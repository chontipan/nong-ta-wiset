// Frozen decision rule used in the multi-view study. No training or persistence.
const GuardedScan = (() => {
    async function decide(predict, burst, threshold = 0.65) {
        const views = [];
        const confirmed = ({candidate, second}) => candidate?.key && second?.bin === candidate.key
            && second.score >= threshold && second.margin >= 0.15;
        const first = await predict(1);
        views.push(first);
        if (first.candidate?.batteryWarning || first.candidate?.key === 'hazardous' || confirmed(first)) {
            return {stage:'full', candidate:first.candidate};
        }
        for (const ratio of [0.85, 0.72]) views.push(await predict(ratio));
        const warning = views.find(v => v.candidate?.batteryWarning)
            || views.find(v => v.candidate?.key === 'hazardous');
        if (warning) return {stage:'vote', candidate:warning.candidate};
        const winner = views.find(v => v.candidate?.key &&
            views.filter(w => w.candidate?.key === v.candidate.key).length >= 2);
        const stage = winner ? 'vote' : 'burst';
        const candidate = winner ? winner.candidate : await burst();
        if (candidate?.key === 'recyclable' &&
            !views.some(v => v.candidate?.key === 'recyclable' && confirmed(v))) {
            return {stage, candidate:{guardedReview:true}};
        }
        return {stage, candidate};
    }
    return {decide};
})();
if (typeof module !== 'undefined') module.exports = GuardedScan;
