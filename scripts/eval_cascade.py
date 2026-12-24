"""Two-stage (confidence-gated) MobileCLIP-S0 -> DINOv2-S cascade, exploratory check for the Engineering Access paper.

Stage 1 runs the MobileCLIP-S0 linear probe on every image. When its top class probability is below a threshold tau,
stage 2 runs DINOv2-S and the image gets the averaged class probabilities of both probes (the same ensemble as
eval_methods_v8.py). Otherwise the MobileCLIP-S0 answer is kept and DINOv2-S is never run.

Draws, seeds 0-19, k = 10 / 50 and the probe settings (LR, C = 10) are those of eval_methods_v8.py (image-level draws),
so MobileCLIP-S0 alone and the always-on ensemble reproduce that script's numbers.

tau is chosen on the k labelled on-site photos only, never on the test images: 5-fold stratified cross-validation inside
the draw gives out-of-fold probabilities for both probes, and tau is the lowest value (fewest images passed on) whose
out-of-fold cascade balanced accuracy is within MARGIN points of the out-of-fold always-on ensemble. A second rule passes
on a fixed share of images: tau is the BUDGET quantile of the out-of-fold MobileCLIP-S0 confidences.

Mean latency is estimated, not measured: t(MobileCLIP-S0) + share passed on x (t(both in sequence) - t(MobileCLIP-S0)),
with the single-thread WebAssembly means in results/paper-v8/bench_hybrid_wasm.json.

Run after eval_taco_mobileclip.py (reads the cached features; same environment variables).
Output: CACHE_DIR/cascade_report.txt and cascade_results.json
"""
import json
import os
from pathlib import Path

import numpy as np
from scipy.stats import ttest_rel
from sklearn.model_selection import StratifiedKFold

import reproduce_tables_3_4 as R
import eval_taco_mobileclip as E

SEEDS = list(range(int(os.environ.get("N_SEEDS", 20))))
MARGIN = float(os.environ.get("CASCADE_MARGIN", 0.5))
BUDGET = float(os.environ.get("CASCADE_BUDGET", 0.30))
BENCH = Path(__file__).resolve().parent.parent / "results" / "paper-v8" / "bench_hybrid_wasm.json"


def holm(ps):
    order = np.argsort(ps); adj = np.empty(len(ps)); run = 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - r) * ps[i])); adj[i] = run
    return adj


def cascade(pm, pe, tau):
    hard = pm.max(1) < tau
    return np.where(hard, pe.argmax(1), pm.argmax(1)), hard.mean()


def oof(fm, fd, y, seed):
    pm = np.zeros((len(y), y.max() + 1)); pd = np.zeros_like(pm)
    for a, b in StratifiedKFold(5, shuffle=True, random_state=seed).split(fm, y):
        pm[b] = R.lr(fm[a], y[a], seed).predict_proba(fm[b]); pd[b] = R.lr(fd[a], y[a], seed).predict_proba(fd[b])
    return pm, (pm + pd) / 2


def pick_tau(pm, pe, y):
    target = R.bacc(y, pe.argmax(1), None) - MARGIN
    for tau in np.r_[0.0, np.unique(pm.max(1)) + 1e-9]:          # ascending tau = ascending share passed on
        if R.bacc(y, cascade(pm, pe, tau)[0], None) >= target:
            return float(tau)
    return 1.01


def main():
    rep, RES = [], {"margin": MARGIN, "budget": BUDGET}
    P = lambda *a: (print(*a, flush=True), rep.append(" ".join(str(x) for x in a)))
    tn = R.load_flat(R.TN_DIR, R.TN_MAP); rw = R.load_flat(R.RW_DIR, R.RW_MAP); tc_p, tc_y, _ = E.load_taco()
    bench = {(r["name"].split()[0], r["throttle"]): r["mean"] for r in json.loads(BENCH.read_text())["runs"]}
    t_m1, t_m4 = bench[("MobileCLIP-S0", 1)], bench[("MobileCLIP-S0", 4)]
    t_d1, t_d4 = bench[("Hybrid", 1)] - t_m1, bench[("Hybrid", 4)] - t_m4      # extra time when stage 2 runs
    P(f"Latency inputs (single-thread WASM means): MobileCLIP-S0 {t_m1} ms, both in sequence {t_m1 + t_d1:.1f} ms (1x); {t_m4} / {t_m4 + t_d4:.1f} ms (4x)")
    sites = [("TrashNet", "trashnet", [r[0] for r in tn], np.array([r[1] for r in tn])),
             ("RealWaste", "realwaste", [r[0] for r in rw], np.array([r[1] for r in rw])),
             ("TACO", "taco", tc_p, tc_y)]
    tests = []
    for name, tag, paths, y_all in sites:
        fm_all, fd_all = E.mclip_embed(paths, tag), E.dino_embed(paths, tag)
        sh = y_all != "glass"; classes = [c for c in R.C5 if c in set(y_all[sh])]
        y = np.array([classes.index(c) for c in y_all[sh]]); fm, fd = fm_all[sh], fd_all[sh]
        for k in (10, 50):
            rows = {key: [] for key in ("mclip", "ens", "casc", "casc_pass", "bud", "bud_pass", "tau")}
            sweep = []
            for seed in SEEDS:
                rng = np.random.default_rng(seed)
                tr = np.concatenate([rng.permutation(np.where(y == c)[0])[:k] for c in range(len(classes))])
                te = np.setdiff1d(np.arange(len(y)), tr)
                mm, md = R.lr(fm[tr], y[tr], seed), R.lr(fd[tr], y[tr], seed)
                pm = mm.predict_proba(fm[te]); pe = (pm + md.predict_proba(fd[te])) / 2
                opm, ope = oof(fm[tr], fd[tr], y[tr], seed)
                tau = pick_tau(opm, ope, y[tr]); tau_b = float(np.quantile(opm.max(1), BUDGET))
                pc, r = cascade(pm, pe, tau); pb, rb = cascade(pm, pe, tau_b)
                rows["mclip"].append(R.bacc(y[te], pm.argmax(1), None)); rows["ens"].append(R.bacc(y[te], pe.argmax(1), None))
                rows["casc"].append(R.bacc(y[te], pc, None)); rows["casc_pass"].append(r * 100); rows["tau"].append(tau)
                rows["bud"].append(R.bacc(y[te], pb, None)); rows["bud_pass"].append(rb * 100)
                # descriptive only: the trade-off curve on the test images (never used to choose tau)
                sweep.append([[q, R.bacc(y[te], cascade(pm, pe, np.quantile(pm.max(1), q))[0], None)] for q in (0.1, 0.2, 0.3, 0.4, 0.5)])
            m = {key: float(np.mean(v)) for key, v in rows.items()}; sd = {key: float(np.std(v, ddof=1)) for key, v in rows.items()}
            lat = lambda share, a, b: a + share / 100 * b
            P(f"\n=== {name}, k = {k} ({len(te)} test images, {len(SEEDS)} seeds; mean ± SD balanced accuracy) ===")
            P(f"MobileCLIP-S0 alone        {m['mclip']:.1f} ± {sd['mclip']:.1f} | latency {t_m1:.0f} ms (4x {t_m4:.0f})")
            P(f"Always-on ensemble         {m['ens']:.1f} ± {sd['ens']:.1f} | latency {t_m1 + t_d1:.0f} ms (4x {t_m4 + t_d4:.0f})")
            P(f"Cascade, tau from CV rule  {m['casc']:.1f} ± {sd['casc']:.1f} | passed on {m['casc_pass']:.1f}% "
              f"(range {min(rows['casc_pass']):.1f}-{max(rows['casc_pass']):.1f}) | est. latency {lat(m['casc_pass'], t_m1, t_d1):.0f} ms "
              f"(4x {lat(m['casc_pass'], t_m4, t_d4):.0f}) | tau median {np.median(rows['tau']):.3f}")
            P(f"Cascade, {BUDGET:.0%} budget rule  {m['bud']:.1f} ± {sd['bud']:.1f} | passed on {m['bud_pass']:.1f}% "
              f"| est. latency {lat(m['bud_pass'], t_m1, t_d1):.0f} ms (4x {lat(m['bud_pass'], t_m4, t_d4):.0f})")
            sw = np.mean(np.array(sweep), 0)
            P("Test-image trade-off (descriptive, not used for tau): " + ", ".join(f"{q:.0%} passed -> {a:.1f}" for q, a in sw))
            for a, b in [("casc", "mclip"), ("casc", "ens"), ("bud", "mclip"), ("bud", "ens")]:
                t = ttest_rel(rows[a], rows[b]); tests.append((f"{name} k={k} {a} vs {b}", float(np.mean(np.array(rows[a]) - np.array(rows[b]))), float(t.pvalue)))
            RES[f"{name}_k{k}"] = dict(mean=m, sd=sd, per_seed=rows, sweep=sw.tolist(),
                                       latency_ms=dict(mclip=t_m1, ens=t_m1 + t_d1, casc=lat(m["casc_pass"], t_m1, t_d1), bud=lat(m["bud_pass"], t_m1, t_d1),
                                                       mclip_4x=t_m4, ens_4x=t_m4 + t_d4, casc_4x=lat(m["casc_pass"], t_m4, t_d4), bud_4x=lat(m["bud_pass"], t_m4, t_d4)))
    adj = holm([p for _, _, p in tests])
    P("\n=== Paired t over seeds, Holm within this exploratory family ===")
    for (lab, d, p), pa in zip(tests, adj):
        P(f"{lab}: mean diff {d:+.2f} points, p = {p:.2g}, Holm p = {pa:.2g}")
    RES["tests"] = [dict(test=l, diff=d, p=p, holm=float(pa)) for (l, d, p), pa in zip(tests, adj)]
    (R.CACHE / "cascade_results.json").write_text(json.dumps(RES, indent=1, default=float))
    (R.CACHE / "cascade_report.txt").write_text("\n".join(rep), encoding="utf-8")


if __name__ == "__main__":
    main()
