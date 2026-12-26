# Run 40 (2026-12-26 AM): NM3, architecture draft A4 (host side vs memory side, packets)

Third near-memory item (BACKLOG NM3). Runs 38–39 placed the engine and attention memory side and gave every rank /
DIMM its own unit (row slices). This study decides **what else moves into the units**, **what crosses the host link
and in which format**, and **where the plan is made**, then writes the result down as the A4 draft
(`docs/A4_BitSieve_NearMemory_Draft.md`).

**Labels.** E2: [sim] Run-39 token model (`../2026-12-25_run39_nm2_ranks/nm2_token.py`, no link: cycle-level engine
on real Qwen3-0.6B plans, Qwen3-4B / 8B shapes with proxy activations, Run-11 VU, attention by kv head) + a per-packet
link model defined in `a4_packets.py`; P0 reproduces Run 39 exactly (341.3 / 38.9 tok/s). E1, E1b, E1c: [meas] real
Qwen3-0.6B weights, numpy model (`model/qwen3np.py`), Run-7 text windows (8 wiki + 4 code × 128 tokens, positions
4..127), KL to the FP model. Nothing is a board measurement.

| file | what |
|---|---|
| `a4_packets.py` | E2: placements P0–P4 × N 1–8 × 3 models × N3.0 / D4 × ctx 512 / 4096, link-rate × RTT sweep, x broadcast / unicast, plan in unit / from host -> `a4_packets.json` (1 s) |
| `ynarrow.py` | E1: link formats for y (fp32, fp16, bf16, INT8 per unit slice, INT8 per token) with FP weights + INT8 x -> `ynarrow.json` (9 min) |
| `ydiag.py` | E1c: same formats without INT8 x, and fp32 last-bit noise (control) -> `ydiag.json` (3 min) |
| `colsplit.py` | E1b: o / down split by input columns over 8 units (per-slice INT8 scale + budget scan), N3.0 weights -> `colsplit.json` (8 min) |
| `run_quality.sh` | E1 then E1b (one at a time: each needs ≈ 2.8 GB RAM) |
| `analyse.py`, `charts.py` | `analysis.json`, `tables.md`, R40_2, R40_3 |

Placements (each adds to the one before; P4 replaces P3's o / down handling):
- **P0** Run 39: weights, plans, lanes, reduce, top-K, pass 2, attention in the units; the host does every element-wise
  step; y returns as 64-b words; q / k / v go back to the units; 5 round trips per layer.
- **P1** final scale in the unit → y as fp16; attention output fp16; head returns only the K refine words.
- **P2** head-aligned qkv rows (unit holds q heads 2g, 2g+1, k head g, v head g): q/k norm, RoPE, q8, KV append and
  attention in the unit; qkv y never crosses; 4 round trips per layer.
- **P3** gate / up rows paired: SiLU(g)·u in the unit, F values out instead of 2F.
- **P4** o and down split by input columns (Megatron-style, as LoL-PIM does for Proj / FFN2): no broadcast of their
  inputs, N partial y of H values each summed at the host; 2 round trips per layer.

## Commands (repo root)
```
bash scripts/get_qwen3.sh; pip install --break-system-packages "tokenizers<0.23"
curl -L -o work/data/wikitext2_test_head.txt https://raw.githubusercontent.com/Nathanw1014/strix-halo-llamacpp/master/tools/prompts/prose-32k-wikitext.txt
python3 sim/2026-12-06_run7_qwen3_perlayer/prep_data.py          # work/data/run7_seqs.npz
python3 sim/2026-12-26_run40_nm3_a4/a4_packets.py                 # needs ../2026-12-25_run39_nm2_ranks/nm2_engine.json (in git)
bash sim/2026-12-26_run40_nm3_a4/run_quality.sh; python3 sim/2026-12-26_run40_nm3_a4/ydiag.py
python3 sim/2026-12-26_run40_nm3_a4/analyse.py; python3 sim/2026-12-26_run40_nm3_a4/charts.py
python3 tools/runs/r40_fig1.py && node tools/drawio/render_dv.js diagrams/daily diagrams/daily/R40_1_A4_Host_Memory_Split_F6.drawio
```

## Results (all in `tables.md`)
- N = 8, ctx 512, shared DDR4-channel link (16.2 GB/s, RTT 100 ns): Qwen3-0.6B P0 341.3 → P1 358.0 → P2 361.1 →
  **P3 362.5 tok/s** (no link 369.5), link 3.39 → 0.67 MB per token, 141 → 113 round trips; P4 345.5 (partials N·H).
  Qwen3-8B 38.9 → 39.9 (no link 40.2), 13.0 → 2.7 MB.
- Slow link (2 GB/s, N = 8): Qwen3-0.6B P0 226 → P3 328 tok/s (+45 %); Qwen3-8B 32 → 38.
- P3 options: x unicast instead of broadcast 351.4 (−3 %); plan made at the host and sent 361.1 (−0.4 %).
- Link format, FP model (E1c): y fp16 KL 2·10⁻⁶, bf16 8·10⁻⁵, INT8 per unit slice 0.011.
  With INT8 x (E1): fp16 / bf16 within the spread (wiki 0.032 / 0.035 vs 0.037), INT8 per unit slice +25 % (wiki) /
  +37 % (code), INT8 per token +79 % / +89 %. Control: fp32 last-bit noise alone moves the INT8-x model by KL 0.033.
- Column split of o / down (E1b, N3.0): KL 0.239 / 0.234 → 0.258 / 0.235 (fp32 partials), 0.248 / 0.254 (fp16);
  +1 … +9 %, no gain, and slower at N = 8 → rejected.

## Caveats
- Element-wise VU time is kept at the Run-11 host value in every placement (conservative: moved steps run on 1/N of
  the data in each unit, but each unit then needs its own element lanes).
- Engine time of P4's column-split o / down is taken from the row-slice simulation (same bytes per unit) [est].
- The INT8-x forward is sensitive to last-bit changes (E1c), so KL differences of a few % between link variants are
  within its spread; only the INT8-y losses are clearly above it.
- 4B / 8B use proxy activations (Run 39); the rank-broadcast write is not in JEDEC DDR4 (Run 39).
