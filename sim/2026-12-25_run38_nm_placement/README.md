# Run 38 (2026-12-25 AM): NM1 placement study, BitSieve at the memory side vs the host side

First near-memory item (Khalid's direction of 24 Dec). The same engine, plans, DDR model and VU are placed on either side
of a host link; only the link position changes (rule taken from BitSieve-FPGA-LLM-Decoding `research/nmp`: same buffers,
layout and scheduler for both placements).

| placement | what crosses the host link |
|---|---|
| HOST | every planned weight plane, the head screen, the K pass-2 rows, the KV cache (+ 8-B read requests) |
| MEM-A | descriptor + x + s_x in, y (64-b words) out, the KV stream for attention at the host |
| MEM-B | as MEM-A, but attention (KV stream + MACs) is memory side: + q, new k / v in, attention output (fp32) out |

**Labels.** E1 / E1b: [sim, RTL] `bs_core` + board shell in Verilator 5.054, nominal bench DDR model (40–160 cycles,
ARREADY 90 %, RVALID 95 %, 54 B/cycle = 13.5 GB/s), real Qwen3-0.6B matrices (Run-8 cases) and the real LM head (Run-32
case), synthetic Run-8 cases; every job checked bit-exact. Memory side in E1 = the no-link job + link transfer of
descriptor, x and y + one link delay, serial (model, upper bound). E2: [sim] Run-9 cycle-level engine model on real
Qwen3-0.6B plans (2 decode positions, one per prompt) + Run-11 op-level VU model (all Run-11 fixes), KV260 DDR4
19.2 GB/s × 0.845; head pass 1 = S2.0 screen planned on a **proxy input** (layer-27 input-norm activation of the same
position; the real final-norm input is not stored), K 512. The link is a rate limit in series with the DDR plus an extra
round-trip delay (RTT). Nothing here is a board measurement.

## Commands (repo root)
```
pip install --break-system-packages verilator==5.54.0 "tokenizers<0.23"
bash scripts/get_qwen3.sh                                            # weights (git-ignored)
python3 sim/2026-12-07_run9_cycle_model/capture.py                   # work/run9/acts.npz (~1 min)
python3 sim/2026-12-22_run32_refine_core/gen_vectors.py real         # work/run32 (real LM head case, ~1 min)
bash sim/2026-12-25_run38_nm_placement/rtl_sweep.sh                  # E1  -> rtl_sweep.txt (~6 min)
bash sim/2026-12-25_run38_nm_placement/rtl_head.sh                   # E1b -> rtl_head.txt (~2 min)
python3 sim/2026-12-25_run38_nm_placement/token_place.py             # E2  -> token_place.json (~70 s, 2 CPUs)
python3 sim/2026-12-25_run38_nm_placement/analyse.py                 # analysis.json, tables.md
python3 sim/2026-12-25_run38_nm_placement/charts.py                  # R38_2, R38_3
```
The link model lives in `sim/2026-12-24_board_shell/cpp/bench.cpp` (env `LINK_BPC`, `LINK_LAT`; default off, so the
board-shell regression is unchanged) with the new mode `bench place <case>...`.

## Results (details in `tables.md`)
- RTL: **672 / 672 jobs bit-exact**, real head 10 / 10 (token row 311 at every link setting).
- Host side on the RTL: cycles grow as 1 / link rate below the bench DDR rate (L0 qkv: 6.30× at 2 GB/s, 1.63× at
  8 GB/s), equal from 56 B/cycle (14 GB/s); memory side 1.02–1.14× (x / y transfer). Real head: 3.03 ms no link,
  10.2 ms at 4 GB/s, 3.04 / 4.04 / 6.43 ms at 16 GB/s with 0.5 / 1 / 2 µs extra latency.
- Token model, ctx 512: HOST 16.4 / MEM-A 44.5 / MEM-B 59.1 tok/s at 4 GB/s; all ≈ 61.5 at 16 GB/s; no link 62.1.
  RTT 1 µs caps HOST at 47.7 tok/s at any rate. ctx 4096 at 4 GB/s: 8.8 / 13.4 / 33.4.
- Link bytes per token (N3.0): HOST 246 MB (ctx 512) / 454 MB (4096); MEM-A 33 / 242 MB; MEM-B 3.3 MB (83 % y words).

## Caveats
- One channel, one engine: the DDR is the same for both placements, so the study isolates the link. It does not show
  the rank / DIMM parallelism that a near-memory design would add (NM2).
- MEM-A/B link transfers are serial with the engine (no overlap of y with the next tile): pessimistic for the memory side.
- The prior result in BitSieve-FPGA-LLM-Decoding (crossover ≈ 7 GB/s, Ramulator) could not be re-read in this run
  (the scheduled session's GitHub access covers only `my-fyp`); the numbers are quoted from BACKLOG NM1, not compared
  line by line. Our crossover is the DDR's sustained rate (16.2 GB/s in the token model, 13.5 GB/s in the bench).
