"""Inputs for bench_cascade_wasm.mjs: the seed-0, k = 50 confidence-gated cascade of eval_cascade.py, per unseen site.

For each site this fits the MobileCLIP-S0 and DINOv2-S probes on the seed-0 draw of 50 photos per class (as in
eval_cascade.py), sets tau with the 30th-percentile rule on out-of-fold confidences, and picks N_BENCH test images at
random (not drawn for training). It writes their preprocessed input tensors (the same preprocessing as the cached
features), the probe weights, tau and the Python decisions, so the browser run can be checked against them.
Output: OUT_DIR/cascade_<site>.bin (float32: MobileCLIP-S0 3x256x256 then DINOv2-S 3x224x224, per image) and
OUT_DIR/cascade_bench.json
"""
import json
import os
from pathlib import Path

import numpy as np

import reproduce_tables_3_4 as R
import eval_taco_mobileclip as E
import eval_cascade as C

N = int(os.environ.get("N_BENCH", 50))
OUT = Path(os.environ.get("OUT_DIR", R.CACHE / "cascade_bench")); OUT.mkdir(parents=True, exist_ok=True)


def main():
    tn = R.load_flat(R.TN_DIR, R.TN_MAP); rw = R.load_flat(R.RW_DIR, R.RW_MAP); tc_p, tc_y, _ = E.load_taco()
    sites = [("TrashNet", "trashnet", [r[0] for r in tn], np.array([r[1] for r in tn])),
             ("RealWaste", "realwaste", [r[0] for r in rw], np.array([r[1] for r in rw])),
             ("TACO", "taco", tc_p, tc_y)]
    meta = {}
    for name, tag, paths, y_all in sites:
        fm_all, fd_all = E.mclip_embed(paths, tag), E.dino_embed(paths, tag)
        sh = np.where(y_all != "glass")[0]; classes = [c for c in R.C5 if c in set(y_all[sh])]
        y = np.array([classes.index(c) for c in y_all[sh]]); fm, fd = fm_all[sh], fd_all[sh]
        seed, k = 0, 50
        rng = np.random.default_rng(seed)
        tr = np.concatenate([rng.permutation(np.where(y == c)[0])[:k] for c in range(len(classes))])
        te = np.setdiff1d(np.arange(len(y)), tr)
        mm, md = R.lr(fm[tr], y[tr], seed), R.lr(fd[tr], y[tr], seed)
        opm, _ = C.oof(fm[tr], fd[tr], y[tr], seed)
        tau = float(np.quantile(opm.max(1), C.BUDGET))
        pick = np.random.default_rng(1000).choice(te, N, replace=False)
        pm = mm.predict_proba(fm[pick]); pe = (pm + md.predict_proba(fd[pick])) / 2
        pred, _ = C.cascade(pm, pe, tau)
        with open(OUT / f"cascade_{tag}.bin", "wb") as fh:
            for i in pick:
                p = paths[sh[i]]
                fh.write(E.mclip_prep(p).astype(np.float32).tobytes()); fh.write(E.dino_prep(p).astype(np.float32).tobytes())
        meta[tag] = dict(site=name, n=N, tau=tau, classes=classes,
                         mclip=dict(coef=mm.coef_.tolist(), intercept=mm.intercept_.tolist()),
                         dino=dict(coef=md.coef_.tolist(), intercept=md.intercept_.tolist()),
                         py_passed=(pm.max(1) < tau).astype(int).tolist(), py_pred=pred.tolist(),
                         test_pass_share_all=float(np.mean(mm.predict_proba(fm[te]).max(1) < tau)))
        print(name, "tau", round(tau, 3), "passed on (bench sample)", float(np.mean(pm.max(1) < tau)),
              "(all test images)", round(meta[tag]["test_pass_share_all"], 3), flush=True)
    (OUT / "cascade_bench.json").write_text(json.dumps(meta))


if __name__ == "__main__":
    main()
