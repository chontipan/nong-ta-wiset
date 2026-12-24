// Measured single-thread WebAssembly latency of the confidence-gated MobileCLIP-S0 -> DINOv2-S cascade, per image,
// in headless Chromium at 1x and under 4x CPU throttling (same settings as bench_hybrid_wasm.mjs).
// Inputs come from scripts/export_cascade_bench.py: preprocessed tensors of random test images per unseen site, the
// seed-0 k = 50 probe weights and tau. Each image is timed from its tensors to the final class: MobileCLIP-S0 encoder,
// L2 norm, probe softmax, and only if the top probability is below tau, DINOv2-S encoder, [CLS | mean patch] feature,
// L2 norm, probe softmax and the average. Image decoding and resizing are not timed. 2 warm-up images per site.
// Browser decisions are compared with the Python decisions to check the port.
// Usage: MCLIP_ONNX_PATH=... DINO_ONNX_PATH=... BENCH_DIR=... node scripts/bench_cascade_wasm.mjs
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const require = createRequire(path.join(ROOT, 'package.json'));
const { chromium } = require('playwright');
const DIR = process.env.BENCH_DIR;
const meta = JSON.parse(fs.readFileSync(path.join(DIR, 'cascade_bench.json'), 'utf8'));

const files = { '/m0.onnx': process.env.MCLIP_ONNX_PATH, '/m1.onnx': process.env.DINO_ONNX_PATH, '/meta.json': path.join(DIR, 'cascade_bench.json') };
for (const f of fs.readdirSync(path.join(ROOT, 'vendor/ort'))) files['/vendor/ort/' + f] = path.join(ROOT, 'vendor/ort', f);
for (const tag of Object.keys(meta)) files[`/${tag}.bin`] = path.join(DIR, `cascade_${tag}.bin`);
const MIME = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.wasm': 'application/wasm', '.json': 'application/json' };
const server = http.createServer((req, res) => {
  const u = req.url.split('?')[0];
  if (u === '/') { res.writeHead(200, { 'Content-Type': 'text/html' }); return res.end('<script src="/vendor/ort/ort.wasm.min.js"></script>'); }
  const fp = files[u];
  if (!fp) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(fp)] || 'application/octet-stream' });
  fs.createReadStream(fp).pipe(res);
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${server.address().port}/`;

const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROMIUM_PATH || undefined });
const out = { cpu: os.cpus()[0]?.model, cores: os.cpus().length, platform: `${os.platform()} ${os.release()}`, chromium: browser.version(), runs: [] };
try {
  for (const throttle of [1, 4]) {
    const page = await (await browser.newContext()).newPage();
    await page.goto(base);
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: throttle });
    for (const tag of Object.keys(meta)) {
      const r = await page.evaluate(async (tag) => {
        ort.env.wasm.numThreads = 1;
        ort.env.wasm.wasmPaths = '/vendor/ort/';
        const M = (await (await fetch('/meta.json')).json())[tag];
        const buf = new Float32Array(await (await fetch(`/${tag}.bin`)).arrayBuffer());
        const a = await ort.InferenceSession.create('/m0.onnx', { executionProviders: ['wasm'] });
        const b = await ort.InferenceSession.create('/m1.onnx', { executionProviders: ['wasm'] });
        const SA = 3 * 256 * 256, SB = 3 * 224 * 224;
        const l2 = (v) => { let n = 0; for (const x of v) n += x * x; n = Math.sqrt(n) + 1e-12; return v.map((x) => x / n); };
        const probe = (P, v) => {
          const z = P.coef.map((w, c) => w.reduce((s, x, i) => s + x * v[i], P.intercept[c]));
          const m = Math.max(...z); const e = z.map((x) => Math.exp(x - m)); const s = e.reduce((x, y) => x + y, 0);
          return e.map((x) => x / s);
        };
        const classify = async (i) => {
          const off = i * (SA + SB);
          const ea = await a.run({ pixel_values: new ort.Tensor('float32', buf.subarray(off, off + SA), [1, 3, 256, 256]) });
          const pm = probe(M.mclip, l2(Array.from(ea.image_embeds.data)));
          if (Math.max(...pm) >= M.tau) return { pred: pm.indexOf(Math.max(...pm)), passed: 0 };
          const hb = (await b.run({ pixel_values: new ort.Tensor('float32', buf.subarray(off + SA, off + SA + SB), [1, 3, 224, 224]) })).last_hidden_state;
          const [, T, D] = hb.dims; const h = hb.data; const f = new Array(2 * D).fill(0);
          for (let d = 0; d < D; d++) f[d] = h[d];
          for (let t = 1; t < T; t++) for (let d = 0; d < D; d++) f[D + d] += h[t * D + d] / (T - 1);
          const pd = probe(M.dino, l2(f)); const pe = pm.map((x, c) => (x + pd[c]) / 2);
          return { pred: pe.indexOf(Math.max(...pe)), passed: 1 };
        };
        await classify(0); await classify(1);
        const t = [], passed = [], pred = [];
        for (let i = 0; i < M.n; i++) { const s0 = performance.now(); const o = await classify(i); t.push(performance.now() - s0); passed.push(o.passed); pred.push(o.pred); }
        await a.release(); await b.release();
        const mean = (xs) => xs.reduce((x, y) => x + y, 0) / Math.max(xs.length, 1);
        const med = (xs) => { const s = [...xs].sort((x, y) => x - y); const n = s.length; return n ? (n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2) : null; };
        const tp = t.filter((_, i) => passed[i]), tk = t.filter((_, i) => !passed[i]);
        return {
          n: M.n, passShare: mean(passed), mean: +mean(t).toFixed(1), median: +med(t).toFixed(1),
          meanKept: +mean(tk).toFixed(1), medianKept: +med(tk).toFixed(1), meanPassed: +mean(tp).toFixed(1), medianPassed: +med(tp).toFixed(1),
          agreePassed: mean(passed.map((p, i) => +(p === M.py_passed[i]))), agreePred: mean(pred.map((p, i) => +(p === M.py_pred[i]))),
          testPassShareAll: M.test_pass_share_all,
        };
      }, tag);
      r.expectedMeanAtTestShare = +(r.meanKept + r.testPassShareAll * (r.meanPassed - r.meanKept)).toFixed(1);
      out.runs.push({ site: meta[tag].site, throttle, ...r });
      console.error(meta[tag].site, throttle + 'x', JSON.stringify(r));
    }
    await page.close();
  }
  console.log(JSON.stringify(out, null, 2));
} finally {
  await browser.close();
  server.close();
}
