"""Generate Fig. 2: 4x5 visual comparison of AlphaTrash, TrashNet, RealWaste, and TACO crops.

Paths come from ALPHATRASH_DIR (trash_dataset), TRASHNET_DIR (dataset-resized), REALWASTE_DIR (RealWaste/),
TACO_CROPS (output of prepare_taco_crops.py) and DOCS_DIR; RealWaste images are downloaded if REALWASTE_DIR is unset.
"""

import os
from pathlib import Path
import urllib.parse
import urllib.request
from PIL import Image, ImageOps
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AT_DIR = Path(os.environ.get("ALPHATRASH_DIR", "scratch/alphatrash/trash_dataset"))
TN_DIR = Path(os.environ.get("TRASHNET_DIR", "scratch/trashnet/dataset-resized"))
RW_DIR = os.environ.get("REALWASTE_DIR")
TACO_DIR = Path(os.environ.get("TACO_CROPS", "scratch/taco_crops"))
RW_CACHE = Path(os.environ.get("RW_CACHE", "scratch/realwaste_samples"))
DOCS_DIR = Path(os.environ.get("DOCS_DIR", Path(__file__).resolve().parent.parent / "docs"))
OUT_JPG = DOCS_DIR / "fig_datasets_en.jpg"

plt.rcParams["font.family"] = ["DejaVu Sans"]


def pick_local_image(folder: Path, idx: int = 0) -> Path:
    files = sorted(
        p for p in folder.iterdir()
        if p.is_file()
        and not p.name.startswith("._")
        and p.suffix.lower() in {".jpg", ".jpeg", ".png"}
    )
    if not files:
        raise FileNotFoundError(f"No images found in {folder}")
    return files[min(idx, len(files) - 1)]


def pick_taco(cls: str, min_side: int = 220) -> Path:
    """First crop of the class (sorted by name) whose shorter side is at least min_side pixels."""
    for p in sorted((TACO_DIR / cls).glob("*.jpg")):
        with Image.open(p) as im:
            if min(im.size) >= min_side:
                return p
    raise FileNotFoundError(cls)


def fetch_realwaste_sample(cls_dir: str, filename: str) -> Path:
    if RW_DIR:
        return Path(RW_DIR) / cls_dir / filename
    RW_CACHE.mkdir(parents=True, exist_ok=True)
    dst = RW_CACHE / filename
    if dst.exists() and dst.stat().st_size > 1000:
        return dst
    url = (
        "https://raw.githubusercontent.com/sam-single/realwaste/main/RealWaste/"
        f"{urllib.parse.quote(cls_dir)}/{urllib.parse.quote(filename)}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "NongTaWiset-DatasetFig/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        dst.write_bytes(resp.read())
    return dst


def load_square_crop(path: Path, size: int = 320) -> Image.Image:
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        w, h = im.size
        side = min(w, h)
        left = (w - side) // 2
        top = (h - side) // 2
        im = im.crop((left, top, left + side, top + side))
        return im.resize((size, size), Image.Resampling.LANCZOS)


def main():
    cols = ["Plastic", "Paper", "Metal", "General", "Organic / Glass*"]
    rows = [
        (
            "AlphaTrash (TH)\n(Enclosed box)",
            [
                (pick_local_image(AT_DIR / "test" / "plastic", 0), None),
                (pick_local_image(AT_DIR / "test" / "paper", 0), None),
                (pick_local_image(AT_DIR / "test" / "metal", 0), None),
                (pick_local_image(AT_DIR / "test" / "general", 0), "foil / foam"),
                (pick_local_image(AT_DIR / "test" / "organic", 0), "Organic"),
            ],
        ),
        (
            "TrashNet (US)\n(White studio)",
            [
                (pick_local_image(TN_DIR / "plastic", 0), None),
                (pick_local_image(TN_DIR / "paper", 0), None),
                (pick_local_image(TN_DIR / "metal", 0), None),
                (pick_local_image(TN_DIR / "trash", 0), "mixed trash"),
                (pick_local_image(TN_DIR / "glass", 0), "Glass* (no Organic)"),
            ],
        ),
        (
            "RealWaste (AU)\n(Sorting facility)",
            [
                (fetch_realwaste_sample("Plastic", "Plastic_1.jpg"), None),
                (fetch_realwaste_sample("Paper", "Paper_1.jpg"), None),
                (fetch_realwaste_sample("Metal", "Metal_1.jpg"), None),
                (fetch_realwaste_sample("Textile Trash", "Textile Trash_1.jpg"), "textile / misc"),
                (fetch_realwaste_sample("Food Organics", "Food Organics_1.jpg"), "Organic (Food)"),
            ],
        ),
        (
            "TACO crops\n(Outdoor litter)",
            [
                (pick_taco("plastic"), None),
                (pick_taco("paper"), None),
                (pick_taco("metal"), None),
                (pick_taco("general"), "foam piece"),
                (pick_taco("glass"), "Glass* (no Organic)"),
            ],
        ),
    ]

    fig, axes = plt.subplots(
        len(rows),
        5,
        figsize=(11.0, 2.07 * len(rows)),
        gridspec_kw={"wspace": 0.08, "hspace": 0.14},
    )
    fig.patch.set_facecolor("white")

    for c_idx, col_title in enumerate(cols):
        axes[0, c_idx].set_title(col_title, fontsize=11, fontweight="bold", pad=9, color="#111827")

    for r_idx, (row_label, items) in enumerate(rows):
        title_line, sub_line = row_label.split("\n", 1)
        axes[r_idx, 0].text(
            -0.12,
            0.55,
            title_line,
            transform=axes[r_idx, 0].transAxes,
            ha="right",
            va="center",
            fontsize=10.5,
            fontweight="bold",
            color="#111827",
        )
        axes[r_idx, 0].text(
            -0.12,
            0.39,
            sub_line,
            transform=axes[r_idx, 0].transAxes,
            ha="right",
            va="center",
            fontsize=8.8,
            color="#4b5563",
        )
        for c_idx, (img_path, badge) in enumerate(items):
            ax = axes[r_idx, c_idx]
            ax.imshow(load_square_crop(img_path))
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_edgecolor("#cbd5e1")
                spine.set_linewidth(0.9)
            if badge:
                ax.text(
                    0.5,
                    0.04,
                    badge,
                    transform=ax.transAxes,
                    ha="center",
                    va="bottom",
                    fontsize=8.0,
                    fontweight="bold",
                    color="#ffffff",
                    bbox={
                        "boxstyle": "round,pad=0.22",
                        "facecolor": "#0f172a",
                        "alpha": 0.78,
                        "edgecolor": "none",
                    },
                )

    fig.subplots_adjust(left=0.165, right=0.985, top=0.92, bottom=0.03)
    OUT_JPG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_JPG, dpi=300, format="jpg", pil_kwargs={"quality": 95})
    plt.close(fig)
    print(f"Saved: {OUT_JPG} ({OUT_JPG.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
