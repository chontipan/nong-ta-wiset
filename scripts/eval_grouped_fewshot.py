"""Reviewer-requested checks for the Engineering Access revision (Nong Ta Wiset).

1. Object-grouped few-shot on TrashNet and RealWaste (INT8 CLIP, C = 10).
   Target images are clustered with the same adjacent-frame rule used for
   AlphaTrash (cosine >= TAU on L2-normalised CLIP embeddings, files in natural
   filename order). For each seed and class, k distinct clusters are drawn and
   one image per cluster is used for training; EVERY image of those clusters is
   removed from the test set. The old image-level split is run on the same
   seeds for comparison.
2. Source mixing (all AlphaTrash, 10x local weight) under the grouped split,
   with per-seed exact McNemar p-values (no pooling across seeds) and a paired
   t-test over the five seed means.
3. Optional hazardous recall: put held-out hazardous photos (batteries, spray
   cans, bulbs, e-waste) in HAZARD_DIR; reports how many the production 8-class
   CLIP and Waste3Bin-v2 (raw and gated) flag as hazardous.

Usage (Windows, from the repo root):
    set WASTE_SCRATCH_DIR=<folder holding waste-train\\raw and clip_cache>
    set WASTE_REALWASTE_DIR=<folder holding the RealWaste class folders>
    set HAZARD_DIR=<optional folder of hazardous photos>
    python scripts\\eval_grouped_fewshot.py > docs\\grouped_fewshot_results.txt
"""

import os
import re
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from scipy.stats import ttest_rel
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_ablations_and_production as base  # noqa: E402

TAU = float(os.environ.get("GROUP_TAU", "0.85"))
SEEDS = [0, 1, 2, 3, 4]
KS = [10, 50]
CACHE = base.SCRATCH_DIR / "grouped_fewshot_cache.npz"

RW_MAP = {
    "Plastic": "plastic", "Metal": "metal", "Paper": "paper", "Cardboard": "paper",
    "Food Organics": "organic", "Vegetation": "organic",
    "Textile Trash": "general", "Miscellaneous Trash": "general",
}  # Glass excluded from the 5 shared classes
RW5 = ["plastic", "metal", "paper", "organic", "general"]
AT5 = ["plastic", "metal", "paper", "organic", "general"]


def natural_key(p):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", Path(p).name)]


def realwaste_dir():
    cands = [os.environ.get("WASTE_REALWASTE_DIR", ""),
             str(base.RAW_DIR / "realwaste" / "RealWaste"), str(base.RAW_DIR / "realwaste"),
             str(base.RAW_DIR / "RealWaste")]
    for c in cands:
        if c and Path(c).is_dir() and any((Path(c) / k).is_dir() for k in RW_MAP):
            return Path(c)
    raise SystemExit("RealWaste not found: set WASTE_REALWASTE_DIR to the folder with the class folders")


def collect(root, mapping, classes):
    paths, labels = [], []
    for sub, cls in mapping.items():
        d = Path(root) / sub
        if not d.is_dir():
            continue
        files = sorted((f for f in d.iterdir() if f.suffix.lower() in base.IMAGE_EXTS), key=natural_key)
        paths += files
        labels += [classes.index(cls)] * len(files)
    return paths, np.array(labels, dtype=np.int64)


def adjacent_groups(emb, labels, paths, tau):
    """Cluster id per image: consecutive files of the same class/folder with cosine >= tau."""
    gid = np.zeros(len(emb), dtype=np.int64)
    g = 0
    for i in range(1, len(emb)):
        same_folder = Path(paths[i]).parent == Path(paths[i - 1]).parent and labels[i] == labels[i - 1]
        if not (same_folder and float(emb[i] @ emb[i - 1]) >= tau):
            g += 1
        gid[i] = g
    return gid


def split_image(labels, n_cls, k, seed):
    return base.split_few_shot(labels, n_cls, k, seed)


def split_grouped(labels, groups, n_cls, k, seed):
    rng = np.random.default_rng(seed)
    tr, used = [], set()
    for c in range(n_cls):
        cg = np.unique(groups[labels == c])
        chosen = rng.permutation(cg)[:k]
        for g in chosen:
            members = np.where(groups == g)[0]
            tr.append(int(rng.choice(members)))
            used.add(int(g))
    te = np.array([i for i in range(len(labels)) if int(groups[i]) not in used])
    return np.array(tr), te


def fit_pred(x_tr, y_tr, x_te, seed, w=None):
    clf = LogisticRegression(C=10.0, max_iter=2000, random_state=seed)
    clf.fit(x_tr, y_tr, sample_weight=w)
    return clf.predict(x_te)


def run_target(name, emb, labels, groups, n_cls, at_emb, at_lab_mapped, at_keep):
    print(f"\n=== {name}: n={len(labels)}, clusters={len(np.unique(groups))} (tau={TAU}) ===")
    for k in KS:
        img_acc, grp_acc, mix_acc, ps = [], [], [], []
        for seed in SEEDS:
            tr, te = split_image(labels, n_cls, k, seed)
            img_acc.append(balanced_accuracy_score(labels[te], fit_pred(emb[tr], labels[tr], emb[te], seed)) * 100)

            tr, te = split_grouped(labels, groups, n_cls, k, seed)
            y_te = labels[te]
            p_on = fit_pred(emb[tr], labels[tr], emb[te], seed)
            x_m = np.vstack([at_emb[at_keep], emb[tr]])
            y_m = np.concatenate([at_lab_mapped[at_keep], labels[tr]])
            w_m = np.concatenate([np.ones(int(at_keep.sum())), np.full(len(tr), 10.0)])
            p_mix = fit_pred(x_m, y_m, emb[te], seed, w_m)
            grp_acc.append(balanced_accuracy_score(y_te, p_on) * 100)
            mix_acc.append(balanced_accuracy_score(y_te, p_mix) * 100)
            ps.append(base.mcnemar_exact_p(y_te, p_on, p_mix)[0])
        t = ttest_rel(grp_acc, mix_acc)
        print(f"  k={k}: image-level {np.mean(img_acc):.1f} ± {np.std(img_acc, ddof=1):.1f} | "
              f"object-grouped {np.mean(grp_acc):.1f} ± {np.std(grp_acc, ddof=1):.1f} | "
              f"grouped + AlphaTrash 10x {np.mean(mix_acc):.1f} ± {np.std(mix_acc, ddof=1):.1f}")
        print(f"         per-seed McNemar p (on-site vs mix): {', '.join(f'{p:.2e}' for p in ps)} "
              f"(median {np.median(ps):.2e}); paired t over seeds p={t.pvalue:.3g}")


def hazard_recall():
    hz = os.environ.get("HAZARD_DIR")
    if not hz or not Path(hz).is_dir():
        print("\n(HAZARD_DIR not set: hazardous recall skipped)")
        return
    paths = sorted(f for f in Path(hz).rglob("*") if f.suffix.lower() in base.IMAGE_EXTS)
    sess = ort.InferenceSession(str(base.CLIP_ONNX), providers=["CPUExecutionProvider"])
    emb = base.extract_clip_embeddings(sess, paths)
    import json
    meta = json.loads(base.TEXT_META.read_text(encoding="utf-8"))
    txt = np.stack([np.array(c["embedding"], dtype=np.float32) for c in meta["classes"]])
    txt /= np.linalg.norm(txt, axis=1, keepdims=True)
    haz_idx = [i for i, c in enumerate(meta["classes"]) if c["bin"] == "hazardous"]
    pred = np.argmax(emb @ txt.T, axis=1)
    clip_hit = np.isin(pred, haz_idx)
    w3 = ort.InferenceSession(str(base.WASTE3BIN_ONNX), providers=["CPUExecutionProvider"])
    raw, gated = [], []
    for p in paths:
        logits = w3.run(["logits"], {"image": base.load_batch([p], base.IMAGENET_MEAN, base.IMAGENET_STD)})[0][0]
        pr = np.exp(logits - logits.max()); pr /= pr.sum()
        o = np.argsort(-pr)
        raw.append(o[0] == 2)
        gated.append(o[0] == 2 and pr[o[0]] >= 0.88 and pr[o[0]] - pr[o[1]] >= 0.45)
    n = len(paths)
    print(f"\n=== Hazardous recall (n={n}, {hz}) ===")
    print(f"  8-class INT8 CLIP: {clip_hit.sum()}/{n} = {clip_hit.mean()*100:.1f}%")
    print(f"  Waste3Bin-v2 raw: {sum(raw)}/{n} = {np.mean(raw)*100:.1f}% | gated (0.88/0.45): {sum(gated)}/{n} = {np.mean(gated)*100:.1f}%")


def main():
    _, at_paths, at_labels = base.collect_alphatrash()
    tn5_classes, tn_paths, tn5_labels = base.collect_trashnet()
    at_emb, tn_emb = base.get_or_extract_clip_embeddings(at_paths, tn_paths)

    if os.environ.get("SKIP_REALWASTE"):
        rw_paths = None
    else:
        rw_paths, rw_labels = collect(realwaste_dir(), RW_MAP, RW5)
    if rw_paths is None:
        rw_emb = None
    elif CACHE.exists() and len(np.load(CACHE)["rw_emb"]) == len(rw_paths):
        rw_emb = np.load(CACHE)["rw_emb"]
    else:
        sess = ort.InferenceSession(str(base.CLIP_ONNX), providers=["CPUExecutionProvider"])
        rw_emb = base.extract_clip_embeddings(sess, rw_paths)
        np.savez(CACHE, rw_emb=rw_emb)

    # TrashNet: 4 shared non-glass classes, natural filename order for clustering
    tn4 = ["plastic", "metal", "paper", "general"]
    keep = np.array([tn5_classes[y] in tn4 for y in tn5_labels])
    tn_p = [p for p, k in zip(tn_paths, keep) if k]
    tn_l = np.array([tn4.index(tn5_classes[y]) for y in tn5_labels[keep]])
    tn_e = tn_emb[keep]
    order = sorted(range(len(tn_p)), key=lambda i: (str(Path(tn_p[i]).parent), natural_key(tn_p[i])))
    tn_p = [tn_p[i] for i in order]; tn_l = tn_l[order]; tn_e = tn_e[order]
    tn_g = adjacent_groups(tn_e, tn_l, tn_p, TAU)

    at_to_tn = np.array([tn4.index(AT5[y]) if AT5[y] in tn4 else -1 for y in at_labels])
    run_target("TrashNet (4 shared)", tn_e, tn_l, tn_g, 4, at_emb, at_to_tn, at_to_tn >= 0)

    if rw_emb is not None:
      rw_g = adjacent_groups(rw_emb, rw_labels, rw_paths, TAU)
      run_target("RealWaste (5 shared)", rw_emb, rw_labels, rw_g, 5, at_emb, at_labels,
                 np.ones(len(at_labels), dtype=bool))

    hazard_recall()


if __name__ == "__main__":
    main()
