import os
import json
from pathlib import Path
import numpy as np
from PIL import Image
import onnxruntime as ort
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, balanced_accuracy_score, classification_report
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRATCH_DIR = Path(os.environ.get("WASTE_SCRATCH_DIR", str(REPO_ROOT / "scratch")))
RAW_DIR = Path(os.environ.get("WASTE_RAW_DIR", str(SCRATCH_DIR / "waste-train" / "raw")))
CLIP_ONNX = Path(
    os.environ.get("CLIP_ONNX_PATH", str(SCRATCH_DIR / "clip_cache" / "vision_model_quantized.onnx"))
)
TEXT_META = REPO_ROOT / "models" / "clip-text-embeddings.json"
DOCS_DIR = Path(os.environ.get("DOCS_DIR", str(REPO_ROOT / "docs")))
LATEX_DIR = DOCS_DIR / "engineering_access_latex"
FIG3_OUT = DOCS_DIR / "fig3_confusion_en.jpg"

MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32).reshape(1, 3, 1, 1)
STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32).reshape(1, 3, 1, 1)

plt.rcParams["font.family"] = ["DejaVu Sans", "Arial", "Tahoma"]
plt.rcParams["axes.unicode_minus"] = False


def load_batch_tensor(paths):
    arrs = []
    for p in paths:
        im = Image.open(p).convert("RGB").resize((224, 224), Image.BICUBIC)
        a = np.asarray(im, dtype=np.float32) / 255.0
        a = np.transpose(a, (2, 0, 1))
        arrs.append(a)
    batch = np.stack(arrs, axis=0)
    return (batch - MEAN) / STD


def extract_clip_embeddings(sess, paths, batch_size=32):
    embs = []
    for i in range(0, len(paths), batch_size):
        x = load_batch_tensor(paths[i : i + batch_size])
        out = sess.run(["image_embeds"], {"pixel_values": x})[0]
        norms = np.linalg.norm(out, axis=1, keepdims=True) + 1e-12
        embs.append(out / norms)
    return np.vstack(embs)


def main():
    meta = json.loads(TEXT_META.read_text(encoding="utf-8"))
    text_vecs = {c["id"]: np.array(c["embedding"], dtype=np.float32) for c in meta["classes"]}
    for k, v in text_vecs.items():
        text_vecs[k] = v / (np.linalg.norm(v) + 1e-12)

    sess = ort.InferenceSession(str(CLIP_ONNX), providers=["CPUExecutionProvider"])

    # 1. AlphaTrash test subset (200 images across 5 shared classes)
    at_classes = ["plastic", "metal", "paper", "organic", "general"]
    at_paths, at_labels = [], []
    at_test_dir = RAW_DIR / "alphatrash" / "test"
    for idx, cls in enumerate(at_classes):
        files = sorted((at_test_dir / cls).glob("*"))
        files = [f for f in files if f.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}]
        at_paths.extend(files)
        at_labels.extend([idx] * len(files))
    at_labels = np.array(at_labels)
    print(f"Extracting CLIP INT8 embeddings for AlphaTrash test ({len(at_paths)} imgs)...")
    at_emb = extract_clip_embeddings(sess, at_paths)

    at_text_mat = np.stack([text_vecs[c] for c in at_classes], axis=0)
    at_zs_preds = np.argmax(at_emb @ at_text_mat.T, axis=1)
    at_cm = confusion_matrix(at_labels, at_zs_preds, labels=list(range(len(at_classes))))
    at_recalls = at_cm.diagonal() / at_cm.sum(axis=1)
    at_bacc = balanced_accuracy_score(at_labels, at_zs_preds)

    # 2. TrashNet full dataset-resized (exclude __MACOSX)
    tn_map = {
        "plastic": "plastic",
        "metal": "metal",
        "paper": "paper",
        "cardboard": "paper",
        "glass": "glass",
        "trash": "general",
    }
    tn5_classes = ["plastic", "metal", "paper", "glass", "general"]
    tn5_idx = {c: i for i, c in enumerate(tn5_classes)}
    tn_paths, tn5_labels = [], []
    tn_dir = RAW_DIR / "trashnet" / "dataset-resized"
    for sub in sorted(tn_dir.iterdir()):
        if not sub.is_dir() or sub.name not in tn_map:
            continue
        mapped = tn_map[sub.name]
        files = sorted(f for f in sub.iterdir() if f.is_file() and f.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"})
        tn_paths.extend(files)
        tn5_labels.extend([tn5_idx[mapped]] * len(files))
    tn5_labels = np.array(tn5_labels)
    print(f"Extracting CLIP INT8 embeddings for TrashNet ({len(tn_paths)} imgs)...")
    tn_emb = extract_clip_embeddings(sess, tn_paths)

    # 2a. Zero-shot CLIP INT8 on TrashNet (4 shared non-glass classes & 5 TrashNet classes)
    tn5_text_mat = np.stack([text_vecs[c] for c in tn5_classes], axis=0)
    tn5_zs_preds = np.argmax(tn_emb @ tn5_text_mat.T, axis=1)
    tn5_zs_cm = confusion_matrix(tn5_labels, tn5_zs_preds, labels=list(range(5)))
    tn5_zs_rec = tn5_zs_cm.diagonal() / tn5_zs_cm.sum(axis=1)

    # 2b. 50-shot CLIP INT8 Linear Probe on TrashNet 5 classes (5 seeds)
    seeds = [42, 43, 44, 45, 46]
    recalls_5seed = []
    baccs_5seed = []
    cm_seed42 = None
    for s_i, seed in enumerate(seeds):
        rng = np.random.default_rng(seed)
        tr_idx, te_idx = [], []
        for c in range(5):
            c_idx = np.where(tn5_labels == c)[0]
            perm = rng.permutation(c_idx)
            tr_idx.extend(perm[:50])
            te_idx.extend(perm[50:])
        tr_idx, te_idx = np.array(tr_idx), np.array(te_idx)
        clf = LogisticRegression(C=10.0, max_iter=1000, random_state=seed)
        clf.fit(tn_emb[tr_idx], tn5_labels[tr_idx])
        preds = clf.predict(tn_emb[te_idx])
        cm = confusion_matrix(tn5_labels[te_idx], preds, labels=list(range(5)))
        recalls_5seed.append(cm.diagonal() / cm.sum(axis=1))
        baccs_5seed.append(balanced_accuracy_score(tn5_labels[te_idx], preds))
        if s_i == 0:
            cm_seed42 = cm

    # Also check 4 shared non-glass classes (to compare cleanly with Table 3/4 definition)
    mask4 = tn5_labels != tn5_idx["glass"]
    tn4_classes = ["plastic", "metal", "paper", "general"]
    tn4_map = {tn5_idx[c]: i for i, c in enumerate(tn4_classes)}
    tn4_emb = tn_emb[mask4]
    tn4_labels = np.array([tn4_map[int(y)] for y in tn5_labels[mask4]])
    tn4_text_mat = np.stack([text_vecs[c] for c in tn4_classes], axis=0)
    tn4_zs_preds = np.argmax(tn4_emb @ tn4_text_mat.T, axis=1)
    tn4_zs_rec = confusion_matrix(tn4_labels, tn4_zs_preds).diagonal() / np.bincount(tn4_labels)

    rec4_5seed, bacc4_5seed = [], []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        tr_idx, te_idx = [], []
        for c in range(4):
            c_idx = np.where(tn4_labels == c)[0]
            perm = rng.permutation(c_idx)
            tr_idx.extend(perm[:50])
            te_idx.extend(perm[50:])
        clf = LogisticRegression(C=10.0, max_iter=1000, random_state=seed)
        clf.fit(tn4_emb[tr_idx], tn4_labels[tr_idx])
        preds = clf.predict(tn4_emb[te_idx])
        cm4 = confusion_matrix(tn4_labels[te_idx], preds, labels=list(range(4)))
        rec4_5seed.append(cm4.diagonal() / cm4.sum(axis=1))
        bacc4_5seed.append(balanced_accuracy_score(tn4_labels[te_idx], preds))

    summary = {
        "alphatrash_test_zs_int8": {
            "n": int(len(at_labels)),
            "classes": at_classes,
            "balanced_acc_pct": round(float(at_bacc * 100), 1),
            "per_class_recall_pct": {c: round(float(r * 100), 1) for c, r in zip(at_classes, at_recalls)},
            "confusion_counts": at_cm.tolist(),
        },
        "trashnet_5class_zs_int8": {
            "n": int(len(tn5_labels)),
            "classes": tn5_classes,
            "balanced_acc_pct": round(float(np.mean(tn5_zs_rec) * 100), 1),
            "per_class_recall_pct": {c: round(float(r * 100), 1) for c, r in zip(tn5_classes, tn5_zs_rec)},
            "confusion_counts": tn5_zs_cm.tolist(),
        },
        "trashnet_5class_50shot_int8": {
            "heldout_n": int(len(tn5_labels) - 250),
            "classes": tn5_classes,
            "bacc_5seed_mean_pct": round(float(np.mean(baccs_5seed) * 100), 1),
            "bacc_5seed_sd_pct": round(float(np.std(baccs_5seed) * 100), 1),
            "per_class_recall_5seed_mean_pct": {
                c: round(float(m * 100), 1) for c, m in zip(tn5_classes, np.mean(recalls_5seed, axis=0))
            },
            "seed42_confusion_counts": cm_seed42.tolist(),
        },
        "trashnet_4shared_50shot_int8": {
            "classes": tn4_classes,
            "zs_bacc_pct": round(float(np.mean(tn4_zs_rec) * 100), 1),
            "zs_per_class_pct": {c: round(float(r * 100), 1) for c, r in zip(tn4_classes, tn4_zs_rec)},
            "50shot_bacc_5seed_mean_pct": round(float(np.mean(bacc4_5seed) * 100), 1),
            "50shot_per_class_5seed_mean_pct": {
                c: round(float(m * 100), 1) for c, m in zip(tn4_classes, np.mean(rec4_5seed, axis=0))
            },
        },
    }
    print(json.dumps(summary, indent=2))

    # Plot Figure 3: 2-panel row-normalized 5x5 confusion matrices
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.9), dpi=300, gridspec_kw={"wspace": 0.32})

    def draw_cm(ax, cm, labels, title, show_ylabel=True):
        row_sums = cm.sum(axis=1, keepdims=True)
        pct = (cm / np.maximum(row_sums, 1)) * 100.0
        im = ax.imshow(pct, cmap="Blues", vmin=0, vmax=100, aspect="auto")
        disp_labels = [l.capitalize() for l in labels]
        ax.set_xticks(np.arange(len(labels)))
        ax.set_yticks(np.arange(len(labels)))
        ax.set_xticklabels(disp_labels, fontsize=8.5, rotation=22, ha="right")
        ax.set_yticklabels(disp_labels, fontsize=8.5)
        ax.set_xlabel("Predicted Class", fontsize=9.2, fontweight="bold")
        if show_ylabel:
            ax.set_ylabel("True Class", fontsize=9.2, fontweight="bold")
        ax.set_title(title, fontsize=9.5, fontweight="bold", pad=10)
        for i in range(cm.shape[0]):
            for j in range(cm.shape[1]):
                v = pct[i, j]
                cnt = cm[i, j]
                color = "white" if v >= 52 else "#0f172a"
                ax.text(j, i, f"{v:.1f}%\n({cnt})", ha="center", va="center", fontsize=7.4, color=color, fontweight="bold" if i == j else "normal")
        return im

    draw_cm(
        ax1,
        at_cm,
        at_classes,
        f"(a) AlphaTrash Subset (n = {len(at_labels)})\nZero-Shot CLIP INT8 (Bal. Acc. {at_bacc*100:.1f}%)",
        show_ylabel=True,
    )
    im2 = draw_cm(
        ax2,
        cm_seed42,
        tn5_classes,
        f"(b) TrashNet Held-Out (n = {len(tn5_labels)-250})\n50-Shot CLIP INT8 (Bal. Acc. {baccs_5seed[0]*100:.1f}%)",
        show_ylabel=False,
    )
    cbar = fig.colorbar(im2, ax=[ax1, ax2], fraction=0.022, pad=0.03)
    cbar.set_label("Row-Normalized Recall (%)", fontsize=8.8)

    plt.savefig(str(FIG3_OUT), dpi=300, bbox_inches="tight", facecolor="white", format="jpeg")
    plt.close(fig)
    (LATEX_DIR / FIG3_OUT.name).write_bytes(FIG3_OUT.read_bytes())
    print(f"Saved Figure 3 -> {FIG3_OUT} ({FIG3_OUT.stat().st_size/1024:.1f} KB)")


if __name__ == "__main__":
    main()
