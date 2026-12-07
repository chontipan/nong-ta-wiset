"""Generate Fig. 3: Left-to-right experimental pipeline and model evaluation diagram."""

from pathlib import Path
from PIL import Image, ImageOps
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

RAW_AT = Path(
    r"C:\Users\Chontipan-PC\.gemini\antigravity\brain\8daece2b-eb2a-4c7f-8706-ecfebdb23f9c\scratch\waste-train\raw\alphatrash\test"
)
DOCS_DIR = Path(r"c:\Users\Chontipan-PC\Documents\Waste\docs")
OUT_JPG = DOCS_DIR / "fig_pipeline_en.jpg"

plt.rcParams["font.family"] = ["DejaVu Sans", "Arial", "Tahoma"]


def pick_square_thumb(folder: Path, size: int = 240) -> Image.Image:
    files = sorted(
        p for p in folder.iterdir()
        if p.is_file()
        and not p.name.startswith("._")
        and p.suffix.lower() in {".jpg", ".jpeg", ".png"}
    )
    if not files:
        raise FileNotFoundError(f"No sample image found in {folder}")
    with Image.open(files[0]) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        w, h = im.size
        side = min(w, h)
        left = (w - side) // 2
        top = (h - side) // 2
        im = im.crop((left, top, left + side, top + side))
        return im.resize((size, size), Image.Resampling.LANCZOS)


def draw_rbox(ax, x, y, w, h, fc, ec="#1F2937", lw=1.1, ls="-", r=0.55, zorder=2):
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0,rounding_size={r}",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        linestyle=ls,
        zorder=zorder,
    )
    ax.add_patch(patch)
    return patch


def draw_big_arrow(ax, x1, y1, x2, y2):
    arr = FancyArrowPatch(
        (x1, y1),
        (x2, y2),
        arrowstyle="Simple,tail_width=4.2,head_width=10.5,head_length=7.5",
        facecolor="#E05A5A",
        edgecolor="none",
        zorder=4,
    )
    ax.add_patch(arr)


def draw_small_arrow(ax, x1, y1, x2, y2):
    arr = FancyArrowPatch(
        (x1, y1),
        (x2, y2),
        arrowstyle="-|>,head_length=4.5,head_width=3.0",
        color="#4B5563",
        linewidth=1.2,
        zorder=4,
    )
    ax.add_patch(arr)


def main():
    fig, ax = plt.subplots(figsize=(13.2, 5.2), dpi=300)
    fig.patch.set_facecolor("white")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 40)
    ax.set_aspect("auto")
    ax.axis("off")

    # Main figure title
    ax.text(
        50, 38.4,
        "Experimental Pipeline and Model Evaluation Design",
        ha="center", va="center", fontsize=13.5, fontweight="bold", color="#111827",
    )

    # ------------------------------------------------------------------
    # Stage 1: Left Box (Datasets & Splitting)
    # ------------------------------------------------------------------
    draw_rbox(ax, 1.0, 2.0, 24.0, 33.4, fc="#FFFFFF", ec="#111827", lw=1.3, r=0.5)
    ax.text(
        13.0, 33.1,
        "1. Datasets & Splitting",
        ha="center", va="center", fontsize=10.5, fontweight="bold", color="#111827",
    )

    ds_bars = [
        (22.2, "#E2B4B4", "#991B1B", "AlphaTrash (5,691)", "GroupKFold (997 obj, cos ≥ 0.85)"),
        (12.6, "#C7DEC5", "#166534", "TrashNet (2,527)", "Unseen Target (4 shared)"),
        (3.0,  "#93C5FD", "#1E40AF", "RealWaste (4,752)", "Unseen Target (5 shared)"),
    ]
    for y0, fc, ec, title, sub in ds_bars:
        draw_rbox(ax, 2.0, y0, 17.5, 8.2, fc=fc, ec=ec, lw=0.9, r=0.45)
        ax.text(10.75, y0 + 5.25, title, ha="center", va="center", fontsize=9.2, fontweight="bold", color="#111827")
        ax.text(10.75, y0 + 2.45, sub, ha="center", va="center", fontsize=7.0, color="#1F2937")

    # Vertical preprocessing pill inside Stage 1
    draw_rbox(ax, 20.4, 3.0, 3.6, 27.4, fc="#DBEAFE", ec="#3B82F6", lw=0.9, r=0.7)
    ax.text(
        22.2, 16.7,
        "Center-Crop & Resize 224 × 224 × 3",
        ha="center", va="center", rotation=90,
        fontsize=8.3, fontweight="bold", color="#1E3A8A",
    )

    # Big arrow: Stage 1 -> Outer Right Container
    draw_big_arrow(ax, 25.4, 18.6, 28.4, 18.6)

    # ------------------------------------------------------------------
    # Outer Right Container Box (Stages 2, 3, 4)
    # ------------------------------------------------------------------
    draw_rbox(ax, 28.8, 2.0, 70.2, 33.4, fc="#FFFFFF", ec="#111827", lw=1.3, r=0.5, zorder=1)

    # Stage 2: Frozen Backbones
    draw_rbox(ax, 30.0, 3.2, 21.8, 31.0, fc="#FAFAFA", ec="#374151", lw=1.1, ls="--", r=0.5, zorder=2)
    ax.text(
        40.9, 32.3,
        "2. Frozen Backbones",
        ha="center", va="center", fontsize=10.2, fontweight="bold", color="#111827",
    )

    # Top branch: MobileNetV2
    top_blocks = [
        (26.2, 3.6, "#FBBF24", "#B45309", "MobileNetV2 (ImageNet)", True),
        (21.7, 3.0, "#FDE68A", "#B45309", "Global Avg. Pool", False),
        (17.2, 3.0, "#FEF3C7", "#B45309", "1,280-d Features", True),
    ]
    for y0, bh, fc, ec, txt, bld in top_blocks:
        draw_rbox(ax, 31.4, y0, 19.0, bh, fc=fc, ec=ec, lw=0.9, r=0.4, zorder=3)
        ax.text(40.9, y0 + bh / 2, txt, ha="center", va="center",
                fontsize=8.3, fontweight=("bold" if bld else "normal"), color="#111827", zorder=4)
    draw_small_arrow(ax, 40.9, 26.2, 40.9, 24.7)
    draw_small_arrow(ax, 40.9, 21.7, 40.9, 20.2)

    # Subtle divider label
    ax.text(40.9, 16.0, "vs.", ha="center", va="center", fontsize=8.0, fontweight="bold", color="#6B7280")

    # Bottom branch: CLIP ViT-B/32
    bot_blocks = [
        (11.6, 3.2, "#60A5FA", "#1D4ED8", "CLIP ViT-B/32 (400M)", True),
        (7.5,  2.7, "#BFDBFE", "#1D4ED8", "L2-Norm Embedding", False),
        (3.8,  2.3, "#DBEAFE", "#1D4ED8", "512-d (FP32 / INT8 89.1 MB)", True),
    ]
    for y0, bh, fc, ec, txt, bld in bot_blocks:
        draw_rbox(ax, 31.4, y0, 19.0, bh, fc=fc, ec=ec, lw=0.9, r=0.4, zorder=3)
        ax.text(40.9, y0 + bh / 2, txt, ha="center", va="center",
                fontsize=(7.4 if "512-d" in txt else 8.3),
                fontweight=("bold" if bld else "normal"), color="#111827", zorder=4)
    draw_small_arrow(ax, 40.9, 11.6, 40.9, 10.2)
    draw_small_arrow(ax, 40.9, 7.5, 40.9, 6.1)

    # Big arrow: Stage 2 -> Stage 3
    draw_big_arrow(ax, 52.2, 18.6, 54.6, 18.6)

    # Stage 3: Evaluation Regimes
    draw_rbox(ax, 55.0, 3.2, 21.6, 31.0, fc="#FAFAFA", ec="#374151", lw=1.1, ls="--", r=0.5, zorder=2)
    ax.text(
        65.8, 32.3,
        "3. Evaluation Regimes",
        ha="center", va="center", fontsize=10.2, fontweight="bold", color="#111827",
    )

    regimes = [
        (25.2, "#FDBA74", "#C2410C", "R1: Source Only", "(AlphaTrash)"),
        (19.9, "#7DD3FC", "#0369A1", "R2: Zero-Shot CLIP", "(Text Prompts)"),
        (14.6, "#86EFAC", "#15803D", "R3: On-Site Few-Shot LP", "(k = 10, 50; C = 10)"),
        (9.3,  "#DDD6FE", "#6D28D9", "R4: Source-Mixed", "(AlphaTrash + 10× Local)"),
    ]
    for y0, fc, ec, t1, t2 in regimes:
        draw_rbox(ax, 56.2, y0, 19.2, 4.4, fc=fc, ec=ec, lw=0.9, r=0.4, zorder=3)
        ax.text(65.8, y0 + 2.85, t1, ha="center", va="center", fontsize=8.3, fontweight="bold", color="#111827", zorder=4)
        ax.text(65.8, y0 + 1.15, t2, ha="center", va="center", fontsize=7.6, color="#1F2937", zorder=4)

    # Bottom metrics pill
    draw_rbox(ax, 56.0, 3.9, 19.6, 4.4, fc="#FEF08A", ec="#CA8A04", lw=1.0, r=0.6, zorder=3)
    ax.text(
        65.8, 6.1,
        "5-Seed Bal. Acc. · 2,000 Bootstrap CI\nExact McNemar Test",
        ha="center", va="center", fontsize=6.7, fontweight="bold", color="#713F12", zorder=4, linespacing=1.35,
    )

    # Big arrow: Stage 3 -> Stage 4
    draw_big_arrow(ax, 77.0, 18.6, 79.4, 18.6)

    # Stage 4: Output (5 Classes -> 2 Bins)
    draw_rbox(ax, 79.8, 3.2, 18.0, 31.0, fc="#FAFAFA", ec="#374151", lw=1.1, ls="--", r=0.5, zorder=2)
    draw_rbox(ax, 80.5, 30.6, 16.6, 2.8, fc="#FDE047", ec="#CA8A04", lw=0.9, r=0.7, zorder=3)
    ax.text(
        88.8, 32.0,
        "Output: 5 Classes → 2 Bins",
        ha="center", va="center", fontsize=7.6, fontweight="bold", color="#111827", zorder=4,
    )

    # Real waste thumbnails + bin borders (0..4)
    # 1 x-unit = 13.2/100 in; 1 y-unit = 5.2/40 in -> square aspect ratio h/w = 13.2/13.0
    classes = [
        ("0", "Plastic", "Recyclable", RAW_AT / "plastic", "#EAB308"),
        ("1", "Paper",   "Recyclable", RAW_AT / "paper",   "#EAB308"),
        ("2", "Metal",   "Recyclable", RAW_AT / "metal",   "#EAB308"),
        ("3", "Organic", "General",    RAW_AT / "organic", "#3B82F6"),
        ("4", "General", "General",    RAW_AT / "general", "#3B82F6"),
    ]
    tw = 3.7
    th = tw * (13.2 / 13.0)
    y_centers = [27.3, 22.4, 17.5, 12.6, 7.7]

    for yc, (idx_str, cname, bin_name, folder, border_col) in zip(y_centers, classes):
        ax.text(81.3, yc, idx_str, ha="center", va="center", fontsize=8.8, fontweight="bold", color="#111827", zorder=4)
        thumb = pick_square_thumb(folder, size=240)
        x_left = 82.6
        y_bot = yc - th / 2
        ax.imshow(
            thumb,
            extent=(x_left, x_left + tw, y_bot, y_bot + th),
            aspect="auto",
            zorder=4,
        )
        rect = Rectangle(
            (x_left, y_bot), tw, th,
            fill=False, edgecolor=border_col, linewidth=1.8, zorder=5,
        )
        ax.add_patch(rect)
        ax.text(87.3, yc + 0.85, cname, ha="left", va="center", fontsize=8.7, fontweight="bold", color="#111827", zorder=4)
        ax.text(87.3, yc - 0.95, f"({bin_name})", ha="left", va="center", fontsize=7.5,
                color=("#A16207" if bin_name == "Recyclable" else "#1D4ED8"), fontweight="bold", zorder=4)

    ax.text(
        88.8, 4.35,
        "+ Glass (TrashNet bin routing)",
        ha="center", va="center", fontsize=7.2, style="italic", color="#4B5563", zorder=4,
    )

    fig.savefig(
        OUT_JPG,
        dpi=300,
        format="jpeg",
        bbox_inches="tight",
        pad_inches=0.10,
        pil_kwargs={"quality": 95, "optimize": True},
    )
    plt.close(fig)
    print(f"SAVED: {OUT_JPG} ({OUT_JPG.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
