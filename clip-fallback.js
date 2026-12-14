// Optional second opinion on unresolved guarded scans only.
const ClipFallback = (() => {
    function eligible(c) {
        return Boolean(c && !c.key && !c.info && !c.retry && !c.batteryWarning &&
            !c.hazardReview && (c.uncertain || c.guardedReview));
    }

    function resolve(c, p, threshold = 0.80) {
        if (!eligible(c) || !p) return c;
        if (p.bin === 'hazardous') return {hazardReview:true, fromClip:true};
        if (!['general','recyclable'].includes(p.bin) ||
            !Number.isFinite(p.score) || p.score < threshold || p.score > 1 ||
            !Number.isFinite(p.margin) || p.margin < 0.15) return c;
        return {key:p.bin, score:p.score, fromClip:true};
    }

    // Keep this model independent of the primary CLIP mode. Loading is shared
    // across scans, and timing out never replaces an unresolved result.
    function create(factory, limitMs = 8000) {
        let model, loading;
        async function ask(c, source, current, threshold) {
            if (!eligible(c) || !current()) return c;
            let timer;
            try {
                if (!model) model = factory();
                if (!model.ready && !loading) {
                    loading = model.load().finally(() => { loading = null; });
                }
                const work = async () => {
                    if (loading) await loading;
                    if (!model.ready || !current()) return c;
                    const p = await model.predict(source, false);
                    return current() ? resolve(c, p, threshold) : c;
                };
                return await Promise.race([work(), new Promise(done => {
                    timer = setTimeout(() => done(c), limitMs);
                })]);
            } catch {
                return c;
            } finally {
                clearTimeout(timer);
            }
        }
        return {ask};
    }
    return {eligible, resolve, create};
})();
if (typeof module !== 'undefined') module.exports = ClipFallback;
