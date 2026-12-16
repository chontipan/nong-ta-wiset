# Paper v7 logs

- `clip_precision.log`: `scripts/eval_clip_precision.py` (FP32 vs INT8 CLIP ViT-B/32: file size, ONNX Runtime CPU latency at 1 and 4 threads, AlphaTrash 849 test zero-shot / linear-probe top-1, embedding cosine). Run on an idle 4-vCPU Linux host, ONNX Runtime 1.29.0.
- `hybrid.log`: `scripts/eval_hybrid.py` (feature concatenation and probability ensemble of MobileCLIP-S0 + DINOv2-S and CLIP + DINOv2-S, on the same folds, seeds and draws as `results/paper-v6`). Paired t-tests use 5 seeds and are not corrected for multiple comparisons. Not reported in the paper yet.
- `scripts/docx_to_latex.py` converts the clean manuscript .docx into the journal LaTeX layout.
- `scripts/generate_dataset_figure.py` now adds a TACO row to Fig. 2 and reads dataset paths from environment variables.
