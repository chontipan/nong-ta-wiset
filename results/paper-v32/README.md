# Measured browser latency of the confidence-gated cascade

- `bench_cascade_wasm.json` / `.log`: `scripts/bench_cascade_wasm.mjs` on inputs from `scripts/export_cascade_bench.py` (60 random test images per unseen site, seed-0 k = 50 probes, 30th-percentile tau). Single-thread WebAssembly in headless Chromium on the 4-vCPU re-run host, 1x and 4x CPU throttling; image decoding and resizing not timed. agreePassed / agreePred compare browser decisions with the Python run.
