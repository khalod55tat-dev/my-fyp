# BitSieve Run 39 · 2026-12-25 · PM · NM2: one BitSieve unit per rank / DIMM

## Summary
- Second near-memory item. Every rank / DIMM gets its own BitSieve unit (the A3 KV260 engine on the rank's own 64-b data path), the rows of every matrix are split over the units, and the host keeps the element-wise VU and talks to the units over the shared DDR4 channel [sim].
- **Rank-level units give the bandwidth the host cannot see.** Qwen3-0.6B at ctx 512: one engine on the channel 62.2 tok/s, N = 8 units **341 tok/s (5.5×)**; Qwen3-8B (proxy activations) 5.4 → **38.9 tok/s (7.2×)**. Larger models scale better because fixed per-matrix costs (front-end, drain, host VU, link) weigh less [sim].
- **Rows must be cut as short row slices, not dealt out as whole 1 024-row tiles.** o and down have one tile, so whole tiles leave 72 % of the unit-time idle at N = 8 on Qwen3-0.6B (145 vs 341 tok/s). Proposed for A4: a per-descriptor tile height h.
- **Column choice still pays inside each unit**: BitSieve N3.0 over dense INT4 at N = 8 is 1.08× (0.6B), 1.20× (4B), 1.23× (8B), against 1.18 / 1.26 / 1.27× with one unit.
- Ramulator 2.1 says short slices cost no DRAM efficiency (94.0 % of peak at h 1 024, 94.8 % at h 128 on one unit's real stream). The Run-9 run-start rule used in the tables is pessimistic there, so the tables are a lower bound (1–4 % lower).

## What I did
- Decisions (unattended): the top unchecked near-memory item is **NM2**; I also folded in "overlap the x / y transfers" (as a link mode). Not a Saturday: the Week 3–4 digest is Sat 26 Dec PM. No catch-up needed (Run 38 complete at cc1e071 / de0290e). Push check: OK.
- Model of one unit (`sim/2026-12-25_run39_nm2_ranks/nm_cycle.py`): the Run-9 cycle-level engine model with a tile height h. A unit that holds h rows of a tile reads h/2 B per selected column (2 planes) and h B of scales per group; reads ≤ 256 B; drain and reduce h / 4 cycles. At h = 1 024 it gives exactly the Run-9 cycles (self-test).
- E1 (`nm2_engine.py`): Qwen3-0.6B (real plans, token 0, 28 layers), Qwen3-4B and Qwen3-8B (shapes from their `config.json`; **proxy activations** = 0.6B activations concatenated, 7 sampled layers) × N3.0 / dense INT4 × N = 1, 2, 4, 8 × row / tile policy × two DRAM rules. The units are identical, so the busiest unit is simulated.
- E2 (`ram_check.py`): Ramulator 2.1 built from GitHub (DDR4-2400R, 8 Gb x8, 64-b channel = one rank, FR-FCFS, open row, MOP4CLXOR) on one unit's real read stream (layers 0 / 13 / 27, all four matrices) at h = 1 024 … 128.
- E3 (`nm2_token.py`): Run-11 VU model for the rest of the token; attention split by kv head (8 / N per unit, own KV stream); LM head with tiles round robin, **each unit keeps its own top-K (K 512) and refines it, the host takes the best of N·K refined logits** (exact: the union contains the global top-K). Link: shared channel 16.2 GB/s, RTT 100 ns; per matrix descriptor + x (rank broadcast) in, y rows (64-b words) out, one round trip. Sweeps: link rate 2–64 GB/s, RTT 0.1–1 µs, x unicast, y as fp16, serial vs overlapped y.
- `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → R39.2, R39.3; `tools/runs/r39_fig1.py` → R39.1 (F2).

## Results

**Tokens per second, ctx 512, shared DDR4-channel link** [sim; 4B / 8B: proxy activations]

| model | point | HOST (1 engine on the channel) | N=1 | N=2 | N=4 | N=8 | N=8 / HOST |
|---|---|---|---|---|---|---|---|
| Qwen3-0.6B | N3.0 | 62.2 | 61.4 | 115.8 | 204.5 | 341.3 | 5.49× |
| Qwen3-0.6B | dense INT4 | 52.4 | 51.8 | 99.3 | 182.1 | 315.4 | 6.02× |
| Qwen3-4B | N3.0 | 9.7 | 9.7 | 18.8 | 36.2 | 67.3 | 6.90× |
| Qwen3-4B | dense INT4 | 7.7 | 7.7 | 15.1 | 29.3 | 56.0 | 7.24× |
| Qwen3-8B | N3.0 | 5.4 | 5.4 | 10.6 | 20.6 | 38.9 | 7.23× |
| Qwen3-8B | dense INT4 | 4.2 | 4.2 | 8.4 | 16.4 | 31.5 | 7.46× |

ctx 4096 (N3.0): Qwen3-0.6B HOST 34.3 → N = 8 219.3; Qwen3-8B 4.6 → 33.5 tok/s [sim].

**Where the time goes, N3.0, ctx 512 (ms per token)** [sim]

| model | N | matrices | attention | head | host VU | link | total |
|---|---|---|---|---|---|---|---|
| Qwen3-0.6B | 1 | 11.35 | 1.90 | 2.66 | 0.17 | 0.22 | 16.30 |
| Qwen3-0.6B | 8 | 1.74 | 0.27 | 0.37 | 0.33 | 0.22 | 2.93 |
| Qwen3-8B | 1 | 170.25 | 4.78 | 10.17 | 0.54 | 0.82 | 186.56 |
| Qwen3-8B | 8 | 21.93 | 0.65 | 1.41 | 0.86 | 0.82 | 25.68 |

- At N = 8 on the small model, the matrices scale 6.5× (not 8×: front-end and per-tile fixed cycles do not shrink with h) and the host VU + link become 19 % of the token. The host VU grows with N because tile-streamed post-processing has fewer tiles to hide behind.
- BitSieve / dense falls with N for the small model (1.18 → 1.08×) for the same reason: the bytes shrink with N, the fixed cycles do not.

**Row policy and DRAM rule, N3.0, ctx 512 (tok/s)** [sim]

| model | N | row slices | row slices, no run-start loss | whole tiles | whole tiles: idle unit-time |
|---|---|---|---|---|---|
| Qwen3-0.6B | 4 | 204.5 | 210.1 | 123.5 | 52 % |
| Qwen3-0.6B | 8 | 341.3 | 354.8 | 145.4 | 72 % |
| Qwen3-8B | 4 | 20.6 | 21.0 | 19.8 | 4 % |
| Qwen3-8B | 8 | 38.9 | 39.9 | 29.5 | 28 % |

**Ramulator 2.1, one unit's real stream** [sim]: N3.0 94.0 / 93.8 / 94.2 / 94.8 % of 19.2 GB/s at h = 1 024 / 512 / 256 / 128 (4 345 contiguous runs; 1 940 → 242 B per run; row hits 82 → 73 %); dense INT4 93.6–94.6 %. The Run-9 rule (0.845 × peak + 3.77 ns per run) gives 81.9 → 67.5 % for N3.0: it was calibrated on 256-B chunks and over-charges short runs. FR-FCFS with 64 reads in flight hides the row misses.

**Shared host link, N = 8, N3.0** [sim]: Qwen3-0.6B 226 / 280 / 318 / 341 / 354 / 361 tok/s at 2 / 4 / 8 / 16.2 / 32 / 64 GB/s; RTT 1 µs −4 %; y as fp16 +5 % at 16.2 GB/s (+30 % at 2 GB/s); x sent N times instead of broadcast −3 % at 16.2 GB/s. Qwen3-8B loses at most 21 % even at 2 GB/s. Link bytes per token stay ≈ 3.3 MB (0.6B) / 13 MB (8B) for any N, because the rows are split, not copied. Overlapping y with later tiles saves nothing at N = 8 on the small model (one tile per unit).

**Plan made where?** [meas, golden plans] Plan RAM words are 175 KB per token against 201 KB of x; x must reach the lanes anyway, so each unit runs its own front-end + planner (≈ 4.4 k LUT [est, Run 19]) and only x is broadcast. **Head pass 2**: local top-K per unit vs a merged global top-K split K / N (one more round trip): ≤ 1 % difference (341.3 vs 344.7 tok/s at N = 8), so the simpler exact local scheme stays.

**Caveats.** (1) A private rank data path per unit assumes a buffer-chip / rank-level NMP DIMM (RecNMP, L3 style); plain DDR4 DIMMs share the channel bus. (2) x broadcast needs a rank-broadcast write that JEDEC DDR4 does not have (unicast costs 3 %). (3) Qwen3-4B / 8B use proxy activations and 7 sampled layers. (4) LM head pass 1 planned on a proxy input (as Run 38). (5) Identical deterministic units: per-unit DRAM variation is not modelled. (6) No RTL change and no board measurement.

## Design changes
- A3 edited (version line, new §9 "Run 39: NM2" table, §10 Run-39 kit, §11 item 9, §12), in the project and `docs/`.
- **Proposed for A4 (not in the RTL yet):** a per-descriptor **tile height h** (multiple of 64, ≤ 1 024) so a unit can hold a row slice of every matrix; drain and reduce take h / 4 cycles; AGU column stride h / 2 B. Today `bs_lanes` / drain / reduce assume 1 024 rows.
- **Proposed:** plan in every unit (replicated front-end + planner), x broadcast; LM head = local top-K + local pass 2 per unit, host merges N·K refined logits; attention per unit by kv head.
- Note for §9 numbers: the Run-9 run-start penalty is pessimistic for chunks < 256 B (Ramulator).

## New in this run
- **RecNMP** (Ke et al., ISCA 2020, [arXiv 1912.12953](https://arxiv.org/abs/1912.12953)): rank-level near-memory processing on the DIMM buffer chip for recommendation embeddings, each rank's unit reads its own rank. It is the hardware model NM2 assumes (private rank data path) and the standard citation for rank-level parallelism.
- **Sangam** (Kiyawat et al., UVA / UCSD, [arXiv 2511.12286](https://arxiv.org/abs/2511.12286)): CXL-attached DRAM-PIM chiplets for LLM inference; projection weights split along the output dimension with the input broadcast to all chips, attention per head, outputs concatenated at the rank. The same partition as our row slices + kv-head attention, independently chosen; reports 6.4–10.3× decode throughput over an H100.
- **RH+** (Jung et al., [arXiv 2606.05511](https://arxiv.org/abs/2606.05511)): row-hit-aware address stride for HBM-PIM LLM inference (Ramulator 2.0), 8–12× from turning 0 % row hits into 32 MACs per row. Relevant to our layout choice: contiguous column runs keep 73–88 % row hits in E2.
- **AQPIM** (Matsushima et al., Institute of Science Tokyo, [arXiv 2604.18137](https://arxiv.org/abs/2604.18137)): product-quantised KV cache computed in HBM-PIM, one attention head per HBM. Supports splitting attention by head across memory units, as in E3.
- Qwen3 shapes: [Qwen3-4B config](https://huggingface.co/Qwen/Qwen3-4B/blob/main/config.json), [Qwen3-8B config](https://huggingface.co/Qwen/Qwen3-8B/blob/main/config.json).

<!-- FIGURES -->

## What I need from Khalid
- Nothing new is blocking. The open questions in INPUTS stay (Vivado OOC results; what "near-memory" means for the thesis). Run 39 makes question 4 concrete: the proposal "one unit per rank / DIMM, KV260 = one unit" gives 5.5–7.2× at 8 units in simulation, but only with a rank-level NMP DIMM (private rank data path). Please confirm with Dr Arnidza whether this rank-level model is acceptable as the thesis's near-memory target.

## Next steps
- Run 40 (Sat 26 Dec AM): NM3, architecture draft A4 (memory side / host side split, command and result packets, tile height h, rank broadcast), F6 figure. Sat 26 Dec PM: Week 3–4 digest.
- Later: tile height h in the RTL (lanes, drain, reduce, AGU); NM4 link emulator on the KV260.

## Sources
- RecNMP: https://arxiv.org/abs/1912.12953
- Sangam: https://arxiv.org/abs/2511.12286
- RH+: https://arxiv.org/abs/2606.05511
- AQPIM: https://arxiv.org/abs/2604.18137
- Ramulator 2.1: https://github.com/CMU-SAFARI/ramulator2
- Qwen3-4B / 8B configs: https://huggingface.co/Qwen/Qwen3-4B/blob/main/config.json, https://huggingface.co/Qwen/Qwen3-8B/blob/main/config.json
- Earlier work used: Run 9 cycle model (`sim/2026-12-07_run9_cycle_model/`), Run 11 VU model (`model/cycle/bitsieve_vu.py`), Run 38 placement (`sim/2026-12-25_run38_nm_placement/`).
