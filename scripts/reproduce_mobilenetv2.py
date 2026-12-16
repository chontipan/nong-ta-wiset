"""Rebuild the MobileNetV2 and Deployed App rows of Tables 3-4 (companion to reproduce_tables_3_4.py).

Both come from the Teachable-Machine-style model in models/alphatrash (git commit e1d1bca):
its trunk is MobileNetV2 1.0/224 with ImageNet weights (the Teachable Machine copy of
mobilenet_v2_weights_tf_dim_ordering_tf_kernels_1.0_224_no_top) + global average pooling (1,280-d),
and its head (dense 100 + softmax over 5 AlphaTrash classes + background) is the deployed app classifier.

Preprocessing follows tools/eval-alphatrash/train-tm.js: centre square crop, bilinear resize to 224, x/127.5 - 1.
Uses the same environment variables as reproduce_tables_3_4.py, plus TM_MODEL_DIR (folder with model.json + weights.bin).
"""

import json
import os
from pathlib import Path

import numpy as np
import tensorflow as tf
from PIL import Image
from scipy.stats import ttest_rel
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold

import reproduce_tables_3_4 as R

TM_DIR = Path(os.environ["TM_MODEL_DIR"])
TM_CLASSES = ["plastic", "metal", "paper", "organic", "general", "background"]


def load_tm():
    meta = json.loads((TM_DIR / "model.json").read_text())
    blob = np.frombuffer((TM_DIR / "weights.bin").read_bytes(), dtype=np.float32)
    W, off = {}, 0
    for w in meta["weightsManifest"][0]["weights"]:
        n = int(np.prod(w["shape"])) if w["shape"] else 1
        W[w["name"]] = blob[off:off + n].reshape(w["shape"]); off += n
    assert off == blob.size, (off, blob.size)
    base = tf.keras.applications.MobileNetV2(input_shape=(224, 224, 3), include_top=False, weights=None)
    order = {"Conv2D": ["kernel"], "DepthwiseConv2D": ["depthwise_kernel"],
             "BatchNormalization": ["gamma", "beta", "moving_mean", "moving_variance"]}
    used = 0
    for layer in base.layers:
        kind = type(layer).__name__
        if kind in order:
            vals = [W[f"{layer.name}/{k}"] for k in order[kind]]
            layer.set_weights(vals); used += len(vals)
    trunk = tf.keras.Model(base.input, tf.keras.layers.GlobalAveragePooling2D()(base.output))
    head = {k.split("/")[-2] + "/" + k.split("/")[-1]: v for k, v in W.items() if "tm_dense" in k}
    print(f"loaded {used} trunk tensors + {len(head)} head tensors of {len(W)}")
    return trunk, head


def head_predict(head, f):
    h = np.maximum(f @ head["tm_dense_1/kernel"] + head["tm_dense_1/bias"], 0)
    z = h @ head["tm_dense_2/kernel"] + head["tm_dense_2/bias"]
    z = np.exp(z - z.max(1, keepdims=True))
    return z / z.sum(1, keepdims=True)


def prep(p):
    im = Image.open(p).convert("RGB"); w, h = im.size; s = min(w, h)
    im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s)).resize((224, 224), Image.BILINEAR)
    return np.asarray(im, np.float32) / 127.5 - 1.0


def features(trunk, paths, tag):
    f = R.CACHE / f"mnv2_{tag}.npz"
    if f.exists():
        d = np.load(f, allow_pickle=True)
        if list(d["paths"]) == [str(p) for p in paths]:
            return d["feat"]
    out = []
    for i in range(0, len(paths), 32):
        out.append(trunk(np.stack([prep(p) for p in paths[i:i + 32]]), training=False).numpy())
    feat = np.vstack(out)
    np.savez(f, feat=feat, paths=np.array([str(p) for p in paths]))
    return feat


def l2(x):
    return x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-12)


def main():
    rep = []
    P = lambda *a: (print(*a, flush=True), rep.append(" ".join(str(x) for x in a)))
    trunk, head = load_tm()

    at = R.load_alphatrash(); at_p = [r[0] for r in at]; at_y = np.array([r[1] for r in at])
    at_split = np.array([r[2] for r in at]); at_copy = np.array([r[3] for r in at])
    tn = R.load_flat(R.TN_DIR, R.TN_MAP); tn_p = [r[0] for r in tn]; tn_y = np.array([r[1] for r in tn])
    rw = R.load_flat(R.RW_DIR, R.RW_MAP); rw_p = [r[0] for r in rw]; rw_y = np.array([r[1] for r in rw])
    at_f = features(trunk, at_p, "alphatrash"); tn_f = features(trunk, tn_p, "trashnet"); rw_f = features(trunk, rw_p, "realwaste")
    at_e = R.embed(at_p, "alphatrash"); tn_e = R.embed(tn_p, "trashnet"); rw_e = R.embed(rw_p, "realwaste")  # CLIP (cached)
    yi = np.array([R.C5.index(c) for c in at_y])

    # ---------------- Deployed App (TM head) ----------------
    P("=== Deployed App (models/alphatrash, Teachable Machine head) ===")
    te = at_split == "test"
    pa = np.array(TM_CLASSES)[head_predict(head, at_f[te]).argmax(1)]
    P(f"AlphaTrash 849 test: top-1 {np.mean(pa == at_y[te])*100:.1f}% (model metadata: 96.0%)")
    for name, f, y_all in [("TrashNet", tn_f, tn_y), ("RealWaste", rw_f, rw_y)]:
        pred = np.array(TM_CLASSES)[head_predict(head, f).argmax(1)]
        sh = y_all != "glass"
        y = np.array([R.C5.index(c) for c in y_all[sh]])
        p = np.array([R.C5.index(c) if c in R.C5 else -1 for c in pred[sh]])
        v = R.bacc(y, p, None); ci = R.boot_ci(y, p)
        nowaste = np.mean(pred == "background") * 100
        b_true = R.to_bin(y_all)
        b_pred = np.array([-1 if c == "background" else (0 if c in R.RECYCLABLE else 1) for c in pred])
        bin_all = np.mean(b_pred == b_true) * 100
        acc = b_pred >= 0
        bin_acc_accepted = np.mean(b_pred[acc] == b_true[acc]) * 100
        P(f"{name}: balanced {R.fmt(v, ci)} | bin {bin_all:.1f}% (no-waste counted wrong) | 'no waste' on {nowaste:.1f}% | "
          f"bin accuracy on accepted images {bin_acc_accepted:.1f}% (n={acc.sum()}) | wrong bin among all {np.mean(acc & (b_pred != b_true))*100:.1f}%")
        if name == "TrashNet":
            pap = y_all == "paper"
            P(f"  TrashNet paper+cardboard labeled general: {np.sum(pred[pap] == 'general')}/{pap.sum()}")
        else:
            org = y_all == "organic"
            P(f"  RealWaste organic rejected as background: {np.sum(pred[org] == 'background')}/{org.sum()}")

    # ---------------- MobileNetV2 + LR rows ----------------
    P("\n=== MobileNetV2 (ImageNet, frozen 1,280-d) + LR, C = 10, same folds as CLIP ===")
    atf = l2(at_f)
    oof = np.zeros(len(yi), np.int64)
    for a, b in StratifiedKFold(5, shuffle=True, random_state=0).split(atf, yi):
        oof[b] = R.lr(atf[a], yi[a]).predict(atf[b])
    rand = R.bacc(yi, oof, None)
    P(f"AlphaTrash random 5-fold: {rand:.1f}")
    for tau in (0.85, 0.90):
        g = R.adjacent_groups(at_e, yi, None, tau, force_same=at_copy)
        o_m = np.zeros(len(yi), np.int64); o_c = np.zeros(len(yi), np.int64)
        for a, b in StratifiedGroupKFold(5, shuffle=True, random_state=0).split(at_e, yi, g):
            o_m[b] = R.lr(atf[a], yi[a]).predict(atf[b]); o_c[b] = R.lr(at_e[a], yi[a]).predict(at_e[b])
        v = R.bacc(yi, o_m, None); ci = R.boot_ci(yi, o_m, g)
        binacc = np.mean(R.to_bin([R.C5[i] for i in o_m]) == R.to_bin(at_y)) * 100
        n_c = int(np.sum((o_c == yi) & (o_m != yi))); n_m = int(np.sum((o_m == yi) & (o_c != yi)))
        P(f"AlphaTrash object-disjoint tau={tau}: {R.fmt(v, ci)} (bin {binacc:.1f}); drop {rand - v:.1f} pts | "
          f"CLIP vs MobileNetV2 uniquely correct {n_c} vs {n_m}, McNemar p = {R.mcnemar(yi, o_c, o_m):.1e}")
    clf = R.lr(atf, yi)
    for name, f, e, y_all in [("TrashNet", tn_f, tn_e, tn_y), ("RealWaste", rw_f, rw_e, rw_y)]:
        sh = y_all != "glass"; y = np.array([R.C5.index(c) for c in y_all[sh]])
        p = clf.predict(l2(f[sh])); v = R.bacc(y, p, None); ci = R.boot_ci(y, p)
        b = np.mean(R.to_bin([R.C5[i] for i in clf.predict(l2(f))]) == R.to_bin(y_all)) * 100
        P(f"{name} (AlphaTrash-trained): {R.fmt(v, ci)} (bin {b:.1f})")

    # few-shot, identical draws to reproduce_tables_3_4.py (image-level mode)
    P("")
    for name, f_all, e_all, y_all in [("TrashNet", tn_f, tn_e, tn_y), ("RealWaste", rw_f, rw_e, rw_y)]:
        sh = y_all != "glass"; f = l2(f_all[sh]); e = e_all[sh]; ylab = y_all[sh]
        classes = [c for c in R.C5 if c in set(ylab)]; y = np.array([classes.index(c) for c in ylab])
        for k in (10, 50):
            m_acc, c_acc, ps = [], [], []
            for seed in R.SEEDS:
                rng = np.random.default_rng(seed)
                tr_i = np.concatenate([rng.permutation(np.where(y == c)[0])[:k] for c in range(len(classes))])
                te_i = np.setdiff1d(np.arange(len(y)), tr_i)
                pm = R.lr(f[tr_i], y[tr_i], seed).predict(f[te_i]); pc = R.lr(e[tr_i], y[tr_i], seed).predict(e[te_i])
                m_acc.append(R.bacc(y[te_i], pm, None)); c_acc.append(R.bacc(y[te_i], pc, None)); ps.append(R.mcnemar(y[te_i], pc, pm))
            t = ttest_rel(c_acc, m_acc).pvalue
            P(f"{name} k={k}: MobileNetV2 on-site {np.mean(m_acc):.1f} ± {np.std(m_acc, ddof=1):.1f} | CLIP on-site {np.mean(c_acc):.1f} | "
              f"per-seed McNemar (CLIP vs MobileNetV2) max p = {max(ps):.1e} | paired t p = {t:.3g}")

    (R.CACHE / "mobilenetv2_report.txt").write_text("\n".join(rep), encoding="utf-8")


if __name__ == "__main__":
    main()
