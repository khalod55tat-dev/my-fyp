# Run 7 (2026-12-06 AM): Qwen3-0.6B validation, part 2 — per-layer allocation + GPTQ-rounded planes

All numbers are **measured** in software on **real Qwen3-0.6B weights** with the **simulated** BitSieve datapath
(INT8 per-token activations, G = 128, INT4 sign-magnitude + residual nibble, hardware Ckt-1 scan, LM head FP), the same rules as Run 6.

## Commands (from this folder; ≈ 55 min on 2 CPUs)
```
bash ../../scripts/get_qwen3.sh            # weights into models/ (git-ignored)
python3 prep_data.py                       # text windows -> work/data/run7_seqs.npz, data_info.json
python3 calib.py 16                        # proxy.json, gptq_stats.json, work/run7_gptq_t.npz   (12 min)
python3 study.py U P L Q                   # results_run7.json                                 (30 min)
python3 fix.py                             # allocator fix tests F1/F2 -> results_run7.json     (7 min)
python3 charts.py && python3 tables.py     # R7_*.png, tables.md
```

## Inputs
- Model: Qwen3-0.6B BF16 (repo release `Qwen3-0.6B`, sha256-checked). Numpy model `model/qwen3np.py`.
- Text: WikiText-2 raw **test** split, first 131 KB only (public GitHub copy:
  `Nathanw1014/strix-halo-llamacpp/master/tools/prompts/prose-32k-wikitext.txt`, sha256 in `data_info.json`).
  - eval windows 0–7 (128 tokens each): H0 = 0–3 (fit), H1 = 4–7 (held-out);
  - calibration windows 8–23 (2 048 tokens, disjoint from eval) for the proxy and the GPTQ Hessians;
  - domain shift: 4 windows of numpy `lib/_function_base_impl.py`.
  - **These windows differ from Run 6's** (Run 6's `prep_data.py` was never pushed), so every baseline was re-measured here. FP PPL: wiki 42.1, code 12.7 (Run 6: 32.5 / 7.0).

## Method
1. **Proxy** (calib.py): for each of the 112 matrices and 9 options (S2.0–S3.5, N3.0–N5.0, I4) the relative output error
   e = Σ‖Y_o − Y_fp‖² / Σ‖Y_fp‖² on the calibration windows (FP inputs).
2. **Block probes** (study.py P): 28 measured runs, one block of 4 layers × one group at {4,skip} 2 b, KL on H0.
3. **KL model**: pred[l,g,o] = c[block,g]·e[l,g,o], with c = probe KL / Σ e(S2.0) over the block.
4. **Allocator**: exact 2-D multiple-choice knapsack (fetched ≤ B, stored ≤ cap) over 112 matrices (Run-5 solver).
5. **Fix tests** (fix.py): F1 family-corrected model (scale factors from uniform points on H0); F2 low-bit floor (no S2.0/S2.5 at B ≥ 3).
6. **GPTQ** (calib.py + study.py Q): same group scales, sign-magnitude t ∈ [−7, 7], damp 0.01, block 128, FP-input Hessians from 2 048 wiki tokens;
   residual r = clip(round(16(w/s − t))) on the original weights.

## Labels
KL = mean KL(P_fp ‖ P_cfg) per scored position (positions 16–126) in nats; top-1 = agreement with FP argmax; PPL from the true next token.
Small set: 12 windows, 1 332 scored positions; H0 and H1 differ noticeably (FP PPL 35.5 vs 49.8).

## Files
`run7lib.py` (datapath + quantisers + solver) · `results_run7.json` · `proxy.json` · `gptq_stats.json` · `tables.md` · `R7_2…R7_5*.png` · logs.
