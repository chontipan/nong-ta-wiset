"""FP32 vs INT8 CLIP ViT-B/32 image encoder: file size, CPU latency, and AlphaTrash 849-image test accuracy.

Same environment variables as reproduce_tables_3_4.py, plus CLIP_FP32_ONNX (Xenova/clip-vit-base-patch32
onnx/vision_model.onnx). Zero-shot uses the deployed prompt file (6 classes incl. glass, scored on the 5 AlphaTrash
classes); the linear probe (C = 10) is trained on the train+val folders and tested on the 849 test images.
Latency: ONNX Runtime CPU, batch 1, 20 warm-up and 200 timed runs, 1 thread and all threads.
Output: CACHE_DIR/clip_precision_report.txt
"""
import os
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

import reproduce_tables_3_4 as R

FP32 = Path(os.environ["CLIP_FP32_ONNX"])


def embed(path, paths, tag):
    f = R.CACHE / f"{tag}.npz"
    if f.exists():
        d = np.load(f, allow_pickle=True)
        if list(d["paths"]) == [str(p) for p in paths]:
            return d["emb"]
    s = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"]); out = []
    for i in range(0, len(paths), 32):
        x = np.stack([np.transpose(np.asarray(Image.open(p).convert("RGB").resize((224, 224), Image.BICUBIC), np.float32) / 255.0, (2, 0, 1))
                      for p in paths[i:i + 32]])
        e = s.run(["image_embeds"], {"pixel_values": (x - R.MEAN) / R.STD})[0]
        out.append(e / np.linalg.norm(e, axis=1, keepdims=True))
    e = np.vstack(out); np.savez(f, emb=e, paths=np.array([str(p) for p in paths])); return e


def main():
    rep = []
    P = lambda *a: (print(*a, flush=True), rep.append(" ".join(str(x) for x in a)))
    import json
    meta = json.loads(R.TEXT_META.read_text(encoding="utf-8"))
    zs = ["plastic", "metal", "paper", "glass", "organic", "general"]
    T = np.stack([np.array(next(c for c in meta["classes"] if c["id"] == k)["embedding"], np.float32) for k in zs])
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    at = R.load_alphatrash(); paths = [r[0] for r in at]; y = np.array([r[1] for r in at]); split = np.array([r[2] for r in at])
    yi = np.array([R.C5.index(c) for c in y]); te = split == "test"
    E = {"INT8": R.embed(paths, "alphatrash"), "FP32": embed(FP32, paths, "clip_fp32_alphatrash")}
    P(f"Mean cosine FP32 vs INT8 image embeddings on all {len(y)} AlphaTrash images: {float(np.mean((E['INT8'] * E['FP32']).sum(1))):.4f}")
    for k, e in E.items():
        pz = np.array(zs)[np.argmax(e[te] @ T.T, 1)]
        lp = R.lr(e[~te], yi[~te]).predict(e[te])
        P(f"{k}: AlphaTrash 849 test top-1 zero-shot {np.mean(pz == y[te]) * 100:.1f}% | linear probe {np.mean(lp == yi[te]) * 100:.1f}%")
    x = np.random.default_rng(0).random((1, 3, 224, 224), dtype=np.float32)
    for k, p in [("INT8", R.CLIP_ONNX), ("FP32", FP32)]:
        for th in (1, os.cpu_count()):
            so = ort.SessionOptions(); so.intra_op_num_threads = th
            s = ort.InferenceSession(str(p), so, providers=["CPUExecutionProvider"])
            for _ in range(20): s.run(None, {"pixel_values": x})
            t = []
            for _ in range(200):
                a = time.perf_counter(); s.run(None, {"pixel_values": x}); t.append((time.perf_counter() - a) * 1000)
            P(f"{k}: {Path(p).stat().st_size / 1e6:.1f} MB | {th} thread(s): median {np.median(t):.1f} ms, p95 {np.percentile(t, 95):.1f} ms "
              f"(ONNX Runtime {ort.__version__}, {os.cpu_count()} logical CPUs)")
    (R.CACHE / "clip_precision_report.txt").write_text("\n".join(rep), encoding="utf-8")


if __name__ == "__main__":
    main()
