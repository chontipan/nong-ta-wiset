"""Crop single items out of TACO (tacodataset.org, Proenca & Simoes 2020) and map them to the paper's classes.

Each annotation's bounding box is expanded by 10% on every side, made square around its centre
(clipped to the photo), and saved as one JPEG. Boxes whose shorter side is under MIN_SIDE pixels are
skipped, as are categories with no clear bin (listed in EXCLUDED). The source photo id is kept as the
group id so that crops from one photo never fall on both sides of a split.

Usage: python prepare_taco_crops.py <TACO data dir with annotations.json> <output dir>
Writes <output dir>/<class>/<photo>_<ann>.jpg and <output dir>/taco_crops.csv.
"""
import csv, json, sys
from pathlib import Path
from PIL import Image, ImageOps

MIN_SIDE = 40
MAP = {
    "plastic": ["Clear plastic bottle", "Other plastic bottle", "Plastic bottle cap", "Disposable plastic cup",
                "Other plastic cup", "Plastic lid", "Disposable food container", "Other plastic container",
                "Tupperware", "Spread tub"],
    "metal": ["Drink can", "Food Can", "Metal bottle cap", "Metal lid", "Pop tab", "Scrap metal"],
    "paper": ["Normal paper", "Magazine paper", "Wrapping paper", "Paper bag", "Corrugated carton", "Other carton",
              "Egg carton", "Meal carton", "Pizza box", "Toilet tube"],
    "glass": ["Glass bottle", "Glass jar", "Glass cup", "Broken glass"],
    "general": ["Plastic film", "Other plastic wrapper", "Crisp packet", "Garbage bag", "Single-use carrier bag",
                "Polypropylene bag", "Six pack rings", "Styrofoam piece", "Foam food container", "Foam cup",
                "Cigarette", "Tissues", "Rope & strings", "Shoe", "Plastic glooves", "Plastic straw", "Plastic utensils"],
}
EXCLUDED = ["Unlabeled litter", "Other plastic", "Aluminium foil", "Drink carton", "Paper cup", "Paper straw",
            "Food waste", "Battery", "Aerosol", "Squeezable tube", "Aluminium blister pack", "Carded blister pack",
            "Plastified paper bag"]


def main(src, out):
    src, out = Path(src), Path(out)
    d = json.loads((src / "annotations.json").read_text())
    cat = {c["id"]: c["name"] for c in d["categories"]}
    name2cls = {n: c for c, ns in MAP.items() for n in ns}
    assert set(name2cls) | set(EXCLUDED) == set(cat.values()), set(cat.values()) - set(name2cls) - set(EXCLUDED)
    imgs = {i["id"]: i for i in d["images"]}
    rows, skipped_small, skipped_cat = [], 0, 0
    cache = {}
    for a in sorted(d["annotations"], key=lambda a: (a["image_id"], a["id"])):
        cls = name2cls.get(cat[a["category_id"]])
        if cls is None:
            skipped_cat += 1; continue
        x, y, w, h = a["bbox"]
        if min(w, h) < MIN_SIDE:
            skipped_small += 1; continue
        info = imgs[a["image_id"]]
        if a["image_id"] not in cache:
            cache.clear(); cache[a["image_id"]] = ImageOps.exif_transpose(Image.open(src / info["file_name"])).convert("RGB")
        im = cache[a["image_id"]]
        W, H = im.size
        s = max(w, h) * 1.2; cx, cy = x + w / 2, y + h / 2
        box = (max(0, int(cx - s / 2)), max(0, int(cy - s / 2)), min(W, int(cx + s / 2)), min(H, int(cy + s / 2)))
        (out / cls).mkdir(parents=True, exist_ok=True)
        f = out / cls / f"{a['image_id']:05d}_{a['id']:05d}.jpg"
        im.crop(box).save(f, quality=92)
        rows.append(dict(file=str(f.relative_to(out)), cls=cls, category=cat[a["category_id"]], photo=a["image_id"]))
    with open(out / "taco_crops.csv", "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
    from collections import Counter
    print(f"crops={len(rows)} skipped_small={skipped_small} skipped_unmapped={skipped_cat}")
    print(dict(Counter(r["cls"] for r in rows)), "photos:", len({r["photo"] for r in rows}))


if __name__ == "__main__":
    main(*sys.argv[1:3])
