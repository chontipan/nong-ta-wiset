"""Fig. 7 (paper v11): label-budget curves and the zero-shot + probe blend, from CACHE_DIR/v11_results.json.

Usage: python generate_label_budget_figure.py <v11_results.json> <out.jpg>
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

KS = [1, 2, 5, 10, 20, 50, 100]
SITES = ["TrashNet", "RealWaste", "TACO"]
SERIES = [  # key, label, colour, line style, marker
    ("MobileNetV2 probe", "MobileNetV2 probe", "#94A3B8", "-", "s"),
    ("DINOv2-S probe", "DINOv2-S probe", "#7C3AED", "-", "D"),
    ("CLIP probe", "CLIP probe", "#2563EB", "-", "o"),
    ("MobileCLIP-S0 probe", "MobileCLIP-S0 probe", "#EA580C", "-", "^"),
    ("CLIP blend", "CLIP blend (zero-shot + probe)", "#2563EB", "--", "o"),
    ("MobileCLIP-S0 blend", "MobileCLIP-S0 blend (zero-shot + probe)", "#EA580C", "--", "^"),
]
ZS = [("CLIP zero-shot (site classes)", "Zero-shot CLIP, site classes (k = 0)", "#2563EB"),
      ("MobileCLIP-S0 zero-shot (site classes)", "Zero-shot MobileCLIP-S0, site classes (k = 0)", "#EA580C")]


def main(src, out):
    R = json.load(open(src))
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.6), dpi=300, sharey=True)
    for ax, site, tag in zip(axes, SITES, "abc"):
        for key, lab, col, ls, mk in SERIES:
            m = [R[f"{site}_k{k}"][key][0] for k in KS]; s = [R[f"{site}_k{k}"][key][1] for k in KS]
            ax.plot(KS, m, ls=ls, marker=mk, ms=4.5, lw=1.8, color=col, label=lab, mfc="white" if ls == "--" else col)
            ax.fill_between(KS, [a - b for a, b in zip(m, s)], [a + b for a, b in zip(m, s)], color=col, alpha=0.08, lw=0)
        for key, lab, col in ZS:
            v = sum(R[f"{site}_k{k}"][key][0] for k in KS) / len(KS)
            ax.axhline(v, color=col, ls=":", lw=1.6, label=lab)
        ax.set_xscale("log"); ax.set_xticks(KS); ax.set_xticklabels([str(k) for k in KS])
        ax.set_title(f"({tag}) {site}", fontsize=11.5, fontweight="bold")
        ax.set_xlabel("On-site photos per class (k)", fontsize=10)
        ax.grid(alpha=0.25); ax.set_ylim(30, 95)
    axes[0].set_ylabel("Balanced accuracy (%)", fontsize=10.5)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=4, fontsize=8.8, frameon=False, bbox_to_anchor=(0.5, -0.12))
    fig.tight_layout()
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor="white", pil_kwargs={"quality": 92})


if __name__ == "__main__":
    main(*sys.argv[1:3])
