"""Paper v10 follow-up checks (reads the cached features of eval_methods_v8.py; same environment variables).

A) TrashNet source-mixing check with 20 seeds (seeds 0-19, the same image-level draws as eval_methods_v8.py, so the
   on-site CLIP scores equal Table 5): on-site only vs. CLIP + AlphaTrash at 10x on-site weight using
   (i) all 5,691 images, (ii) all images without the unmatched Organic class, (iii) a class-balanced sample of 160
   images per class (800, drawn with the same seed), (iv) that sample without Organic (640). Plus a C sweep
   (0.1, 1, 10, 100) for on-site probes. Deployed INT8 CLIP features, four shared non-glass TrashNet classes.
B) Feature concatenation of MobileCLIP-S0 and DINOv2-S (L2-normalised each, then joined) vs. the probability-average
   ensemble and the single encoders, 20 seeds, TrashNet / RealWaste / TACO, k = 10 / 50.
C) Sensitivity to the general-waste class: everything repeated with general waste removed from the target site and
   from AlphaTrash: (1) cross-site transfer of probes trained on all AlphaTrash images; (2) 20-seed few-shot on-site
   probes and CLIP + AlphaTrash mixing at 10x and 1x.
Output: CACHE_DIR/v10_report.txt and v10_results.json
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
ENC = ["MobileNetV2", "CLIP", "MobileCLIP-S0", "DINOv2-S"]
G = {}


def draw(y, n_cls, k, seed):
    rng = np.random.default_rng(seed)
    tr = np.concatenate([rng.permutation(np.where(y == c)[0])[:k] for c in range(n_cls)])
    return tr, np.setdiff1d(np.arange(len(y)), tr)


def job_a(args):
    k, seed = args
    F, y, at, atl = G["tnF"], G["tny"], G["atF"], G["atl_tn"]
    tr, te = draw(y, 4, k, seed)
    out = {}
    p_on = R.lr(F[tr], y[tr], seed).predict(F[te]); out["on-site"] = R.bacc(y[te], p_on, None)
    rng = np.random.default_rng(1000 + seed)
    bal = np.concatenate([rng.choice(np.where(G["yi"] == c)[0], 160, replace=False) for c in range(5)])
    org = R.C5.index("organic")
    sets = {"AT all": np.arange(len(atl)), "AT all, no Organic": np.where(G["yi"] != org)[0],
            "AT 800": bal, "AT 640 (800 no Organic)": bal[G["yi"][bal] != org]}
    mc = {}
    for name, idx in sets.items():
        xm = np.vstack([at[idx], F[tr]]); ym = np.concatenate([atl[idx], y[tr]])
        wm = np.concatenate([np.ones(len(idx)), np.full(len(tr), 10.0)])
        p = R.lr(xm, ym, seed, wm).predict(F[te]); out[name] = R.bacc(y[te], p, None); mc[name] = R.mcnemar(y[te], p_on, p)
    for c in (0.1, 1.0, 10.0, 100.0):
        from sklearn.linear_model import LogisticRegression
        p = LogisticRegression(C=c, max_iter=3000, random_state=seed).fit(F[tr], y[tr]).predict(F[te])
        out[f"C={c:g}"] = R.bacc(y[te], p, None)
    return k, seed, out, mc


def job_bc(args):
    name, k, seed, nogen = args
    key = (name, nogen)
    F, y, classes = G["F"][key], G["y"][key], G["classes"][key]
    tr, te = draw(y, len(classes), k, seed)
    out, pred, mdl = {}, {}, {}
    for enc in ENC:
        mdl[enc] = R.lr(F[enc][tr], y[tr], seed); pred[enc] = mdl[enc].predict(F[enc][te])
    pe = (mdl["MobileCLIP-S0"].predict_proba(F["MobileCLIP-S0"][te]) + mdl["DINOv2-S"].predict_proba(F["DINOv2-S"][te])) / 2
    pred["Ensemble (prob. average)"] = mdl["MobileCLIP-S0"].classes_[pe.argmax(1)]
    if not nogen:
        Fc = np.hstack([F["MobileCLIP-S0"], F["DINOv2-S"]])
        pred["Concat (MobileCLIP-S0 | DINOv2-S)"] = R.lr(Fc[tr], y[tr], seed).predict(Fc[te])
    atF, atl = G["AT"][nogen], G["atl"][key]
    for w in (10.0, 1.0):
        xm = np.vstack([atF["CLIP"], F["CLIP"][tr]]); ym = np.concatenate([atl, y[tr]])
        wm = np.concatenate([np.ones(len(atl)), np.full(len(tr), w)])
        pred[f"CLIP + AT {w:g}x"] = R.lr(xm, ym, seed, wm).predict(F["CLIP"][te])
    for kk, p in pred.items():
        out[kk] = R.bacc(y[te], p, None)
    mc = {"CLIP | CLIP + AT 10x": R.mcnemar(y[te], pred["CLIP"], pred["CLIP + AT 10x"])}
    if not nogen:
        mc["Concat | Ensemble"] = R.mcnemar(y[te], pred["Concat (MobileCLIP-S0 | DINOv2-S)"], pred["Ensemble (prob. average)"])
    return name, k, seed, nogen, out, mc


def main():
    rep, RES = [], {}
    P = lambda *a: (print(*a, flush=True), rep.append(" ".join(str(x) for x in a)))
    ms = lambda v: f"{np.mean(v):.1f} ± {np.std(v, ddof=1):.1f}"
    at = R.load_alphatrash(); at_p = [r[0] for r in at]; at_y = np.array([r[1] for r in at])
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
    yi = np.array([R.C5.index(c) for c in at_y]); G["yi"] = yi
    gen = R.C5.index("general")

    # ---------------- A ----------------
    sh = tn_y != "glass"; cl = [c for c in R.C5 if c in set(tn_y[sh])]
    G["tnF"] = feats["CLIP"]["trashnet"][sh]; G["tny"] = np.array([cl.index(c) for c in tn_y[sh]])
    G["atF"] = feats["CLIP"]["alphatrash"]; G["atl_tn"] = np.array([cl.index(R.C5[i]) if R.C5[i] in cl else len(cl) for i in yi])

    sites = [("TrashNet", "trashnet", tn_y), ("RealWaste", "realwaste", rw_y), ("TACO", "taco", tc_y)]
    G.update(F={}, y={}, classes={}, atl={}, AT={})
    for nogen in (False, True):
        keep_at = np.ones(len(yi), bool) if not nogen else yi != gen
        G["AT"][nogen] = {e: feats[e]["alphatrash"][keep_at] for e in ENC}
        for name, tag, y_all in sites:
            m = (y_all != "glass") & ((y_all != "general") if nogen else True)
            classes = [c for c in R.C5 if c in set(y_all[m])]
            G["F"][(name, nogen)] = {e: feats[e][tag][m] for e in ENC}
            G["y"][(name, nogen)] = np.array([classes.index(c) for c in y_all[m]])
            G["classes"][(name, nogen)] = classes
            G["atl"][(name, nogen)] = np.array([classes.index(R.C5[i]) if R.C5[i] in classes else len(classes) for i in yi[keep_at]])

    W = int(os.environ.get("WORKERS", os.cpu_count()))
    with ProcessPoolExecutor(W) as ex:
        ra = list(ex.map(job_a, [(k, s) for k in (10, 50) for s in SEEDS]))
        rb = list(ex.map(job_bc, [(n, k, s, ng) for n, _, _ in sites for k in (10, 50) for s in SEEDS for ng in (False, True)]))

    P(f"=== A) TrashNet mixing check, {len(SEEDS)} seeds, CLIP INT8, 4 shared non-glass classes, AT added at 10x on-site weight ===")
    for k in (10, 50):
        rr = [r for r in ra if r[0] == k]; keys = list(rr[0][2].keys())
        A = {kk: np.array([r[2][kk] for r in rr]) for kk in keys}
        P(f"k={k}: " + " | ".join(f"{kk} {ms(A[kk])}" for kk in keys))
        RES[f"A_k{k}"] = {kk: (float(A[kk].mean()), float(A[kk].std(ddof=1))) for kk in keys}
        for kk in rr[0][3]:
            mc = np.array([r[3][kk] for r in rr]); t = ttest_rel(A["on-site"], A[kk]).pvalue
            P(f"   on-site - {kk}: {A['on-site'].mean() - A[kk].mean():+.1f} points | paired t p = {t:.3g} | McNemar median p = "
              f"{np.median(mc):.3g}, range {mc.min():.3g}-{mc.max():.3g}, {(mc < .05).sum()}/{len(SEEDS)} seeds p < .05")
            RES[f"A_k{k}_test_{kk}"] = dict(diff=float(A['on-site'].mean() - A[kk].mean()), t_p=float(t), mc_median=float(np.median(mc)),
                                            mc_min=float(mc.min()), mc_max=float(mc.max()), mc_sig=int((mc < .05).sum()))

    for nogen in (False, True):
        P(f"\n=== {'C2) without general waste' if nogen else 'B) with all shared classes'}: few-shot on-site, {len(SEEDS)} seeds ===")
        for name, _, _ in sites:
            for k in (10, 50):
                rr = [r for r in rb if r[0] == name and r[1] == k and r[3] == nogen]; keys = list(rr[0][4].keys())
                A = {kk: np.array([r[4][kk] for r in rr]) for kk in keys}
                P(f"{name} k={k} ({len(G['classes'][(name, nogen)])} classes): " + " | ".join(f"{kk} {ms(A[kk])}" for kk in keys))
                RES[f"{'nogen' if nogen else 'all'}_{name}_k{k}"] = {kk: (float(A[kk].mean()), float(A[kk].std(ddof=1))) for kk in keys}
                for kk in rr[0][5]:
                    a, b = kk.split(" | ")
                    a = "Concat (MobileCLIP-S0 | DINOv2-S)" if a == "Concat" else a
                    b = "Ensemble (prob. average)" if b == "Ensemble" else b
                    mc = np.array([r[5][kk] for r in rr]); t = ttest_rel(A[a], A[b]).pvalue
                    P(f"   {a} - {b}: {A[a].mean() - A[b].mean():+.1f} points | paired t p = {t:.3g} | McNemar {(mc < .05).sum()}/{len(SEEDS)} seeds p < .05")
                    RES[f"{'nogen' if nogen else 'all'}_{name}_k{k}_test_{kk}"] = dict(diff=float(A[a].mean() - A[b].mean()), t_p=float(t), mc_sig=int((mc < .05).sum()))

    P("\n=== C1) Cross-site transfer of probes trained on all AlphaTrash: balanced accuracy, all shared non-glass classes vs. without general waste ===")
    for name, tag, y_all in sites:
        line = [name]
        for enc in ENC:
            v = {}
            for nogen in (False, True):
                keep = np.ones(len(yi), bool) if not nogen else yi != gen
                clf = R.lr(feats[enc]["alphatrash"][keep], yi[keep])
                m = (y_all != "glass") & ((y_all != "general") if nogen else True)
                y = np.array([R.C5.index(c) for c in y_all[m]])
                v[nogen] = R.bacc(y, clf.predict(feats[enc][tag][m]), None)
            line.append(f"{enc} {v[False]:.1f} -> {v[True]:.1f}")
            RES[f"C1_{name}_{enc}"] = dict(all=v[False], nogen=v[True])
        P(" | ".join(line))
    (R.CACHE / "v10_results.json").write_text(json.dumps(RES, indent=1, default=float))
    (R.CACHE / "v10_report.txt").write_text("\n".join(rep), encoding="utf-8")


if __name__ == "__main__":
    main()
