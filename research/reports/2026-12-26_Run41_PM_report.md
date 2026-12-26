# BitSieve Run 41 · 26 Dec 2026 · PM · Tile height h in the RTL (+ Weeks 3–4 digest)

Khalid Ahmed Elzubair Ahmed · FYP2, UTM · research run 41 (scheduled, unattended)

Labels: **[sim]** Icarus Verilog 12 RTL with the Run-12 randomised AXI BFM, or a cycle model · **[golden]** golden-model counts · **[est]** Yosys 0.33, not Vivado. Synthetic = random weights; real = Qwen3-0.6B weights × real activations. Nothing ran on a board.

## Summary
- **The tile height h is now in the RTL**: h = 1024 >> hs rows per tile, hs = descriptor w6[27:26] (h 1 024 / 512 / 256 / 128). It is the first RTL change for the near-memory design: NM2 (Run 39) needs every rank unit to hold a row slice of every matrix.
- **30 / 30 bs_core runs bit-exact** at all four heights: 23 synthetic (M0 / M1 / M3, regions moved off 4 KB alignment, 4 with a harsh BFM) and 7 real Qwen3-0.6B cases, including L0 qkv as 32 tiles of 128 rows. At h = 1 024 the cycle counts equal the Run-40 RTL on all 7 Run-8 cases [sim].
- On one engine, a real L13 o matrix takes **14 857 / 14 436 / 14 242 / 15 293 cycles at h 1 024 / 512 / 256 / 128** [sim]. Down to h 256 the shorter drain / reduce tail and better slice fill make it faster. At h 128, one-column runs become 4-beat reads, and 16 outstanding reads per HP port no longer hide the memory latency.
- With 32 outstanding reads, h 128 drops to 14 180 cycles (L13 o) and 29 003 → 27 063 (L0 qkv) [sim]. A KV260 HP port cannot issue more than 16 reads, but a rank unit can. The Run-22 AGU prefetch gains only 0.5 %, so it stays off.
- **Saturday PM: the Weeks 3–4 digest** (Runs 21–41) is a separate PDF.

## What I did
1. **Decision (unattended).** The Saturday PM run owes the combined Week 3–4 digest. For the main item I took the top unchecked near-memory BACKLOG item, "Tile height h in the RTL". The push check passed, and no catch-up was needed (Run 40 is complete at 7d94d9c / 23bb7f1).
2. **Golden model** (`model/golden/bitsieve_a3.py`, new Run-41 section): `pack_image_h`, `agu_h` / `agu16_h`, `run_matrix_h`, `descriptor_h`, `unit_beats_h`. Per column, each plane is h/4 B (h/64 beats), a column is h/2 B and an SC block is h B. At hs = 0 each function equals its Run-8 counterpart (asserted for every hs-0 case).
3. **Vectors** (`sim/2026-12-26_run41_tile_height/gen_vectors.py`): 16 synthetic cases in `vectors/syn/`, with d_out 1 024 = 1 / 2 / 4 / 8 tiles. There are 7 real cases (git-ignored, in `work/run41/real/`): L13 o N3.0 at every h, L0 qkv N3.0 at h 128, L27 down S2.5 at h 256 and L13 gate;up N3.5 at h 512. Every case asserts beat-level replay = int64 GEMV.
4. **RTL** (`rtl/`): `bs_dispatch`, `bs_agu`, `bs_router`, `bs_lanes`, `bs_reduce`, `bs_replay`, `bs_engine`, `bs_ctrl` and `bs_core` gained a 2-bit input `hs` (default 0). The front-end and planner are unchanged, because the plan is per column. The new planted faults are FAULT 16, 17 and FAULT_CTL 15.
5. **Testbench** `sv/tb_core41.sv`: Run-22 tb_core with hs in w6, y expected at y_dst + τ·h + r, and parameters PFP (prefetch) and OUTP (outstanding reads). Scripts: `sv/run_sv.sh` (syn / harsh / real / faults / same), `sv/run_pf.sh`, `sv/run_out.sh`. Analysis: `analyse.py`, `charts.py`. Yosys: `synth/synth.sh`.
6. **CI check**: `scripts/ci_sv.sh` parts 1, 2 and 4 rerun locally on the new RTL (`ci_local.txt`). Part 3 (the 30-minute SoC firmware layer) was not rerun.

## Results

**Verification [sim].**

| Set | Runs | Result |
|---|---|---|
| synthetic, nominal BFM, 2-descriptor chain (seed 1, + 3 seed-2 runs) | 19 | all bit-exact, counters = golden |
| synthetic, regions moved off alignment, harsh BFM | 4 | all bit-exact |
| real Qwen3-0.6B (L13 o × 4 heights, L0 qkv h 128, L27 down h 256, L13 gu h 512) | 7 | all bit-exact |
| h = 1 024: Run-22 tb_core, Run-40 RTL vs Run-41 RTL, 7 Run-8 cases | 7 + 7 | cycle lines identical, all PASS |
| prefetch PF 1 / 2 on the real cases | 10 | all bit-exact |
| FAULT 16 (router ignores hs), FAULT_CTL 15 (y tile stride 1 024) | 4 + 4 | FAIL at h < 1 024, PASS at h = 1 024 (as expected) |
| FAULT 17 (drain always 256 addresses) | 4 | results still exact (extra drain cycles add zeros to unread partial-y addresses); visible only in cycles: +33 % on syn_m0_d256 at h 128 |

**One engine, real L13 o (N3.0, 1 024 × 2 048), nominal BFM [sim].**

| h | cycles | AXI reads | beats per read | port util | 32 outstanding | Run-39 model (rel.) |
|---|---|---|---|---|---|---|
| 1 024 | 14 857 | 3 136 | 16.0 | 0.84 | 14 843 | 1.000 |
| 512 | 14 436 | 3 136 | 16.0 | 0.87 | – | 0.950 |
| 256 | 14 242 | 3 736 | 13.4 | 0.88 | 14 247 | 0.921 |
| 128 | 15 293 | 5 144 | 9.8 | 0.82 | 14 180 | 0.912 |

- **Why h 128 is slower.** The bytes do not change, but a 1-column run at h 128 is 64 B: P0 and P1 make one 4-beat read. With 16 reads in flight per port that is about 64 beats, which is less than the BFM's 40–160-cycle latency. With 32 outstanding, h 128 is 4.6 % faster than h 1 024 [sim]. L0 qkv at h 128 behaves the same way (29 003 → 27 063).
- **Model check.** The Run-39 cycle model counts reads only through DRAM bandwidth and a latency bound, so it sees h 128 as 9 % faster. The RTL with 16 outstanding reads disagrees (+3 %). The Run-39 rank-unit numbers therefore assume a unit that allows ≥ 32 outstanding reads. The KV260 prototype of one unit is capped at 16 by the HP ports.
- **Small matrices** (synthetic, d_in 256 = 2 units per tile): 3 311 → 1 903 cycles at h 1 024 → 512, because 2 tiles fill all 4 slices. This is the slice-fill effect behind NM2's "rows must be sliced", now seen in RTL [sim].
- **Prefetch.** PF 2 changes L13 o h 128 by −0.5 % and L0 qkv h 128 by 0.0 %. The entry pipeline is not the limit, so the Run-22 rejection stands.
- **Yosys [est].** LUTs and LUT levels, Run 40 → Run 41: router 45 → 66 LUT (5 → 6 levels), AGU 420 → 509 LUT (13 levels both), dispatcher 280 → 324 LUT (9 → 11 levels, from the variable shift before the stride add; fix: compute the strides once at start), bs_ctrl 1 250 → 1 345 LUT (20 levels both), reduce unchanged, lanes 6 876 → 6 881 LUT (14 levels both).

![R41.2](../../sim/2026-12-26_run41_tile_height/R41_2_tile_height_rtl.png)

**Caveats.** The BFM is not a KV260 DDR model: its latency is random per read with no bank effects, so absolute cycles are not board numbers. The OUT 32 / 64 runs break the BFM's 16-outstanding protocol check by design, so only their results and counters were checked (0 errors). The row base of a unit's slice is still only the region base in the descriptor; per-unit images are toolflow work. The board shell (`rtl/board/`, `sw/`) does not set hs yet.

## Design changes
- **A3 §7.1:** w6[27:26] = hs for normal descriptors (h = 1024 >> hs, d_out = h·n_tiles, y needs n_tiles·h words); 0 for STREAM and head descriptors.
- **A3 §6.3:** a new "Tile height h (Run 41)" bullet covers the strides, AGU, router split, drain / reduce h/4, the y address and the measured cycles. **§10:** Run-41 kit. **§11 item 9:** tile height done. **§12:** dated line. Edited in the project and in repo `docs/`.
- **A4 §7 item 1:** marked built. It now states that a rank unit should allow ≥ 32 outstanding reads at h 128.
- **Not adopted:** the AGU next-entry prefetch at small h (−0.5 %).

## New in this run
- **BitAcc** (Zhou, Lyu, Luo, Yue, Mutlu; arXiv 2612.09494, acknowledges HPCA 2027 reviewers): a processing-near-memory BitNet decoder on one DDR5 DIMM, with 256 bank engines plus a DIMM-level engine that broadcasts activations. o / gate / up / down are split by output over the banks and QKV by head; weights are stored contiguously in consumption order (22–54 accesses per row activation). It is the same output split as our row slices and head-aligned qkv (A4), with a layout chosen for row hits. https://arxiv.org/abs/2612.09494
- **UMDAM** (Huang, Qiang, Zhao, Liu, Beihang; arXiv 2511.03293): one tile-based column-major weight layout and DRAM address map shared by an NPU and an LPDDR5 PIM, with no weight re-layout; 2.8–3.0× TTFT. It is relevant to keeping one DRAM image for the host path and the rank units when h changes. https://arxiv.org/abs/2511.03293
- **MVDRAM** (Kubo et al., U. Tokyo / Microsoft Research; arXiv 2503.23817): GeMV for 2–8-bit LLM weights inside unmodified DDR4 by processing-using-DRAM; 2.18× end to end at 2 bit, 1.31× at 4 bit. It is a commodity-DRAM baseline for "near-memory" without new hardware, and a contrast to the rank unit we assume. https://arxiv.org/abs/2503.23817

## Figures
<!-- FIGURES -->

## What I need from Khalid
- Nothing new for this run. The open requests in INPUTS stand; Vivado (request 1) and the near-memory definition (request 4) matter most.
- For Dr Arnidza: the digest lists five questions. The new one this run is whether the rank-unit model may assume ≥ 32 outstanding reads per port (the KV260 has 16).

## Next steps
1. Register the dispatcher strides at start (11 → 9 LUT levels) and give the board shell / `bs_dcheck` / `sw/bs_case.h` the hs field, so the Verilator bench can run row slices.
2. fp16 Y writer at the reduce output (A4 §7.2): final scale + fp16 RNE per row, reusing the bs_refine fp32 operators.
3. Toolflow per-unit packing (head-aligned qkv, paired gate / up, per-unit images and row base), then NM4, the link emulator.

## Sources
- BitAcc: https://arxiv.org/abs/2612.09494 · UMDAM: https://arxiv.org/abs/2511.03293 · MVDRAM: https://arxiv.org/abs/2503.23817
- RecNMP (rank-level NMP, the NM2 hardware assumption): https://arxiv.org/abs/1912.12953
- AMD HP-port traffic shaping (issuing capability ≤ 16): https://xilinx-wiki.atlassian.net/wiki/spaces/A/pages/688128001/Traffic+Shaping+of+HP+Ports+on+Zynq+UltraScale
- Repo: `sim/2026-12-26_run41_tile_height/`, `rtl/`, `model/golden/bitsieve_a3.py`, `docs/A3_BitSieve_Architecture_Spec.md`, `docs/A4_BitSieve_NearMemory_Draft.md`
