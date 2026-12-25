# BitSieve Run 38 · 2026-12-25 · AM · NM1: the same engine at the memory side or at the host side

## Summary
- First near-memory result (Khalid's direction of 24 Dec). I placed the unchanged BitSieve engine on either side of a host link and kept everything else equal (DDR, plans, layout, VU). Two models agree: `bs_core` RTL in Verilator with a new link model on the AXI R channel (**672 / 672 jobs and 10 / 10 real LM-head runs bit-exact**), and the cycle-level token model on real Qwen3-0.6B plans [sim].
- **With one DDR channel, the memory side wins only when the link is slower than the DDR's sustained rate** (≈ 16 GB/s for the KV260 DDR4 in the token model, 14 GB/s in the RTL bench), or when the link adds about 1 µs or more of round-trip latency. At 4 GB/s: 59.1 tok/s memory side vs 16.4 host side (ctx 512); at ≥ 16 GB/s and no extra latency both reach about 61.5–62.1 tok/s.
- **Attention has to move with the engine.** If the KV cache is read across the link (MEM-A), the memory side loses most of its gain at long context: 13.4 tok/s at 4 GB/s and ctx 4096, against 33.4 with the KV stream memory side (MEM-B) [sim].
- Link bytes per token: host side 246 MB (ctx 512) / 454 MB (ctx 4096); memory side 3.3 MB, of which 83 % are y returned as 64-bit words. Narrowing y (fp16 / INT8 after a memory-side final scale) would give about 1.3 MB [est].
- Consequence for the thesis: with one engine behind one channel the near-memory gain is a pure link effect. A bandwidth gain needs several units, one per rank or DIMM (BACKLOG NM2, next).

## What I did
- Decisions (unattended): INPUTS asked to copy the newer repo BACKLOG to the project and to pause VU / sampling work, so the planned Run-38 VU element pass was dropped. The first unchecked item of the new order is **NM1, placement study**; done here. The prior result in BitSieve-FPGA-LLM-Decoding (`research/nmp`) could not be re-read in this run, because the scheduled session's GitHub access covers only `my-fyp`; I quote it from BACKLOG only. Not a Saturday: Week 3–4 digest Sat 26 Dec PM.
- Placements (same buffers, layout and scheduler, rule taken from the ChatGPT repo's study):
    - **HOST**: engine + VU at the host; every planned weight byte, the head screen, the pass-2 rows and the KV cache cross the link.
    - **MEM-A**: matrix engine + LM head (both passes) next to the DDR; the host keeps the VU and attention. Link: descriptor + x + s_x in, y out, and the KV stream.
    - **MEM-B**: as MEM-A, but the KV stream and the attention MACs are also memory side. Link: + q and new k / v in, attention output out.
    - Link = a rate limit in series with the DDR + an extra round-trip delay (RTT). MEM-A/B link transfers are serial with the engine (upper bound on their cost), one RTT per matrix.
- E1, RTL (`sim/2026-12-24_board_shell/cpp/bench.cpp`): new environment variables `LINK_BPC` (bytes per cycle on the R channel) and `LINK_LAT` (extra cycles on every read), default off, and a new mode `bench place`. `sim/2026-12-25_run38_nm_placement/rtl_sweep.sh`: 3 real Qwen3-0.6B matrices (L0 qkv N3.0, L13 o N3.5, L27 down S2.5) + 3 synthetic Run-8 cases × 11 link rates (1–24 GB/s) × 5 latencies (0–2 µs) × 2 seeds. `rtl_head.sh`: the real LM head (S2.0 + K 512, one descriptor) at 10 link settings.
- E2, token model (`token_place.py`): Run-9 cycle model on real plans of 2 decode positions; host side gets DDR rate min(DDR, link) and latency 300 ns + RTT; Run-11 VU model for the rest of the token; N3.0 and dense-INT4 layers, ctx 512 and 4096, 13 link rates × 5 RTTs. The no-link case reproduces the A3 point (62.1 vs 62.2 tok/s; the head plan uses a proxy input, see caveats).
- `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → R38.2, R38.3; `tools/runs/r38_fig1.py` → R38.1 (F1).
- Board-shell quick regression re-run with the changed bench (link off): PASS (see below).

## Results

**E1, RTL: cycles relative to the engine with no link** (nominal bench DDR = 54 B/cycle = 13.5 GB/s; 4 B/cycle = 1 GB/s)

| case | beats | no-link cycles | 2 GB/s host / mem | 4 GB/s | 8 GB/s | 12 GB/s | 16 GB/s | host equal from |
|---|---|---|---|---|---|---|---|---|
| real L0 qkv N3.0 | 50 176 | 16 137 | 6.30 / 1.14 | 3.17 / 1.07 | 1.63 / 1.03 | 1.12 / 1.02 | 1.00 / 1.02 | 56 B/cycle |
| real L13 o N3.5 | 58 368 | 19 079 | 6.19 / 1.07 | 3.13 / 1.03 | 1.61 / 1.02 | 1.10 / 1.01 | 1.00 / 1.01 | 56 |
| real L27 down S2.5 | 62 976 | 20 676 | 6.17 / 1.07 | 3.12 / 1.03 | 1.60 / 1.02 | 1.13 / 1.01 | 1.00 / 1.01 | 56 |

With +2 µs link latency the host side stays at 2.05–2.11× even at 16 GB/s; +0.5 µs costs 0–2 % [sim]. Memory-side link bytes per matrix: 10–17 KB (y dominates); host side 0.83–1.04 MB.

**E1b, real Qwen3-0.6B LM head through bs_core (one descriptor, 2.55 M beats)** [sim, real weights]

| link | extra latency | ms at 250 MHz | pass 2 cycles | token |
|---|---|---|---|---|
| none | 0 | 3.029 | 10 035 | row 311 ' to' |
| 4 GB/s | 0 | 10.208 | 33 373 | 311 |
| 8 GB/s | 0 | 5.107 | 16 780 | 311 |
| 12 GB/s | 0 | 3.406 | 11 235 | 311 |
| 16 GB/s | 0.5 / 1 / 2 µs | 3.036 / 4.038 / 6.429 | 11 610 / 16 276 / 26 115 | 311 |

**E2, token model (N3.0 layers + S2.0/K512 head), tok/s** [sim]

| ctx | placement | 1 GB/s | 4 GB/s | 8 GB/s | 16 GB/s | 32 GB/s | 16 GB/s + RTT 1 µs | link MB / token |
|---|---|---|---|---|---|---|---|---|
| 512 | HOST | 4.2 | 16.4 | 32.2 | 61.5 | 62.1 | 47.7 | 246 |
| 512 | MEM-A | 21.2 | 44.5 | 54.5 | 61.4 | 61.8 | 59.0 | 33 |
| 512 | MEM-B | 51.5 | 59.1 | 60.6 | 61.3 | 61.7 | 60.8 | 3.3 |
| 4096 | HOST | 2.2 | 8.8 | 17.5 | 34.1 | 34.3 | 26.7 | 454 |
| 4096 | MEM-A | 3.9 | 13.4 | 22.5 | 34.1 | 34.2 | 29.8 | 242 |
| 4096 | MEM-B | 30.8 | 33.4 | 33.8 | 34.1 | 34.2 | 33.9 | 3.3 |

- No link: 62.1 / 34.3 tok/s (ctx 512 / 4096). Above 16 GB/s with no extra latency, MEM-B is 0.1–1.0 % slower than HOST (its serial x / y transfers).
- Dense-INT4 layers (same head): host side needs the link a bit more (52.4 tok/s no link; 13.5 at 4 GB/s host side vs 50.2 MEM-B). Column choice still pays on the host side, because it cuts the link bytes: 246 MB vs 303 MB per token at ctx 512.
- Agreement of the two models: the crossover is the DDR rate of each model (16.2 GB/s token model, 13.5 GB/s bench → host equal from 14 GB/s); latency hurts the host side from about 1 µs RTT in both (4 HP ports × 16 outstanding 256-B reads = 16 KB in flight).

**Caveats.** One channel and one engine only; the head pass 1 in E2 is planned on a proxy input (layer-27 input-norm activation; the real final-norm input is not stored); serial link transfers on the memory side are pessimistic; the link is idealised (rate + delay, no packet overhead or credits); no board measurement. The ChatGPT repo's crossover (≈ 7 GB/s, Ramulator, BACKLOG note) is not directly comparable: different DDR and host models, not re-read here.

## Design changes
- None to the RTL datapath or the interfaces. A3 edited (version line, new §9 "Run 38: placement" table, §11 item 9, §12) in the project and in the repo `docs/`.
- New verification hook: host-link model in the board-shell bench (`LINK_BPC`, `LINK_LAT`, `bench place`), the software twin of NM4 (link emulator on the KV260).
- Proposed for NM3 (A4 draft): attention (KV stream + MACs) stays memory side with the engine; y crosses the link narrowed after a memory-side final scale; one link round trip per matrix is affordable (112 per token).

## New in this run
- **CENT** (Gu et al., ASPLOS 2025, [arXiv 2502.07578](https://arxiv.org/abs/2502.07578)): GPU-free LLM inference on CXL memory devices with near-bank processing units; 2.3× throughput and 2.3× less energy than GPU baselines at similar power. Why it matters: the strongest recent "whole decoder near memory" design; our Run-38 finding (attention must be memory side) matches its choice of keeping all of decode in memory.
- **Hermes / NDP-DIMM** (Liu et al., ICT-CAS, [arXiv 2502.16963](https://arxiv.org/abs/2502.16963)): GPU + NDP-DIMMs; the DIMMs run the GEMV of "cold" neurons and attention, PCIe 4.0 between them, 13.75 tok/s for LLaMA2-70B on consumer hardware. Why: the closest DIMM-level split to BitSieve's NM2 / NM3 question; their split is static (hot / cold neurons), ours is per token by |x|.
- **L3** (Liu, Chen et al., SJTU, [arXiv 2504.17584](https://arxiv.org/abs/2504.17584)): DIMM-PIM with rank-level PUs on the buffer chip and bank-level PUs for decoding attention and the KV cache; up to 6.1× over HBM-PIM. Why: shows how attention maps onto ranks and banks and how results are collected per rank, input for NM2.
- **PNM KV-cache management for 1M tokens** (Hanyang Univ. + Samsung, [arXiv 2511.00321](https://arxiv.org/abs/2511.00321)): KV-cache page selection and attention in PNM inside CXL memory modules, FC layers on the GPU; GPU–PNM transfer size stays constant with context. Why: independent support for MEM-B over MEM-A (KV traffic must not cross the link).
- Added to BACKLOG "Ideas to evaluate" (NM5 related work).

## Figures
<!-- FIGURES -->

## What I need from Khalid
- Nothing new for this run. Still open: Vivado OOC results (`fpga/README.md` step 1), the meaning of "near-memory" for the thesis (now with data: one unit per channel gains only when the link is slower than the DDR; proposal stays one unit per rank / DIMM), and read access for the scheduled runs to `BitSieve-FPGA-LLM-Decoding` if you want its NM numbers compared line by line.

## Next steps
- Run 39: NM2, one unit per rank / DIMM: Ramulator 2.1 with 1 / 2 / 4 / 8 units, rows of each matrix split over the units, x and plan broadcast, y collection; real Qwen3 plans; baselines dense near-memory units and one host-side engine on a shared channel.
- Then NM3 (A4 host / memory split, F6 figure) and NM4 (the bench link model as an RTL block on the KV260).
- Week 3–4 digest: Sat 26 Dec PM.

## Sources
- CENT: https://arxiv.org/abs/2502.07578
- Hermes (NDP-DIMM): https://arxiv.org/abs/2502.16963
- L3 (DIMM-PIM): https://arxiv.org/abs/2504.17584
- PNM KV cache for 1M-token inference: https://arxiv.org/abs/2511.00321
- Code and data: `sim/2026-12-25_run38_nm_placement/`, `sim/2026-12-24_board_shell/cpp/bench.cpp`, `tools/runs/r38_fig1.py`.
