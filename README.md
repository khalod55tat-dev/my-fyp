# BitSieve

**Activation-Steered Near-Memory Architecture for Bandwidth-Bound Large Language Model Decoding**

Final Year Project (FYP2) · Universiti Teknologi Malaysia, Faculty of Electrical Engineering
Khalid Ahmed Elzubair Ahmed · Supervisor: Dr Arnidza Ramli

> **Status (11 Dec 2026, Run 17):** the architecture is frozen as [A3.1](docs/A3_BitSieve_Architecture_Spec.md) (KV260 is the main board; Runs 6–7 refined the allocator and quantiser rules, datapath unchanged). **Qwen3-0.6B validated on real weights: the operating point is ≈ 3 b/w nested.** Research and simulation continue twice daily (code in [`sim/`](sim/)) until **RTL starts about 12 Dec 2026**. New diagrams follow the reference formats in [`research/STYLE_GUIDE_ZAFRI.md`](research/STYLE_GUIDE_ZAFRI.md).

![BitSieve SoC](diagrams/solid/png/S1_BitSieve_SoC.png)

## What it is

During batch-1 LLM decoding, every weight is read from DRAM once per token, so tokens per second are set by memory bandwidth, not compute. BitSieve is a near-memory GEMV engine, attached to a PicoRV32 RISC-V SoC, that reads **fewer weight bits per token and spends them where the current activation needs them**.

For each token and each input group (the matrices that share one input vector):
1. **Budget-exact tiering.** The engine reads the activation vector once. A 15-bin |x| histogram and a top-down scan pick exactly N_hi columns to read at 8 bits (**refine**), N_any − N_hi at 4 bits (**base**), and **skip** the rest. Every token moves the same bytes, so latency is deterministic. See [S4](diagrams/solid/png/S4_Budget_Exact_Tiering.png).
2. **Bit-plane layout.** Weights are stored as 2-bit planes in DRAM: INT4 sign-magnitude (P0, P1), plus an optional residual nibble (R0, R1) that refines a column to 8 bits. A column's precision is therefore just *which planes are read*. See [S5](diagrams/solid/png/S5_BitPlane_Layout_Zoom.png).
3. **Plan once, replay per tile.** The column choice becomes a burst list in a Plan RAM, which is replayed for every 1024-row tile, so only planned planes cross the DDR bus. See [S6](diagrams/solid/png/S6_Plan_Once_Replay.png).
4. **Multiplier-free lanes.** 64 lanes select from {0, x, 2x, 3x}, shift and add; 4 shared DSPs apply the group scales. See [S7](diagrams/solid/png/S7_Lane_and_Scale.png).
5. **RISC-V control.** PCPI custom instructions (`bs.cfg / bs.run / bs.wait / bs.stat`), per-matrix byte budgets in 32-byte descriptors, and hardware bandwidth counters. See [S8](diagrams/solid/png/S8_RISCV_Programming_Model.png).

## Results so far

Labels: **[meas]** measured in software on real weights · **[sim]** simulated · **[est]** estimate.

| Finding | Number | Source |
|---|---|---|
| DRAM time tracks bytes on DDR3 ×16 (A7-Lite): skipping costs no efficiency | {4,skip} at 2 b/w → **2.00×** weight-streaming speed-up; 96.3 % of peak in every mode [sim, Ramulator 2.1, real GPT-2 burst plans] | [Run 3](research/reports/2026-12-04_Run3_PM_report.md) |
| On DDR4 ×64 (KV260), with a bank-interleaving map | 2 b/w → 1.90×; 1 b/w → 3.57× [sim] | Run 3 |
| Residual-nested {8,4,skip} beats dense INT4 at equal bytes | KL 0.037 vs 0.115 at 4.0 b/w [meas, GPT-2 124M] | [Day 2](research/reports/2026-11-30_Day2_report.md) |
| Per-matrix byte budgets vs best uniform format | −27 % KL at 2.0 b/w, −15 % at 3.0 b/w; the same on held-out text [meas, GPT-2] | [Run 4](research/reports/2026-12-05_Run4_AM_report.md), [Run 5](research/reports/2026-12-05_Run5_AM_report.md) |
| Dense-INT4 quality at fewer bytes, under the 512 MB storage cap | ≈ 22 % fewer weight bytes with a 5 b/w storage cap [meas + interpolated, GPT-2] | Run 5 |
| **Qwen3-0.6B: nested {8,4,skip} at 3.0 b/w vs dense INT4 (4 b/w)** | KL **0.216 vs 0.437** (WikiText-2 PPL 38.4 vs 48.5, FP 32.5): half the error at 25 % fewer bytes [meas, real weights]. Confirmed on new windows in Run 7 (held-out 0.255 vs 0.469) | [Run 6](research/reports/2026-12-05_Run6_PM_report.md), [Run 7](research/reports/2026-12-06_Run7_AM_report.md) |
| Qwen3-0.6B: {4,skip} at 2 b/w is **not quality-feasible** | KL 1.57, PPL 143 [meas]. The B = 2 speed-ups are a bandwidth ceiling, not the operating point | Run 6 |
| Qwen3-0.6B: per-layer budgets (with a low-bit floor) | −20 % KL at 2.5 b/w, −6 % at 3.5 b/w (held-out); at 3.0 b/w uniform nested is already best [meas] | Run 7 |
| GPTQ-rounded planes | Break the nested residual (r clips for 22–31 % of weights) → nested planes use RTN [meas] | Run 7 |
| Qwen3-0.6B on the KV260, engine only (cycle-level model, real plans) | 40.9 tok/s dense INT4 (INT8 LM head) → **46.6 tok/s BitSieve at 3 b/w nested** (1.14×; 60.4 vs 51.1 with INT4 heads); the INT8 LM head is 46 % of the token time [sim] | [A3 §9](docs/A3_BitSieve_Architecture_Spec.md), [Run 9](sim/2026-12-07_run9_cycle_model/) |
| **Two-pass LM head** (N3.0 screen of all 151 936 rows + top-128 rows at INT8), Qwen3-0.6B on the KV260 | **64.8 tok/s at KL 0.241** vs 46.6 tok/s (INT8 head, KL 0.236) and 40.9 tok/s for dense INT4 + INT8 head (KL 0.486) [sim time, meas KL] | [Run 10](research/reports/2026-12-07_Run10_PM_report.md) |
| **Full decode token** (engine + VU + attention + firmware), Qwen3-0.6B on the KV260, context 512 | **57.9 tok/s** (N3.0 + two-pass head) vs 38.1 dense INT4 + INT8 head (1.52×) and 46.8 dense INT4 + INT4 head; 33.0 vs 25.4 at context 4096 [sim]. KV cache now read through the engine's 4 HP ports (KV stream mode) | [Run 11](research/reports/2026-12-08_Run11_AM_report.md) |
| **Pre-RTL verification kit** | Clocked SV testbenches with a randomised AXI BFM for HP0–3: 138 PASS bit-exact, every planted fault caught [sim]. LM head screen now uses one super-scale so the top-K tracker ranks y_int exactly (A3.1 ranking lost 0.8 % argmax recall, +21 % KL) [meas] | [Run 12](research/reports/2026-12-08_Run12_PM_report.md) |
| **Sampling after the two-pass head** | The VU only has the K refined logits: exact for greedy / Qwen3 default top-k 20 / min-p (TV 0.031 = INT8 head), not for T = 1 full sampling (TV 0.105). A Gumbel mode in the tracker matches the INT8-head sample in 100 % of 4 096 draws [meas]. A7-Lite head without a row copy (block refine): 4.7 → 6.5 tok/s [sim + est] | [Run 13](research/reports/2026-12-09_Run13_AM_report.md) |
| **Gumbel noise unit + block refine, bit-exact** | Speck32/64 counter PRNG + segmented Gumbel ROM (2 048 × 17 b): exact full-vocabulary TV 5.3·10⁻⁵ vs 0.017 for the Run-13 flat u16 ROM [meas]; block-refine read list fixed; 6 PASS, 9 planted faults FAIL; CI on GitHub Actions (`scripts/ci_sv.sh`) | [Run 14](research/reports/2026-12-09_Run14_PM_report.md) |
| **VU number formats, bit-exact** | A3 §7.5: fp32 RNE/FTZ lanes, 3 SFU ROMs (≤ 8·10⁻⁶), INT8 QK / UINT8 P·s_v online softmax; INT8 K cache needs per-channel K smoothing (VU-only KL 0.083 → 0.0015 [meas]); real layers 0/13/27 decode step bit-exact, SV fp32 reference 3 PASS, 6 planted faults FAIL | [Run 15](research/reports/2026-12-10_Run15_AM_report.md) |
| **Whole-token golden case** | one Qwen3-0.6B decode token (28 layers + two-pass head + greedy) bit-exact through every A3 block at spec; SV reference 28/28 layers + head PASS; all-at-spec KL 0.225 wiki / 0.199 code [meas]; greedy demo "def fibonacci(n):" = FP for 16 tokens | [Run 16](research/reports/2026-12-10_Run16_PM_report.md) |
| **LM-head screen budget** | an S2.0 screen (half the columns at 4 b) + K = 512 keeps the greedy token at all 1 980 positions (INT8 argmax at screen rank ≤ 20); KL +2.5 % / +1.9 %; full token 57.9 → 62.2 tok/s at ctx 512 (1.63× dense INT4 + INT8 head) [meas + sim]; first-token error is shared by weights and INT8 activation (no fix adopted) | [Run 17](research/reports/2026-12-11_Run17_AM_report.md) |

Run 8: an A3.1 golden model and RTL test vectors (`sim/2026-12-06_run8_golden_vectors/`), bit-exact on all 112 Qwen3 matrices. Run 9: a cycle-level KV260 engine model (`sim/2026-12-07_run9_cycle_model/`): 16 outstanding 256-B reads per HP port are required. Run 10: the LM-head study (`sim/2026-12-07_run10_lm_head/`): a two-pass head replaces the INT8 head. Run 11: VU and inter-matrix time (`sim/2026-12-08_run11_vu_token/`, `model/cycle/bitsieve_vu.py`): the first full-token time; KV stream mode via the HP ports. Run 12: pre-RTL verification kit (`sim/2026-12-08_run12_verif_kit/`): STREAM and top-K tracker golden models + vectors, clocked testbenches with a randomised AXI BFM. Run 13: sampling after the two-pass head and the A7-Lite head (`sim/2026-12-09_run13_head_sampling/`): Gumbel mode for the tracker, block refine. Run 14: the Gumbel noise unit and block-refine AGU bit-exact (`sim/2026-12-09_run14_gumbel_blkagu/`) and a CI job. Run 15: the VU number formats bit-exact (`sim/2026-12-10_run15_vu_formats/`, `model/golden/vu_a3.py`), K smoothing for the INT8 K cache, and a token-level vector case. Run 16: the whole-token golden case (`sim/2026-12-10_run16_whole_token/`): 28 layers + two-pass head + greedy, bit-exact, the first RTL top-level target. Run 17: the LM-head screen budget (`sim/2026-12-11_run17_head_screen/`): S2.0 + K = 512 is the new head default (62.2 tok/s at ctx 512). Run 18: Gumbel sampling on the same S2.0 screen with K = 128, and a CRC-32 trace log for comparing the KV260 run with the golden model (`sim/2026-12-11_run18_gumbel_s2/`). Run 19: **the RTL started** — the front-end and planner (`rtl/bs_frontend.sv`, `rtl/bs_planner.sv`) are bit-exact with the golden model on synthetic and real Qwen3 cases and run in CI (`sim/2026-12-12_run19_rtl_frontend/`). Run 20: the replay side (dispatcher, AGU + 4 KB splitter, router, STREAM merge; `rtl/bs_replay.sv`) is bit-exact under random AXI back-pressure on real Qwen3 cases and in CI (`sim/2026-12-12_run20_rtl_replay/`); Week-2 digest in `reports/`. Run 21: the lanes, drain and reduce (`rtl/bs_lanes.sv`, `rtl/bs_reduce.sv`, top `rtl/bs_engine.sv`): the engine is RTL from the Plan RAM to y_tile, bit-exact on real Qwen3 cases and in CI (`sim/2026-12-13_run21_rtl_lanes/`); the lanes dominate the LUT estimate. Run 22: the control FSM / descriptor fetch / monitor counters (`rtl/bs_ctrl.sv`) and the first descriptor → x → y top (`rtl/bs_core.sv`), bit-exact on real Qwen3 matrices with descriptor chains and in CI; the AGU next-entry prefetch was measured and rejected, and a per-cycle attribution shows where the port cycles go (`sim/2026-12-14_run22_agu_prefetch/`). Run 23: six corner-case fixes from Khalid's Astra review (`sim/2026-12-14_run23_astra_port/`). Run 24: **RTL block 8** (`rtl/bs_pcpi.sv`, the custom-0 decoder) and the PL control top `rtl/bs_soc.sv` (PicoRV32 + firmware BRAM + 4-bank scratchpad + mailbox + bs_core): C firmware runs real Qwen3-0.6B layers 0 / 13 / 27 through the engine bit-exact; the RISC-V control costs 103 cycles per matrix, 0.38 % of the engine time [sim] (`sim/2026-12-15_run24_pcpi_firmware/`). Next: a formal response-bound check, end-of-matrix imbalance, the top-K tracker RTL, Vivado numbers.

## Contributions (wording after the prior-art check)
| # | Claim |
|---|---|
| C1 | Budget-exact, per-column, per-token precision choice made **in near-memory hardware** over a bit-plane layout (deterministic bytes per token) |
| C2 | Residual-nested {8,4,skip} tiers without midpoint bias |
| C3 | Per-matrix byte budgets (with a storage cap) compiled offline into descriptors |
| C4 | Plan-once / replay-per-tile fetch with a byte-proportional DRAM speed-up |
| C5 | Multiplier-free lanes, RISC-V PCPI control and hardware bandwidth counters |

Closest prior art, cited and used as baselines: GRINQH (https://arxiv.org/abs/2606.23419), SpAx (https://arxiv.org/abs/2610.02598), BitNest (https://arxiv.org/abs/2610.02800), TEAL (https://arxiv.org/abs/2408.14690), Any-Precision LLM (https://arxiv.org/abs/2402.10517), MatQuant (https://arxiv.org/abs/2502.06786).

## Platform
| | |
|---|---|
| FPGA (main) | **AMD Kria KV260**: Zynq UltraScale+ XCK26, 4 GB DDR4-2400 ×64 (19.2 GB/s) via 4 AXI HP ports, PL at 250 MHz |
| FPGA (secondary) | MicroPhase A7-Lite: Artix-7 XC7A35T, 512 MB DDR3 ×16 (1.6 GB/s), for bring-up |
| CPU | PicoRV32 (RV32IMC + PCPI) |
| ASIC | Synopsys VCS → Design Compiler → IC Compiler II → PrimeTime, to GDSII (no tape-out) |
| Models | Qwen3-0.6B (main), SmolLM2-135M (bring-up), GPT-2 124M (early validation) |

## Repository layout
```
docs/                A3 architecture spec (implementation baseline), glossary, history (A2, first proposal, master plan)
diagrams/reference_formats/  the six diagram formats F1–F6 every new figure follows
diagrams/solid/      canonical figure set S1–S9 (.drawio, editable) + PNGs incl. S10 chart; BitSieve_Solid_Set.drawio = all pages
diagrams/a2_final/   earlier A2 figure set (superseded)
diagrams/proposal_v1 first proposal Fig 1–7 (superseded)
research/            research backlog, figure style guide, daily research reports (Day 1 … Run 7) + Week-1 digest
reports/             PDFs: compiled "everything so far" (5 Dec), Day-1 report, A2 figures
model/               numpy GPT-2 and Qwen3 models + BitSieve accuracy model; A3.1 golden bit-exact model of every block (model/golden/bitsieve_a3.py)
models/qwen3-0.6b/   Qwen3-0.6B config + tokenizer (weights are a release asset)
tools/               draw.io builder/renderer and the figure generators
scripts/             get_qwen3.sh (download weights), daily_setup.sh (research environment)
sim/                 simulation workspace: one folder per study (scripts + README + small results)
rtl/                 RTL plan (implementation starts about 12 Dec 2026)
```

## Getting started
```bash
bash scripts/get_qwen3.sh        # Qwen3-0.6B weights from the release (1.5 GB, sha256-checked)
bash scripts/daily_setup.sh      # GPT-2 validation weights + draw.io viewer for rendering
```
Open any `.drawio` file in [diagrams.net](https://app.diagrams.net) or the draw.io desktop app. `diagrams/solid/BitSieve_Solid_Set.drawio` opens all nine solid figures as pages.

## Read first
1. [`reports/BitSieve_Everything_2026-12-05.pdf`](reports/BitSieve_Everything_2026-12-05.pdf): the solid figure set, the A3 spec, the Day-1 report and the figure history, in one bookmarked PDF.
2. [`docs/A3_BitSieve_Architecture_Spec.md`](docs/A3_BitSieve_Architecture_Spec.md): parameters, data formats, DRAM layout, engine blocks, descriptor, ISA, counters, expected performance, open items.
3. [`research/reports/`](research/reports/): what each research run measured, with every number labelled and paper links.
