import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { createRequire } from 'node:module';

const require = createRequire('c:/Users/Chontipan-PC/Documents/Waste/package.json');
const { chromium } = require('playwright');

const ROOT = 'c:/Users/Chontipan-PC/Documents/Waste';
const CLIP_ONNX = 'C:/Users/Chontipan-PC/.gemini/antigravity/brain/8daece2b-eb2a-4c7f-8706-ecfebdb23f9c/scratch/clip_cache/vision_model_quantized.onnx';

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.wasm': 'application/wasm',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.onnx': 'application/octet-stream',
  '.webmanifest': 'application/manifest+json',
};

const server = http.createServer((req, res) => {
  const urlPath = decodeURIComponent(req.url.split('?')[0]);
  const fp = path.resolve(ROOT, '.' + (urlPath === '/' ? '/index.html' : urlPath));
  if (!fp.startsWith(ROOT + path.sep)) {
    res.writeHead(403);
    return res.end('Forbidden');
  }
  fs.readFile(fp, (err, data) => {
    if (err) {
      res.writeHead(404);
      return res.end('Not found');
    }
    const ext = path.extname(fp).toLowerCase();
    res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
    res.end(data);
  });
});

await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
const { port } = server.address();
const baseUrl = `http://127.0.0.1:${port}/`;

const browser = await chromium.launch({ headless: true });
try {
  const context = await browser.newContext();
  const page = await context.newPage();

  // Serve cached CLIP quantized ONNX locally so timing measures WebAssembly session init & inference, not Internet bandwidth
  if (fs.existsSync(CLIP_ONNX)) {
    const clipBytes = fs.readFileSync(CLIP_ONNX);
    await page.route('https://huggingface.co/**', async (route) => {
      await route.fulfill({
        status: 200,
        headers: {
          'Content-Type': 'application/octet-stream',
          'Content-Length': String(clipBytes.length),
          'Access-Control-Allow-Origin': '*',
        },
        body: clipBytes,
      });
    });
  }

  // Minimal harness loading vendor ort.min.js + ai-vision.js cleanly without camera UI startup
  await page.goto(baseUrl);
  const results = await page.evaluate(async () => {
    // Wait until RecycleNet / Waste3BinModel / ClipZeroShotModel and ort are available
    const canvas = document.createElement('canvas');
    canvas.width = 480;
    canvas.height = 480;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#e2e8f0';
    ctx.fillRect(0, 0, 480, 480);
    ctx.fillStyle = '#0284c7';
    ctx.fillRect(160, 100, 160, 280);

    function stats(arr) {
      const sorted = [...arr].sort((a, b) => a - b);
      const mean = arr.reduce((s, x) => s + x, 0) / arr.length;
      const sd = Math.sqrt(arr.reduce((s, x) => s + (x - mean) ** 2, 0) / arr.length);
      const mid = Math.floor(sorted.length / 2);
      const median = sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
      return { mean: +mean.toFixed(1), sd: +sd.toFixed(1), median: +median.toFixed(1), min: +sorted[0].toFixed(1), max: +sorted[sorted.length - 1].toFixed(1) };
    }

    async function bench(name, makeModel, unloadFn) {
      const m = makeModel();
      const t0 = performance.now();
      await m.load();
      const loadMs = +(performance.now() - t0).toFixed(1);
      // Warmup 2 runs
      await m.predict(canvas, true);
      await m.predict(canvas, true);
      const times = [];
      for (let i = 0; i < 10; i++) {
        const ts = performance.now();
        await m.predict(canvas, true);
        times.push(performance.now() - ts);
      }
      if (unloadFn) await unloadFn(m);
      return { name, loadMs, ...stats(times) };
    }

    const r1 = await bench('RecycleNet-Small', () => new window.RecycleNet(), async (m) => { if (m.session?.release) await m.session.release(); });
    const r2 = await bench('Waste3Bin-v2', () => new window.Waste3BinModel(), async (m) => { if (m.session?.release) await m.session.release(); });
    const r3 = await bench('CLIP ViT-B/32 INT8', () => new window.ClipZeroShotModel(), async (m) => { await m.unload(); });
    return {
      userAgent: navigator.userAgent,
      wasmThreads: ort.env.wasm.numThreads,
      benchmarks: [r1, r2, r3],
    };
  });

  const sizes = {
    recyclenetMB: +(fs.statSync(path.join(ROOT, 'models/recyclenet-small.onnx')).size / (1024 * 1024)).toFixed(2),
    waste3binMB: +(fs.statSync(path.join(ROOT, 'models/waste-3bin.onnx')).size / (1024 * 1024)).toFixed(2),
    clipInt8MB: +(fs.statSync(CLIP_ONNX).size / (1024 * 1024)).toFixed(2),
  };

  console.log(JSON.stringify({
    cpu: os.cpus()[0]?.model,
    cores: os.cpus().length,
    platform: `${os.platform()} ${os.release()}`,
    sizes,
    ...results,
  }, null, 2));
} finally {
  await browser.close();
  server.close();
}
