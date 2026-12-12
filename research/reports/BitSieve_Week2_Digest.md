# BitSieve · Week 2 digest (6 – 12 Dec 2026)

Khalid Ahmed Elzubair Ahmed · FYP2, UTM · supervisor Dr Arnidza Ramli · prepared by the research runs (Run 20, Saturday PM)

Labels: **[meas]** measured in software on real Qwen3-0.6B weights (simulated datapath) · **[sim]** simulated (cycle model or Icarus RTL / testbench) · **[est]** estimate (Yosys, analytic).

## 1. The week in five lines
- **The whole A3.1 decode path is now bit-exact** from token id to token id: golden models for every block (Run 8 engine, Run 12 STREAM + top-K tracker, Run 14 Gumbel unit, Run 15 VU), one complete Qwen3-0.6B token through 28 layers + the two-pass head reproduced by an independent SystemVerilog reference (Run 16), all in a GitHub-Actions CI job.
- **Thesis operating point (KV260, ctx 512): 62.2 tok/s vs 38.1 for dense INT4 + INT8 head (1.63×)** at KL 0.231 (wiki) / 0.203 (code) to the FP model, half the KL of dense INT4 [sim + meas, Runs 9–11, 16–17]. The speed-up falls with context (1.57× at 128 → 1.30× at 4096) because KV bytes are not reduced.
- **Three design errors were found and fixed before RTL:** the reduce path needed 36 b (Run 8); the LM-head tracker ranked the wrong quantity (Run 12, fixed with one super-scale for the head); an INT8 K cache costs +26 / +45 % KL on Qwen3 (Run 15, fixed with per-channel K smoothing).
- **The LM head was the bottleneck (46 % of a token)** and became a two-pass head: a cheap S2.0 screen on the engine + the top-512 rows at INT8 on the VU; the greedy token equals a full INT8 head at 1 980 / 1 980 positions [meas, Runs 10, 17]. Sampling: Gumbel mode makes full-vocabulary sampling exact (Runs 13, 14, 18).
- **RTL started on 12 Dec:** front-end + planner (Run 19) and dispatcher + AGU + router + STREAM merge (Run 20) are bit-exact with the golden model on synthetic and real Qwen3-0.6B cases under random AXI back-pressure.

## 2. Findings by run
| Run | Topic | Key result |
|---|---|---|
| 7 (6 Dec AM) | Qwen3 per-layer allocation, GPTQ | At 3.0 b/w uniform nested N3.0 is the right plan; per-layer pays at ≤ 2.5 b (−20 %) and 3.5 b (−6 %). Low-bit floor (no M0 below 3 b/w). GPTQ breaks the residual nibble → RTN for nested planes [meas] |
| 8 (6 Dec PM) | Golden test-vector generator | 896 / 896 full-model replays bit-exact vs int64 GEMV (91 M beats); reduce 32 → 36 b; no per-tile slice barrier (90.8 → 97.1 % slice efficiency) [meas, sim] |
| 9 (7 Dec AM) | Cycle-level KV260 engine model | Layers N3.0 11.59 ms vs dense INT4 14.59 ms (1.26×); LM head = 46 % of the token; 16 outstanding 256-B reads per HP port needed [sim] |
| 10 (7 Dec PM) | LM-head study | Two-pass head (screen + top-128 INT8 rows): INT8-head quality (+2 % KL) at 39 % of its time; 64.8 tok/s engine-only [meas + sim] |
| 11 (8 Dec AM) | VU + full decode token | 57.9 tok/s at ctx 512 vs 38.1 (1.52×); KV stream mode through the 4 HP ports (attention 7.5 → 1.9 ms) [sim] |
| 12 (8 Dec PM) | Pre-RTL verification kit | Head tracker key fixed (uniform super-scale, +0.3 % KL); randomised AXI BFM; 138 testbench runs PASS, 7 / 7 planted faults FAIL [meas, sim] |
| 13 (9 Dec AM) | Sampling after the two-pass head | Exact for greedy / top-k / min-p; Gumbel mode for temperature sampling; A7-Lite block refine (no row copy) [meas] |
| 14 (9 Dec PM) | Gumbel unit + block refine bit-exact | Flat 16-bit Gumbel ROM not exact enough (TV 0.053 worst); segmented ROM 1.6·10⁻⁴; CI on GitHub Actions [meas, sim] |
| 15 (10 Dec AM) | VU number formats | fp32 RNE/FTZ VU, three 256-word SFU ROMs (≤ 8·10⁻⁶ rel. error); INT8 K cache needs per-channel K smoothing (VU-only KL 0.083 → 0.0015) [meas] |
| 16 (10 Dec PM) | Whole-token case | One full Qwen3-0.6B token bit-exact through every block; all-at-spec KL 0.225 / 0.199; position 0 is 5–7× worse under every weight format [meas, sim] |
| 17 (11 Dec AM) | Head screen budget | S2.0 screen + K = 512: greedy unchanged at 100 %, +2.5 % KL, full token 62.2 tok/s (1.63×) [meas + sim] |
| 18 (11 Dec PM) | Gumbel on S2.0 + trace log | Gumbel winner at screen rank ≤ 46 → K = 128; CRC-32 trace log locates a 1-LSB fault at the right layer while all tokens stay unchanged [meas] |
| 19 (12 Dec AM) | **RTL blocks 1–2** | Front-end + planner bit-exact on 2 019 cases (1 792 real); first plan entry d/4 + 58 cycles (1.96 % of a token); 10 / 11 LUT levels after three fixes [sim, est] |
| 20 (12 Dec PM) | **RTL blocks 3–4** | Dispatcher + AGU + 4 KB splitter + router + STREAM merge; see the Run-20 report and §3 |

## 3. Run 20 headline (RTL blocks 3–4)
- Dispatcher, per-slice AGU with the 4 KB splitter, stream router and STREAM merge are written in RTL and **bit-exact with the golden model: 117 / 117 runs PASS** under random AXI back-pressure (466 789 reads, 7.46 M beats; 51 runs on real Qwen3-0.6B weights and activations), **6 / 6 planted faults FAIL** [sim].
- The testbench found a double-grant bug in the first dispatcher (one unit of tile 1 was never read); fixed.
- Port utilisation on real matrices 0.855 on average; vs a fixed golden slice assignment, run-time dispatch is 1–2 points lower at gentle back-pressure and 5 points higher at harsh back-pressure [sim].
- ≈ 3.9 k LUT / 5.0 k FF for 4 slices + dispatcher + merge (3.4 % of the XCK26 LUTs) + 4 RAMB36 [est, Yosys]; STREAM staging moved from flops to LUTRAM.

## 4. Design decisions taken this week (A3 §12 has the dated list)
1. **Allocator** (Run 7): probe-calibrated model + low-bit floor + keep-uniform-unless-held-out-win; plans 3.0 b → uniform N3.0. Quantiser: RTN for nested planes.
2. **Datapath widths and dispatch** (Run 8): partial y / reduce 36 b; two partial-y buffers per slice, no per-tile barrier; exact budgets in descriptor w7; M2 {4,2,skip} out of RTL v1.
3. **HP-port rules** (Run 9): 256-B reads, 16 outstanding per port, look-ahead unit claim; pass 2 at 4 columns / cycle, reduce at 4 rows / cycle.
4. **Two-pass LM head** (Runs 10, 12, 17): top-K tracker on the reduce output, uniform super-scale for the screen planes, S2.0 screen + K = 512, INT8 row-major copy read by the VU (KV260).
5. **KV stream mode** (Runs 11–12): descriptor mode 2 = STREAM; read k on slice k mod 4, 2 × 256 B staging per slice, in-order drain into a 64-B/cycle VU FIFO; VU 128 MAC/cycle, 64 KB scratchpad, online softmax.
6. **Sampling** (Runs 13, 14, 18): sample only from the K refined logits; optional Gumbel mode (Speck32/64 counter PRNG + segmented ROM) on the S2.0 screen with K = 128; A7-Lite block refine.
7. **VU formats** (Run 15): fp32 RNE/FTZ, no FMA, lane-ordered sums, rcp/rsqrt/exp2 ROMs, INT8 QK / UINT8 P·s_v per 256-position block; **per-channel K smoothing** of the INT8 K cache.
8. **Board demo** (Runs 16, 18): whole-token vector case as the top-level RTL target; CRC-32 trace log (TRACE_CRC / HEAD_CRC) for board-vs-golden comparison.
9. **RTL conventions** (Runs 19–20): SV-2012 that runs in Icarus, async active-low reset, valid/ready between blocks, FAULT parameters for planted-fault tests, Yosys depth check (≤ ≈ 10 LUT levels outside plain adders) before Vivado.

## 5. Open questions for Dr Arnidza
1. **Headline number and context.** Is 62.2 tok/s at ctx 512 (1.63× dense INT4 + INT8 head) the right headline, with the 128–4096 context sweep (1.57× → 1.30×) next to it, or should the thesis compare against dense INT4 with an INT4 head (1.24×)?
2. **RTL scope for FYP2.** RTL blocks 1–4 exist; lanes, scale and reduce come next. Is a complete engine (blocks 1–8) on the KV260 with the whole-token demo expected, or is a verified engine core + cycle-model projection acceptable if board time is short?
3. **Sampling in the demo.** Greedy only (simplest), Qwen3's default top-k sampling (exact over the K refined logits), or the Gumbel mode (more RTL: Speck PRNG + ROM)?
4. **First-token error.** Position 0 has 5–7× the KL of later positions under every weight format (activation spikes of the first token). Report it as a known limitation, or spend a run on a QFeM-style fix?
5. **Quality metric.** KL + top-1 + PPL so far, with every block at spec. Is a small downstream task check (a few hundred multiple-choice items) needed before the thesis claims, given that perplexity can understate damage?

## 6. Paper list (cited 6 – 12 Dec, with why each matters)

**Closest prior art and baselines**
- StrataFlux — selective per-channel residual refinement on GPUs; closest system-level prior art to C1 + C2: https://arxiv.org/abs/2611.08363
- SPDP (PVLDB 19(11) 2026) — static + per-token column skipping on GPUs with tiled bitmaps; bytes per token float (BitSieve is budget-exact): https://arxiv.org/abs/2607.21985
- SpQt, practical activation sparsity for quantized LLMs (Run 20) — column-contiguous "zigzag" layout so skipped columns really save reads, fixed thresholds, GPUs: https://arxiv.org/abs/2511.04477
- Hummingbird — KV260 LLaMA3-8B W4 at 94 % DDR bandwidth; strongest dense KV260 baseline: https://arxiv.org/abs/2507.03308
- PD-Swap — BitNet on a KV260, HP ports remapped for K/V; supports KV stream mode: https://arxiv.org/abs/2512.11550
- apex-inference-chip — one Qwen2.5 layer in RTL bit-exact to a NumPy golden model; closest public flow to ours (not peer reviewed): https://github.com/SigmanticAI/apex-inference-chip
- FAST-Prefill (Run 20) — FPGA sparse-attention prefill with LUT bit-plane arithmetic (U280); different phase, related arithmetic: https://arxiv.org/abs/2602.20515

**Allocation and quantisation**
- Layer role vs sensitivity (low-bit cliff → our floor): https://arxiv.org/abs/2609.34866 · LieQ: https://arxiv.org/abs/2508.03332 · MXSens: https://arxiv.org/abs/2607.17733 · BS-Spec (self-speculation from high bits): https://arxiv.org/abs/2610.22877 · GPTQ: https://arxiv.org/abs/2210.17323 · Qwen3 quantisation study: https://arxiv.org/abs/2505.02214

**LM head and sampling**
- Loretz & Hochreiter, vector-index LM head (ICML 2026): https://arxiv.org/abs/2608.27460 · SVD-Softmax: https://proceedings.neurips.cc/paper/2017/hash/4e2a6330465c8ffcaa696a5a16639176-Abstract.html · L2S: https://arxiv.org/abs/1810.12406 · FR-Spec: https://arxiv.org/abs/2502.14856
- CSV-Decode (certified sub-vocabulary top-k): https://arxiv.org/abs/2511.21702 · FlashHead: https://arxiv.org/abs/2603.14591 · SpecVocab: https://arxiv.org/abs/2602.13836
- FlashSampling (Gumbel sampling fused into the head matmul): https://arxiv.org/abs/2603.15854 · Kool et al., Gumbel-top-k: https://arxiv.org/abs/1903.06059 · Truncation Blind Spot: https://arxiv.org/abs/2603.18482 · Qrita: https://arxiv.org/abs/2602.01518 · SonicSampler: https://arxiv.org/abs/2607.20475 · Mussmann et al. (UAI 2017): https://arxiv.org/abs/1707.03372
- Speck (ePrint 2013/404): https://eprint.iacr.org/2013/404 · Random123 (SC 2011): https://users.cs.utah.edu/~hari/teaching/bigdata/random123sc11.pdf · Squares: https://arxiv.org/abs/2004.06278 · ThundeRiNG: https://arxiv.org/abs/2105.09578

**VU, KV cache and attention**
- Online softmax: https://arxiv.org/abs/1805.02867 · Softermax: https://arxiv.org/abs/2103.09301 · KIVI: https://arxiv.org/abs/2402.02750 · SmoothQuant: https://arxiv.org/abs/2211.10438 · KVSink: https://arxiv.org/abs/2508.04257
- SparQ Attention: https://arxiv.org/abs/2312.04985 · Quest: https://arxiv.org/abs/2406.10774 · FOSCAR: https://arxiv.org/abs/2611.09722 · Salca (histogram top-K for KV): https://arxiv.org/abs/2604.24820
- Massive activations: https://arxiv.org/abs/2402.17762 · Activation spikes (QFeM/QFeP): https://arxiv.org/abs/2405.14428 · PrefixQuant: https://arxiv.org/abs/2410.05265 · CushionCache: https://arxiv.org/abs/2406.12016

**Platform, verification and RTL**
- Serrano-Cases et al. (ECRTS 2021, HP1/HP2 share a DDRC port): https://drops.dagstuhl.de/opus/volltexte/2021/13934/pdf/LIPIcs-ECRTS-2021-3.pdf · Restuccia et al. (IEEE TC, PS/DRAM latency): https://retis.santannapisa.it/~a.biondi/papers/ToC22-intc.pdf · AMD HP-port traffic shaping: https://xilinx-wiki.atlassian.net/wiki/spaces/A/pages/688128001/Traffic+Shaping+of+HP+Ports+on+Zynq+UltraScale
- AMD PG313, single vs multiple AXI IDs and read reordering (Run 20; why one ID per HP port keeps the router tag-RAM-free): https://docs.amd.com/r/en-US/pg313-network-on-chip/Single-ID-Versus-Multiple-ID-for-AXI-Transactions
- CGRA4ML (randomised AXI testbenches): https://arxiv.org/abs/2408.15561 · GarageWorks (cocotb on simulation and board): https://arxiv.org/abs/2610.15925 · Kogge & Stone 1973: https://doi.org/10.1109/TC.1973.5009159 · Yosys: https://yosyshq.net/yosys/
- Verifiable inference: EigenAI https://arxiv.org/abs/2602.00182 · DiFR https://arxiv.org/abs/2511.20621 · tritify exact-integer inference https://arxiv.org/abs/2611.13730 · Integer Alibi https://arxiv.org/abs/2608.13756

## 7. Figures of the week
All diagrams of Runs 7–20 and the solid-set redraws, one per page.

<!-- FIGURES -->
