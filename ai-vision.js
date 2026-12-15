const IMAGENET_MEAN = [0.485, 0.456, 0.406];
const IMAGENET_STD = [0.229, 0.224, 0.225];
const CENTER_FOCUS_RATIO = 0.72;

function extractImageTensor(context, source, size, mean, std, cropCenter) {
    const plane = size * size;
    const width = source.videoWidth || source.naturalWidth || source.width;
    const height = source.videoHeight || source.naturalHeight || source.height;
    const side = Math.min(width, height) * CENTER_FOCUS_RATIO;
    const region = cropCenter
        ? [(width - side) / 2, (height - side) / 2, side, side]
        : [0, 0, width, height];
    context.drawImage(source, ...region, 0, 0, size, size);
    const rgba = context.getImageData(0, 0, size, size).data;
    const data = new Float32Array(3 * plane);
    for (let channel = 0; channel < 3; channel++) {
        for (let i = 0; i < plane; i++) {
            data[channel * plane + i] = (rgba[i * 4 + channel] / 255 - mean[channel]) / std[channel];
        }
    }
    return new ort.Tensor('float32', data, [1, 3, size, size]);
}

/* RecycleNet MobileNetV3 Small, RGB / ImageNet normalization, NCHW. */
window.RecycleNet = class RecycleNet {
    constructor() {
        this.canvas = document.createElement('canvas');
        this.canvas.width = this.canvas.height = 224;
        this.context = this.canvas.getContext('2d', { willReadFrequently: true });
        this.queue = Promise.resolve();
    }

    async load() {
        ort.env.wasm.numThreads = 1;
        ort.env.wasm.wasmPaths = new URL('vendor/ort/', document.baseURI).href;
        const modelUrl = new URL('models/recyclenet-small.onnx', document.baseURI);
        const deadline = AbortSignal.timeout(12000);
        let onTimeout;
        const timeout = new Promise((_, reject) => {
            onTimeout = () => reject(new Error('RecycleNet initialization timed out'));
            deadline.addEventListener('abort', onTimeout, { once: true });
        });
        const initialize = async () => {
            const response = await fetch(modelUrl, { signal: deadline });
            if (!response.ok) throw new Error(`RecycleNet download failed (HTTP ${response.status})`);
            const bytes = await response.arrayBuffer();
            const session = await ort.InferenceSession.create(bytes, { executionProviders: ['wasm'] });
            if (deadline.aborted) await session.release();
            return session;
        };
        try {
            this.session = await Promise.race([initialize(), timeout]);
        } finally {
            deadline.removeEventListener('abort', onTimeout);
        }
    }

    predict(source, cropCenter = false, confidenceThreshold = 0.65, minimumMargin = 0.15) {
        const task = this.queue.then(() => this.run(source, cropCenter, confidenceThreshold, minimumMargin));
        this.queue = task.catch(() => {});
        return task;
    }

    async run(source, cropCenter, confidenceThreshold, minimumMargin) {
        const input = extractImageTensor(this.context, source, 224, IMAGENET_MEAN, IMAGENET_STD, cropCenter);
        const { logits, material_log_odds: materialLogOdds, battery_score: batteryScore, coin_score: coinScore, foam_score: foamScore } = await this.session.run({ image: input });
        const labels = ['cardboard', 'glass', 'metal', 'paper', 'plastic', 'trash'];
        const max = Math.max(...logits.data);
        const scores = Array.from(logits.data, value => Math.exp(value - max));
        const sum = scores.reduce((total, value) => total + value, 0);
        const rank = () => labels.map((_, i) => i).sort((a, b) => scores[b] - scores[a]);
        let [best, second] = rank();
        const recyclePair = best !== 5 && second !== 5
            ? { recyclablePairScore: (scores[best] + scores[second]) / sum, outsidePairScore: scores[5] / sum }
            : {};
        const glass = 1;
        const plastic = 4;
        const pairIsOnTop = (best === glass && second === plastic) || (best === plastic && second === glass);
        const uncertain = scores[best] / sum < confidenceThreshold
            || (scores[best] - scores[second]) / sum < minimumMargin;
        const helperOdds = materialLogOdds?.data[0];
        if (pairIsOnTop && uncertain && Number.isFinite(helperOdds)) {
            // Split only the existing probability mass of the two materials.
            const pairMass = scores[glass] + scores[plastic];
            const blendedOdds = (logits.data[plastic] - logits.data[glass] + helperOdds) / 2;
            const plasticShare = 1 / (1 + Math.exp(-blendedOdds));
            scores[plastic] = pairMass * plasticShare;
            scores[glass] = pairMass * (1 - plasticShare);
            [best, second] = rank();
        }
        const recyclableIndices = [0, 1, 2, 3, 4];
        const bestRecyclableIdx = recyclableIndices.reduce((a, b) => (scores[b] > scores[a] ? b : a), 0);
        return { label: labels[best], score: scores[best] / sum, margin: (scores[best] - scores[second]) / sum, ...recyclePair,
            bestRecyclableLabel: labels[bestRecyclableIdx],
            foamScore: foamScore?.data[0],
            batteryScore: batteryScore?.data[0],
            batteryWarning: batteryScore?.data[0] >= 0.66 || coinScore?.data[0] >= 0.85 };
    }
};

/* 3-Bin ONNX Classifier (Yellow Recyclable, Blue General, Red Hazardous - MobileNetV3-Small, 91.4% Thai+Global val acc, 97.8% hazardous F1). */
window.Waste3BinModel = class Waste3BinModel {
    constructor() {
        this.canvas = document.createElement('canvas');
        this.canvas.width = this.canvas.height = 224;
        this.context = this.canvas.getContext('2d', { willReadFrequently: true });
        this.queue = Promise.resolve();
        this.session = null;
        this.ready = false;
    }

    async load() {
        ort.env.wasm.numThreads = 1;
        ort.env.wasm.wasmPaths = new URL('vendor/ort/', document.baseURI).href;
        const modelUrl = new URL('models/waste-3bin.onnx', document.baseURI);
        const res = await fetch(modelUrl);
        if (!res.ok) throw new Error(`Waste3Bin download failed (HTTP ${res.status})`);
        const bytes = await res.arrayBuffer();
        this.session = await ort.InferenceSession.create(bytes, { executionProviders: ['wasm'] });
        this.ready = true;
    }

    predict(source, cropCenter = false) {
        const task = this.queue.then(() => this.run(source, cropCenter));
        this.queue = task.catch(() => {});
        return task;
    }

    async run(source, cropCenter) {
        if (!this.ready || !this.session) return null;
        const input = extractImageTensor(this.context, source, 224, IMAGENET_MEAN, IMAGENET_STD, cropCenter);
        const { logits } = await this.session.run({ image: input });
        const labels = ['recyclable', 'general', 'hazardous'];
        const max = Math.max(...logits.data);
        const scores = Array.from(logits.data, v => Math.exp(v - max));
        const sum = scores.reduce((t, v) => t + v, 0);
        const ranked = labels.map((_, i) => i).sort((a, b) => scores[b] - scores[a]);
        const [best, second] = ranked;
        return {
            bin: labels[best],
            score: scores[best] / sum,
            margin: (scores[best] - scores[second]) / sum
        };
    }
};

/* Ultra-Light face detector (RFB-320, MIT, ~1.2 MB). Used only to keep photos
   that show a face out of the shared dataset; see face-guard.js. */
window.FaceGuardModel = class FaceGuardModel {
    constructor() {
        this.canvas = document.createElement('canvas');
        this.canvas.width = 320;
        this.canvas.height = 240;
        this.context = this.canvas.getContext('2d', { willReadFrequently: true });
        this.session = null;
        this.queue = Promise.resolve();
    }

    async load() {
        ort.env.wasm.numThreads = 1;
        ort.env.wasm.wasmPaths = new URL('vendor/ort/', document.baseURI).href;
        const res = await fetch(new URL('models/face-rfb320.onnx', document.baseURI));
        if (!res.ok) throw new Error(`Face detector download failed (HTTP ${res.status})`);
        this.session = await ort.InferenceSession.create(await res.arrayBuffer(), { executionProviders: ['wasm'] });
    }

    // image: a data URL or anything drawImage accepts. Resolves true when a face is found.
    detect(image) {
        const task = this.queue.then(() => this.run(image));
        this.queue = task.catch(() => {});
        return task;
    }

    async run(image) {
        let source = image;
        if (typeof image === 'string') {
            source = new Image();
            source.src = image;
            await source.decode();
        }
        const sw = source.videoWidth || source.naturalWidth || source.width;
        const sh = source.videoHeight || source.naturalHeight || source.height;
        const W = 320, H = 240;
        const scale = Math.min(W / sw, H / sh);
        const dw = sw * scale, dh = sh * scale;
        const g = this.context;
        g.fillStyle = '#000';
        g.fillRect(0, 0, W, H);
        g.drawImage(source, (W - dw) / 2, (H - dh) / 2, dw, dh);
        const rgba = g.getImageData(0, 0, W, H).data;
        const plane = W * H;
        const data = new Float32Array(3 * plane);
        for (let c = 0; c < 3; c++) {
            for (let i = 0; i < plane; i++) data[c * plane + i] = (rgba[i * 4 + c] - 127) / 128;
        }
        const { scores } = await this.session.run({ input: new ort.Tensor('float32', data, [1, 3, H, W]) });
        return FaceGuard.hasFace(scores.data);
    }
};

/* CLIP ViT-B/32 8-bit Quantized ONNX Zero-Shot Classifier (~89 MB, cached on-device). */
window.ClipZeroShotModel = class ClipZeroShotModel {
    constructor() {
        this.canvas = document.createElement('canvas');
        this.canvas.width = this.canvas.height = 224;
        this.context = this.canvas.getContext('2d', { willReadFrequently: true });
        this.queue = Promise.resolve();
        this.session = null;
        this.ready = false;
        this.meta = null;
        this.lastLatencyMs = 0;
    }

    async load(onProgress) {
        ort.env.wasm.numThreads = 1;
        ort.env.wasm.wasmPaths = new URL('vendor/ort/', document.baseURI).href;

        const metaUrl = new URL('models/clip-text-embeddings.json', document.baseURI);
        const metaRes = await fetch(metaUrl, { cache: 'no-cache' });
        if (!metaRes.ok) throw new Error(`ไม่สามารถโหลดข้อมูลเวกเตอร์ CLIP (HTTP ${metaRes.status})`);
        this.meta = await metaRes.json();

        const size = Number(this.meta.imageSize) || 224;
        this.canvas.width = this.canvas.height = size;
        const modelUrl = this.meta.modelUrl;
        const cacheName = 'ecoscan-clip-v1';

        let bytes = null;
        let cached = false;

        if ('caches' in window) {
            try {
                const cache = await caches.open(cacheName);
                const hit = await cache.match(modelUrl);
                if (hit) {
                    bytes = new Uint8Array(await hit.arrayBuffer());
                    cached = true;
                }
            } catch (e) { /* Cache API unavailable */ }
        }

        if (!bytes) {
            const res = await fetch(modelUrl);
            if (!res.ok) throw new Error(`ดาวน์โหลดโมเดล CLIP ไม่สำเร็จ (HTTP ${res.status})`);
            const total = Number(res.headers.get('Content-Length')) || 89117001;

            if (res.body && res.body.getReader) {
                const reader = res.body.getReader();
                const chunks = [];
                let loaded = 0;
                while (true) {
                    const { done, value } = await reader.read();
                    if (done) break;
                    chunks.push(value);
                    loaded += value.byteLength;
                    onProgress?.({
                        loadedMB: loaded / (1024 * 1024),
                        totalMB: total / (1024 * 1024),
                        percent: Math.min(99, Math.round((loaded / total) * 100))
                    });
                }
                bytes = new Uint8Array(loaded);
                let offset = 0;
                for (const chunk of chunks) {
                    bytes.set(chunk, offset);
                    offset += chunk.byteLength;
                }
            } else {
                bytes = new Uint8Array(await res.arrayBuffer());
            }

            if ('caches' in window && bytes.byteLength > 0) {
                try {
                    const cache = await caches.open(cacheName);
                    await cache.put(
                        modelUrl,
                        new Response(bytes.buffer.slice(0), {
                            headers: {
                                'Content-Type': 'application/octet-stream',
                                'Content-Length': String(bytes.byteLength)
                            }
                        })
                    );
                } catch (e) { /* quota exceeded or private mode */ }
            }
        }

        const nextSession = await ort.InferenceSession.create(bytes.buffer, { executionProviders: ['wasm'] });
        if (this.session && this.session !== nextSession) {
            try { await this.session.release(); } catch (e) { /* ignore */ }
        }
        this.session = nextSession;
        this.ready = true;
        return { cached, classes: (this.meta.classes || []).length };
    }

    async unload() {
        const prev = this.session;
        this.session = null;
        this.ready = false;
        if (prev && prev.release) {
            try { await prev.release(); } catch (e) { /* ignore */ }
        }
    }

    predict(source, cropCenter = true) {
        const task = this.queue.then(() => this.run(source, cropCenter));
        this.queue = task.catch(() => {});
        return task;
    }

    async run(source, cropCenter) {
        if (!this.ready || !this.session || !this.meta) return null;
        const size = Number(this.meta.imageSize) || 224;
        const mean = this.meta.mean || [0.48145466, 0.4578275, 0.40821073];
        const std = this.meta.std || [0.26862954, 0.26130258, 0.27577711];
        const input = extractImageTensor(this.context, source, size, mean, std, cropCenter);

        const inputName = this.session.inputNames?.[0] || 'pixel_values';
        const outputName = this.session.outputNames?.[0] || 'image_embeds';

        const t0 = performance.now();
        const outputs = await this.session.run({ [inputName]: input });
        this.lastLatencyMs = Math.round(performance.now() - t0);

        const embedTensor = outputs[outputName] || Object.values(outputs)[0];
        const raw = embedTensor.data;
        let normSq = 0;
        for (let i = 0; i < raw.length; i++) normSq += raw[i] * raw[i];
        const invNorm = 1 / (Math.sqrt(normSq) + 1e-12);

        const classes = this.meta.classes || [];
        const scale = Number(this.meta.logitScale) || 30.0;
        const logits = new Array(classes.length);
        let maxLogit = -Infinity;

        for (let c = 0; c < classes.length; c++) {
            const vec = classes[c].embedding;
            let dot = 0;
            for (let i = 0; i < raw.length; i++) {
                dot += (raw[i] * invNorm) * vec[i];
            }
            const val = dot * scale;
            logits[c] = val;
            if (val > maxLogit) maxLogit = val;
        }

        const scores = logits.map(v => Math.exp(v - maxLogit));
        const sum = scores.reduce((a, b) => a + b, 0);
        const ranked = classes.map((_, i) => i).sort((a, b) => scores[b] - scores[a]);
        const best = ranked[0];
        const second = ranked[1] ?? best;
        const top = classes[best];

        // Aggregate probabilities at the bin level (e.g., plastic + glass -> recyclable)
        const binTotals = {};
        for (let c = 0; c < classes.length; c++) {
            const b = classes[c].bin;
            binTotals[b] = (binTotals[b] || 0) + scores[c] / sum;
        }
        const sortedBins = Object.values(binTotals).sort((a, b) => b - a);
        const topBinScore = binTotals[top.bin] ?? (scores[best] / sum);
        const secondBinScore = sortedBins[1] ?? 0;

        return {
            label: top.id,
            bin: top.bin,
            thName: top.thName,
            classScore: scores[best] / sum,
            score: topBinScore,
            margin: Math.max(0, topBinScore - secondBinScore),
            latencyMs: this.lastLatencyMs
        };
    }
};

/* Teachable Machine Image Project Loader (lazy-loads TensorFlow.js only when a TM model is used). */
(function () {
    const TFJS_CDN = 'https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.17.0/dist/tf.min.js';
    let tfLoadPromise = null;

    function ensureTfJs() {
        if (typeof window.tf !== 'undefined') return Promise.resolve(window.tf);
        if (!tfLoadPromise) {
            tfLoadPromise = new Promise((resolve, reject) => {
                const script = document.createElement('script');
                script.src = TFJS_CDN;
                script.async = true;
                script.onload = () => (window.tf ? resolve(window.tf) : reject(new Error('TensorFlow.js failed to initialize')));
                script.onerror = () => {
                    tfLoadPromise = null;
                    reject(new Error('ไม่สามารถโหลด TensorFlow.js ได้ กรุณาตรวจสอบอินเทอร์เน็ต'));
                };
                document.head.appendChild(script);
            });
        }
        return tfLoadPromise;
    }

    const TM_BIN_KEYWORDS = [
        ['none', ['background', 'nothing', 'empty', 'none', 'ไม่มีขยะ', 'พื้นหลัง']],
        ['hazardous', ['hazardous', 'hazard', 'battery', 'e-waste', 'ewaste', 'อันตราย', 'ถ่าน', 'แบต']],
        ['money', ['money', 'banknote', 'cash', 'ธนบัตร', 'เงิน']],
        ['plastic_bottle', ['plastic_bottle', 'plastic bottle', 'pet', 'ขวดพลาสติก']],
        ['recyclable', ['recyclable', 'recycle', 'glass', 'metal', 'paper', 'cardboard', 'can', 'plastic', 'รีไซเคิล', 'ขวด', 'กระป๋อง', 'กระดาษ', 'แก้ว']],
        ['general', ['general', 'trash', 'foam', 'organic', 'ทั่วไป', 'โฟม']]
    ];

    function mapTmLabelToBin(label) {
        const lower = String(label || '').toLowerCase();
        for (const [bin, words] of TM_BIN_KEYWORDS) {
            if (words.some(w => lower.includes(w))) return bin;
        }
        return 'general';
    }

    function cleanTmDisplayName(label) {
        const match = String(label || '').match(/^[^:\-–|]+?\s*[:\-–|]\s*(.+)$/);
        return (match ? match[1] : String(label || '')).trim();
    }

    window.TeachableMachineModel = class TeachableMachineModel {
        constructor() {
            this.model = null;
            this.labels = [];
            this.bins = [];
            this.size = 224;
            this.url = '';
            this.ready = false;
            this.queue = Promise.resolve();
        }

        async load(baseUrl) {
            const trimmed = String(baseUrl || '').trim();
            if (!trimmed) throw new Error('กรุณาระบุลิงก์หรือโฟลเดอร์โมเดล Teachable Machine');
            const base = trimmed.endsWith('/') ? trimmed : trimmed + '/';
            const metaRes = await fetch(base + 'metadata.json', { cache: 'no-cache' });
            if (!metaRes.ok) throw new Error(`ไม่พบ metadata.json (HTTP ${metaRes.status})`);
            const meta = await metaRes.json();
            const tfLib = await ensureTfJs();
            const loaded = await tfLib.loadLayersModel(base + 'model.json');
            const size = Number(meta.imageSize) || 224;
            tfLib.tidy(() => loaded.predict(tfLib.zeros([1, size, size, 3])));
            if (this.model && this.model !== loaded) {
                try { this.model.dispose(); } catch (e) { /* ignore */ }
            }
            this.model = loaded;
            this.labels = Array.isArray(meta.labels) ? meta.labels : [];
            this.bins = this.labels.map(mapTmLabelToBin);
            this.size = size;
            this.url = base;
            this.ready = this.labels.length > 0;
            return { labels: this.labels, bins: this.bins, url: this.url };
        }

        unload() {
            if (this.model) {
                try { this.model.dispose(); } catch (e) { /* ignore */ }
            }
            this.model = null;
            this.labels = [];
            this.bins = [];
            this.url = '';
            this.ready = false;
        }

        predict(source, cropCenter = true) {
            const task = this.queue.then(() => this.run(source, cropCenter));
            this.queue = task.catch(() => {});
            return task;
        }

        async run(source, cropCenter) {
            if (!this.ready || !this.model || typeof window.tf === 'undefined') return null;
            const tfLib = window.tf;
            const out = tfLib.tidy(() => {
                const pixels = tfLib.browser.fromPixels(source);
                const [h, w] = pixels.shape;
                const side = Math.min(w, h);
                const y1 = cropCenter ? (h - side) / (2 * h) : 0;
                const x1 = cropCenter ? (w - side) / (2 * w) : 0;
                const y2 = cropCenter ? 1 - y1 : 1;
                const x2 = cropCenter ? 1 - x1 : 1;
                const batch = pixels.expandDims(0).toFloat();
                const crop = tfLib.image.cropAndResize(batch, [[y1, x1, y2, x2]], [0], [this.size, this.size]);
                const input = crop.div(127.5).sub(1);
                return this.model.predict(input).squeeze();
            });
            const probs = Array.from(await out.data());
            out.dispose();
            const ranked = probs.map((p, i) => ({ i, p })).sort((a, b) => b.p - a.p);
            const best = ranked[0];
            const second = ranked[1] || { p: 0 };
            if (!best) return null;
            const label = this.labels[best.i] || `class_${best.i}`;
            return {
                label,
                displayName: cleanTmDisplayName(label),
                bin: this.bins[best.i] || 'general',
                score: best.p,
                margin: best.p - second.p
            };
        }
    };
})();
