"""TACO as a third unseen site; MobileCLIP-S0 and DINOv2 ViT-S/14 as extra encoders (companion to reproduce_tables_3_4.py).

Same environment variables as reproduce_tables_3_4.py and reproduce_mobilenetv2.py, plus:
  TACO_CROPS      output folder of prepare_taco_crops.py (<class>/<photo>_<ann>.jpg + taco_crops.csv)
  MCLIP_DIR       Xenova/mobileclip_s0 files: onnx/vision_model.onnx, onnx/text_model.onnx (FP32),
                  onnx/vision_model_quantized.onnx (INT8, only for the check below) and tokenizer.json, flat in one folder.
                  The INT8 vision export is not used: on TrashNet its embeddings have cosine ~0 with the FP32 ones and
                  zero-shot accuracy is at chance (the repo's transformers.js config also pins the vision model to fp32).
                  The text model needs input padded to 77 tokens with "!" (id 0).
  DINO_ONNX       onnx-community/dinov2-small onnx/model_quantized.onnx (INT8). Feature = [CLS ; mean of patch
                  tokens] (768-d), the linear-probe feature of the DINOv2 paper. Image-only pretraining: no zero-shot.
  CLIP_TEXT_DIR   Xenova/clip-vit-base-patch32 text_model_quantized.onnx + tokenizer.json (only used to check that
                  the prompt-ensemble recipe reproduces models/clip-text-embeddings.json)

What it runs (all seeds, folds, k and C exactly as in reproduce_tables_3_4.py):
  1. Zero-shot text classifiers for MobileCLIP-S0 from the deployed prompts and templates.
  2. AlphaTrash random vs object-disjoint 5-fold (MobileCLIP-S0 + LR; groups from the CLIP embeddings so the
     folds are the ones used for CLIP and MobileNetV2).
  3. Cross-site transfer to TrashNet, RealWaste and TACO: deployed app, MobileNetV2 + LR, CLIP + LR,
     MobileCLIP-S0 + LR (all trained on AlphaTrash) and zero-shot CLIP / MobileCLIP-S0.
  4. Few-shot k = 10/50 on each site: on-site only and AlphaTrash + on-site (10x), image-level and grouped
     (TrashNet/RealWaste: adjacent-frame clusters tau = 0.85 on CLIP embeddings; TACO: source photo).
  5. Row-normalised confusion matrices on TACO for the main models.
  6. Single-image CPU latency of both vision encoders on this host.
Output: CACHE_DIR/taco_mobileclip_report.txt and CACHE_DIR/taco_mobileclip_results.json.
"""

import csv
import json
import os
import platform
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image
from scipy.stats import ttest_rel
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold
from tokenizers import Tokenizer

import reproduce_tables_3_4 as R
import reproduce_mobilenetv2 as M

TACO = Path(os.environ["TACO_CROPS"])
MCLIP = Path(os.environ["MCLIP_DIR"])
CLIP_TEXT = os.environ.get("CLIP_TEXT_DIR")
DINO = Path(os.environ["DINO_ONNX"])
IMNET_MEAN = np.array([0.485, 0.456, 0.406], np.float32).reshape(3, 1, 1)
IMNET_STD = np.array([0.229, 0.224, 0.225], np.float32).reshape(3, 1, 1)
ZS = ["plastic", "metal", "paper", "glass", "organic", "general"]


# ---------------- encoders ----------------
def mclip_prep(p):
    """Xenova/mobileclip_s0 preprocessor_config: shortest edge 256 (bilinear), centre crop 256, x/255, no mean/std."""
    im = Image.open(p).convert("RGB"); w, h = im.size; s = 256 / min(w, h)
    im = im.resize((max(256, round(w * s)), max(256, round(h * s))), Image.BILINEAR); w, h = im.size
    l, t = (w - 256) // 2, (h - 256) // 2
    return np.transpose(np.asarray(im.crop((l, t, l + 256, t + 256)), np.float32) / 255.0, (2, 0, 1))


def mclip_embed(paths, tag):
    f = R.CACHE / f"mclip_{tag}.npz"
    if f.exists():
        d = np.load(f, allow_pickle=True)
        if list(d["paths"]) == [str(p) for p in paths]:
            return d["emb"]
    sess = ort.InferenceSession(str(MCLIP / "vision_model.onnx"), providers=["CPUExecutionProvider"])
    out = []
    for i in range(0, len(paths), 32):
        e = sess.run(["image_embeds"], {"pixel_values": np.stack([mclip_prep(p) for p in paths[i:i + 32]])})[0]
        out.append(e / (np.linalg.norm(e, axis=1, keepdims=True) + 1e-12))
    emb = np.vstack(out)
    np.savez(f, emb=emb, paths=np.array([str(p) for p in paths]))
    return emb


def dino_prep(p):
    """onnx-community/dinov2-small preprocessor_config: shortest edge 256 (bicubic), centre crop 224, ImageNet mean/std."""
    im = Image.open(p).convert("RGB"); w, h = im.size; s = 256 / min(w, h)
    im = im.resize((max(256, round(w * s)), max(256, round(h * s))), Image.BICUBIC); w, h = im.size
    l, t = (w - 224) // 2, (h - 224) // 2
    x = np.transpose(np.asarray(im.crop((l, t, l + 224, t + 224)), np.float32) / 255.0, (2, 0, 1))
    return (x - IMNET_MEAN) / IMNET_STD


def dino_embed(paths, tag):
    f = R.CACHE / f"dino_{tag}.npz"
    if f.exists():
        d = np.load(f, allow_pickle=True)
        if list(d["paths"]) == [str(p) for p in paths]:
            return d["emb"]
    sess = ort.InferenceSession(str(DINO), providers=["CPUExecutionProvider"])
    out = []
    for i in range(0, len(paths), 32):
        h = sess.run(["last_hidden_state"], {"pixel_values": np.stack([dino_prep(p) for p in paths[i:i + 32]])})[0]
        e = np.concatenate([h[:, 0], h[:, 1:].mean(1)], axis=1)
        out.append(e / (np.linalg.norm(e, axis=1, keepdims=True) + 1e-12))
    emb = np.vstack(out)
    np.savez(f, emb=emb, paths=np.array([str(p) for p in paths]))
    return emb


def text_classifier(model_dir, meta, ids, onnx_name="text_model_quantized.onnx", pad77=False):
    """Prompt ensemble: every prompt x template, L2-normalise each text embedding, average, L2-normalise."""
    tok = Tokenizer.from_file(str(Path(model_dir) / "tokenizer.json"))
    sess = ort.InferenceSession(str(Path(model_dir) / onnx_name), providers=["CPUExecutionProvider"])
    rows = []
    for k in ids:
        c = next(c for c in meta["classes"] if c["id"] == k); E = []
        for pr in c["prompts"]:
            for t in meta["templates"]:
                ids_ = tok.encode(t.format(pr)).ids
                if pad77:
                    ids_ = ids_ + [0] * (77 - len(ids_))
                e = sess.run(None, {"input_ids": np.array([ids_], np.int64)})[0][0]
                E.append(e / np.linalg.norm(e))
        v = np.mean(E, 0); rows.append(v / np.linalg.norm(v))
    return np.stack(rows)


def load_taco():
    with open(TACO / "taco_crops.csv", newline="") as fh:
        rows = list(csv.DictReader(fh))
    return [TACO / r["file"] for r in rows], np.array([r["cls"] for r in rows]), np.array([int(r["photo"]) for r in rows])


def latency(sess, x, n=200):
    name = sess.get_inputs()[0].name
    for _ in range(20):
        sess.run(None, {name: x})
    t = []
    for _ in range(n):
        t0 = time.perf_counter(); sess.run(None, {name: x}); t.append((time.perf_counter() - t0) * 1000)
    return float(np.median(t)), float(np.percentile(t, 95))


def main():
    rep, RES = [], {}
    P = lambda *a: (print(*a, flush=True), rep.append(" ".join(str(x) for x in a)))
    meta = json.loads(R.TEXT_META.read_text(encoding="utf-8"))

    # ---- data and features ----
    at = R.load_alphatrash(); at_p = [r[0] for r in at]; at_y = np.array([r[1] for r in at])
    at_split = np.array([r[2] for r in at]); at_copy = np.array([r[3] for r in at])
    tn = R.load_flat(R.TN_DIR, R.TN_MAP); tn_p = [r[0] for r in tn]; tn_y = np.array([r[1] for r in tn])
    rw = R.load_flat(R.RW_DIR, R.RW_MAP); rw_p = [r[0] for r in rw]; rw_y = np.array([r[1] for r in rw])
    tc_p, tc_y, tc_photo = load_taco()
    from collections import Counter
    P(f"TACO crops n={len(tc_y)} from {len(set(tc_photo))} photos: {dict(Counter(tc_y))}")

    feats = {"CLIP": {}, "MobileCLIP-S0": {}, "DINOv2-S": {}, "MobileNetV2": {}}
    trunk, head = M.load_tm()
    for tag, paths in [("alphatrash", at_p), ("trashnet", tn_p), ("realwaste", rw_p), ("taco", tc_p)]:
        feats["CLIP"][tag] = R.embed(paths, tag)
        feats["MobileCLIP-S0"][tag] = mclip_embed(paths, tag)
        feats["DINOv2-S"][tag] = dino_embed(paths, tag)
        feats["MobileNetV2"][tag] = M.features(trunk, paths, tag)
    raw_mnv2 = {k: v for k, v in feats["MobileNetV2"].items()}
    feats["MobileNetV2"] = {k: M.l2(v) for k, v in raw_mnv2.items()}
    yi = np.array([R.C5.index(c) for c in at_y])

    # ---- zero-shot text heads ----
    T = {"CLIP": np.stack([np.array(next(c for c in meta["classes"] if c["id"] == k)["embedding"], np.float32) for k in ZS])}
    T["CLIP"] /= np.linalg.norm(T["CLIP"], axis=1, keepdims=True)
    if CLIP_TEXT:
        chk = text_classifier(CLIP_TEXT, meta, ZS)
        P("Prompt-ensemble check vs models/clip-text-embeddings.json (cosine): " +
          ", ".join(f"{k} {float(a @ b):.4f}" for k, a, b in zip(ZS, chk, T["CLIP"])))
    T["MobileCLIP-S0"] = text_classifier(MCLIP, meta, ZS, "text_model.onnx", pad77=True)
    # INT8 vision export check on the TrashNet images (cosine with FP32, and zero-shot top-1 of both)
    q = ort.InferenceSession(str(MCLIP / "vision_model_quantized.onnx"), providers=["CPUExecutionProvider"])
    sub = tn_p[::10]; x = np.stack([mclip_prep(p) for p in sub]); eq = q.run(["image_embeds"], {"pixel_values": x})[0]
    eq /= np.linalg.norm(eq, axis=1, keepdims=True); ef = feats["MobileCLIP-S0"]["trashnet"][::10]
    yz = tn_y[::10]; top = lambda e: np.mean(np.array(ZS)[np.argmax(e @ T["MobileCLIP-S0"].T, 1)] == yz) * 100
    P(f"MobileCLIP-S0 INT8 vision export check on every 10th TrashNet image (n={len(sub)}): mean cosine to FP32 "
      f"{float(np.mean((eq * ef).sum(1))):.3f}; zero-shot top-1 INT8 {top(eq):.1f}% vs FP32 {top(ef):.1f}% (6 prompts incl. organic)")

    # ---- AlphaTrash: random vs object-disjoint (MobileCLIP-S0; CLIP rows are in reproduce_tables_3_4) ----
    P("\n=== AlphaTrash random vs object-disjoint 5-fold, LR C = 10 ===")
    e_clip = feats["CLIP"]["alphatrash"]
    for enc in ["MobileCLIP-S0", "DINOv2-S", "CLIP"]:
        e = feats[enc]["alphatrash"]; oof = np.zeros(len(yi), np.int64)
        for a, b in StratifiedKFold(5, shuffle=True, random_state=0).split(e, yi):
            oof[b] = R.lr(e[a], yi[a]).predict(e[b])
        rand = R.bacc(yi, oof, None); RES[f"at_random_{enc}"] = rand
        for tau in (0.85, 0.90):
            g = R.adjacent_groups(e_clip, yi, None, tau, force_same=at_copy)
            o = np.zeros(len(yi), np.int64)
            for a, b in StratifiedGroupKFold(5, shuffle=True, random_state=0).split(e, yi, g):
                o[b] = R.lr(e[a], yi[a]).predict(e[b])
            v = R.bacc(yi, o, None); ci = R.boot_ci(yi, o, g)
            binacc = np.mean(R.to_bin([R.C5[i] for i in o]) == R.to_bin(at_y)) * 100
            P(f"{enc} + LR | random {rand:.1f} | object-disjoint tau={tau}: {R.fmt(v, ci)} (bin {binacc:.1f}); drop {rand - v:.1f}")
            RES[f"at_grouped_{tau}_{enc}"] = dict(bacc=v, ci=list(ci), bin=binacc)
    for enc in ["CLIP", "MobileCLIP-S0"]:
        pz = np.array(ZS)[np.argmax(feats[enc]["alphatrash"] @ T[enc].T, axis=1)]
        p = np.array([R.C5.index(c) if c in R.C5 else -1 for c in pz]); v = R.bacc(yi, p, None)
        b = np.mean(R.to_bin(pz) == R.to_bin(at_y)) * 100
        P(f"Zero-shot {enc} on AlphaTrash (all 5,691): {v:.1f} (bin {b:.1f})"); RES[f"at_zeroshot_{enc}"] = dict(bacc=v, bin=b)

    # ---- cross-site transfer ----
    P("\n=== Cross-site transfer (trained on all AlphaTrash) | balanced accuracy over shared non-glass classes [95% CI] (bin accuracy over all images incl. glass) ===")
    clfs = {enc: R.lr(feats[enc]["alphatrash"], yi) for enc in feats}
    sites = [("TrashNet", "trashnet", tn_y), ("RealWaste", "realwaste", rw_y), ("TACO", "taco", tc_y)]
    cms = {}
    for name, tag, y_all in sites:
        sh = y_all != "glass"; classes = [c for c in R.C5 if c in set(y_all[sh])]
        y = np.array([R.C5.index(c) for c in y_all[sh]]); b_true = R.to_bin(y_all)
        # deployed app
        pred = np.array(M.TM_CLASSES)[M.head_predict(head, raw_mnv2[tag]).argmax(1)]
        p = np.array([R.C5.index(c) if c in R.C5 else -1 for c in pred[sh]]); v = R.bacc(y, p, None); ci = R.boot_ci(y, p)
        bp = np.array([-1 if c == "background" else (0 if c in R.RECYCLABLE else 1) for c in pred])
        P(f"{name} | Deployed app: {R.fmt(v, ci)} (bin {np.mean(bp == b_true)*100:.1f}; 'no waste' {np.mean(pred == 'background')*100:.1f}%)")
        RES[f"{name}_app"] = dict(bacc=v, ci=list(ci), bin=float(np.mean(bp == b_true) * 100), nowaste=float(np.mean(pred == "background") * 100))
        cms[(name, "Deployed app")] = (y_all[sh], pred[sh])
        for enc in ["MobileNetV2", "CLIP", "MobileCLIP-S0", "DINOv2-S"]:
            f = feats[enc][tag]
            p = clfs[enc].predict(f[sh]); v = R.bacc(y, p, None); ci = R.boot_ci(y, p)
            b = np.mean(R.to_bin([R.C5[i] for i in clfs[enc].predict(f)]) == b_true) * 100
            P(f"{name} | {enc} + LR: {R.fmt(v, ci)} (bin {b:.1f})"); RES[f"{name}_{enc}_lr"] = dict(bacc=v, ci=list(ci), bin=b)
            cms[(name, f"{enc} + LR (AlphaTrash)")] = (y_all[sh], np.array(R.C5)[p])
        for enc in ["CLIP", "MobileCLIP-S0"]:
            pz = np.array(ZS)[np.argmax(feats[enc][tag] @ T[enc].T, axis=1)]
            p = np.array([R.C5.index(c) if c in R.C5 else -1 for c in pz[sh]]); v = R.bacc(y, p, None); ci = R.boot_ci(y, p)
            b = np.mean(R.to_bin(pz) == b_true) * 100
            P(f"{name} | Zero-shot {enc}: {R.fmt(v, ci)} (bin {b:.1f})"); RES[f"{name}_{enc}_zs"] = dict(bacc=v, ci=list(ci), bin=b)
            cms[(name, f"Zero-shot {enc}")] = (y_all[sh], pz[sh])
        P(f"{name} | n = {sh.sum()} shared ({', '.join(classes)}) / {len(y_all)} for bin")

    # ---- few-shot ----
    P("\n=== Few-shot on-site adaptation, 5 seeds, balanced accuracy mean ± SD on the images not drawn ===")
    grp = {"TrashNet": None, "RealWaste": None, "TACO": tc_photo}
    for name, tag, y_all in sites:
        sh = y_all != "glass"; ylab = y_all[sh]
        classes = [c for c in R.C5 if c in set(ylab)]; y = np.array([classes.index(c) for c in ylab])
        g = R.adjacent_groups(feats["CLIP"][tag][sh], y, None, 0.85) if grp[name] is None else grp[name][sh]
        at_lab_t = np.array([classes.index(R.C5[i]) if R.C5[i] in classes else len(classes) for i in yi])
        for k in (10, 50):
            acc = {}; bins = {}; last_pred = {}
            for seed in R.SEEDS:
                rng = np.random.default_rng(seed)
                for mode in ("img", "grp"):
                    if mode == "img":
                        tr_i = np.concatenate([rng.permutation(np.where(y == c)[0])[:k] for c in range(len(classes))])
                        te_i = np.setdiff1d(np.arange(len(y)), tr_i)
                    else:
                        tr_i, used = [], set()
                        for c in range(len(classes)):
                            for gg in rng.permutation(np.unique(g[y == c]))[:k]:
                                tr_i.append(int(rng.choice(np.where((g == gg) & (y == c))[0]))); used.add(int(gg))
                        tr_i = np.array(tr_i); te_i = np.array([i for i in range(len(y)) if int(g[i]) not in used])
                    for enc in ["MobileNetV2", "CLIP", "MobileCLIP-S0", "DINOv2-S"]:
                        e = feats[enc][tag][sh]
                        p_on = R.lr(e[tr_i], y[tr_i], seed).predict(e[te_i])
                        acc.setdefault((enc, mode, "on"), []).append(R.bacc(y[te_i], p_on, None))
                        if mode == "img":
                            bins.setdefault(enc, []).append(np.mean(R.to_bin([classes[i] for i in p_on]) == R.to_bin([classes[i] for i in y[te_i]])) * 100)
                            if seed == 0 and k == 50:
                                last_pred[enc] = (ylab[te_i], np.array(classes)[p_on])
                        if enc != "MobileNetV2":
                            xm = np.vstack([feats[enc]["alphatrash"], e[tr_i]]); ym = np.concatenate([at_lab_t, y[tr_i]])
                            wm = np.concatenate([np.ones(len(yi)), np.full(len(tr_i), 10.0)])
                            p_mx = R.lr(xm, ym, seed, wm).predict(e[te_i])
                            acc.setdefault((enc, mode, "mix"), []).append(R.bacc(y[te_i], p_mx, None))
            for (enc, mode, kind), v in acc.items():
                P(f"{name} k={k} | {enc} {'image-level' if mode == 'img' else 'grouped'} {'on-site' if kind == 'on' else '+AlphaTrash 10x'}: "
                  f"{np.mean(v):.1f} ± {np.std(v, ddof=1):.1f}")
                RES[f"{name}_k{k}_{enc}_{mode}_{kind}"] = (float(np.mean(v)), float(np.std(v, ddof=1)))
            for enc, v in bins.items():
                P(f"{name} k={k} | {enc} image-level on-site bin accuracy {np.mean(v):.1f} ± {np.std(v, ddof=1):.1f}")
                RES[f"{name}_k{k}_{enc}_bin"] = (float(np.mean(v)), float(np.std(v, ddof=1)))
            for a, b in [("CLIP", "MobileCLIP-S0"), ("CLIP", "DINOv2-S"), ("CLIP", "MobileNetV2"), ("MobileCLIP-S0", "MobileNetV2"), ("DINOv2-S", "MobileNetV2")]:
                for mode in ("img", "grp"):
                    p = ttest_rel(acc[(a, mode, "on")], acc[(b, mode, "on")]).pvalue
                    P(f"{name} k={k} | paired t ({mode}, on-site) {a} vs {b}: p = {p:.3g}")
                    RES[f"{name}_k{k}_t_{a}_vs_{b}_{mode}"] = float(p)
            for enc in ["CLIP", "MobileCLIP-S0", "DINOv2-S"]:
                p = ttest_rel(acc[(enc, "img", "on")], acc[(enc, "img", "mix")]).pvalue
                P(f"{name} k={k} | paired t (img) {enc} on-site vs +AlphaTrash: p = {p:.3g}")
            if k == 50:
                for enc, (yt, pp) in last_pred.items():
                    cms[(name, f"{enc} + LR, 50-shot on-site (seed 0)")] = (yt, pp)
        P(f"{name} | groups used for grouped draws: {len(np.unique(g))}")

    # ---- confusion matrices (TACO + all sites, saved to JSON; TACO printed) ----
    P("\n=== Row-normalised confusion matrices (rows = true class, % of row; columns = predicted) ===")
    RES["confusion"] = {}
    for (name, model), (yt, pp) in cms.items():
        rows = [c for c in R.C5 if c in set(yt)]
        cols = rows + sorted(set(pp) - set(rows), key=lambda c: (c not in ZS + ["background"], c))
        cm = confusion_matrix(yt, pp, labels=cols)[: len(rows)]
        pct = cm / cm.sum(1, keepdims=True) * 100
        RES["confusion"][f"{name} | {model}"] = dict(rows=rows, cols=cols, counts=cm.tolist())
        if name == "TACO":
            P(f"\nTACO | {model} (n={len(yt)})")
            P("true\\pred  " + " ".join(f"{c[:8]:>8}" for c in cols))
            for r, row in zip(rows, pct):
                P(f"{r[:9]:<10} " + " ".join(f"{x:8.1f}" for x in row))

    # ---- size and latency ----
    P("\n=== Encoder size and single-image CPU latency on this host (onnxruntime, batch 1, 200 runs after 20 warm-up) ===")
    P(f"host: {platform.processor() or platform.machine()}, {os.cpu_count()} logical CPUs, onnxruntime {ort.__version__}")
    for name, path, shape in [("CLIP ViT-B/32 INT8", R.CLIP_ONNX, (1, 3, 224, 224)),
                              ("MobileCLIP-S0 FP32", MCLIP / "vision_model.onnx", (1, 3, 256, 256)),
                              ("MobileCLIP-S0 INT8 (not usable)", MCLIP / "vision_model_quantized.onnx", (1, 3, 256, 256)),
                              ("DINOv2 ViT-S/14 INT8", DINO, (1, 3, 224, 224))]:
        so = ort.SessionOptions(); so.intra_op_num_threads = 1
        x = np.random.default_rng(0).random(shape, dtype=np.float32)
        for th in (1, os.cpu_count()):
            so.intra_op_num_threads = th
            med, p95 = latency(ort.InferenceSession(str(path), so, providers=["CPUExecutionProvider"]), x)
            P(f"{name}: {Path(path).stat().st_size/1e6:.1f} MB | {th} thread(s): median {med:.1f} ms, p95 {p95:.1f} ms")
            RES[f"latency_{name}_{th}t"] = dict(mb=Path(path).stat().st_size / 1e6, median_ms=med, p95_ms=p95)

    (R.CACHE / "taco_mobileclip_results.json").write_text(json.dumps(RES, indent=1, default=float))
    (R.CACHE / "taco_mobileclip_report.txt").write_text("\n".join(rep), encoding="utf-8")


if __name__ == "__main__":
    main()
