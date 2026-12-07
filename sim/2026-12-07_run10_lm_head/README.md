# Run 10 (2026-12-07 PM): LM-head study (Qwen3-0.6B, tied 151 936 × 1024 head)

Quality numbers are **measured** in software on **real Qwen3-0.6B weights** and **real final hidden states**, with the
simulated BitSieve datapath (same rules as Runs 6–7: INT8 per-token x, G = 128, RTN INT4 sign-magnitude + residual nibble,
hardware Ckt-1 scan). Times are **simulated** with the Run-9 cycle-level KV260 model on real per-token head plans; pass 2 of
the two-pass head is an **estimate** (formula in `head_cycle.py`).

## Commands (repo root; ≈ 45 min on 2 CPUs)
```
bash scripts/get_qwen3.sh                                   # weights (git-ignored)
curl -L -o work/data/wikitext2_test_head.txt https://raw.githubusercontent.com/Nathanw1014/strix-halo-llamacpp/master/tools/prompts/prose-32k-wikitext.txt
python3 sim/2026-12-07_run10_lm_head/prep_data.py          # windows -> work/data/run10_seqs.npz, data_info.json
python3 sim/2026-12-07_run10_lm_head/capture.py FP          # h for FP layers   (5 min)
python3 sim/2026-12-07_run10_lm_head/capture.py N3.0        # h for N3.0 layers (8 min)
python3 sim/2026-12-07_run10_lm_head/capture.py D4          # h for dense INT4 layers (2 min)
python3 sim/2026-12-07_run10_lm_head/head.py                # every head variant -> results.json (23 min)
python3 sim/2026-12-07_run10_lm_head/head_cycle.py          # KV260 head times -> cycle_results.json (2 min)
cd sim/2026-12-07_run10_lm_head && python3 charts.py && python3 tables.py
```

## Inputs
- Model: Qwen3-0.6B BF16 (repo release, sha256-checked). Layers: `model/qwen3np.py` with the Run-7 datapath (`sim/2026-12-06_run7_qwen3_perlayer/run7lib.py`).
- Text (`data_info.json`): WikiText-2 raw test, first 131 KB (same public copy as Run 7, sha256 c102257d…).
  - eval: windows 0–7 (Run-7 eval set) + **24–55 (new)** = 40 × 128 tokens; positions 16, 18, …, 126 → 2 240 scored positions;
  - calibration windows 8–23: only used to pick the static hot-column lists;
  - code (domain shift): 12 windows of numpy `lib/_function_base_impl.py` → 672 positions.
- Layer configs: FP (isolates the head), uniform nested N3.0 (thesis point), dense INT4 D4 (baseline).

## Head variants (`head.py`, `headlib.py`)
| Name | What |
|---|---|
| FP / A8 | FP head; INT8 x with FP weights (the activation-quantisation floor) |
| I8n | nested INT8 head (t + r/16, every column refined) = the A3.1 head |
| I4 | dense INT4 head |
| Hot16/64/128 | I4 + a **static** keep-list of k columns at 8 b (the columns most often in the per-token top-k on calibration text) |
| Dyn6.25/12.5/25 | I4 + the **per-token** top p % columns at 8 b (hardware scan; M1 with N_any = d) |
| N3.0…N5.0, S2.0…S3.5 | the layer menu applied to the head |
| 2P:<screen>+K | **two-pass head**: pass 1 = <screen> on all rows; pass 2 recomputes the pass-1 top-K rows at nested INT8 from a row-major copy (q = 16t + r, 1 B/w) and replaces their logits |

## Metrics
KL(P_ref ‖ P_variant) in nats, where ref = FP layers + FP head; top-1 agreement with the reference argmax; PPL on the true
next token; for two-pass heads, recall = P(reference argmax ∈ pass-1 top-K).

## Results (see `tables.md`)
- Head-input h is heavy-tailed: max/rms median 14.6, kurtosis 63, the top 16 channels hold 53 % of Σh² [meas]. INT8 x alone costs KL 0.004 (A8).
- Head only (FP layers, wiki / code KL): I8n 0.0043 / 0.0026 at 9.85 ms; I4 0.047 / 0.030 at 4.96 ms; N3.0 0.035 / 0.022 at 3.83 ms.
- Dynamic per-token 8-b columns beat a static keep-list at equal bytes (Dyn6.25 0.0158 vs Hot64 0.0177; Dyn12.5 0.0125 vs Hot128 0.0160).
- Two-pass: the screen's top-8 contains the reference argmax in ≥ 99.2 % of positions; with K ≥ 32 in 100 % for every screen (FP layers). Top-1 agreement equals the INT8 head's (0.959 / 0.975) for every screen with K ≥ 32. 2P:N3.0+128: 0.0087 / 0.0048 at 3.84 ms [sim + est].
- End to end with N3.0 layers (KL wiki / code; tok/s nominal): INT8 head 0.236 / 0.147, 46.6 tok/s; INT4 head 0.272 / 0.174, 60.4; **2P:N3.0+128 0.241 / 0.149, 64.8 tok/s**. Dense INT4 + INT8 head: 0.486 / 0.296, 40.9 tok/s.

## Files
`prep_data.py`, `capture.py`, `headlib.py`, `head.py`, `head_cycle.py`, `charts.py`, `tables.py`, `results.json`, `cycle_results.json`, `tables.md`, `data_info.json`, logs, `R10_2…R10_5*.png`, `R10_bytes.png`.
