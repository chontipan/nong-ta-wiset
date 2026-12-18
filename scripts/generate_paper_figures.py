"""Generate Fig. 1 and Fig. 2 for the Engineering Access manuscript at 300 DPI."""
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

import os
DOCS_DIR = Path(os.environ.get("DOCS_DIR", Path(__file__).resolve().parent.parent / "docs"))


def build_fig1():
    fig, ax = plt.subplots(figsize=(13.5, 6.0), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 50)
    ax.axis("off")

    # Main title
    ax.text(
        50, 47.6,
        "Conceptual Research Framework and Hypotheses (H1–H4)",
        ha="center", va="center", fontsize=14, fontweight="bold", color="#000000",
    )

    # Column header pills (grayscale B&W)
    headers = [
        (14.5, 43.3, "Independent Factors", "#222222"),
        (50.0, 43.3, "Experimental Protocol & Hypotheses", "#222222"),
        (84.5, 43.3, "Outcomes & 2-Stage Deployment", "#222222"),
    ]
    for x, y, label, col in headers:
        ax.text(
            x, y, f"  {label}  ", ha="center", va="center",
            fontsize=10.5, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.35", facecolor=col, edgecolor="none"),
        )

    def draw_box(x, y, w, h, title, body, fc, ec, title_size=10.2, body_size=8.7, lw=1.6):
        patch = FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
            facecolor=fc, edgecolor=ec, linewidth=lw,
        )
        ax.add_patch(patch)
        ax.text(
            x + w / 2, y + h * 0.72 if "\n" not in body else y + h - 2.6,
            title, ha="center", va="center", fontsize=title_size,
            fontweight="bold", color="#000000",
        )
        ax.text(
            x + w / 2, y + h * 0.32 if "\n" not in body else y + (h - 3.6) / 2,
            body, ha="center", va="center", fontsize=body_size,
            color="#111111", linespacing=1.42,
        )

    # Left column: 4 Independent Factor boxes (white fill, crisp black border)
    left_boxes = [
        (31.8, "1. AlphaTrash Split Method", "Random vs. Object-Disjoint (930 objects)", "#FFFFFF", "#111111"),
        (21.7, "2. Cross-Dataset Shift", "AlphaTrash -> TrashNet / RealWaste / TACO", "#FFFFFF", "#111111"),
        (11.6, "3. Visual Backbone", "MobileNetV2, CLIP, MobileCLIP-S0, DINOv2", "#FFFFFF", "#111111"),
        (1.5,  "4. On-Site Photos & Mixing", "k = 0-100/class (Local vs. Mix 1x / 10x)", "#FFFFFF", "#111111"),
    ]
    for y, title, body, fc, ec in left_boxes:
        draw_box(1.5, y, 26.5, 8.2, title, body, fc, ec, lw=1.5)

    # Center column: 2 large protocol boxes (light gray fill, black border)
    draw_box(
        34.0, 21.7, 32.0, 18.3,
        "Cross-Domain Evaluation Pipeline",
        "• 5-Fold GroupKFold (cos >= 0.85; 439 copies)\n"
        "• Unseen sites: TrashNet / RealWaste / TACO\n"
        "• Few-Shot Linear Probe (20 seeds, Local vs. 1x / 10x Mix)\n"
        "• 8-bit ONNX Quantization (89.1 MB, 137.1 ms WASM)",
        "#F3F4F6", "#111111", title_size=10.4, body_size=7.8, lw=1.6,
    )
    draw_box(
        34.0, 1.5, 32.0, 18.3,
        "Statistical Analysis & Hypotheses",
        "H1: Object-disjoint < Random | H2: Cross-site drop\n"
        "H3a: Zero-shot CLIP > AlphaTrash-trained\n"
        "H3b: Few-shot CLIP > MobileNetV2 | H4: Mixing helps*\n"
        "Bootstrap 95% CI · paired t (Holm) · McNemar",
        "#F3F4F6", "#111111", title_size=10.4, body_size=7.8, lw=1.6,
    )

    # Right column: 2 outcome boxes (white fill, thicker black border)
    draw_box(
        70.8, 21.7, 27.7, 18.3,
        "Dependent Outcome Metrics",
        "• Balanced Accuracy (4–5 shared classes)\n"
        "• Bin-Level Accuracy (Recyclable vs. General)\n"
        "• 50-shot CLIP: 91.7–92.2% bin acc. (TN / RW)\n"
        "• *H4 Rejected: Mixing drops 4.5–18.7 pts",
        "#FFFFFF", "#111111", title_size=10.4, body_size=8.1, lw=1.8,
    )
    draw_box(
        70.8, 1.5, 27.7, 18.3,
        "2-Stage Community Rollout",
        "Stage 1: Zero-Shot CLIP (k = 0)\n"
        "56.9–88.3% bin accuracy on Day 1\n"
        "Stage 2: Collect 5–50 on-site photos/class\n"
        "Fit local probe, no pooling (91.7–92.2%)",
        "#FFFFFF", "#111111", title_size=10.4, body_size=8.1, lw=1.8,
    )

    # Arrows + H1–H4 badges (B&W)
    arrow_kw = dict(arrowstyle="-|>,head_length=0.55,head_width=0.32", color="#000000", lw=1.6)
    links = [
        ((28.5, 35.9), (33.6, 35.9), "H1", (31.0, 38.0)),
        ((28.5, 25.8), (33.6, 25.8), "H2", (31.0, 27.9)),
        ((28.5, 15.7), (33.6, 13.5), "H3a/b", (31.0, 17.5)),
        ((28.5,  5.6), (33.6,  5.6), "H4", (31.0,  7.7)),
    ]
    for p0, p1, htag, (bx, by) in links:
        ax.annotate("", xy=p1, xytext=p0, arrowprops=arrow_kw)
        ax.text(
            bx, by, htag, ha="center", va="center", fontsize=8.8, fontweight="bold",
            color="#000000",
            bbox=dict(boxstyle="round,pad=0.22", facecolor="#E5E7EB", edgecolor="#111111", lw=1.0),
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
    mnv2_a = [94.4, 88.2, 43.9, 40.7]
    clip_a = [92.1, 86.4, 49.2, 48.9]
    zs_a = [0.0, 43.6, 65.9, 45.3]

    b1 = ax1.bar(x_a - w, mnv2_a, width=w, color="#94A3B8", label="MobileNetV2 + LR")
    b2 = ax1.bar(x_a, clip_a, width=w, color="#2563EB", label="CLIP INT8 + LR (AlphaTrash trained)")
    b3 = ax1.bar(x_a[1:] + w, zs_a[1:], width=w, color="#10B981", label="Zero-Shot CLIP INT8 (no training)")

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

    # Panel (b): Few-Shot On-Site Adaptation. With FEWSHOT_JSON set (methods_v8_results.json from
    # eval_methods_v8.py) it plots the 20-seed re-run on all three sites with SD error bars; otherwise the
    # original 5-seed TrashNet / RealWaste values.
    fj = os.environ.get("FEWSHOT_JSON")
    if fj:
        import json
        R8 = json.loads(Path(fj).read_text())
        cells = [(s, k) for s in ("TrashNet", "RealWaste", "TACO") for k in (10, 50)]
        groups_b = [f"{s}\nk = {k}" for s, k in cells]
        series = [("MobileNetV2", "MobileNetV2 (On-site only)", "#94A3B8"),
                  ("CLIP + AT 1x", "CLIP (AlphaTrash + On-site 1x)", "#FCD34D"),
                  ("CLIP + AT 10x", "CLIP (AlphaTrash + On-site 10x)", "#F59E0B"),
                  ("CLIP", "CLIP (On-site only)", "#0D9488")]
        n_seeds = 20
    else:
        cells = None
        groups_b = ["TrashNet\nk = 10", "TrashNet\nk = 50", "RealWaste\nk = 10", "RealWaste\nk = 50"]
        series = [([72.4, 81.8, 67.1, 77.4], "MobileNetV2 (On-site only)", "#94A3B8"),
                  ([66.6, 81.5, 65.8, 78.6], "CLIP (AlphaTrash + On-site 10x)", "#F59E0B"),
                  ([78.6, 86.1, 75.9, 83.4], "CLIP (On-site only)", "#0D9488")]
        n_seeds = 5
    x_b = np.arange(len(groups_b))
    wb = 0.8 / len(series)
    for j, (key, lab, col) in enumerate(series):
        if cells:
            vals = [R8[f"{s}_k{k}"][key][0] for s, k in cells]; err = [R8[f"{s}_k{k}"][key][1] for s, k in cells]
        else:
            vals, err = key, None
        bars = ax2.bar(x_b + (j - (len(series) - 1) / 2) * wb, vals, width=wb, color=col, label=lab,
                       yerr=err, capsize=2, error_kw=dict(lw=0.8))
        for bi, bar in enumerate(bars):
            h = bar.get_height(); e = err[bi] if err else 0.0
            ax2.text(bar.get_x() + bar.get_width() / 2, h + e + (1.2 if cells else 1.4), f"{h:.1f}", ha="center",
                     va="bottom", fontsize=(6.4 if cells else 8.8), fontweight="bold", color="#111827",
                     rotation=(90 if cells else 0))

    ax2.set_title(f"(b) Few-Shot On-Site Adaptation ({n_seeds}-Seed Mean)", fontsize=11.5, fontweight="bold", pad=10)
    ax2.set_ylabel("Shared-Class Balanced Accuracy (%)", fontsize=10.5)
    ax2.set_xticks(x_b)
    ax2.set_xticklabels(groups_b, fontsize=9.5)
    ax2.set_ylim(0, 128)
    ax2.yaxis.grid(True, linestyle="--", alpha=0.45)
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper center", ncol=2, fontsize=7.8, framealpha=0.92)

    plt.tight_layout(w_pad=2.5)
    out = DOCS_DIR / "fig2_results_en.jpg"
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {out}")


def build_fig_architecture():
    fig, ax = plt.subplots(figsize=(13.6, 6.6), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 56)
    ax.axis("off")

    # Main title
    ax.text(
        50, 53.8,
        "System Overview and Software Architecture of the Browser-Based Waste-Sorting Web Application",
        ha="center", va="center", fontsize=13.5, fontweight="bold", color="#000000",
    )

    # Outer PWA Edge Container (Top) - white fill, dashed black border
    pwa_box = FancyBboxPatch(
        (1.5, 19.5), 97.0, 31.2, boxstyle="round,pad=0.35,rounding_size=1.2",
        facecolor="#FFFFFF", edgecolor="#111111", linewidth=1.8, linestyle="--",
    )
    ax.add_patch(pwa_box)
    ax.text(
        3.2, 48.8,
        "Client-Side Offline-First PWA (Browser WebAssembly, Zero Server GPU)",
        ha="left", va="center", fontsize=10.2, fontweight="bold", color="#000000",
    )
    ax.text(
        96.8, 48.8,
        "  Service Worker: Caches UI & ONNX Weights Offline  ",
        ha="right", va="center", fontsize=8.0, fontweight="bold", color="white",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#222222", edgecolor="none"),
    )

    def draw_card(x, y, w, h, title, lines, fc, ec, title_col="#000000", title_size=9.6, body_size=8.0, lw=1.5):
        patch = FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.32,rounding_size=1.0",
            facecolor=fc, edgecolor=ec, linewidth=lw,
        )
        ax.add_patch(patch)
        ax.text(
            x + w / 2, y + h - 2.3, title,
            ha="center", va="center", fontsize=title_size, fontweight="bold", color=title_col,
        )
        ax.text(
            x + w / 2, y + (h - 3.6) / 2, "\n".join(lines),
            ha="center", va="center", fontsize=body_size, color="#111111", linespacing=1.42,
        )

    # Stage 1: Capture & Gate (Left inside PWA)
    draw_card(
        3.5, 22.0, 26.0, 23.8,
        "1. Capture & Input Gate",
        [
            "• Standby Start / Stop Overlay",
            "• Fixed 72% Center-Focus Crop",
            "• Background-Diff Empty Gate",
            "  (9.5% threshold, 70% ROI)",
            "• Frames never leave the device;",
            "  Firestore gets bin labels & counts",
        ],
        "#F5F5F5", "#111111", title_size=9.5, body_size=7.9, lw=1.6,
    )

    # Stage 2: Strategy Inference Adapter (Center inside PWA)
    strat_outer = FancyBboxPatch(
        (33.8, 22.0), 32.0, 23.8, boxstyle="round,pad=0.32,rounding_size=1.0",
        facecolor="#F5F5F5", edgecolor="#111111", linewidth=1.6,
    )
    ax.add_patch(strat_outer)
    ax.text(
        49.8, 43.7, "2. Strategy Inference Adapter",
        ha="center", va="center", fontsize=9.4, fontweight="bold", color="#000000",
    )
    ax.text(
        49.8, 40.9, "Runtime Backend Switch (?model=clip or Settings)",
        ha="center", va="center", fontsize=7.8, style="italic", color="#222222",
    )
    draw_card(
        35.4, 31.2, 28.8, 8.0,
        "Desktop / Tablet Tier: INT8 CLIP ViT-B/32",
        [
            "89.1 MB ONNX · 137.1 ms WASM (1x)",
            "Stage 1 Zero-Shot / Stage 2 Linear Probe",
        ],
        "#FFFFFF", "#333333", title_col="#000000", title_size=8.5, body_size=7.6, lw=1.3,
    )
    draw_card(
        35.4, 23.2, 28.8, 6.8,
        "Mobile Tier: MobileNetV3-Small",
        [
            "RecycleNet (6.4 MB) / Waste3Bin-v2 (6.1 MB)",
            "~40 ms WASM under 4x CPU throttling",
        ],
        "#FFFFFF", "#333333", title_col="#000000", title_size=8.4, body_size=7.5, lw=1.3,
    )

    # Stage 3: Temporal Voting & Hazardous Safety-Net (Right inside PWA)
    draw_card(
        70.0, 22.0, 26.5, 23.8,
        "3. Voting FSM & Safety-Net",
        [
            "• Temporal Voting FSM:",
            "  >=4/8 votes in 1,800 ms window",
            "• 3-2-1 Countdown & 4.5 s Cooldown",
            "• Hazardous Guard:",
            "  CLIP prompt + OCR + Gated Override",
            "  (score >= 0.88, margin >= 0.45)",
            "• Opt-in guarded scan: 3 crops ->",
            "  5-frame burst -> CLIP fallback",
            "• Resident Bin Guidance & Confirm",
        ],
        "#F5F5F5", "#111111", title_size=9.5, body_size=7.7, lw=1.6,
    )

    # Bottom-Left: Cloud Sync & Stage 2 Offline Retraining
    stage2_outer = FancyBboxPatch(
        (1.5, 1.8), 56.5, 14.2, boxstyle="round,pad=0.35,rounding_size=1.0",
        facecolor="#F5F5F5", edgecolor="#111111", linewidth=1.6,
    )
    ax.add_patch(stage2_outer)
    ax.text(
        3.2, 14.2, "Stage 2 Offline Adaptation Loop (photos gathered outside the app)",
        ha="left", va="center", fontsize=9.4, fontweight="bold", color="#000000",
    )
    draw_card(
        3.2, 3.0, 22.5, 9.4,
        "Station Photo Batch",
        [
            "50 photos / class taken by staff",
            "with operator consent (no app upload)",
        ],
        "#FFFFFF", "#333333", title_col="#000000", title_size=8.5, body_size=7.6, lw=1.3,
    )
    draw_card(
        30.2, 3.0, 26.2, 9.4,
        "Offline Linear-Probe Retraining",
        [
            "50 verified local photos / class",
            "Bin accuracy: 70-88% -> 91.7-92.2%",
        ],
        "#FFFFFF", "#333333", title_col="#000000", title_size=8.5, body_size=7.6, lw=1.3,
    )

    # Bottom-Right: Automated CI/CD Quality Gate
    cicd_outer = FancyBboxPatch(
        (61.5, 1.8), 37.0, 14.2, boxstyle="round,pad=0.35,rounding_size=1.0",
        facecolor="#F5F5F5", edgecolor="#111111", linewidth=1.6,
    )
    ax.add_patch(cicd_outer)
    ax.text(
        80.0, 14.2, "Automated CI/CD Quality Gate (GitHub Actions)",
        ha="center", va="center", fontsize=9.4, fontweight="bold", color="#000000",
    )
    draw_card(
        63.2, 3.0, 15.6, 9.4,
        "Pre-Deploy Checks",
        [
            "10 Firestore rules tests",
            "18 unit + 12 browser tests",
        ],
        "#FFFFFF", "#333333", title_col="#000000", title_size=8.4, body_size=7.6, lw=1.3,
    )
    draw_card(
        81.6, 3.0, 15.2, 9.4,
        "Firebase Hosting",
        [
            "Versioned PWA build",
            "Reproducible scripts/",
        ],
        "#FFFFFF", "#333333", title_col="#000000", title_size=8.4, body_size=7.6, lw=1.3,
    )

    # Arrows (pure black B&W, dashed for feedback/deploy loops)
    akw = dict(arrowstyle="-|>,head_length=0.52,head_width=0.30", color="#000000", lw=1.6)
    akw_loop = dict(arrowstyle="-|>,head_length=0.52,head_width=0.30", color="#000000", lw=1.6, linestyle="--")

    # Inside PWA horizontal flow
    ax.annotate("", xy=(33.4, 33.9), xytext=(29.9, 33.9), arrowprops=akw)
    ax.annotate("", xy=(69.6, 33.9), xytext=(66.2, 33.9), arrowprops=akw)

    # Firestore -> Offline Retraining
    ax.annotate("", xy=(29.8, 7.7), xytext=(26.1, 7.7), arrowprops=akw)

    # Offline Retraining -> Strategy Adapter (upward feedback loop)
    ax.annotate("", xy=(45.5, 21.6), xytext=(45.5, 16.4), arrowprops=akw_loop)
    ax.text(46.4, 18.0, "Updated probe head", ha="left", va="center", fontsize=7.5, fontweight="bold", color="#000000")

    # CI/CD Checks -> Firebase Hosting -> PWA
    ax.annotate("", xy=(81.2, 7.7), xytext=(79.2, 7.7), arrowprops=akw)
    ax.annotate("", xy=(89.2, 19.2), xytext=(89.2, 16.4), arrowprops=akw_loop)
    ax.text(88.2, 18.0, "Verified deploy", ha="right", va="center", fontsize=7.5, fontweight="bold", color="#000000")

    out = DOCS_DIR / "fig_architecture_en.jpg"
    fig.savefig(out, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {out}")


if __name__ == "__main__":
    build_fig1()
    build_fig_architecture()
    build_fig2()
