"""Paper v8 robustness re-run: 20 seeds, Holm correction, per-seed McNemar, 1x source weighting, DINOv2 grouping.

Run after eval_taco_mobileclip.py (reads the cached features in CACHE_DIR; same environment variables).

1) Few-shot on-site adaptation on TrashNet, RealWaste and TACO (k = 10 / 50, seeds 0-19, image-level and grouped draws)
   for MobileNetV2, CLIP, MobileCLIP-S0, DINOv2-S and the MobileCLIP-S0 + DINOv2-S probability ensemble, plus source
   mixing with all AlphaTrash images at 10x and 1x on-site weight. Draws, C = 10 and grouping are as in
   eval_taco_mobileclip.py; only the number of seeds changes.
   Tests on image-level draws: paired t over the 20 seed scores and an exact McNemar test per seed.
   Holm correction is applied within two pre-declared families:
     primary (H3/H4, 18 tests): CLIP vs MobileNetV2, CLIP on-site vs CLIP + AlphaTrash 10x, and vs 1x, per site and k
     secondary (everything else listed in SECONDARY)
2) AlphaTrash object leakage (H1) with groups built from DINOv2-S embeddings instead of CLIP, at the DINOv2 cut-offs
   that give the same number of clusters as CLIP tau = 0.85 and 0.90.
Output: CACHE_DIR/methods_v8_report.txt and methods_v8_results.json
"""
import json
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.stats import ttest_rel
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold

import reproduce_tables_3_4 as R
import reproduce_mobilenetv2 as M
import eval_taco_mobileclip as E

SEEDS = list(range(int(os.environ.get("N_SEEDS", 20))))
ENC = ["MobileNetV2", "CLIP", "MobileCLIP-S0", "DINOv2-S"]
ENS = "Ensemble(MobileCLIP-S0 + DINOv2-S)"
PRIMARY = [("CLIP", "MobileNetV2"), ("CLIP", "CLIP + AT 10x"), ("CLIP", "CLIP + AT 1x")]
SECONDARY = [("MobileCLIP-S0", "CLIP"), ("DINOv2-S", "CLIP"), (ENS, "MobileCLIP-S0"), (ENS, "DINOv2-S"),
             ("MobileCLIP-S0", "MobileCLIP-S0 + AT 10x"), ("DINOv2-S", "DINOv2-S + AT 10x"),
             ("CLIP [grp]", "CLIP + AT 10x [grp]")]
G = {}


def holm(ps):
    order = np.argsort(ps); adj = np.empty(len(ps)); run = 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - r) * ps[i])); adj[i] = run
    return adj


def task(args):
    name, k, seed = args
    F, y, g, classes, at_lab = G["F"][name], G["y"][name], G["g"][name], G["classes"][name], G["at_lab"]
    rng = np.random.default_rng(seed); acc, pred, out = {}, {}, {}
    for mode in ("img", "grp"):
        if mode == "img":
            tr = np.concatenate([rng.permutation(np.where(y == c)[0])[:k] for c in range(len(classes))])
            te = np.setdiff1d(np.arange(len(y)), tr)
        else:
            tr, used = [], set()
            for c in range(len(classes)):
                for gg in rng.permutation(np.unique(g[y == c]))[:k]:
                    tr.append(int(rng.choice(np.where((g == gg) & (y == c))[0]))); used.add(int(gg))
            tr = np.array(tr); te = np.array([i for i in range(len(y)) if int(g[i]) not in used])
        sfx = "" if mode == "img" else " [grp]"
        models = {}
        for enc in ENC:
            m = R.lr(F[enc][tr], y[tr], seed); models[enc] = m
            pred[enc + sfx] = m.predict(F[enc][te])
        pe = (models["MobileCLIP-S0"].predict_proba(F["MobileCLIP-S0"][te]) + models["DINOv2-S"].predict_proba(F["DINOv2-S"][te])) / 2
        pred[ENS + sfx] = models["MobileCLIP-S0"].classes_[pe.argmax(1)]
        mixes = [("CLIP", 10.0), ("CLIP", 1.0), ("MobileCLIP-S0", 10.0), ("DINOv2-S", 10.0)] if mode == "img" else [("CLIP", 10.0)]
        for enc, w in mixes:
            xm = np.vstack([G["AT"][enc], F[enc][tr]]); ym = np.concatenate([at_lab[name], y[tr]])
            wm = np.concatenate([np.ones(len(at_lab[name])), np.full(len(tr), w)])
            pred[f"{enc} + AT {w:g}x{sfx}"] = R.lr(xm, ym, seed, wm).predict(F[enc][te])
        for key in pred:
            acc[key] = R.bacc(y[te], pred[key], None)
        if mode == "img":
            out["bin_CLIP"] = float(np.mean(R.to_bin([classes[i] for i in pred["CLIP"]]) == R.to_bin([classes[i] for i in y[te]])) * 100)
            out["mcnemar"] = {f"{a} | {b}": R.mcnemar(y[te], pred[a], pred[b]) for a, b in PRIMARY + SECONDARY if "[grp]" not in a}
        else:
            yt = y[te]
            out["mcnemar_grp"] = {"CLIP [grp] | CLIP + AT 10x [grp]": R.mcnemar(yt, pred["CLIP [grp]"], pred["CLIP + AT 10x [grp]"])}
        pred = {}
    out["acc"] = acc
    return name, k, seed, out


def main():
    rep, RES = [], {}
    P = lambda *a: (print(*a, flush=True), rep.append(" ".join(str(x) for x in a)))
    at = R.load_alphatrash(); at_p = [r[0] for r in at]; at_y = np.array([r[1] for r in at]); at_copy = np.array([r[3] for r in at])
    tn = R.load_flat(R.TN_DIR, R.TN_MAP); tn_p = [r[0] for r in tn]; tn_y = np.array([r[1] for r in tn])
    rw = R.load_flat(R.RW_DIR, R.RW_MAP); rw_p = [r[0] for r in rw]; rw_y = np.array([r[1] for r in rw])
    tc_p, tc_y, tc_photo = E.load_taco()
    trunk, _ = M.load_tm()
    feats = {e: {} for e in ENC}
    for tag, paths in [("alphatrash", at_p), ("trashnet", tn_p), ("realwaste", rw_p), ("taco", tc_p)]:
        feats["CLIP"][tag] = R.embed(paths, tag)
        feats["MobileCLIP-S0"][tag] = E.mclip_embed(paths, tag)
        feats["DINOv2-S"][tag] = E.dino_embed(paths, tag)
        feats["MobileNetV2"][tag] = M.l2(M.features(trunk, paths, tag))
    yi = np.array([R.C5.index(c) for c in at_y])

    # ---------------- H1 with DINOv2 grouping ----------------
    if not os.environ.get("SKIP_H1"):
        P("=== AlphaTrash object leakage: CLIP-built vs DINOv2-built clusters (5-fold, LR C = 10) ===")
        gc = {t: R.adjacent_groups(feats["CLIP"]["alphatrash"], yi, None, t, force_same=at_copy) for t in (0.85, 0.90)}
        ed = feats["DINOv2-S"]["alphatrash"]
        gd = {}
        for t, gg in gc.items():
            target = len(np.unique(gg)); lo, hi = 0.0, 1.0
            for _ in range(40):
                mid = (lo + hi) / 2; n = len(np.unique(R.adjacent_groups(ed, yi, None, mid, force_same=at_copy)))
                lo, hi = (mid, hi) if n < target else (lo, mid)
            tau_d = hi; gd[t] = R.adjacent_groups(ed, yi, None, tau_d, force_same=at_copy)
            P(f"CLIP tau = {t}: {target} clusters (largest {np.bincount(gg).max()}) | DINOv2 tau = {tau_d:.4f}: "
              f"{len(np.unique(gd[t]))} clusters (largest {np.bincount(gd[t]).max()}); adjusted Rand index between the two "
              f"groupings {__import__('sklearn.metrics', fromlist=['x']).adjusted_rand_score(gg, gd[t]):.3f}")
            RES[f"dino_tau_for_clip_{t}"] = tau_d
        for enc in ENC:
            e = feats[enc]["alphatrash"]; oof = np.zeros(len(yi), np.int64)
            for a, b in StratifiedKFold(5, shuffle=True, random_state=0).split(e, yi):
                oof[b] = R.lr(e[a], yi[a]).predict(e[b])
            rnd = R.bacc(yi, oof, None); line = [f"{enc}: random {rnd:.1f}"]
            for src, groups in [("CLIP", gc), ("DINOv2", gd)]:
                for t in (0.85, 0.90):
                    o = np.zeros(len(yi), np.int64)
                    for a, b in StratifiedGroupKFold(5, shuffle=True, random_state=0).split(e, yi, groups[t]):
                        o[b] = R.lr(e[a], yi[a]).predict(e[b])
                    v = R.bacc(yi, o, None); line.append(f"{src}-groups({t}) {v:.1f} (drop {rnd - v:.1f})")
                    RES[f"H1_{enc}_{src}_{t}"] = dict(random=rnd, grouped=v, drop=rnd - v)
            P(" | ".join(line))

    # ---------------- few-shot, 20 seeds ----------------
    sites = [("TrashNet", "trashnet", tn_y, None), ("RealWaste", "realwaste", rw_y, None), ("TACO", "taco", tc_y, tc_photo)]
    G.update(F={}, y={}, g={}, classes={}, at_lab={}, AT={e: feats[e]["alphatrash"] for e in ENC})
    for name, tag, y_all, photo in sites:
        sh = y_all != "glass"; classes = [c for c in R.C5 if c in set(y_all[sh])]
        y = np.array([classes.index(c) for c in y_all[sh]])
        G["F"][name] = {e: feats[e][tag][sh] for e in ENC}; G["y"][name] = y; G["classes"][name] = classes
        G["g"][name] = R.adjacent_groups(feats["CLIP"][tag][sh], y, None, 0.85) if photo is None else photo[sh]
        G["at_lab"][name] = np.array([classes.index(R.C5[i]) if R.C5[i] in classes else len(classes) for i in yi])
    jobs = [(n, k, s) for n, _, _, _ in sites for k in (10, 50) for s in SEEDS]
    with ProcessPoolExecutor(int(os.environ.get("WORKERS", os.cpu_count()))) as ex:
        res = list(ex.map(task, jobs))
    P(f"\n=== Few-shot on-site, {len(SEEDS)} seeds (0-{SEEDS[-1]}), balanced accuracy mean ± SD over seeds; "
      "AT = all 5,691 AlphaTrash images added with on-site weight 10x or 1x ===")
    fam = {"primary": [], "secondary": []}
    for name, _, _, _ in sites:
        for k in (10, 50):
            rr = [r[3] for r in res if r[0] == name and r[1] == k]
            keys = list(rr[0]["acc"].keys())
            A = {kk: np.array([r["acc"][kk] for r in rr]) for kk in keys}
            P(f"\n{name} k={k}: " + " | ".join(f"{kk} {A[kk].mean():.1f} ± {A[kk].std(ddof=1):.1f}" for kk in keys))
            b = np.array([r["bin_CLIP"] for r in rr]); P(f"{name} k={k}: CLIP on-site bin accuracy {b.mean():.1f} ± {b.std(ddof=1):.1f}")
            RES[f"{name}_k{k}"] = {kk: (float(A[kk].mean()), float(A[kk].std(ddof=1))) for kk in keys}
            RES[f"{name}_k{k}"]["bin_CLIP"] = (float(b.mean()), float(b.std(ddof=1)))
            for fname, pairs in [("primary", PRIMARY), ("secondary", SECONDARY)]:
                for a, bb in pairs:
                    p = float(ttest_rel(A[a], A[bb]).pvalue)
                    src = "mcnemar_grp" if "[grp]" in a else "mcnemar"
                    mc = np.array([r[src][f"{a} | {bb}"] for r in rr])
                    fam[fname].append(dict(site=name, k=k, a=a, b=bb, diff=float(A[a].mean() - A[bb].mean()), t_p=p,
                                           mc_median=float(np.median(mc)), mc_max=float(mc.max()), mc_sig=int((mc < .05).sum())))
    for fname, rows in fam.items():
        adj = holm(np.array([r["t_p"] for r in rows]))
        P(f"\n=== {fname} family: {len(rows)} paired t-tests over {len(SEEDS)} seeds, Holm-adjusted; McNemar per seed (median p, max p, seeds with p < .05) ===")
        for r, a in zip(rows, adj):
            r["t_p_holm"] = float(a)
            P(f"{r['site']} k={r['k']} | {r['a']} - {r['b']}: {r['diff']:+.1f} points | t p = {r['t_p']:.3g}, Holm p = {a:.3g} | "
              f"McNemar median p = {r['mc_median']:.3g}, max {r['mc_max']:.3g}, {r['mc_sig']}/{len(SEEDS)} seeds p < .05")
        RES[f"tests_{fname}"] = rows
    (R.CACHE / "methods_v8_results.json").write_text(json.dumps(RES, indent=1, default=float))
    (R.CACHE / "methods_v8_report.txt").write_text("\n".join(rep), encoding="utf-8")


if __name__ == "__main__":
    main()
