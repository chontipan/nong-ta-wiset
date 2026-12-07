"""Generate Fig. 1 and Fig. 2 for the Engineering Access manuscript at 300 DPI."""
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

DOCS_DIR = Path(r"c:\Users\Chontipan-PC\Documents\Waste\docs")


def build_fig1():
    fig, ax = plt.subplots(figsize=(13.5, 6.0), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 50)
    ax.axis("off")

    # Main title
    ax.text(
        50, 47.6,
        "Conceptual Research Framework and Hypotheses (H1–H4)",
        ha="center", va="center", fontsize=14, fontweight="bold", color="#111827",
    )

    # Column header pills
    headers = [
        (14.5, 43.3, "Independent Factors", "#0F766E"),
        (50.0, 43.3, "Experimental Protocol & Hypotheses", "#1D4ED8"),
        (84.5, 43.3, "Outcomes & 2-Stage Deployment", "#047857"),
    ]
    for x, y, label, col in headers:
        ax.text(
            x, y, f"  {label}  ", ha="center", va="center",
            fontsize=10.5, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.35", facecolor=col, edgecolor="none"),
        )

    def draw_box(x, y, w, h, title, body, fc, ec, title_size=10.2, body_size=8.7):
        patch = FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
            facecolor=fc, edgecolor=ec, linewidth=1.8,
        )
        ax.add_patch(patch)
        ax.text(
            x + w / 2, y + h * 0.72 if "\n" not in body else y + h - 2.6,
            title, ha="center", va="center", fontsize=title_size,
            fontweight="bold", color="#111827",
        )
        ax.text(
            x + w / 2, y + h * 0.32 if "\n" not in body else y + (h - 3.6) / 2,
            body, ha="center", va="center", fontsize=body_size,
            color="#1F2937", linespacing=1.42,
        )

    # Left column: 4 Independent Factor boxes
    left_boxes = [
        (31.8, "1. AlphaTrash Split Method", "Random vs. Object-Disjoint (997 objects)", "#FEF9E7", "#D97706"),
        (21.7, "2. Cross-Dataset Shift", "AlphaTrash -> TrashNet / RealWaste", "#FEF2F2", "#DC2626"),
        (11.6, "3. Visual Backbone", "MobileNetV2 (1,280d) vs. CLIP (512d)", "#EFF6FF", "#2563EB"),
        (1.5,  "4. On-Site Photos & Mixing", "k = 0, 10, 50/class (Local vs. Mix 10x)", "#ECFDF5", "#0D9488"),
    ]
    for y, title, body, fc, ec in left_boxes:
        draw_box(1.5, y, 26.5, 8.2, title, body, fc, ec)

    # Center column: 2 large protocol boxes
    draw_box(
        34.0, 21.7, 32.0, 18.3,
        "Cross-Domain Evaluation Pipeline",
        "• 5-Fold GroupKFold (cos >= 0.85; 439 copies)\n"
        "• Unseen target sites (TrashNet 2,527 / RealWaste 4,752)\n"
        "• Few-Shot Linear Probe (5 seeds, Local vs. 10x Mix)\n"
        "• 8-bit ONNX Quantization (89.1 MB, 137.1 ms WASM)",
        "#F8FAFC", "#334155", title_size=10.4, body_size=7.8,
    )
    draw_box(
        34.0, 1.5, 32.0, 18.3,
        "Statistical Analysis & Hypotheses",
        "H1: Object-disjoint < Random | H2: Cross-site drop\n"
        "H3: CLIP > MobileNetV2 | H4: Mixing AlphaTrash helps*\n"
        "Bootstrap 95% CI (2,000 resamples) · McNemar (p < .001)",
        "#FFF7ED", "#EA580C", title_size=10.4, body_size=7.8,
    )

    # Right column: 2 outcome boxes
    draw_box(
        70.8, 21.7, 27.7, 18.3,
        "Dependent Outcome Metrics",
        "• Balanced Accuracy (4–5 shared classes)\n"
        "• Bin-Level Accuracy (Recyclable vs. General)\n"
        "• 50-shot CLIP reaches 93.2–93.8% bin acc.\n"
        "• *H4 Rejected: Mixing drops 2.7–10.0 pts",
        "#ECFDF5", "#059669", title_size=10.4, body_size=8.1,
    )
    draw_box(
        70.8, 1.5, 27.7, 18.3,
        "2-Stage Community Kiosk Rollout",
        "Stage 1: Zero-Shot CLIP (k = 0)\n"
        "76.0–87.4% bin accuracy on Day 1\n"
        "Stage 2: Collect 50 on-site photos/class\n"
        "Fit local linear probe only (93.2–93.8%)",
        "#ECFDF5", "#059669", title_size=10.4, body_size=8.1,
    )

    # Arrows + H1–H4 badges
    arrow_kw = dict(arrowstyle="-|>,head_length=0.55,head_width=0.32", color="#1E293B", lw=1.6)
    links = [
        ((28.5, 35.9), (33.6, 35.9), "H1", (31.0, 38.0)),
        ((28.5, 25.8), (33.6, 25.8), "H2", (31.0, 27.9)),
        ((28.5, 15.7), (33.6, 13.5), "H3", (31.0, 17.5)),
        ((28.5,  5.6), (33.6,  5.6), "H4", (31.0,  7.7)),
    ]
    for p0, p1, htag, (bx, by) in links:
        ax.annotate("", xy=p1, xytext=p0, arrowprops=arrow_kw)
        ax.text(
            bx, by, htag, ha="center", va="center", fontsize=8.8, fontweight="bold",
            color="#92400E",
            bbox=dict(boxstyle="round,pad=0.22", facecolor="#FEF3C7", edgecolor="#D97706", lw=1.0),
        )

    ax.annotate("", xy=(70.4, 30.8), xytext=(66.5, 30.8), arrowprops=arrow_kw)
    ax.annotate("", xy=(70.4, 10.6), xytext=(66.5, 10.6), arrowprops=arrow_kw)

    out = DOCS_DIR / "fig1_framework_en.jpg"
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {out}")


def build_fig2():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.2), dpi=300)

    # Panel (a): Object Leakage vs. Cross-Dataset Domain Shift
    groups_a = [
        "AlphaTrash\n(Random)",
        "AlphaTrash\n(Object-Disjoint)",
        "TrashNet\n(Unseen Site)",
        "RealWaste\n(Unseen Site)",
    ]
    x_a = np.arange(len(groups_a))
    w = 0.25
    mnv2_a = [94.0, 86.9, 43.3, 38.4]
    clip_a = [94.9, 90.8, 51.9, 50.8]
    zs_a = [0.0, 61.0, 72.8, 60.9]

    b1 = ax1.bar(x_a - w, mnv2_a, width=w, color="#94A3B8", label="MobileNetV2 + LR")
    b2 = ax1.bar(x_a, clip_a, width=w, color="#2563EB", label="CLIP + LR (AlphaTrash trained)")
    b3 = ax1.bar(x_a[1:] + w, zs_a[1:], width=w, color="#10B981", label="Zero-Shot CLIP (no training)")

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax1.text(
                bar.get_x() + bar.get_width() / 2, h + 1.4,
                f"{h:.1f}", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#111827",
            )

    ax1.set_title("(a) Object Leakage vs. Cross-Dataset Domain Shift", fontsize=11.5, fontweight="bold", pad=10)
    ax1.set_ylabel("Shared-Class Balanced Accuracy (%)", fontsize=10.5)
    ax1.set_xticks(x_a)
    ax1.set_xticklabels(groups_a, fontsize=9.5)
    ax1.set_ylim(0, 110)
    ax1.yaxis.grid(True, linestyle="--", alpha=0.45)
    ax1.set_axisbelow(True)
    ax1.legend(loc="upper right", fontsize=8.6, framealpha=0.92)

    # Panel (b): Few-Shot On-Site Adaptation (5-Seed Mean)
    groups_b = [
        "TrashNet\nk = 10",
        "TrashNet\nk = 50",
        "RealWaste\nk = 10",
        "RealWaste\nk = 50",
    ]
    x_b = np.arange(len(groups_b))
    mnv2_b = [64.8, 75.9, 61.6, 73.5]
    mix_b = [66.7, 83.6, 68.2, 79.7]
    loc_b = [76.7, 86.5, 72.1, 82.4]

    c1 = ax2.bar(x_b - w, mnv2_b, width=w, color="#94A3B8", label="MobileNetV2 (On-site only)")
    c2 = ax2.bar(x_b, mix_b, width=w, color="#F59E0B", label="CLIP (AlphaTrash + On-site 10x)")
    c3 = ax2.bar(x_b + w, loc_b, width=w, color="#0D9488", label="CLIP (On-site only)")

    for bars in (c1, c2, c3):
        for bar in bars:
            h = bar.get_height()
            ax2.text(
                bar.get_x() + bar.get_width() / 2, h + 1.4,
                f"{h:.1f}", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#111827",
            )

    ax2.set_title("(b) Few-Shot On-Site Adaptation (5-Seed Mean)", fontsize=11.5, fontweight="bold", pad=10)
    ax2.set_ylabel("Shared-Class Balanced Accuracy (%)", fontsize=10.5)
    ax2.set_xticks(x_b)
    ax2.set_xticklabels(groups_b, fontsize=9.5)
    ax2.set_ylim(0, 110)
    ax2.yaxis.grid(True, linestyle="--", alpha=0.45)
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper right", fontsize=8.6, framealpha=0.92)

    plt.tight_layout(w_pad=2.5)
    out = DOCS_DIR / "fig2_results_en.jpg"
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {out}")


if __name__ == "__main__":
    build_fig1()
    build_fig2()
