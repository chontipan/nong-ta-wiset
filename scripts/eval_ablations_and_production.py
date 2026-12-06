"""Reproducible ablations and production safety-net audit for Nong Ta Wiset.

Runs three offline evaluations against cached datasets and shipped models:
1. Class-set-matched H4 ablation on TrashNet (4 shared non-glass classes,
   n = 2,026, seeds 0..4, k = 10 and k = 50) comparing on-site-only CLIP INT8
   linear probes against AlphaTrash 5-class vs. 4-class (Organic removed) mixing,
   with per-seed exact McNemar p-values (scipy.stats.binomtest).
2. Regularization C sensitivity sweep (C in {0.1, 1.0, 10.0, 100.0}) on TrashNet
   4 shared classes across seeds 0..4 at k = 10 and k = 50.
3. Production 8-class Zero-Shot INT8 CLIP and smartphone ONNX safety-net audit
   (Waste3Bin-v2 raw vs. score >= 0.88 & margin >= 0.45 gated FPR; RecycleNet-Small
   2-bin accuracy & batteryWarning FPR) on full TrashNet (n = 2,527; 0 hazardous).
"""

import json
import os
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image
from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRATCH_DIR = Path(
    os.environ.get(
        "WASTE_SCRATCH_DIR",
        r"C:\Users\Chontipan-PC\.gemini\antigravity\brain\8daece2b-eb2a-4c7f-8706-ecfebdb23f9c\scratch",
    )
)
RAW_DIR = Path(os.environ.get("WASTE_RAW_DIR", str(SCRATCH_DIR / "waste-train" / "raw")))
CLIP_ONNX = Path(
    os.environ.get("CLIP_ONNX_PATH", str(SCRATCH_DIR / "clip_cache" / "vision_model_quantized.onnx"))
)
CACHE_NPZ = SCRATCH_DIR / "ablation_embs_cache.npz"

TEXT_META = REPO_ROOT / "models" / "clip-text-embeddings.json"
WASTE3BIN_ONNX = REPO_ROOT / "models" / "waste-3bin.onnx"
RECYCLENET_ONNX = REPO_ROOT / "models" / "recyclenet-small.onnx"

CLIP_MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32).reshape(1, 3, 1, 1)
CLIP_STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32).reshape(1, 3, 1, 1)
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 3, 1, 1)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 3, 1, 1)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
SEEDS = [0, 1, 2, 3, 4]


def load_batch(paths, mean, std):
    arrs = []
    for p in paths:
        im = Image.open(p).convert("RGB").resize((224, 224), Image.BICUBIC)
        a = np.asarray(im, dtype=np.float32) / 255.0
        arrs.append(np.transpose(a, (2, 0, 1)))
    batch = np.stack(arrs, axis=0)
    return (batch - mean) / std


def extract_clip_embeddings(sess, paths, batch_size=32):
    embs = []
    for i in range(0, len(paths), batch_size):
        x = load_batch(paths[i : i + batch_size], CLIP_MEAN, CLIP_STD)
        out = sess.run(["image_embeds"], {"pixel_values": x})[0]
        norms = np.linalg.norm(out, axis=1, keepdims=True) + 1e-12
        embs.append(out / norms)
    return np.vstack(embs)


def collect_alphatrash():
    at_classes = ["plastic", "metal", "paper", "organic", "general"]
    paths, labels = [], []
    for split in ("train", "test"):
        split_dir = RAW_DIR / "alphatrash" / split
        for idx, cls in enumerate(at_classes):
            files = sorted(p for p in (split_dir / cls).glob("*") if p.suffix.lower() in IMAGE_EXTS)
            paths.extend(files)
            labels.extend([idx] * len(files))
    return at_classes, paths, np.array(labels, dtype=np.int64)


def collect_trashnet():
    tn_map = {
        "plastic": "plastic",
        "metal": "metal",
        "paper": "paper",
        "cardboard": "paper",
        "glass": "glass",
        "trash": "general",
    }
    tn5_classes = ["plastic", "metal", "paper", "glass", "general"]
    idx_map = {c: i for i, c in enumerate(tn5_classes)}
    paths, labels = [], []
    tn_dir = RAW_DIR / "trashnet" / "dataset-resized"
    for sub in sorted(tn_dir.iterdir()):
        if not sub.is_dir() or sub.name not in tn_map:
            continue
        lbl = idx_map[tn_map[sub.name]]
        files = sorted(f for f in sub.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_EXTS)
        paths.extend(files)
        labels.extend([lbl] * len(files))
    return tn5_classes, paths, np.array(labels, dtype=np.int64)


def get_or_extract_clip_embeddings(at_paths, tn_paths):
    if CACHE_NPZ.exists():
        data = np.load(CACHE_NPZ)
        if len(data["at_emb"]) == len(at_paths) and len(data["tn_emb"]) == len(tn_paths):
            return data["at_emb"], data["tn_emb"]
    sess = ort.InferenceSession(str(CLIP_ONNX), providers=["CPUExecutionProvider"])
    at_emb = extract_clip_embeddings(sess, at_paths)
    tn_emb = extract_clip_embeddings(sess, tn_paths)
    np.savez(CACHE_NPZ, at_emb=at_emb, tn_emb=tn_emb)
    return at_emb, tn_emb


def mcnemar_exact_p(y_true, pred_a, pred_b):
    ok_a = pred_a == y_true
    ok_b = pred_b == y_true
    n10 = int(np.sum(ok_a & ~ok_b))
    n01 = int(np.sum(~ok_a & ok_b))
    total = n10 + n01
    if total == 0:
        return 1.0, n10, n01
    return float(binomtest(min(n10, n01), total, p=0.5).pvalue), n10, n01


def split_few_shot(labels, n_classes, k, seed):
    rng = np.random.default_rng(seed)
    tr_idx, te_idx = [], []
    for c in range(n_classes):
        c_idx = np.where(labels == c)[0]
        perm = rng.permutation(c_idx)
        tr_idx.extend(perm[:k])
        te_idx.extend(perm[k:])
    return np.array(tr_idx), np.array(te_idx)


def eval_ablation1_and_2(at_emb, at_labels, tn5_emb, tn5_labels, tn5_classes):
    # Align TrashNet 4 shared non-glass classes (plastic=0, metal=1, paper=2, general=3)
    # Matching AlphaTrash shared indices: plastic=0, metal=1, paper=2, organic=3, general=4 -> map 4->3 for 4-class
    tn4_names = ["plastic", "metal", "paper", "general"]
    tn5_to_tn4 = {tn5_classes.index(c): i for i, c in enumerate(tn4_names)}
    mask_tn4 = tn5_labels != tn5_classes.index("glass")
    tn4_emb = tn5_emb[mask_tn4]
    tn4_labels = np.array([tn5_to_tn4[int(y)] for y in tn5_labels[mask_tn4]], dtype=np.int64)

    # AlphaTrash labels in common space {0:plastic, 1:metal, 2:paper, 3:general, 4:organic}
    at_to_common = {0: 0, 1: 1, 2: 2, 4: 3, 3: 4}
    at_common_labels = np.array([at_to_common[int(y)] for y in at_labels], dtype=np.int64)
    mask_at4 = at_common_labels != 4
    at4_emb = at_emb[mask_at4]
    at4_labels = at_common_labels[mask_at4]

    print(f"Dataset sizes: TrashNet_4={len(tn4_labels)}, AlphaTrash_5={len(at_labels)}, AlphaTrash_4={len(at4_labels)}")
    print("\n=== Ablation 1: Class-Set-Matched H4 Check (TrashNet 4 shared, C=10, seeds 0..4) ===")
    for k in (10, 50):
        bacc_onsite, bacc_mix5, bacc_mix4 = [], [], []
        p_mix5, p_mix4 = [], []
        for seed in SEEDS:
            tr_idx, te_idx = split_few_shot(tn4_labels, 4, k, seed)
            x_tr, y_tr = tn4_emb[tr_idx], tn4_labels[tr_idx]
            x_te, y_te = tn4_emb[te_idx], tn4_labels[te_idx]

            clf_on = LogisticRegression(C=10.0, max_iter=1000, random_state=seed)
            clf_on.fit(x_tr, y_tr)
            pred_on = clf_on.predict(x_te)
            bacc_onsite.append(balanced_accuracy_score(y_te, pred_on) * 100)

            # Mixing 5-class AlphaTrash (with Organic=4) + 10x on-site
            x_m5 = np.vstack([at_emb, x_tr])
            y_m5 = np.concatenate([at_common_labels, y_tr])
            w_m5 = np.concatenate([np.ones(len(at_emb)), np.full(len(x_tr), 10.0)])
            clf_m5 = LogisticRegression(C=10.0, max_iter=1000, random_state=seed)
            clf_m5.fit(x_m5, y_m5, sample_weight=w_m5)
            pred_m5 = clf_m5.predict(x_te)
            bacc_mix5.append(balanced_accuracy_score(y_te, pred_m5) * 100)
            p_mix5.append(mcnemar_exact_p(y_te, pred_on, pred_m5)[0])

            # Mixing 4-class matched AlphaTrash (Organic dropped) + 10x on-site
            x_m4 = np.vstack([at4_emb, x_tr])
            y_m4 = np.concatenate([at4_labels, y_tr])
            w_m4 = np.concatenate([np.ones(len(at4_emb)), np.full(len(x_tr), 10.0)])
            clf_m4 = LogisticRegression(C=10.0, max_iter=1000, random_state=seed)
            clf_m4.fit(x_m4, y_m4, sample_weight=w_m4)
            pred_m4 = clf_m4.predict(x_te)
            bacc_mix4.append(balanced_accuracy_score(y_te, pred_m4) * 100)
            p_mix4.append(mcnemar_exact_p(y_te, pred_on, pred_m4)[0])

        print(f"  k={k}: On-site={np.mean(bacc_onsite):.1f}±{np.std(bacc_onsite):.1f}% | "
              f"Mix5={np.mean(bacc_mix5):.1f}±{np.std(bacc_mix5):.1f}% (p=[{min(p_mix5):.2e}..{max(p_mix5):.2e}], med={np.median(p_mix5):.2e}) | "
              f"Mix4(no Organic)={np.mean(bacc_mix4):.1f}±{np.std(bacc_mix4):.1f}% (p=[{min(p_mix4):.2e}..{max(p_mix4):.2e}], med={np.median(p_mix4):.2e})")

    print("\n=== Ablation 2: Regularization C Sensitivity Sweep (TrashNet 4 shared, seeds 0..4) ===")
    for k in (10, 50):
        row = []
        for c_val in (0.1, 1.0, 10.0, 100.0):
            scores = []
            for seed in SEEDS:
                tr_idx, te_idx = split_few_shot(tn4_labels, 4, k, seed)
                clf = LogisticRegression(C=c_val, max_iter=1000, random_state=seed)
                clf.fit(tn4_emb[tr_idx], tn4_labels[tr_idx])
                preds = clf.predict(tn4_emb[te_idx])
                scores.append(balanced_accuracy_score(tn4_labels[te_idx], preds) * 100)
            row.append(f"C={c_val}: {np.mean(scores):.1f}±{np.std(scores):.1f}%")
        print(f"  k={k}: " + " | ".join(row))


def softmax(logits):
    m = np.max(logits, axis=1, keepdims=True)
    e = np.exp(logits - m)
    return e / np.sum(e, axis=1, keepdims=True)


def eval_production_audit(tn_paths, tn5_emb, tn5_labels, tn5_classes):
    n = len(tn5_labels)
    # True 2-bin label on TrashNet: plastic(0), metal(1), paper(2), glass(3) -> recyclable(0); general(4) -> general(1)
    true_bin = np.array([1 if y == tn5_classes.index("general") else 0 for y in tn5_labels], dtype=np.int64)

    # 1. Production 8-class CLIP Zero-Shot
    meta = json.loads(TEXT_META.read_text(encoding="utf-8"))
    classes = meta["classes"]
    logit_scale = float(meta.get("logitScale", 100.0))
    txt_mat = np.stack([np.array(c["embedding"], dtype=np.float32) for c in classes], axis=0)
    txt_mat = txt_mat / (np.linalg.norm(txt_mat, axis=1, keepdims=True) + 1e-12)
    probs8 = softmax((tn5_emb @ txt_mat.T) * logit_scale)

    bin_names = ["recyclable", "general", "hazardous", "none"]
    bin_probs = np.zeros((n, 4), dtype=np.float32)
    for j, c in enumerate(classes):
        bin_probs[:, bin_names.index(c["bin"])] += probs8[:, j]

    pred_cls8 = np.argmax(probs8, axis=1)
    pred_bin8 = np.argmax(bin_probs, axis=1)
    # When routing to recyclable/general vs true_bin (0 recyclable, 1 general)
    clip_bin_acc = float(np.mean(pred_bin8 == true_bin) * 100)
    clip_haz_fpr = float(np.mean(pred_cls8 == 6) * 100)  # hazardous index 6
    clip_bg_fpr = float(np.mean(pred_cls8 == 7) * 100)   # background index 7

    # 2. Waste3Bin-v2 (models/waste-3bin.onnx, fixed batch=1 input)
    sess_w3 = ort.InferenceSession(str(WASTE3BIN_ONNX), providers=["CPUExecutionProvider"])
    w3_logits = [
        sess_w3.run(["logits"], {"image": load_batch([p], IMAGENET_MEAN, IMAGENET_STD)})[0][0]
        for p in tn_paths
    ]
    w3_probs = softmax(np.vstack(w3_logits))
    w3_order = np.argsort(-w3_probs, axis=1)
    w3_top = w3_order[:, 0]
    w3_top_score = w3_probs[np.arange(n), w3_top]
    w3_margin = w3_top_score - w3_probs[np.arange(n), w3_order[:, 1]]

    w3_raw_haz = w3_top == 2  # labels: ['recyclable', 'general', 'hazardous']
    w3_gated_haz = w3_raw_haz & (w3_top_score >= 0.88) & (w3_margin >= 0.45)
    w3_bin_acc = float(np.mean(w3_top == true_bin) * 100)

    # 3. RecycleNet-Small (models/recyclenet-small.onnx, fixed batch=1 input)
    sess_rn = ort.InferenceSession(str(RECYCLENET_ONNX), providers=["CPUExecutionProvider"])
    rn_logits_list, rn_bat_list, rn_coin_list = [], [], []
    for p in tn_paths:
        x = load_batch([p], IMAGENET_MEAN, IMAGENET_STD)
        logits, _, bat, coin, _ = sess_rn.run(
            ["logits", "material_log_odds", "battery_score", "coin_score", "foam_score"],
            {"image": x},
        )
        rn_logits_list.append(logits[0])
        rn_bat_list.append(float(np.ravel(bat)[0]))
        rn_coin_list.append(float(np.ravel(coin)[0]))
    rn_probs = softmax(np.vstack(rn_logits_list))
    rn_top = np.argmax(rn_probs, axis=1)  # ['cardboard','glass','metal','paper','plastic','trash']
    rn_pred_bin = (rn_top == 5).astype(np.int64)
    rn_bin_acc = float(np.mean(rn_pred_bin == true_bin) * 100)
    rn_bat = np.array(rn_bat_list, dtype=np.float32)
    rn_coin = np.array(rn_coin_list, dtype=np.float32)
    rn_bat_warn = (rn_bat >= 0.66) | (rn_coin >= 0.85)

    print(f"\n=== Ablation 3: Production 8-Class CLIP & Smartphone ONNX Audit (TrashNet n={n}, 0 hazardous) ===")
    print(f"  8-Class Zero-Shot INT8 CLIP: Bin Acc={clip_bin_acc:.1f}% | False Hazardous={clip_haz_fpr:.2f}% ({int(np.sum(pred_cls8 == 6))}/{n}) | False Background={clip_bg_fpr:.2f}% ({int(np.sum(pred_cls8 == 7))}/{n})")
    print(f"  Waste3Bin-v2: Raw Bin Acc={w3_bin_acc:.1f}% | Raw False Hazardous={np.mean(w3_raw_haz)*100:.2f}% ({int(np.sum(w3_raw_haz))}/{n}) | Gated (>=0.88, margin>=0.45) False Hazardous={np.mean(w3_gated_haz)*100:.2f}% ({int(np.sum(w3_gated_haz))}/{n})")
    print(f"  RecycleNet-Small: Bin Acc={rn_bin_acc:.1f}% | batteryWarning FPR={np.mean(rn_bat_warn)*100:.2f}% ({int(np.sum(rn_bat_warn))}/{n})")


def main():
    _, at_paths, at_labels = collect_alphatrash()
    tn5_classes, tn_paths, tn5_labels = collect_trashnet()
    at_emb, tn5_emb = get_or_extract_clip_embeddings(at_paths, tn_paths)
    eval_ablation1_and_2(at_emb, at_labels, tn5_emb, tn5_labels, tn5_classes)
    eval_production_audit(tn_paths, tn5_emb, tn5_labels, tn5_classes)


if __name__ == "__main__":
    main()
