// Single-thread ONNX Runtime Web (WebAssembly) latency of the candidate image encoders in headless Chromium.
// Same protocol as bench_browser_wasm.mjs: cached local weights, 2 warm-up runs, 10 timed runs, at 1x and
// under 4x CPU throttling (Chrome DevTools Protocol). Input is a fixed random tensor, so only the encoder is timed.
//
// Usage: CLIP_ONNX_PATH=... MCLIP_ONNX_PATH=... DINO_ONNX_PATH=... node scripts/bench_encoders_wasm.mjs
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const require = createRequire(path.join(ROOT, 'package.json'));
const { chromium } = require('playwright');

const MODELS = [
  ['CLIP ViT-B/32 INT8', process.env.CLIP_ONNX_PATH, 224],
  ['MobileCLIP-S0 FP32', process.env.MCLIP_ONNX_PATH, 256],
  ['DINOv2 ViT-S/14 INT8', process.env.DINO_ONNX_PATH, 224],
].filter(([, p]) => p && fs.existsSync(p));

const files = { '/vendor/ort/ort.wasm.min.js': path.join(ROOT, 'vendor/ort/ort.wasm.min.js') };
for (const f of fs.readdirSync(path.join(ROOT, 'vendor/ort'))) files['/vendor/ort/' + f] = path.join(ROOT, 'vendor/ort', f);
MODELS.forEach(([, p], i) => { files[`/m${i}.onnx`] = p; });
const MIME = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.wasm': 'application/wasm' };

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

const browser = await chromium.launch({ headless: true });
const out = { cpu: os.cpus()[0]?.model, cores: os.cpus().length, platform: `${os.platform()} ${os.release()}`, chromium: browser.version(), runs: [] };
try {
  for (const throttle of [1, 4]) {
    const page = await (await browser.newContext()).newPage();
    await page.goto(base);
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: throttle });
    for (let i = 0; i < MODELS.length; i++) {
      const [name, p, size] = MODELS[i];
      const r = await page.evaluate(async ({ url, size }) => {
        ort.env.wasm.numThreads = 1;
        ort.env.wasm.wasmPaths = '/vendor/ort/';
        const t0 = performance.now();
        const s = await ort.InferenceSession.create(url, { executionProviders: ['wasm'] });
        const initMs = performance.now() - t0;
        const data = new Float32Array(3 * size * size);
        for (let j = 0; j < data.length; j++) data[j] = Math.sin(j) * 0.5;
        const feeds = { [s.inputNames[0]]: new ort.Tensor('float32', data, [1, 3, size, size]) };
        await s.run(feeds); await s.run(feeds);
        const t = [];
        for (let j = 0; j < 10; j++) { const a = performance.now(); await s.run(feeds); t.push(performance.now() - a); }
        await s.release();
        t.sort((a, b) => a - b);
        const mean = t.reduce((x, y) => x + y, 0) / t.length;
        const sd = Math.sqrt(t.reduce((x, y) => x + (y - mean) ** 2, 0) / t.length);
        return { initMs: +initMs.toFixed(1), mean: +mean.toFixed(1), sd: +sd.toFixed(1), median: +((t[4] + t[5]) / 2).toFixed(1) };
      }, { url: `/m${i}.onnx`, size });
      out.runs.push({ name, throttle, sizeMB: +(fs.statSync(p).size / 1e6).toFixed(1), ...r });
      console.error(name, throttle + 'x', JSON.stringify(r));
    }
    await page.close();
  }
  console.log(JSON.stringify(out, null, 2));
} finally {
  await browser.close();
  server.close();
}
