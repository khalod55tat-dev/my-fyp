# BitSieve · Weeks 3–4 digest (13 – 26 Dec 2026)

Khalid Ahmed Elzubair Ahmed · FYP2, UTM · supervisor Dr Arnidza Ramli · prepared by the research runs (Run 41, Saturday PM)

Labels: **[meas]** measured in software on real Qwen3-0.6B weights (simulated datapath) · **[sim]** simulated (Icarus / Verilator RTL, cycle model, Ramulator) · **[est]** estimate (Yosys, analytic). Nothing in this digest has run in Vivado, Design Compiler or on a board.

No runs took place 18 Dec PM – 20 Dec PM, so the Week-3 digest (due 19 Dec) is merged into this one. It covers Runs 21–41 and the chat session of 24 Dec.

## 1. The two weeks in five lines
- **The whole engine and the two-pass LM head now exist in RTL and are bit-exact with the golden model** (Runs 21–36): lanes, drain and reduce (21), control FSM and the first descriptor-to-y top `bs_core` (22), six corner-case fixes from Khalid's Astra review (23), the PicoRV32 control path with C firmware (24), the top-K tracker (27), the Gumbel noise unit (28), both head passes in one descriptor (29–32), driven from firmware (30, 34). Real Qwen3-0.6B LM head from firmware: **3.19 ms per token, token = full INT8 head** [sim].
- **Verification grew with it:** bounded formal checks (A-QED style) found two Run-22 bugs in seconds that 117 random runs never reached (25); CI was split into four parallel GitHub-Actions parts after an independent review showed it had been cancelled at 20 min since Run 30 (33); a Verilator board-shell bench runs the real 149-tile head in ≈ 6 s instead of 25–40 CPU-min (24 Dec).
- **Timing and area work before Vivado:** largest-unit-first dispatch (−2.4 % matrix cycles, o −6.6 %) (26), one-adder lane (Yosys 11 286 → 7 769 LUT per slice) and a scratchpad bounds check (33), registered ready chains and pipelined fp32 stage in the head (35, 36). All Yosys numbers are estimates; Vivado has to confirm 250 MHz.
- **24 Dec: Khalid set the direction to near-memory processing** and paused the VU / sampling work (the first VU block, RMSNorm on 16 fp32 lanes, was done in Run 37). Near-memory results: one engine behind one DDR channel only gains through a slow host link (38); **one unit per rank / DIMM with row slices gives 5.5× (Qwen3-0.6B) to 7.2× (Qwen3-8B, proxy activations) at 8 units** (39); the **A4 draft** splits host and memory side and cuts link traffic 3.39 → 0.67 MB per token (40).
- **Run 41 (today) put the tile height h into the RTL** (h = 1 024 / 512 / 256 / 128, descriptor w6[27:26]), the first RTL change for the near-memory design: bit-exact on synthetic and real Qwen3-0.6B cases, unchanged at h = 1 024 (see the Run-41 report).

## 2. Findings by run
| Run | Topic | Key result |
|---|---|---|
| 21 (13 Dec AM) | RTL blocks 5–6: lanes, drain, reduce | Engine RTL complete from the Plan RAM to y; 117 / 117 runs bit-exact; one 24-b accumulator per row (−35 % accumulator LUTRAM); tail 519 cycles per matrix [sim, est] |
| 22 (14 Dec AM) | Block 7 + `bs_core` top | Descriptor → y in RTL, 65 / 65 runs bit-exact; AGU prefetch measured and rejected (≤ 0.04 % of slice-cycles) [sim] |
| 23 (14 Dec PM) | Astra port: six corner-case fixes | Plan RAM 4 128, empty plan, planner done, y_ready, block-RAM Plan RAM port, descriptor / RRESP checks; 14 / 15 new tests failed on the old RTL, all pass now [sim] |
| 24 (15 Dec AM) | Block 8 `bs_pcpi` + PicoRV32 firmware | Real layers from C firmware bit-exact; control = 0.38 % of engine time; firmware cannot copy x (as slow as the engine) [sim] |
| 25 (15 Dec PM) | A-QED bounded formal checks | No violation in the current RTL; the two Run-22 bugs found in 4 s / 37 s; 7 / 7 planted faults [formal] |
| 26 (16 Dec AM) | Matrix tail: largest unit first | Imbalance 4.35 → 2.05 % of slice-cycles, −2.36 % cycles (o −6.6 %) on 36 real runs; Stream-K left as a model [sim] |
| 27 (16 Dec PM) | Block 9: top-K tracker | 58 / 58 runs bit-exact incl. 20 real head screens; insert 10 cycles at K 512; never delays the engine on real data [sim] |
| 28 (17 Dec AM) | Block 10: Gumbel noise unit | Speck32/64 lanes + segmented ROM bit-exact; +30 cycles per token; ≈ 5.8 k LUT [sim, est] |
| 29 (17 Dec PM) | Head pass 1 in `bs_core` | Real 149-tile head bit-exact, 3.17 ms per token [sim] |
| 30 (18 Dec AM) | Gumbel CSRs + firmware head | Greedy / Gumbel heads from firmware bit-exact; control ≤ 198 CPU cycles per head [sim] |
| 31 (21 Dec AM) | Block 11: head pass 2 (`bs_refine`) | 100 / 100 runs bit-exact incl. 28 real; 42.4 µs per token at K 512; 71 % of the head's fp16 scales are subnormal → conversion rule [sim, meas] |
| 32 (22 Dec AM) | Both head passes in one descriptor | Real head 798 699 cycles (3.19 ms), pass 2 hidden behind the tracker's sorted output [sim] |
| 33 (22 Dec PM) | Review follow-ups | CI in 4 parts (was cancelled at 20 min since Run 30); one-adder lane (−3.5 k LUT per slice [est]); scratchpad bounds check [sim, meas] |
| 34 (23 Dec AM) | Firmware one-descriptor head | Real head from firmware bit-exact; bounds check works with refine results [sim] |
| 35 (23 Dec PM) | Ready chain + reduce sum pipeline | Tracker ready no longer reaches the reduce; enable fanout 8 607 → 336 FF bits [est]; +2 cycles [sim] |
| 36 (24 Dec AM) | `bs_refine` stage-B pipeline | 41 → 20 LUT levels [est]; 600 000 operand sets and 129 / 129 runs identical; +14–15 cycles per head [sim] |
| chat (24 Dec) | Comparison with the ChatGPT repo, board layer | Core clean-up (Verilator warnings 41 → 0, ≈ −5.9 k LUT [est]); `rtl/board/` shell, bus guards, C driver, Vivado scripts; Verilator bench [sim] |
| 37 (24 Dec PM) | VU block 1: RMSNorm (`bs_vu_norm`) | 65 / 65 jobs bit-exact in Icarus and Verilator; lane-ordered sum is a loop-carried chain (Run-11 model 2.8× optimistic) [sim] |
| 38 (25 Dec AM) | NM1: placement study | 672 / 672 RTL jobs bit-exact with a link model; memory side wins only below ≈ 16 GB/s or above ≈ 1 µs RTT; attention must be memory side [sim] |
| 39 (25 Dec PM) | NM2: one unit per rank / DIMM | 62.2 → 341 tok/s (0.6B) and 5.4 → 38.9 (8B) at 8 units; rows must be sliced (h < 1 024); short slices keep 94 % DRAM efficiency in Ramulator [sim] |
| 40 (26 Dec AM) | NM3: A4 draft | Final scale + fp16 y, attention and SiLU·mul in the unit; link 3.39 → 0.67 MB per token; INT8 y and column split rejected [sim, meas] |
| 41 (26 Dec PM) | Tile height h in the RTL | Bit-exact at h 1 024 / 512 / 256 / 128 on synthetic and real cases; see the Run-41 report [sim] |

## 3. Design decisions taken in these two weeks (A3 §12 has the dated list)
1. **Lanes** (Runs 21, 33): one 24-b accumulator per row a = 16·acc0 + acc1, fresh flags instead of a clearing pass; one 25-b adder per lane behind two extra pipeline registers.
2. **Control** (Runs 22–24, 33): control FSM with descriptor chaining and 64-b monitor counters; Plan RAM 4 128 entries; descriptor, RRESP and scratchpad-bounds checks; PCPI instruction encodings fixed; x comes from the VU, never from firmware.
3. **Dispatch** (Run 26): largest unit first once the plan is complete (`bs_dispatch` ORD = 1).
4. **LM head in hardware** (Runs 27–36): top-K tracker (fill 1 row / cycle, insert log2K + 1 cycles), Gumbel unit (30-stage lanes, 21-cycle key schedule), `bs_refine` pass 2 from a split row-major copy (1 040 B per row), both passes in one descriptor (w0.refine_en), CSRs at 0x1100_0000; fp16 → fp32 keeps subnormals.
5. **Timing rules** (Runs 35–37): free-running pipelines with credit FIFOs instead of global stalls; lane-ordered sums are accumulated in the producing pass.
6. **Near-memory direction** (24 Dec, Runs 38–41): one BitSieve unit per rank / DIMM, rows split as row slices (tile height h), plan made in every unit, x broadcast, fp16 y after a memory-side final scale, attention and SiLU·mul memory side, host keeps norms / residual / q8 / token pick (A4 draft). Rejected: INT8 y on the link, column split of o / down at batch 1, whole-tile dealing.

## 4. Open questions for Dr Arnidza
1. **What "near-memory" means in the thesis.** Proposal: one BitSieve unit per memory rank or DIMM (RecNMP-style buffer-chip unit), with the KV260 as a working prototype of **one** unit; multi-unit numbers come from the cycle model and Ramulator. Is that acceptable, and is the rank-level hardware assumption (each unit owns its rank's data path) acceptable?
2. **Headline speed table.** Quote the split (two-pass head 1.23×, column choice 1.33×, together 1.63× vs dense INT4 at ctx 512) rather than one number? For near-memory: 5.5–7.2× at 8 units over one engine on the shared channel [sim].
3. **Vivado and board.** All area / timing numbers are Yosys estimates. When can the Vivado OOC run (`fpga/README.md` step 1) and the first board run be scheduled? Many RTL decisions wait for it.
4. **Budget-exact claim.** Astra's ZERO_ELIDE (skip columns whose INT8 x is exactly 0) would make bytes per token a ceiling instead of exact. Keep the strict budget-exact claim (C1), or allow the ceiling?
5. **Demo scope with the VU paused.** Is a demo where the KV260 runs the matrix engine and the LM head in the PL and the A53 cores do norms / attention acceptable for FYP2, or is a PL vector unit expected?

## 5. Paper list (cited 13 – 26 Dec, with why each matters)

**Near-memory and PIM for LLM decode (Runs 38–41)**
- CENT (ASPLOS 2025) — GPU-free LLM inference on CXL memory with near-bank units; supports putting the whole decoder (attention included) near memory: https://arxiv.org/abs/2502.07578
- Hermes — NDP-DIMMs next to a GPU for cold neurons and attention; static hot / cold split vs our per-token choice: https://arxiv.org/abs/2502.16963
- L3 — DIMM-PIM with rank-level units on the buffer chip; result collection pattern for NM2: https://arxiv.org/abs/2504.17584
- PNM KV cache for 1M tokens — KV selection + attention in CXL PNM; supports attention memory side: https://arxiv.org/abs/2511.00321
- RecNMP (ISCA 2020) — rank-level NMP on the DIMM buffer chip; the hardware assumption of NM2: https://arxiv.org/abs/1912.12953
- Sangam — CXL DRAM-PIM chiplets, output-dimension split with x broadcast; same partition as our row slices: https://arxiv.org/abs/2511.12286
- RH+ — row-hit-aware PIM layout; check row hits when h shrinks: https://arxiv.org/abs/2606.05511
- AQPIM — product-quantised KV cache in HBM-PIM, one head per stack: https://arxiv.org/abs/2604.18137
- LoL-PIM — multi-node DRAM-PIM, QKV / FFN1 by output and Proj / FFN2 by input; the counter-design we tested and rejected at batch 1: https://arxiv.org/abs/2412.20166
- Megatron-LM — column / row tensor-parallel split, the origin of the P4 placement: https://arxiv.org/abs/1909.08053
- CD-PIM — LPDDR5 PIM for edge low-batch decode, input sub-vectors broadcast to banks: https://arxiv.org/abs/2601.12298
- PUD-LLM (preprint) — processing-using-DRAM decode, host reduces partial sums; contrast with finished fp16 rows: https://arxiv.org/abs/2611.02401
- BitAcc (Run 41) — PNM BitNet decoder on one DDR5 DIMM, projections split by output over 256 bank engines, weights stored in consumption order: https://arxiv.org/abs/2612.09494
- UMDAM (Run 41) — one data layout + address map shared by an NPU and LPDDR5-PIM, no re-layout: https://arxiv.org/abs/2511.03293
- MVDRAM (Run 41) — GeMV in unmodified DDR4 for 2–4-bit weights: https://arxiv.org/abs/2503.23817
- Mutlu et al., a modern primer on processing in memory (thesis framing): https://arxiv.org/abs/2012.03112

**FPGA LLM accelerators and baselines**
- PCCX — open KV260 decode accelerator, closest public KV260 design: https://github.com/pccxai/pccx · SECDA-LLM (KV260 llama.cpp offload): https://eprints.gla.ac.uk/396791/ · TeLLMe (KV260 ternary): https://arxiv.org/abs/2504.16266
- FlightLLM: https://arxiv.org/abs/2401.03868 · FlexLLM: https://arxiv.org/abs/2601.15710 · SpeedLLM: https://arxiv.org/abs/2507.14139 · SwiftKV: https://arxiv.org/abs/2601.10953 · Chimera: https://arxiv.org/abs/2611.21677
- MxGLUT (operand-broadcast LUT datapath, like our lane bus): https://arxiv.org/abs/2607.01607 · EVA (VQ decode): https://arxiv.org/abs/2605.24144 · LazyWeights (entropy-coded weights): https://arxiv.org/abs/2611.17108 · FIGFLEX: https://arxiv.org/abs/2610.30480 · Hsieh et al. (N:M sparse INT4): https://arxiv.org/abs/2512.24713 · Harmonia (BFP activations, 4-b KV): https://arxiv.org/abs/2602.04595
- PowerInfer (hot / cold neurons): https://arxiv.org/abs/2312.12456 · Patel & Singh, memory-wall survey: https://arxiv.org/abs/2608.28048

**LM head, top-K and sampling hardware**
- TRINE (FPGA top-k): https://arxiv.org/abs/2603.22867 · VitaLLM (histogram top-K): https://arxiv.org/abs/2605.00320 · He et al. (FPGA top-k retrieval): https://arxiv.org/abs/2603.29002 · DART (sampling as a bottleneck): https://arxiv.org/abs/2601.20706 · HADES (speculative sampling in Verilog): https://arxiv.org/abs/2412.19925 · NanoSpec: https://arxiv.org/abs/2605.26444 · SLED: https://arxiv.org/abs/2506.09397 · edge speculative cost model: https://arxiv.org/abs/2602.08060
- Pipelined heaps: Bhagwan & Lin (INFOCOM 2000) https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/infocom2000-1.pdf · Ioannou & Katevenis (ToN 2007) https://ics.forth.gr/sites/default/files/carvfiles/heap/pipeHeap_ioan_ton07.pdf
- Speck on FPGA, Maene & Verbauwhede (NIST LWC 2015): https://csrc.nist.gov/csrc/media/events/lightweight-cryptography-workshop-2015/documents/papers/session7-maene-paper.pdf · Lee et al. (IEEE TC 2006, LZD range reduction): https://cel.eng.sydney.edu.au/wp-content/uploads/2019/01/bm_tc06.pdf

**Arithmetic, DSPs, number formats**
- OCP MX v1.1.0: https://www.opencompute.org/wp-content/uploads/2026/10/OCP_MicroXcaling_Spec_v1.1.0.pdf · Fasoli et al. (MX scale range): https://arxiv.org/abs/2601.19026
- AMD WP486 (two INT8 products per DSP48E2): https://www.edge-ai-vision.com/2016/11/deep-learning-with-int8-optimization-on-xilinx-devices/ · DSP-Packing: https://arxiv.org/abs/2203.11028 · DSP48E2 arithmetic packing: https://arxiv.org/abs/2606.11065 · Cruella: https://arxiv.org/abs/2611.27323 · Geens et al. (LUT MatMul vs INT8): https://arxiv.org/abs/2604.25183 · SA4 (FPL 2024): https://sfu.ca/~zhenman/files/C40-FPL2024-SA4.pdf
- FloPoCo (de Dinechin & Pasca): https://hal-ens-lyon.archives-ouvertes.fr/ensl-00542396 · Istoan & de Dinechin (DATE 2017): https://past.date-conference.com/proceedings-archive/2017/html/0277.html · LightningRMS (GLSVLSI 2026): https://research.sabanciuniv.edu/id/eprint/54340/ · Paidimarri et al. (FCCM 2009): https://www.epfl.ch/labs/lap/wp-content/uploads/2018/05/PaidimarriApr09_FpgaImplementationOfASinglePrecisionFloatingPointMultiplyAccumulatorWithSingleCycleAccumulation_FCCM09.pdf · Uguen & de Dinechin (Kulisch accumulator): https://core.ac.uk/download/132068379.pdf · MIVE: https://arxiv.org/abs/2606.17781

**Verification, RTL methodology, control**
- A-QED2: https://arxiv.org/abs/2108.06081 · G-QED (DAC 2023): https://cs.stanford.edu/~trippel/pubs/chattopadhyay_DAC23.pdf · AutoSVA (DAC 2021): https://oar.princeton.edu/bitstream/88435/pr17d2q72b/1/AutoSva.pdf
- Guo et al. (DAC 2020, broadcasts and skid buffers in HLS): https://www.csl.cornell.edu/~zhiruz/pdfs/hls-timing-dac2020.pdf · Murray & Betz (FPGA 2014): https://www.eecg.utoronto.ca/~kmurray/LI_cost/fpga2014_LI_cost.pdf · Carloni (latency-insensitive design): https://sld.cs.columbia.edu/pubs/carloni_fmgals05.pdf
- Stream-K (PPoPP 2023): https://arxiv.org/abs/2301.03598 · MAD-HiSpMV (TRETS 2025): https://www.sfu.ca/~zhenman/files/J21-TRETS2025-MAD-HiSpMV.pdf
- PicoRV32: https://github.com/YosysHQ/picorv32 · RISCBench: https://arxiv.org/abs/2603.06580 · FPGA RISC-V ISA extensions: https://arxiv.org/abs/2511.06955 · MARVEL: https://arxiv.org/abs/2508.01800 · PeakRDL-regblock: https://github.com/SystemRDL/PeakRDL-regblock · CHESSY: https://arxiv.org/abs/2604.10093 · Verilator timing: https://verilator.org/guide/latest/languages.html
- cocotb CI: https://www.cocotb.org/2023/11/01/ci.html · HDLRegression (CERN FDF 2025): https://indico.cern.ch/event/1467417/contributions/6393970/attachments/3070854/5432627/HDLRegression_2025_fdf_cern.pdf · AMD UG1085 (Zynq UltraScale+ TRM): https://docs.amd.com/v/u/en-US/ug1085-zynq-ultrascale-trm

## 6. Figures of the two weeks
All daily diagrams of Runs 21–41, one per page (the solid-set redraws were finished in Run 15).

<!-- FIGURES -->
