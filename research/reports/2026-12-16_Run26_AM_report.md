# BitSieve Run 26 · 2026-12-16 · AM · End-of-matrix imbalance: largest-unit-first dispatch in RTL (+ Stream-K tail estimate)

## Summary
- **The end of a matrix now costs half as much.** The dispatcher hands out each tile's scale-group units largest first once the plan is complete (`rtl/bs_dispatch.sv` parameter ORD = 1). On 36 real Qwen3-0.6B matrix runs, end-of-matrix imbalance falls from 4.35 % to 2.05 % of slice-cycles, matrix cycles drop by 2.36 % on average, and port utilisation rises from 0.875 to 0.896 [sim, RTL, real data].
- **o gains most:** −6.6 % cycles on average (−1.9 to −9.7 %), because it is a single tile of only 16 units. down −1.0 %, gate;up −1.1 %, qkv −0.7 %. 9 of the 36 runs are 0.05–0.63 % slower (scanner delay plus BFM randomness) [sim].
- **Per token** (estimate from the simulated cycles, engine only, 28 layers): −0.20 ms at N3.0 (−1.7 % of layer time), −0.26 ms at S2.5. Indicatively the thesis point rises from 62.2 to ≈ 63.0 tok/s at ctx 512 [est].
- **Stream-K split: not worth it now.** A unit-level model, fitted to the ORD-0 RTL and checked against the ORD-1 RTL (0.14 % mean error), says splitting the tail would add only −1.8 points on o and −2.2 points on down, at the cost of a reduce-counter change and a re-read of the scale burst [sim, model]. Kept in BACKLOG.
- **Cost and checks:** +355 LUT / +460 FF for the dispatcher, with the same 9 LUT levels [est, Yosys]. Every run is bit-exact (72 real, 14 base). All 11 planted faults are caught. A new formal property (largest-first after plan completion) holds for 46 cycles. The old 46-cycle response bound no longer holds, by design: the scanner adds ≤ nu + 2 cycles per grant [formal, bounded].

## What I did
- **Decision (unattended):** I took the next item named by Runs 22–25, "end-of-matrix imbalance". I implemented option (b), largest-unit-first, in RTL, because it needs no datapath or reduce change. I evaluated option (a), the Stream-K split, in a model only.
- **RTL** (`rtl/bs_dispatch.sv`, ORD passed through `bs_replay.sv`, `bs_engine.sv`, `bs_core.sv`):
    - The dispatcher sums each unit's beats from the Plan RAM words it already snoops (SC 64 beats, N0/N1 32 beats per column).
    - It keeps a taken mask per tile.
    - A serial scanner checks one unit per cycle and offers the largest untaken unit. The pick is ready ≤ nu + 1 cycles after a grant; the look-ahead claim hides this.
    - Before the plan is complete, units still go out in plan order, so the overlap with the front-end is kept.
    - Unit sizes are the same in every tile, so every later tile is also dispatched largest-first.
    - New planted fault 11: the scanner ignores the taken mask.
- **Testbench** (`sim/2026-12-16_run26_matrix_tail/sv/`): the Run-22 `tb_engine` plus parameter ORDP. With ORD 1, the per-port check becomes "tiles non-decreasing"; every other check is unchanged (each unit once per tile, contiguous golden reads, ping-pong window, every y row once and exact).
- **Real regression:** 36 real matrix runs at N3.0, N3.5 and S2.5 (layers 0/13/27 × qkv/o/gate;up/down), each with ORD 0 and ORD 1 under the same BFM seed, with per-cycle port attribution (`+ATT`). D4 was left out to save Icarus time (`run_sv.sh real`). Base set and faults 1–11 with ORD 1: `run_sv.sh base|faults`.
- **Unit-level model** (`tailmodel.py`): policies P0 plan order, P1 = ORD 1, P2 oracle largest-first from cycle 0, P3 = P1 + Stream-K tail split, and perfect balance. The beat rate r and start latency L are fitted to the ORD-0 RTL cycles; the ORD-1 prediction is an independent check.
- **Formal** (`formal/fv_dispatch_ord.sv`): the Run-25 dispatcher harness with ORD 1:
    - D2' replaces D2: each unit exactly once per tile, in any order, and only complete units.
    - New property L1: a grant decided after the plan is complete goes to a largest untaken unit (ties → lower index). Unit beats are symbolic.
- **Other:** Yosys estimate (`synth/`); CI gets 2 positive checks and 1 negative check (`scripts/ci_sv.sh`; the full local CI passes 51 positive and 36 negative checks with 0 unexpected, including tb_core / tb_soc now running ORD 1 through `bs_core`); `analyse.py`, `charts.py`, diagram `tools/runs/r26_fig1.py`.

## Results
**T1: ORD 1 vs ORD 0 by group** [sim: Icarus RTL + Run-12 AXI BFM (nominal, seed 7), real Qwen3-0.6B weights × real activations; 9 runs per group]

| group | units × tiles | cycles, mean (range) | imbalance, % of slice-cycles | fixed tail | port utilisation |
|---|---|---|---|---|---|
| qkv | 8 × 4 | −0.74 % (−4.83 … +0.63) | 1.66 → 0.92 | 1.91 | 0.906 → 0.913 |
| o | 16 × 1 | **−6.58 %** (−9.65 … −1.90) | **9.77 → 3.39** | 3.41 | 0.808 → **0.865** |
| gate;up | 8 × 6 | −1.11 % (−5.20 … +0.38) | 1.99 → 0.89 | 1.28 | 0.912 → 0.922 |
| down | 24 × 1 | −0.99 % (−3.21 … +0.27) | 3.97 → 2.98 | 2.47 | 0.875 → 0.884 |
| all 36 | | **−2.36 %** | **4.35 → 2.05** | | 0.875 → 0.896 |

**T2: per token** [est from the simulated matrix cycles; mean of layers 0/13/27 per group × 28 layers, 250 MHz, engine only]: N3.0 11.88 → 11.68 ms (−0.20 ms, −1.7 %); N3.5 −0.15 ms (−1.1 %); S2.5 −0.26 ms (−2.6 %).

**T3: unit model** [sim, behavioural; r = 0.95 beats/cycle and L = 140 cycles fitted to ORD 0 with mean absolute error 0.11 % (max 0.29 %); its ORD-1 prediction, not fitted, has mean absolute error 0.14 % (max 0.34 %)], cycles vs plan order:

| group | P1 = ORD 1 | P2 oracle largest-first | P3 = ORD 1 + Stream-K split | perfect balance |
|---|---|---|---|---|
| qkv | −0.67 % | −1.20 % | −0.97 % | −2.49 % |
| o | −5.98 % | −6.86 % | −7.78 % | −10.50 % |
| gate;up | −0.97 % | −1.35 % | −1.44 % | −2.42 % |
| down | −0.84 % | −1.32 % | −3.09 % | −4.97 % |

![R26.2](../../sim/2026-12-16_run26_matrix_tail/R26_2_dispatch_order.png)

**Other checks:**
- All 72 real ORD-0 and ORD-1 runs PASS bit-exact (plus 4 D4 ORD-0 runs). Base set with ORD 1: 14 / 14 PASS (7 Run-8 cases, 4 relocated synthetic cases, 3 STREAM cases). Planted faults 1–11 with ORD 1: all 11 detected (1–5 of 6 runs fail each) [sim].
- Formal [bounded, ABC bmc3, real S = 4, MAXU = 32, ≤ 3 units × ≤ 3 tiles, symbolic unit sizes]:
    - FAULT 11 is found in 6 s (a 10-cycle trace that fails the "unit granted twice" assertion).
    - `main`: D1, D2', **L1 (largest-first)** and D3–D5 show no violation for 46 cycles (741 s).
    - The Run-25 response bound (done ≤ 46 cycles) **fails at cycle 47** with ORD 1. This is expected, not a bug: every grant after the plan is complete now waits up to nu + 2 cycles for the scanner, so a 3-tile × 3-unit plan needs a larger bound. Every RTL run finished. A re-check with a ≈ 90-cycle bound is in BACKLOG; BMC at that depth takes far longer than this run allowed.
- Yosys [est, not Vivado]: `bs_dispatch` ORD 0 505 LUT / 634 FF → ORD 1 860 LUT / 1 094 FF; 9 LUT levels for both. The 32 × 16-b beat table is held in flops.

**Caveats:**
- The BFM is not the KV260 PS, and DRAM sharing between ports is not modelled.
- 9 of the 36 runs are +0.05 to +0.63 % slower: the first grants of a tile wait for the scan (≤ 33 cycles), and the BFM's random timing differs between the two orders.
- Run 8's unit-level model reported "largest-first +0.3 %". That figure was a token-weighted slice efficiency dominated by the multi-tile qkv / gate;up matrices. The RTL shows the gain sits in the single-tile o and down matrices.
- The per-token figure is engine-only and indicative.

## Design changes
- **Adopted:** A3 §6.3 dispatch order = largest unit first once the plan is complete (ORD 1), default in `bs_core` (so also in `bs_soc`). `bs_dispatch`, `bs_replay` and `bs_engine` keep a default of 0, so the in-order unit tests of Runs 20–25 still apply. No interface, datapath or reduce change.
- **Not adopted (for now):** the Stream-K split of the matrix tail. The model shows a remaining gain of ≈ 1.8 points (o) and 2.2 points (down). That gain would need a reduce that counts split pieces and a second scale-burst read; it moves to BACKLOG behind the top-K tracker RTL.
- A3 has been edited: version line, §6.3, §10 Run-26 kit and §12.

## New in this run
- **Graham's LPT rule** (longest processing time first; makespan ≤ (4/3 − 1/(3m)) × optimum): the classical basis for ORD 1. With m = 4 slices, the worst case is 1.25 × optimum, which is why the remaining tail is small. https://en.wikipedia.org/wiki/Longest-processing-time-first_scheduling
- **MAD-HiSpMV** (Rajashekar et al., ACM TRETS 2025): SpMV on FPGAs with a hybrid row distribution. Processing elements either work on separate rows or all cooperate on one long row ("intra-row" mode), chosen by a preprocessing balancer; cyclic assignment can be up to 280× slower on imbalanced matrices. This is the FPGA analogue of our Stream-K option (split long units across idle slices). https://www.sfu.ca/~zhenman/files/J21-TRETS2025-MAD-HiSpMV.pdf
- **Stream-K** (Osama et al., PPoPP 2023, already cited in Run 22): the GPU work-split that option (a) follows. https://arxiv.org/abs/2301.03598
- **LazyWeights** (Sanyal, Datta, Chinchali, arXiv Nov 2026): entropy-coded GPTQ weights decoded on demand in a unit between DRAM and L2 (Jetson Orin; ZU+ FPGA prototype); up to −36 % latency per token. A different way to cut weight bytes (lossless coding of a fixed format) that could stack with our per-token planes; related-work row. https://arxiv.org/abs/2611.17108
- **Chimera** (Chen et al., arXiv Nov 2026): configurable LLM decode accelerator for HBM multi-die FPGAs (Alveo U280), 1.6× prior FPGA throughput (geometric mean). Related-work row (HBM card, not edge). https://arxiv.org/abs/2611.21677
- Searched but **not cited**: "BASIL" (arXiv 2612.19859, speculative decoding on edge FPGAs). The fetch service's rate limit blocked the page, so I could not verify it; the next run retries.

<!-- FIGURES -->

## What I need from Khalid
- **Nothing blocking.**
- For the 19–20 Dec merge: Run 26 changes `rtl/bs_dispatch.sv` (new ORD logic, FAULT 11) and adds an ORD parameter to `bs_replay`, `bs_engine` and `bs_core` (default 1 in `bs_core` only). Keep that when merging the Astra repo.
- When Vivado runs `bs_core.sv`, it now includes the ORD-1 dispatcher (+≈ 0.36 k LUT [est]).

## Next steps
- Main item next run: top-K tracker RTL (A3 §6.6), then the noise unit; `bs_refine_agu` with VU pass 2.
- Optional: the Stream-K split, only if Vivado leaves room and o / down still dominate the tail after the VU is in.
- Week-3 digest: Sat 19 Dec PM.

## Sources
- Graham's LPT rule: https://en.wikipedia.org/wiki/Longest-processing-time-first_scheduling
- MAD-HiSpMV (TRETS 2025): https://www.sfu.ca/~zhenman/files/J21-TRETS2025-MAD-HiSpMV.pdf
- Stream-K (PPoPP 2023): https://arxiv.org/abs/2301.03598
- LazyWeights: https://arxiv.org/abs/2611.17108
- Chimera: https://arxiv.org/abs/2611.21677
