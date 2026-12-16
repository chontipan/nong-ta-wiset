# Paper v10 checks

`scripts/eval_v10.py` (reads cached features from `eval_methods_v8.py`; run with `N_SEEDS=20 WORKERS=4 OMP_NUM_THREADS=1`, 4-vCPU Linux host, about 2.5 min).

- A) TrashNet source-mixing check (Organic dropped, balanced 800/640-image AlphaTrash samples, C sweep) on the same 20 seeds and draws as Table 5.
- B) MobileCLIP-S0 + DINOv2 feature concatenation vs. probability-average ensemble, 20 seeds.
- C) Sensitivity to the general-waste class (removed from every site and from AlphaTrash): cross-site transfer and 20-seed few-shot/mixing.

Files: `v10.log` (report), `v10_results.json` (all means, SDs and tests).
