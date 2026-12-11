# Run 18 (2026-12-11 PM): Gumbel mode on the S2.0 screen + an execution trace (CRC-32 per layer) for the board demo

Questions:
1. BACKLOG "Gumbel mode with the S2.0 screen" (Run 17): A3 Gumbel mode (full-vocabulary temperature sampling: noise added
   to y_int before the top-K tracker, VU argmax(z/T + g) over the K refined rows) was checked only with the N3.0 screen.
   Is it still exact with the cheaper S2.0 screen that normal mode uses since Run 17, and at which K?
2. BACKLOG idea "output hash for the board demo" (Run 16): how can the KV260 run be compared with the golden model token by
   token without dumping vectors, and does such a check catch small faults that the generated tokens hide?

Labels: sampling and trace results are **measured** in the golden model on **real Qwen3-0.6B weights** with every block at
spec (Run-17 capture: N3.0 layers + §7.5 VU + K smoothing); tracker load is **simulated** (golden timed tracker); tok/s are
**simulated** (Run-17 head_time.json, Run-11 full-token model).

## Commands (repo root; needs `bash scripts/get_qwen3.sh`, the WikiText-2 copy (Run 15 README), Run-15 `kcal.py`, Run-17 `capture.py`)
```
python3 sim/2026-12-10_run15_vu_formats/kcal.py               # K-smoothing factors -> work/run15/kmax.npy (2 min)
python3 sim/2026-12-11_run17_head_screen/capture.py           # spec head inputs -> work/run17/ (5 min)
ND=24 python3 sim/2026-12-11_run18_gumbel_s2/gumbel_s2.py     # E1 (~18 min, ~3 GB) -> gumbel_s2.json, work/run18/ranks.npz
python3 sim/2026-12-11_run18_gumbel_s2/tracker_gumbel.py      # E2 (~3 min) -> tracker_gumbel.json
NGEN=16 python3 sim/2026-12-11_run18_gumbel_s2/trace_hash.py  # E3 (~30 min, ~3.5 GB) -> trace_hash.json, trace_A.hex, trace_B.hex
FAULTS=F4 NGEN=16 python3 sim/2026-12-11_run18_gumbel_s2/trace_hash.py  # E3b: fault F4 merged into trace_hash.json (6 min)
python3 sim/2026-12-11_run18_gumbel_s2/charts.py              # R18_2 .. R18_4
python3 tools/runs/r18_fig1.py                                # R18.1 (F5) -> diagrams/daily/
```
Do not run E1 and E3 at the same time on a 6–7 GB machine.

## Experiments
- **E1 `gumbel_s2.py`**: 1 980 positions (WikiText-2 tokens 3072–4607 as 3 × 512 + numpy source 0–511, positions 16–510),
  24 noise draws per position, T = 0.7 / 1.0 / 1.5, screens N3.0 (A3 Gumbel mode until now), S2.5, S2.0 (A3 normal mode).
  Noise = golden segmented ROM (b = 6) + `gn_scale_csr` / `gn_noise` / `gn_key`, driven by an ideal 32-bit uniform (numpy PCG64)
  instead of Speck32/64 (equal statistics, Run 14). Reference = argmax over ALL rows of fp32(z/T) + g·2⁻¹¹ (the same noise),
  z = INT8 pass-2 logits. Hardware token ≠ reference iff the reference winner's rank in the perturbed screen order is ≥ K,
  so one rank per draw gives P(differ) for every K; the literal golden path (Speck, `gumbel_unit_seg`, `topk_reference`,
  `vu_gumbel_pick`) is asserted against the rank rule once per window, screen and T (36 checks).
  P(differ) bounds TV(hardware, full-vocabulary ROM sampler) from above; Run 14's exact TV of the ROM sampler (seg6
  5.3·10⁻⁵ mean) completes the bound to softmax(z/T).
- **E2 `tracker_gumbel.py`**: golden timed tracker (FIFO 8, 8-cycle inserts) on real Gumbel keys (Speck noise), 8 positions,
  N3.0 vs S2.0 tile period, K = 32 / 128 / 512, T = 1.0 / 0.7.
- **E3 `trace_hash.py`**: proposed trace log: per decode step 30 words = CRC-32 (IEEE, = zlib.crc32; a bit-serial model of the
  32-b/cycle unit is checked against zlib) of each layer's output h2 (1 024 fp32 words), HEAD = CRC-32 of the K row ids ‖ z
  bits, and the token. Golden logs for prompts A / B (16 greedy tokens, head S2.0 + K = 512) → `trace_A.hex`, `trace_B.hex`.
  Three planted faults on prompt A (F1: +1 LSB on one reduce output of layer 13 down; F2: one VU rmsnorm lane one ulp low in
  layer 5; F3: one row of layer 20 gate;up off by x₀; F4: one VU residual-add lane one ulp low in layer 5): do the tokens change, and which trace word differs first?

## Files
gumbel_s2.py, tracker_gumbel.py, trace_hash.py, charts.py, README.md, gumbel_s2.json, tracker_gumbel.json, trace_hash.json,
trace_A.hex, trace_B.hex, tables.md, *.log, R18_2_rank_ccdf.png, R18_3_rank_vs_K.png, R18_4_trace_faults.png.
Rank arrays stay in `work/run18/` (git-ignored).
