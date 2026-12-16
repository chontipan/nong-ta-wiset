# Paper v8 logs

- `methods_v8_fewshot.log`, `methods_v8_results.json`: `scripts/eval_methods_v8.py` with 20 seeds (0-19). Covers few-shot k = 10/50 on TrashNet, RealWaste and TACO, image-level and grouped draws, for MobileNetV2, CLIP, MobileCLIP-S0, DINOv2-S and the MobileCLIP-S0 + DINOv2-S probability ensemble. Also covers AlphaTrash mixing at 10x and 1x weight, paired t with Holm correction within the primary (H3/H4, 18 tests) and secondary (42 tests) families, and per-seed McNemar. Run with `SKIP_H1=1` on a 4-vCPU Linux host.
- `methods_v8_h1_dino_groups.log`: H1 section of the same script (from the 2-seed smoke run; this section has no seeds). AlphaTrash leakage with clusters built from DINOv2 embeddings at the cut-offs that give the same cluster counts as CLIP tau = 0.85 / 0.90.
- `bench_hybrid_wasm.json` / `.log`: `scripts/bench_hybrid_wasm.mjs`, single-thread WebAssembly latency of MobileCLIP-S0 and DINOv2 run one after the other on the same input (headless Chromium, 2 warm-up + 10 timed runs, 1x and 4x CPU throttling).
- Fig. 5 was regenerated with `FEWSHOT_JSON=methods_v8_results.json python3 scripts/generate_paper_figures.py`.
