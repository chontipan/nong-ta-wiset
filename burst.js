// Experimental snapshot mode. Scores are evidence, not calibrated probabilities.
const BurstScan = (() => {
    function quality(rgba, size) {
        const y = new Float32Array(size * size);
        let sum = 0, energy = 0;
        for (let i = 0; i < y.length; i++) {
            const j = i * 4;
            sum += y[i] = 0.299 * rgba[j] + 0.587 * rgba[j + 1] + 0.114 * rgba[j + 2];
        }
        for (let row = 1; row < size - 1; row++) {
            for (let col = 1; col < size - 1; col++) {
                const i = row * size + col;
                const lap = 4 * y[i] - y[i - 1] - y[i + 1] - y[i - size] - y[i + size];
                energy += lap * lap;
            }
        }
        const light = sum / y.length;
        const sharpness = energy / ((size - 2) ** 2);
        return { sharpness, usable: light >= 28 && light <= 235 && sharpness >= 16 };
    }

    // Sample distinct presented frames. On older browsers prefer a missed
    // sample over counting the same decoded frame repeatedly.
    function nextFrame(video) {
        if (!video.requestVideoFrameCallback) return new Promise(resolve => setTimeout(resolve, 85));
        return new Promise(resolve => {
            const id = video.requestVideoFrameCallback((_, meta) => {
                clearTimeout(timer);
                resolve(meta.mediaTime);
            });
            const timer = setTimeout(() => {
                video.cancelVideoFrameCallback(id);
                resolve(null);
            }, 350);
        });
    }

    async function capture(video, isCurrent, empty, ratio) {
        const probe = document.createElement('canvas');
        probe.width = probe.height = 96;
        const ctx = probe.getContext('2d', { willReadFrequently: true });
        const frames = [];
        let lastTime;
        for (let i = 0; i < 7; i++) {
            const stamp = await nextFrame(video);
            if (!isCurrent() || video.readyState < 2 || stamp === null) break;
            const time = stamp ?? video.getVideoPlaybackQuality?.().totalVideoFrames ?? video.currentTime;
            if (time === lastTime) continue;
            lastTime = time;
            const w = video.videoWidth, h = video.videoHeight;
            if (!w || !h) break;
            const scale = Math.min(1, 960 / Math.max(w, h));
            const source = document.createElement('canvas');
            source.width = Math.round(w * scale);
            source.height = Math.round(h * scale);
            source.getContext('2d').drawImage(video, 0, 0, source.width, source.height);
            if (empty(source)) continue;
            const side = Math.min(source.width, source.height) * ratio;
            ctx.drawImage(source, (source.width - side) / 2, (source.height - side) / 2, side, side, 0, 0, 96, 96);
            const q = quality(ctx.getImageData(0, 0, 96, 96).data, 96);
            if (q.usable) frames.push({ source, sharpness: q.sharpness });
        }
        return frames.sort((a, b) => b.sharpness - a.sharpness).slice(0, 5);
    }

    async function decide(frames, rn, w3, threshold, isCurrent) {
        if (frames.length !== 5) return { retry: 'ภาพชัดไม่พอ ลองเพิ่มแสง ถือขยะให้นิ่งตรงกลาง แล้วสแกนอีกครั้ง' };
        if (!w3?.ready) return { retry: 'โมเดลที่สองยังไม่พร้อม ลองอีกครั้งหรือปิดโหมดหลายภาพ' };
        const votes = [];
        for (const { source } of frames) {
            if (!isCurrent()) return null;
            const a = await rn.predict(source, true, threshold, 0.15);
            if (a.batteryWarning) return { source, batteryWarning: true };
            const b = await w3.predict(source, true);
            if (!b) continue;
            if (b.bin === 'hazardous') return { source, hazardReview: true };
            const foam = a.foamScore >= 0.90;
            const bin = foam || a.label === 'trash' ? 'general' : 'recyclable';
            const score = foam ? a.foamScore : a.recyclablePairScore ?? a.score;
            const margin = a.recyclablePairScore == null ? a.margin : score - a.outsidePairScore;
            if (bin === b.bin && score >= threshold && (foam || margin >= 0.15)
                && b.score >= threshold && b.margin >= 0.15) {
                votes.push({ source, bin, label: foam ? 'trash' : a.label, score: Math.min(score, b.score) });
            }
        }
        for (const key of ['general', 'recyclable']) {
            const matching = votes.filter(v => v.bin === key);
            if (matching.length < 4) continue;
            const label = matching.find(v => matching.filter(m => m.label === v.label).length >= 4)?.label;
            const sample = matching.find(v => v.label === label) || matching[0];
            return { key, label, source: sample.source, votes: matching.length,
                score: matching.reduce((s, v) => s + v.score, 0) / matching.length };
        }
        return { source: frames[0].source, uncertain: true };
    }
    return { quality, capture, decide };
})();
if (typeof module !== 'undefined') module.exports = BurstScan;
