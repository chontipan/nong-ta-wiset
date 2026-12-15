"""Rebuild the CLIP rows of Tables 3 and 4 (and Table 5) from raw images, with the deployed INT8 CLIP encoder.

Datasets (set the paths below with environment variables):
  ALPHATRASH_DIR  github.com/Patipol-BKK/alphatrash-dataset  -> trash_dataset/{train,val,test}/<class>/  (5,691 images)
  TRASHNET_DIR    TrashNet dataset-resized/<class>/                                                  (2,527 images)
  REALWASTE_DIR   github.com/sam-single/realwaste -> RealWaste/<class>/                              (4,752 images)
  CLIP_ONNX       Xenova/clip-vit-base-patch32 onnx/vision_model_quantized.onnx
  TEXT_META       models/clip-text-embeddings.json (deployed zero-shot prompts)
  CACHE_DIR       where image embeddings are cached (default: ./emb_cache)

Output: a plain-text report on stdout and results JSON in CACHE_DIR/tables_3_4_results.json.
Logistic regression C = 10 on L2-normalised 512-d embeddings; seeds 0-4; 2,000 bootstrap resamples.
MobileNetV2 rows are not produced here (needs the Keras ImageNet weights).
"""

import json
import os
import re
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image
from scipy.stats import binomtest, ttest_rel
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold

AT_DIR = Path(os.environ["ALPHATRASH_DIR"])
TN_DIR = Path(os.environ["TRASHNET_DIR"])
RW_DIR = Path(os.environ["REALWASTE_DIR"])
CLIP_ONNX = Path(os.environ["CLIP_ONNX"])
TEXT_META = Path(os.environ["TEXT_META"])
CACHE = Path(os.environ.get("CACHE_DIR", "emb_cache")); CACHE.mkdir(parents=True, exist_ok=True)

C5 = ["plastic", "metal", "paper", "organic", "general"]           # shared classes
RECYCLABLE = {"plastic", "metal", "paper", "glass"}
TN_MAP = {"plastic": "plastic", "metal": "metal", "paper": "paper", "cardboard": "paper", "glass": "glass", "trash": "general"}
RW_MAP = {"Plastic": "plastic", "Metal": "metal", "Paper": "paper", "Cardboard": "paper", "Glass": "glass",
          "Food Organics": "organic", "Vegetation": "organic", "Textile Trash": "general", "Miscellaneous Trash": "general"}
SEEDS = [0, 1, 2, 3, 4]
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], np.float32).reshape(1, 3, 1, 1)
STD = np.array([0.26862954, 0.26130258, 0.27577711], np.float32).reshape(1, 3, 1, 1)
EXTS = {".jpg", ".jpeg", ".png"}
COPY_RE = re.compile(r"\s*-\s*Copy(\s*\(\d+\))?$", re.I)


def nkey(name):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def embed(paths, tag):
    f = CACHE / f"{tag}.npz"
    if f.exists():
        d = np.load(f, allow_pickle=True)
        if list(d["paths"]) == [str(p) for p in paths]:
            return d["emb"]
    sess = ort.InferenceSession(str(CLIP_ONNX), providers=["CPUExecutionProvider"])
    out = []
    for i in range(0, len(paths), 32):
        x = np.stack([np.transpose(np.asarray(Image.open(p).convert("RGB").resize((224, 224), Image.BICUBIC), np.float32) / 255.0, (2, 0, 1))
                      for p in paths[i:i + 32]])
        e = sess.run(["image_embeds"], {"pixel_values": (x - MEAN) / STD})[0]
        out.append(e / (np.linalg.norm(e, axis=1, keepdims=True) + 1e-12))
    emb = np.vstack(out)
    np.savez(f, emb=emb, paths=np.array([str(p) for p in paths]))
    return emb


# ---------------- data ----------------
def load_alphatrash():
    rows = []
    for split in ["train", "val", "test"]:
        for c in C5:
            for p in (AT_DIR / split / c).iterdir():
                if p.suffix.lower() in EXTS:
                    rows.append((p, c, split, bool(COPY_RE.search(p.stem))))
    rows.sort(key=lambda r: (r[1], nkey(COPY_RE.sub("", r[0].stem)), r[3]))   # time order per class, copy right after source
    return rows


def load_flat(root, mapping):
    rows = []
    for sub, c in mapping.items():
        d = root / sub
        files = sorted((p for p in d.iterdir() if p.suffix.lower() in EXTS), key=lambda p: nkey(p.name))
        rows += [(p, c) for p in files]
    return rows


def adjacent_groups(emb, cls, keys, tau, force_same=None):
    g = np.zeros(len(emb), np.int64); cur = 0
    for i in range(1, len(emb)):
        same = cls[i] == cls[i - 1] and (float(emb[i] @ emb[i - 1]) >= tau or (force_same is not None and force_same[i]))
        if not same:
            cur += 1
        g[i] = cur
    return g


# ---------------- metrics ----------------
def bacc(y, p, classes):
    """Balanced accuracy over the true classes present; a prediction outside them counts as wrong."""
    return balanced_accuracy_score(y, p) * 100 if set(np.unique(p)) <= set(np.unique(y)) else \
        float(np.mean([np.mean(p[y == c] == c) for c in np.unique(y)]) * 100)


def boot_ci(y, p, groups=None, n=2000, seed=0):
    rng = np.random.default_rng(seed); vals = []
    if groups is None:
        for _ in range(n):
            i = rng.integers(0, len(y), len(y)); vals.append(bacc(y[i], p[i], None))
    else:
        ug = np.unique(groups); idx = {g: np.where(groups == g)[0] for g in ug}
        for _ in range(n):
            i = np.concatenate([idx[g] for g in rng.choice(ug, len(ug))]); vals.append(bacc(y[i], p[i], None))
    return np.percentile(vals, [2.5, 97.5])


def to_bin(labels):
    return np.array([0 if l in RECYCLABLE else 1 for l in labels])


def mcnemar(y, a, b):
    n10 = int(np.sum((a == y) & (b != y))); n01 = int(np.sum((a != y) & (b == y)))
    return 1.0 if n10 + n01 == 0 else binomtest(min(n10, n01), n10 + n01, 0.5).pvalue


def lr(x, y, seed=0, w=None):
    return LogisticRegression(C=10.0, max_iter=3000, random_state=seed).fit(x, y, sample_weight=w)


def fmt(v, ci=None):
    return f"{v:.1f}" + (f" [{ci[0]:.1f}–{ci[1]:.1f}]" if ci is not None else "")


def main():
    R = {}
    rep = []
    P = lambda *a: (print(*a, flush=True), rep.append(" ".join(str(x) for x in a)))

    at = load_alphatrash()
    at_p = [r[0] for r in at]; at_y = np.array([r[1] for r in at]); at_split = np.array([r[2] for r in at])
    at_copy = np.array([r[3] for r in at])
    at_e = embed(at_p, "alphatrash")
    tn = load_flat(TN_DIR, TN_MAP); tn_p = [r[0] for r in tn]; tn_y = np.array([r[1] for r in tn]); tn_e = embed(tn_p, "trashnet")
    rw = load_flat(RW_DIR, RW_MAP); rw_p = [r[0] for r in rw]; rw_y = np.array([r[1] for r in rw]); rw_e = embed(rw_p, "realwaste")
    P(f"AlphaTrash n={len(at_y)} (copies={at_copy.sum()}, test={np.sum(at_split=='test')}); TrashNet n={len(tn_y)}; RealWaste n={len(rw_y)}")

    # ---- duplicate audit ----
    tr = (at_split != "test") & ~at_copy; te = (at_split == "test") & ~at_copy
    mx = (at_e[te] @ at_e[tr].T).max(axis=1)
    P(f"Original test images (no copies) with cosine >= 0.90 to a train/val image: {np.mean(mx >= 0.90)*100:.1f}% ({np.sum(mx>=0.90)}/{te.sum()})")
    R["dup_test_ge090_pct"] = float(np.mean(mx >= 0.90) * 100)

    # ---- Table 3: AlphaTrash random vs object-disjoint ----
    yi = np.array([C5.index(c) for c in at_y])
    oof = np.zeros(len(yi), np.int64)
    for f, (a, b) in enumerate(StratifiedKFold(5, shuffle=True, random_state=0).split(at_e, yi)):
        oof[b] = lr(at_e[a], yi[a]).predict(at_e[b])
    rand = bacc(yi, oof, None); R["at_random"] = rand
    P(f"\nTable 3 | CLIP+LR AlphaTrash random 5-fold: {rand:.1f}")
    for tau in (0.85, 0.90):
        g = adjacent_groups(at_e, yi, None, tau, force_same=at_copy)
        oofg = np.zeros(len(yi), np.int64)
        for a, b in StratifiedGroupKFold(5, shuffle=True, random_state=0).split(at_e, yi, g):
            oofg[b] = lr(at_e[a], yi[a]).predict(at_e[b])
        v = bacc(yi, oofg, None); ci = boot_ci(yi, oofg, g)
        binacc = np.mean(to_bin([C5[i] for i in oofg]) == to_bin(at_y)) * 100
        sizes = np.bincount(g)
        P(f"Table 3 | CLIP+LR AlphaTrash object-disjoint tau={tau}: clusters={len(sizes)} (median {np.median(sizes):.0f}, mean {sizes.mean():.1f}, max {sizes.max()}) "
          f"-> {fmt(v, ci)} (bin {binacc:.1f}); drop {rand - v:.1f} pts")
        R[f"at_grouped_{tau}"] = dict(bacc=v, ci=list(ci), bin=binacc, clusters=int(len(sizes)), median=float(np.median(sizes)), mean=float(sizes.mean()), max=int(sizes.max()))
        if tau == 0.85:
            g85 = g

    # ---- Table 3: cross-dataset (train on all AlphaTrash) ----
    clf_at = lr(at_e, yi)
    meta = json.loads(TEXT_META.read_text(encoding="utf-8"))
    zs_cls = ["plastic", "metal", "paper", "glass", "organic", "general"]
    T = np.stack([np.array(next(c for c in meta["classes"] if c["id"] == k)["embedding"], np.float32) for k in zs_cls])
    T /= np.linalg.norm(T, axis=1, keepdims=True)

    def evaluate(name, e, y_all):
        shared = y_all != "glass"
        y = np.array([C5.index(c) for c in y_all[shared]])
        p_at = clf_at.predict(e[shared])
        p_zs_full = np.array(zs_cls)[np.argmax(e @ T.T, axis=1)]
        p_zs = np.array([C5.index(c) if c in C5 else -1 for c in p_zs_full[shared]])
        b_true = to_bin(y_all)
        out = {}
        for tag, p, pbin in [("CLIP+LR (AlphaTrash)", p_at, to_bin([C5[i] for i in clf_at.predict(e)])),
                             ("Zero-shot CLIP", p_zs, to_bin(p_zs_full))]:
            v = bacc(y, p, None); ci = boot_ci(y, p); bacc_bin = np.mean(pbin == b_true) * 100
            P(f"Table 3 | {name} {tag}: {fmt(v, ci)} (bin {bacc_bin:.1f}, n={len(y)} shared / {len(y_all)} for bin)")
            out[tag] = dict(bacc=v, ci=list(ci), bin=bacc_bin)
        return out, p_at, p_zs, y

    P("")
    zs_at = np.array([C5.index(c) if c in C5 else -1 for c in np.array(zs_cls)[np.argmax(at_e @ T.T, axis=1)]])
    v = bacc(yi, zs_at, None); ci = boot_ci(yi, zs_at, g85)
    zb = np.mean(to_bin(np.array(zs_cls)[np.argmax(at_e @ T.T, axis=1)]) == to_bin(at_y)) * 100
    P(f"Table 3 | AlphaTrash Zero-shot CLIP (all 5,691): {fmt(v, ci)} (bin {zb:.1f})")
    R["at_zeroshot"] = dict(bacc=v, ci=list(ci), bin=zb)
    tmask = at_split == "test"
    v849 = np.mean(zs_at[tmask] == yi[tmask]) * 100
    P(f"Table 3 | AlphaTrash Zero-shot CLIP top-1 on the 849-image test split: {v849:.1f}")
    R["at_zeroshot_test849_top1"] = v849
    lp = lr(at_e[~tmask], yi[~tmask]).predict(at_e[tmask])
    R["at_lp_test849_top1"] = float(np.mean(lp == yi[tmask]) * 100)
    P(f"Table 6 | AlphaTrash linear probe (train+val -> 849 test) top-1: {R['at_lp_test849_top1']:.1f}")
    for nm, e_all, y_all in [("AlphaTrash", at_e, at_y), ("TrashNet", tn_e, tn_y), ("RealWaste", rw_e, rw_y)]:
        m = y_all != "glass"; sh = [c for c in C5 if c in set(y_all[m])]
        Ts = np.stack([T[zs_cls.index(c)] for c in sh]); pz = np.array(sh)[np.argmax(e_all[m] @ Ts.T, axis=1)]
        v = float(np.mean([np.mean(pz[y_all[m] == c] == c) for c in sh]) * 100)
        P(f"Zero-shot restricted to the shared classes only | {nm}: {v:.1f}")
        R[f"zs_shared_only_{nm}"] = v
    R["trashnet"], tn_pat, tn_pzs, tn_yi = evaluate("TrashNet", tn_e, tn_y)
    R["realwaste"], rw_pat, rw_pzs, rw_yi = evaluate("RealWaste", rw_e, rw_y)
    for name, y, a, b in [("TrashNet", tn_yi, tn_pzs, tn_pat), ("RealWaste", rw_yi, rw_pzs, rw_pat)]:
        P(f"Table 3 | {name} zero-shot vs AlphaTrash-trained CLIP McNemar p = {mcnemar(y, a, b):.2e}")

    # ---- Table 4 / Table 5: few-shot on-site vs AlphaTrash mixing ----
    P("")
    R["fewshot"] = {}
    for name, e_all, y_all in [("TrashNet", tn_e, tn_y), ("RealWaste", rw_e, rw_y)]:
        shared = y_all != "glass"
        e = e_all[shared]; ylab = y_all[shared]
        classes = [c for c in C5 if c in set(ylab)]
        y = np.array([classes.index(c) for c in ylab])
        paths = [p for p, s in zip(tn_p if name == "TrashNet" else rw_p, shared) if s]
        g = adjacent_groups(e, y, None, 0.85)
        at_lab = yi  # 5 AlphaTrash classes, organic kept (original Table 4 definition)
        at_lab_t = np.array([classes.index(C5[i]) if C5[i] in classes else len(classes) for i in at_lab])
        for k in (10, 50):
            res = {m: [] for m in ["img_on", "img_mix", "grp_on", "grp_mix"]}; bins = []
            ps = {"img": [], "grp": []}
            for seed in SEEDS:
                rng = np.random.default_rng(seed)
                for mode in ("img", "grp"):
                    if mode == "img":
                        tr_i = np.concatenate([rng.permutation(np.where(y == c)[0])[:k] for c in range(len(classes))])
                        te_i = np.setdiff1d(np.arange(len(y)), tr_i)
                    else:
                        tr_i, used = [], set()
                        for c in range(len(classes)):
                            for gg in rng.permutation(np.unique(g[y == c]))[:k]:
                                tr_i.append(int(rng.choice(np.where(g == gg)[0]))); used.add(int(gg))
                        tr_i = np.array(tr_i); te_i = np.array([i for i in range(len(y)) if int(g[i]) not in used])
                    p_on = lr(e[tr_i], y[tr_i], seed).predict(e[te_i])
                    if mode == "img":
                        bins.append(np.mean(to_bin([classes[i] for i in p_on]) == to_bin([classes[i] for i in y[te_i]])) * 100)
                    xm = np.vstack([at_e, e[tr_i]]); ym = np.concatenate([at_lab_t, y[tr_i]])
                    wm = np.concatenate([np.ones(len(at_e)), np.full(len(tr_i), 10.0)])
                    p_mx = lr(xm, ym, seed, wm).predict(e[te_i])
                    res[f"{mode}_on"].append(bacc(y[te_i], p_on, None)); res[f"{mode}_mix"].append(bacc(y[te_i], p_mx, None))
                    ps[mode].append(mcnemar(y[te_i], p_on, p_mx))
            line = {m: (float(np.mean(v)), float(np.std(v, ddof=1))) for m, v in res.items()}
            t_img = ttest_rel(res["img_on"], res["img_mix"]).pvalue; t_grp = ttest_rel(res["grp_on"], res["grp_mix"]).pvalue
            P(f"Table 4/5 | {name} k={k}: image-level on-site {line['img_on'][0]:.1f} ± {line['img_on'][1]:.1f} | +AlphaTrash(5,691) 10x {line['img_mix'][0]:.1f} ± {line['img_mix'][1]:.1f}"
              f" | per-seed McNemar p {', '.join(f'{p:.1e}' for p in ps['img'])} | paired t p={t_img:.3g}")
            P(f"          object-grouped on-site {line['grp_on'][0]:.1f} ± {line['grp_on'][1]:.1f} | +AlphaTrash(5,691) 10x {line['grp_mix'][0]:.1f} ± {line['grp_mix'][1]:.1f}"
              f" | per-seed McNemar p {', '.join(f'{p:.1e}' for p in ps['grp'])} | paired t p={t_grp:.3g}")
            P(f"          image-level on-site bin accuracy {np.mean(bins):.1f} ± {np.std(bins, ddof=1):.1f}")
            R["fewshot"][f"{name}_k{k}"] = dict(bin=(float(np.mean(bins)), float(np.std(bins, ddof=1))), mean_sd=line, mcnemar=ps, t_img=t_img, t_grp=t_grp, clusters=int(len(np.unique(g))))

    (CACHE / "tables_3_4_results.json").write_text(json.dumps(R, indent=1, default=float))
    (CACHE / "tables_3_4_report.txt").write_text("\n".join(rep), encoding="utf-8")


if __name__ == "__main__":
    main()
