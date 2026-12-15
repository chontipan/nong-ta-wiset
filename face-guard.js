// Keeps photos that show a person's face out of the shared dataset (PDPA).
// The check runs on the device before anything is uploaded, and it fails
// closed: if the face detector cannot load or run, the photo is not saved.
const FaceGuard = (() => {
    // Ultra-Light face detector (RFB-320) score. 0.7 caught every face crop that
    // 0.5 caught in our check, and flags about 6% of plain waste photos.
    const THRESHOLD = 0.7;

    // scores: the model's [N, 2] output flattened; column 1 is "face".
    function hasFace(scores, threshold = THRESHOLD) {
        if (!scores || !scores.length) return false;
        for (let i = 1; i < scores.length; i += 2) {
            if (!(scores[i] < threshold)) return true; // NaN counts as a face
        }
        return false;
    }

    function withTimeout(promise, ms) {
        let timer;
        const limit = new Promise((_, reject) => {
            timer = setTimeout(() => reject(new Error('face check timed out')), ms);
        });
        return Promise.race([promise, limit]).finally(() => clearTimeout(timer));
    }

    function create(factory, limitMs = 10000) {
        let model = null;
        let loading = null;

        function ready() {
            if (!loading) {
                model = factory();
                loading = Promise.resolve(model.load()).then(() => model);
                loading.catch(() => { loading = null; }); // try again on the next photo
            }
            return withTimeout(loading, limitMs);
        }

        // true only when the detector ran and found no face.
        async function isSafe(image) {
            try {
                const m = await ready();
                return (await withTimeout(Promise.resolve(m.detect(image)), limitMs)) === false;
            } catch (e) {
                return false;
            }
        }

        return { isSafe, warm: () => ready().catch(() => {}) };
    }

    return { THRESHOLD, hasFace, create };
})();
if (typeof module !== 'undefined') module.exports = FaceGuard;
