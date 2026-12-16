"""Hybrid encoders: MobileCLIP-S0 + DINOv2 ViT-S/14 (and CLIP + DINOv2), compared with the single encoders.

Run after eval_taco_mobileclip.py (it reads the cached features in CACHE_DIR; same environment variables).
Two ways to combine two frozen encoders, both with logistic regression C = 10:
  concat    - L2-normalised features of each encoder side by side, one probe
  ensemble  - one probe per encoder, average of the two predicted probabilities
Same folds, seeds, k and draws as reproduce_tables_3_4.py / eval_taco_mobileclip.py. Paired t-tests over the 5 seed
means compare each hybrid with the better of its two parts. Output: CACHE_DIR/hybrid_report.txt
"""
import numpy as np
from scipy.stats import ttest_rel
from sklearn.model_selection import StratifiedGroupKFold

import reproduce_tables_3_4 as R
import eval_taco_mobileclip as E

PAIRS = [("MobileCLIP-S0", "DINOv2-S"), ("CLIP", "DINOv2-S")]


def load(name, tag, paths):
    if name == "CLIP":
        return R.embed(paths, tag)
    if name == "MobileCLIP-S0":
        return E.mclip_embed(paths, tag)
    return E.dino_embed(paths, tag)


class Model:
    """kind: single | concat | ensemble."""
    def __init__(self, kind, seed=0, w=None):
        self.kind, self.seed, self.w = kind, seed, w

    def fit(self, xs, y):
        if self.kind == "concat":
            self.m = [R.lr(np.hstack(xs), y, self.seed, self.w)]
        else:
            self.m = [R.lr(x, y, self.seed, self.w) for x in xs]
        return self

    def predict(self, xs):
        if self.kind == "concat":
            return self.m[0].predict(np.hstack(xs))
        p = np.mean([m.predict_proba(x) for m, x in zip(self.m, xs)], axis=0)
        return self.m[0].classes_[p.argmax(1)]


def main():
    rep = []
    P = lambda *a: (print(*a, flush=True), rep.append(" ".join(str(x) for x in a)))
    at = R.load_alphatrash(); at_p = [r[0] for r in at]; at_y = np.array([r[1] for r in at]); at_copy = np.array([r[3] for r in at])
    tn = R.load_flat(R.TN_DIR, R.TN_MAP); tn_p = [r[0] for r in tn]; tn_y = np.array([r[1] for r in tn])
    rw = R.load_flat(R.RW_DIR, R.RW_MAP); rw_p = [r[0] for r in rw]; rw_y = np.array([r[1] for r in rw])
    tc_p, tc_y, tc_photo = E.load_taco()
    F = {n: {t: load(n, t, p) for t, p in [("alphatrash", at_p), ("trashnet", tn_p), ("realwaste", rw_p), ("taco", tc_p)]}
         for n in ["CLIP", "MobileCLIP-S0", "DINOv2-S"]}
    yi = np.array([R.C5.index(c) for c in at_y])
    variants = [("single", (n,)) for n in ["CLIP", "MobileCLIP-S0", "DINOv2-S"]] + \
               [(k, pr) for pr in PAIRS for k in ("concat", "ensemble")]
    label = lambda k, names: names[0] if k == "single" else f"{k}({' + '.join(names)})"

    P("=== AlphaTrash object-disjoint 5-fold (tau = 0.85, groups from CLIP embeddings) ===")
    g = R.adjacent_groups(F["CLIP"]["alphatrash"], yi, None, 0.85, force_same=at_copy)
    for k, names in variants:
        xs = [F[n]["alphatrash"] for n in names]; o = np.zeros(len(yi), np.int64)
        for a, b in StratifiedGroupKFold(5, shuffle=True, random_state=0).split(xs[0], yi, g):
            o[b] = Model(k).fit([x[a] for x in xs], yi[a]).predict([x[b] for x in xs])
        v = R.bacc(yi, o, None); ci = R.boot_ci(yi, o, g)
        P(f"{label(k, names)}: {R.fmt(v, ci)}")

    P("\n=== Unseen sites, trained on all AlphaTrash (balanced accuracy over shared non-glass classes) ===")
    sites = [("TrashNet", "trashnet", tn_y, None), ("RealWaste", "realwaste", rw_y, None), ("TACO", "taco", tc_y, tc_photo)]
    for name, tag, y_all, _ in sites:
        sh = y_all != "glass"; y = np.array([R.C5.index(c) for c in y_all[sh]])
        for k, names in variants:
            m = Model(k).fit([F[n]["alphatrash"] for n in names], yi)
            p = m.predict([F[n][tag][sh] for n in names]); v = R.bacc(y, p, None); ci = R.boot_ci(y, p)
            P(f"{name} | {label(k, names)}: {R.fmt(v, ci)}")

    P("\n=== Few-shot on-site, 5 seeds, balanced accuracy mean ± SD (image-level and grouped draws) ===")
    for name, tag, y_all, photo in sites:
        sh = y_all != "glass"; ylab = y_all[sh]
        classes = [c for c in R.C5 if c in set(ylab)]; y = np.array([classes.index(c) for c in ylab])
        grp = R.adjacent_groups(F["CLIP"][tag][sh], y, None, 0.85) if photo is None else photo[sh]
        for kk in (10, 50):
            acc = {}
            for seed in R.SEEDS:
                rng = np.random.default_rng(seed)
                for mode in ("img", "grp"):
                    if mode == "img":
                        tr = np.concatenate([rng.permutation(np.where(y == c)[0])[:kk] for c in range(len(classes))])
                        te = np.setdiff1d(np.arange(len(y)), tr)
                    else:
                        tr, used = [], set()
                        for c in range(len(classes)):
                            for gg in rng.permutation(np.unique(grp[y == c]))[:kk]:
                                tr.append(int(rng.choice(np.where((grp == gg) & (y == c))[0]))); used.add(int(gg))
                        tr = np.array(tr); te = np.array([i for i in range(len(y)) if int(grp[i]) not in used])
                    for k, names in variants:
                        xs = [F[n][tag][sh] for n in names]
                        p = Model(k, seed).fit([x[tr] for x in xs], y[tr]).predict([x[te] for x in xs])
                        acc.setdefault((label(k, names), mode), []).append(R.bacc(y[te], p, None))
            for mode in ("img", "grp"):
                line = " | ".join(f"{lab} {np.mean(v):.1f} ± {np.std(v, ddof=1):.1f}" for (lab, md), v in acc.items() if md == mode)
                P(f"{name} k={kk} {mode}: {line}")
                for pr in PAIRS:
                    best = max(pr, key=lambda n: np.mean(acc[(n, mode)]))
                    for k in ("concat", "ensemble"):
                        h = acc[(label(k, pr), mode)]
                        t = ttest_rel(h, acc[(best, mode)]).pvalue
                        P(f"    {label(k, pr)} - {best}: {np.mean(h) - np.mean(acc[(best, mode)]):+.1f} points, paired t p = {t:.3g}")
    (R.CACHE / "hybrid_report.txt").write_text("\n".join(rep), encoding="utf-8")


if __name__ == "__main__":
    main()
