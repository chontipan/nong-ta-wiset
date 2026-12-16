"""Paper v11: label-budget curve and a zero-shot + linear-probe blend (reads cached features; same env as eval_methods_v8.py).

1) Label-budget curve: on-site linear probes (C = 10) for MobileNetV2, CLIP, MobileCLIP-S0 and DINOv2-S with
   k = 1, 2, 5, 10, 20, 50, 100 photos per class on TrashNet, RealWaste and TACO (shared non-glass classes),
   seeds 0-19, the same draws as eval_methods_v8.py (so k = 10 / 50 equal Table 5). Zero-shot CLIP and MobileCLIP-S0
   are scored on the same test images, both 6-way as in the paper (glass predictions count as wrong) and restricted
   to the site's classes.
2) Blend for the two encoders with a text head: log p = (1 - lam) log p_probe + lam log p_zeroshot, where p_zeroshot
   is the softmax of 100 x cosine over the site's classes. lam is chosen per encoder and k from {0, 0.1, ..., 1} on
   AlphaTrash only (object-grouped draws with CLIP tau = 0.85 clusters, seeds 100-119, test = clusters not drawn),
   then applied unchanged to the three unseen sites. Paired t over the 20 seeds, Holm-corrected within this
   (exploratory) family: blend vs probe and blend vs restricted zero-shot, per site, encoder and k.
Output: CACHE_DIR/v11_report.txt and v11_results.json
"""
import json
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.stats import ttest_rel

import reproduce_tables_3_4 as R
import reproduce_mobilenetv2 as M
import eval_taco_mobileclip as E

SEEDS = list(range(int(os.environ.get("N_SEEDS", 20))))
KS = [1, 2, 5, 10, 20, 50, 100]
ENC = ["MobileNetV2", "CLIP", "MobileCLIP-S0", "DINOv2-S"]
TXT = ["CLIP", "MobileCLIP-S0"]
LAMS = [round(0.1 * i, 1) for i in range(11)]
G = {}


def softmax(z):
    z = z - z.max(1, keepdims=True); e = np.exp(z); return e / e.sum(1, keepdims=True)


def blend_scores(m, x, zl, lams):
    """Return {lam: predicted class index} for the log-linear blend of probe and zero-shot probabilities."""
    lp = np.log(np.clip(m.predict_proba(x), 1e-12, 1)); lz = np.log(np.clip(softmax(zl), 1e-12, 1))
    # probe classes_ are 0..C-1 (every class is drawn), zero-shot columns are in the same order
    return {l: ((1 - l) * lp + l * lz).argmax(1) for l in lams}


def job_at(args):
    k, seed = args
    y, g = G["at_y"], G["at_g"]; rng = np.random.default_rng(seed)
    tr, used = [], set()
    for c in range(5):
        for gg in rng.permutation(np.unique(g[y == c]))[:k]:
            tr.append(int(rng.choice(np.where((g == gg) & (y == c))[0]))); used.add(int(gg))
    tr = np.array(tr); te = np.array([i for i in range(len(y)) if int(g[i]) not in used])
    out = {}
    for enc in TXT:
        F = G["at_F"][enc]; m = R.lr(F[tr], y[tr], seed)
        zl = 100 * F[te] @ G["T_at"][enc].T
        for l, p in blend_scores(m, F[te], zl, LAMS).items():
            out[(enc, l)] = R.bacc(y[te], p, None)
    return k, seed, out


def job_site(args):
    name, k, seed, lam = args
    F, y, classes = G["F"][name], G["y"][name], G["classes"][name]
    rng = np.random.default_rng(seed)
    tr = np.concatenate([rng.permutation(np.where(y == c)[0])[:k] for c in range(len(classes))])
    te = np.setdiff1d(np.arange(len(y)), tr)
    acc = {}
    for enc in ENC:
        m = R.lr(F[enc][tr], y[tr], seed); acc[f"{enc} probe"] = R.bacc(y[te], m.predict(F[enc][te]), None)
        if enc in TXT:
            zl = 100 * F[enc][te] @ G["T_site"][name][enc].T
            acc[f"{enc} zero-shot (site classes)"] = R.bacc(y[te], zl.argmax(1), None)
            z6 = np.array([classes.index(c) if c in classes else -1 for c in np.array(E.ZS)[(F[enc][te] @ G["T6"][enc].T).argmax(1)]])
            acc[f"{enc} zero-shot (6-way)"] = R.bacc(y[te], z6, None)
            acc[f"{enc} blend"] = R.bacc(y[te], blend_scores(m, F[enc][te], zl, [lam[enc]])[lam[enc]], None)
    return name, k, seed, acc


def holm(ps):
    order = np.argsort(ps); adj = np.empty(len(ps)); run = 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - r) * ps[i])); adj[i] = run
    return adj


def main():
    rep, RES = [], {}
    P = lambda *a: (print(*a, flush=True), rep.append(" ".join(str(x) for x in a)))
    at = R.load_alphatrash(); at_p = [r[0] for r in at]; at_y = np.array([r[1] for r in at]); at_copy = np.array([r[3] for r in at])
    tn = R.load_flat(R.TN_DIR, R.TN_MAP); tn_p = [r[0] for r in tn]; tn_y = np.array([r[1] for r in tn])
    rw = R.load_flat(R.RW_DIR, R.RW_MAP); rw_p = [r[0] for r in rw]; rw_y = np.array([r[1] for r in rw])
    tc_p, tc_y, _ = E.load_taco()
    trunk, _ = M.load_tm()
    feats = {e: {} for e in ENC}
    for tag, paths in [("alphatrash", at_p), ("trashnet", tn_p), ("realwaste", rw_p), ("taco", tc_p)]:
        feats["CLIP"][tag] = R.embed(paths, tag)
        feats["MobileCLIP-S0"][tag] = E.mclip_embed(paths, tag)
        feats["DINOv2-S"][tag] = E.dino_embed(paths, tag)
        feats["MobileNetV2"][tag] = M.l2(M.features(trunk, paths, tag))
    yi = np.array([R.C5.index(c) for c in at_y])

    meta = json.loads(R.TEXT_META.read_text(encoding="utf-8"))
    T6 = {"CLIP": np.stack([np.array(next(c for c in meta["classes"] if c["id"] == k)["embedding"], np.float32) for k in E.ZS])}
    T6["CLIP"] /= np.linalg.norm(T6["CLIP"], axis=1, keepdims=True)
    T6["MobileCLIP-S0"] = E.text_classifier(E.MCLIP, meta, E.ZS, "text_model.onnx", pad77=True)
    pick = lambda enc, cls: T6[enc][[E.ZS.index(c) for c in cls]]

    G.update(at_y=yi, at_F={e: feats[e]["alphatrash"] for e in TXT}, T6=T6,
             at_g=R.adjacent_groups(feats["CLIP"]["alphatrash"], yi, None, 0.85, force_same=at_copy),
             T_at={e: pick(e, R.C5) for e in TXT}, F={}, y={}, classes={}, T_site={})
    sites = [("TrashNet", "trashnet", tn_y), ("RealWaste", "realwaste", rw_y), ("TACO", "taco", tc_y)]
    for name, tag, y_all in sites:
        sh = y_all != "glass"; classes = [c for c in R.C5 if c in set(y_all[sh])]
        G["F"][name] = {e: feats[e][tag][sh] for e in ENC}; G["y"][name] = np.array([classes.index(c) for c in y_all[sh]])
        G["classes"][name] = classes; G["T_site"][name] = {e: pick(e, classes) for e in TXT}
        P(f"{name}: smallest class has {np.bincount(G['y'][name]).min()} images ({', '.join(classes)})")

    W = int(os.environ.get("WORKERS", os.cpu_count()))
    with ProcessPoolExecutor(W) as ex:
        ra = list(ex.map(job_at, [(k, s) for k in KS for s in range(100, 100 + len(SEEDS))]))
    lam = {}
    P("\n=== Blend weight chosen on AlphaTrash only (object-grouped draws, CLIP tau = 0.85 clusters, seeds 100-119) ===")
    for k in KS:
        lam[k] = {}
        for enc in TXT:
            sc = {l: np.mean([r[2][(enc, l)] for r in ra if r[0] == k]) for l in LAMS}
            lam[k][enc] = max(sc, key=sc.get)
            P(f"k={k} {enc}: lam = {lam[k][enc]} (AlphaTrash {sc[lam[k][enc]]:.1f}; probe only {sc[0.0]:.1f}; zero-shot only {sc[1.0]:.1f})")
    RES["lambda"] = {str(k): v for k, v in lam.items()}

    with ProcessPoolExecutor(W) as ex:
        rs = list(ex.map(job_site, [(n, k, s, lam[k]) for n, _, _ in sites for k in KS for s in SEEDS]))
    P(f"\n=== Label-budget curve and blend on unseen sites, {len(SEEDS)} seeds: balanced accuracy mean ± SD ===")
    tests = []
    for name, _, _ in sites:
        for k in KS:
            rr = [r[3] for r in rs if r[0] == name and r[1] == k]; keys = list(rr[0])
            A = {kk: np.array([r[kk] for r in rr]) for kk in keys}
            P(f"{name} k={k}: " + " | ".join(f"{kk} {A[kk].mean():.1f} ± {A[kk].std(ddof=1):.1f}" for kk in keys))
            RES[f"{name}_k{k}"] = {kk: (float(A[kk].mean()), float(A[kk].std(ddof=1))) for kk in keys}
            for enc in TXT:
                for b in (f"{enc} probe", f"{enc} zero-shot (site classes)"):
                    a = f"{enc} blend"; d = A[a] - A[b]
                    p = 1.0 if np.allclose(d, 0) else float(ttest_rel(A[a], A[b]).pvalue)
                    tests.append(dict(site=name, k=k, a=a, b=b, diff=float(d.mean()), t_p=p))
    adj = holm(np.array([t["t_p"] for t in tests]))
    P(f"\n=== Exploratory family: {len(tests)} paired t-tests (blend vs probe, blend vs zero-shot), Holm-adjusted ===")
    for t, a in zip(tests, adj):
        t["t_p_holm"] = float(a)
        P(f"{t['site']} k={t['k']} | {t['a']} - {t['b']}: {t['diff']:+.1f} points | t p = {t['t_p']:.3g}, Holm p = {a:.3g}")
    RES["tests"] = tests
    P("\n=== Smallest k at which the on-site probe beats zero-shot (6-way, as in the paper) on average ===")
    for name, _, _ in sites:
        for enc in TXT:
            ks = [k for k in KS if RES[f"{name}_k{k}"][f"{enc} probe"][0] > RES[f"{name}_k{k}"][f"{enc} zero-shot (6-way)"][0]]
            P(f"{name} {enc}: k = {ks[0] if ks else '>100'}")
    (R.CACHE / "v11_results.json").write_text(json.dumps(RES, indent=1, default=float))
    (R.CACHE / "v11_report.txt").write_text("\n".join(rep), encoding="utf-8")


if __name__ == "__main__":
    main()
