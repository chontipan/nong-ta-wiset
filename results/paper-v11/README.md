# Paper v11: label budget and zero-shot + probe blend

`scripts/eval_v11.py` (reads cached features from `eval_methods_v8.py`; `N_SEEDS=20 WORKERS=4 OMP_NUM_THREADS=1`, 4-vCPU Linux host, about 1 min).

- Label-budget curve: k = 1, 2, 5, 10, 20, 50, 100 photos per class, 4 encoders, TrashNet / RealWaste / TACO, seeds 0-19 (k = 10 / 50 equal Table 5).
- Blend log p = (1 - lam) log p_probe + lam log p_zeroshot for CLIP and MobileCLIP-S0; lam chosen per encoder and k on AlphaTrash only (object-grouped draws, seeds 100-119), then applied unchanged to the unseen sites.
- 84 paired t-tests, Holm within this exploratory family.

Fig. 7: `scripts/generate_label_budget_figure.py results/paper-v11/v11_results.json fig7.jpg`.
