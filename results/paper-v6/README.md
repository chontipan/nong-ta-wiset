# Run logs behind paper v6 (2026-12-16)

Run in a 4-vCPU Linux cloud container: Python 3.13, scikit-learn 1.10.0, SciPy 1.18.1, NumPy 2.5.3, ONNX Runtime 1.29.0, Pillow 13.0.0, TensorFlow 2.22.0, tokenizers 0.23.3. Headless Chromium 158.0.8127.88 for the WebAssembly timings.

| File | Made by |
|---|---|
| prepare_taco_crops.log | `scripts/prepare_taco_crops.py <TACO data> <out>` (TACO from the COCO-format copy of tacodataset.org, 1,500 photos) |
| tables_3_4_rerun.log | `scripts/reproduce_tables_3_4.py` re-run on this software stack |
| mobilenetv2_rerun.log | `scripts/reproduce_mobilenetv2.py` re-run on this software stack |
| taco_mobileclip_report.log, taco_mobileclip_results.json | `scripts/eval_taco_mobileclip.py` (TACO site, MobileCLIP-S0, DINOv2 ViT-S/14, confusion matrices, CPU latency) |
| fig6_taco_confusion.png | `scripts/generate_taco_confusion_figure.py taco_mobileclip_results.json <png>` |
| bench_encoders_wasm.json | `scripts/bench_encoders_wasm.mjs` (single-thread WebAssembly, 1x and 4x CPU throttling) |
| per_class_confusion_rerun.log | `scripts/eval_per_class_confusion.py`; the AlphaTrash panel used the first 40 test files per class (sorted by name), which is not the 200-image subset of the earlier figure |

The re-runs of Tables 4-6 differ from the numbers in the earlier paper versions by at most 1.6 points (largest: grouped RealWaste k = 10), from library versions; every comparison keeps its direction.
MobileCLIP-S0 uses the FP32 ONNX files of Xenova/mobileclip_s0: its INT8 vision export gives embeddings with cosine ~0 to FP32 and chance-level zero-shot accuracy (see the log).
