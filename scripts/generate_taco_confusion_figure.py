"""Draw the 2x2 TACO confusion-matrix figure from CACHE_DIR/taco_mobileclip_results.json (eval_taco_mobileclip.py).

Usage: python generate_taco_confusion_figure.py <results.json> <out.png>
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PANELS = [
    ("TACO | Deployed app", "(a) Deployed app (trained on AlphaTrash)"),
    ("TACO | CLIP + LR (AlphaTrash)", "(b) CLIP INT8 + LR trained on AlphaTrash"),
    ("TACO | Zero-shot CLIP", "(c) Zero-shot CLIP INT8"),
    ("TACO | CLIP + LR, 50-shot on-site (seed 0)", "(d) CLIP INT8, 50 TACO photos per class"),
]


def main(src, out):
    cm_all = json.loads(open(src).read())["confusion"]
    plt.rcParams["font.family"] = ["DejaVu Sans"]
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 8.6), dpi=200, gridspec_kw={"wspace": 0.38, "hspace": 0.55})
    for ax, (key, title) in zip(axes.ravel(), PANELS):
        d = cm_all[key]; cm = np.array(d["counts"], float); rows, cols = d["rows"], d["cols"]
        pct = cm / cm.sum(1, keepdims=True) * 100
        diag = [pct[i, cols.index(r)] for i, r in enumerate(rows)]
        ax.imshow(pct, cmap="Blues", vmin=0, vmax=100, aspect="auto")
        ax.set_xticks(range(len(cols))); ax.set_xticklabels([c.capitalize() for c in cols], rotation=30, ha="right", fontsize=8.5)
        ax.set_yticks(range(len(rows))); ax.set_yticklabels([r.capitalize() for r in rows], fontsize=8.5)
        ax.set_xlabel("Predicted class", fontsize=9); ax.set_ylabel("True class", fontsize=9)
        ax.set_title(f"{title}\nbalanced accuracy {np.mean(diag):.1f}%, n = {int(cm.sum())}", fontsize=9.5)
        for i in range(len(rows)):
            for j in range(len(cols)):
                ax.text(j, i, f"{pct[i, j]:.0f}", ha="center", va="center", fontsize=8,
                        color="white" if pct[i, j] >= 55 else "#0f172a", fontweight="bold" if cols[j] == rows[i] else "normal")
    fig.savefig(out, bbox_inches="tight", facecolor="white")


if __name__ == "__main__":
    main(*sys.argv[1:3])
