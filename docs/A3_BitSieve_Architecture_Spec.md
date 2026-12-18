# BitSieve A3: Architecture Specification (implementation baseline)

**Version:** A3.1, 2026-12-05, updated 2026-12-18 (Run 30). A3.1 makes the **KV260 the main board** (the lab confirmed access on 5 Dec). Run 6 (5 Dec PM, Qwen3-0.6B) corrected §4 mode use, §8 quantiser and the §9 operating point. Run 7 (6 Dec AM) refined the §8 allocator (probe-calibrated model + low-bit floor) and the §8 quantiser rule (RTN for nested planes), and added StrataFlux to §1. Run 8 (6 Dec PM, golden model + test vectors) fixed bit-level encodings (§4, §6.2, §7.1), widened the partial-y / reduce path to 36 b (§2, §6.6), removed the per-tile slice barrier (§6.3) and dropped M2 from RTL v1 (§4). Run 9 (7 Dec AM, cycle-level model) fixed the HP-port read rules (§6.3: 256-B reads, 16 outstanding, look-ahead claim), the pass-2 and reduce rates (§6.1, §6.6), added the HP1/HP2 port-sharing note (§3) and replaced the §9 estimate with simulated tok/s. Run 10 (7 Dec PM, LM-head study) replaced the INT8 LM head with a **two-pass head** (§4, §5, §6.6, §7.1, §7.4, §9): an N3.0 screen of all rows on the engine, then the top-K rows (K = 128) recomputed at INT8 on the VU from a row-major copy. Run 11 (8 Dec AM, VU + inter-matrix time) gave the first **full-token** time and moved the VU's bulk reads (KV cache, pass-2 rows) from HPC0 to the engine's 4 HP ports (**KV stream mode**, §3, §6.4, §7.1), and added a VU command queue, a VU-filled histogram, tile-streamed VU post-processing, a 64 KB scratchpad and online softmax (§3.1, §6.1, §7.4, §9). Run 12 (8 Dec PM, pre-RTL verification kit) fixed what the LM-head top-K tracker compares (**the head is quantised with one super-scale**, so the key is y_int itself; §4, §6.6, §8), sized the tracker, fixed the STREAM descriptor fields and reorder contract (§6.4, §7.1) and added the clocked AXI testbenches (§10). Run 13 (9 Dec AM, sampling after the two-pass head) fixed what the VU may sample from (only the K refined logits exist), added a **Gumbel mode** to the top-K tracker for full-vocabulary sampling (§6.6, §7.1, §7.4), and gave the A7-Lite a two-pass head without a row copy (**block refine** from the column planes, §5, §6.6). Run 14 (9 Dec PM, pre-RTL kit for the Gumbel unit and block refine) made both bit-exact: the Gumbel noise unit is a counter-mode **Speck32/64** PRNG + a **segmented Gumbel ROM** (the flat 16-bit ROM of Run 13 is not exact enough: exact TV up to 0.053 on real logits), the VU pick order and the block-refine read list are fixed, and the SV testbenches run in a GitHub-Actions CI job (§6.6, §7.1, §10, §11). Run 15 (10 Dec AM, VU formats) made the **VU bit-exact** (new §7.5: fp32 RNE/FTZ element lanes, three 256-word SFU ROMs, lane-ordered sums, INT8 quantisers, block-wise online softmax with INT8 QK and UINT8 P·s_v) and found that an INT8 K cache with one scale per (position, head) costs real quality on Qwen3 (outlier key channels); the fix is a calibrated **per-channel K smoothing** folded into q (§5, §7.4, §7.5). A token-level vector case (one real layer, one decode step) passes bit-exact in an independent SV reference (§10). Run 16 (10 Dec PM, whole-token case) ran **one complete decode token** (28 layers, final norm, two-pass LM head, greedy) bit-exact through every block at spec and checked it in the SV reference (§10, §11), fixed the pass-2 and greedy bit rules (§6.6, §7.4) and gave the first end-to-end quality with every block at spec (§9); no datapath change. Run 17 (11 Dec AM, LM-head screen budget) lowered the head's pass-1 screen from N3.0 to **S2.0** ({4,skip}, half the columns at 4 b) with **K = 512** in normal mode: the full-INT8-head greedy token is at screen rank ≤ 20 at every one of 1 980 positions, so the greedy token is unchanged, KL rises 2.5 % / 1.9 %, and the full token goes from 57.9 to 62.2 tok/s at ctx 512 [meas + sim] (§6.6, §7.4, §9). It also corrected the Run-16 first-position note: position 0 is sensitive to the INT8 activation as much as to the weights, and no per-token budget boost fixes it (§9). Run 18 (11 Dec PM) moved **Gumbel mode to the same S2.0 screen with K = 128** (full-vocabulary winner at rank ≤ 46 over 142 560 real draws), so the KV260 head image drops its R0/R1 planes (−79 MB), and added a **CRC-32 trace log** (two monitor registers, 30 words per token) for comparing the board with the golden model (§5, §6.6, §7.3, §7.4). Run 19 (12 Dec AM) **started the RTL**: `rtl/bs_frontend.sv` and `rtl/bs_planner.sv` are bit-exact with the golden model on 2 019 cases (synthetic, Run 8, real Qwen3-0.6B); §6.1 and §6.2 now record how the RTL implements them (a bin register, prefix-count admit, a separate r cycle, a run search with cleared bits; first plan entry at d/4 + 58 cycles, 1.96 % of an N3.0 token [sim]); no interface change (§6.1, §6.2, §10, §11). Run 20 (12 Dec PM) wrote the **replay side up to the lanes** (`rtl/bs_dispatch.sv`, `bs_agu.sv`, `bs_router.sv`, `bs_stream_merge.sv`, top `bs_replay.sv`): bit-exact reads, beat labels and y against the golden model under random AXI back-pressure; §6.3 and §6.4 now record the RTL structure, a shared Plan RAM read port, an explicit `tiles_done` input for the ping-pong window, and LUTRAM STREAM staging (§6.3, §6.4, §10, §11). Run 21 (13 Dec AM, RTL blocks 5–6) wrote the lanes, drain and reduce in RTL and changed §6.5 to one 24-b accumulator per row (a = 16·acc0 + acc1) with fresh flags instead of two 20-b accumulator banks (§6.5, §6.6 RTL notes). Run 22 (14 Dec AM) wrote **block 7** (`rtl/bs_ctrl.sv`: control FSM, descriptor fetch with chaining, monitor counters) and the first **descriptor-to-y top** (`rtl/bs_core.sv` = control + front-end + planner + engine, bit-exact from x in the scratchpad to y_int in the scratchpad); the front-end now hands the lanes 4 columns of x / tier per cycle (x / tier RAM in 4 banks). The AGU next-entry prefetch was measured and **not adopted** (no gain: the entry change is hidden behind 16 outstanding reads) (§6.1, §6.3, §6.5, §6.7, §7.3, §10, §11). Run 23 (14 Dec PM) ported six corner-case fixes from Khalid's Astra review: **Plan RAM depth 4 128** (the analytic worst plan), **empty-plan completion**, planner **done only after the last word is accepted**, **y_ready back-pressure** in the reduce, the Plan RAM read as **one enabled block-RAM port**, and **descriptor checks + RRESP bus errors** in the controller (§6.2, §6.3, §6.6, §6.7, §7.1, §10, §11). Run 24 (15 Dec AM) wrote **block 8** (`rtl/bs_pcpi.sv`, the custom-0 decoder) and the PL control top `rtl/bs_soc.sv` (PicoRV32 + firmware BRAM + 4-bank scratchpad + mailbox + bs_core): firmware in C runs one real Qwen3-0.6B layer through the PCPI instructions, bit-exact; §7.2 now fixes the operand and status encodings and §3 the scratchpad banking (§3, §7.2, §7.4, §10, §11). Run 26 (16 Dec AM) changed the **dispatch order** (§6.3): the dispatcher hands out each tile's units **largest first once the plan is complete** (`bs_dispatch` ORD = 1, default in `bs_core`); end-of-matrix imbalance 4.35 → 2.05 % of slice-cycles and −2.36 % matrix cycles on 36 real matrix runs (o −6.6 %) [sim] (§6.3, §10, §12). Run 27 (16 Dec PM) wrote **block 9, the LM-head top-K tracker** (`rtl/bs_topk.sv`): bit-exact with the golden top-K (set and descending order) on 58 runs incl. 20 real Qwen3-0.6B head screens (S2.0 K = 512, S2.0 Gumbel keys K = 128, N3.0 K = 128); §6.6 now records how it is built: fill at **1 row per cycle** (was 4), heapify ≈ 2·K cycles, inserts in log2K + 1 cycles (8 at K = 128, **10 at K = 512**), and a **sorted output** (K extract-min steps, 5.3 k cycles at K = 512, exposed after the last tile) in the Run-12 topk.hex word format; every reduce stall stays inside the tile period on real screens [sim] (§6.6, §10, §12). Run 28 (17 Dec AM) wrote **block 10, the Gumbel noise unit** (`rtl/bs_gumbel.sv`): Speck32/64 in 22 pipeline stages per lane, segmented ROM, one DSP scale, sat36 key, 4 lanes with one stall enable and a 30-cycle latency, between the reduce output and `bs_topk`; bit-exact on every field against the Run-14 vectors and, chained with `bs_topk`, on real head screens, where the tracker counters equal Run 27's exactly; the Speck key schedule is a 21-cycle FSM started by the GSEED write (§6.6, §7.1, §10, §12). Run 29 (17 Dec PM) put blocks 9 and 10 **into `bs_core`**: one LM-head descriptor (topk_en, log2K, gumbel_en, and **n_pad in w6[31:16]**) now runs the whole pass 1 in RTL, from x in the scratchpad through 149 tiles on the 4 HP ports to the K result words in the scratchpad; three real full-head runs (S2.0 K = 512 on two prompts, S2.0 + Gumbel K = 128) are bit-exact (set and order) and S2.0 pass 1 takes ≈ 3.17 ms per token under the Run-12 BFM [sim]; §6.6, §6.7, §7.1, §7.3 record the controller fields and checks, the y-stream switch, the result-word port and monitor registers 12–15 (§6.6, §6.7, §7.1, §7.3, §10, §11, §12). Run 30 (18 Dec AM) **mapped the Gumbel CSRs into the PicoRV32 address space** of `rtl/bs_soc.sv` at 0x1100_0000 (GSEED_LO / GSEED_HI with the key-schedule start on the HI write, TOK, GSCALE, GSH, read-only GSTAT with rk_ok; writes wait while the engine is busy) and ran the LM-head pass 1 **from C firmware**: greedy, Gumbel (new seed, then a TOK-only change), N3.0 Gumbel, and a Gumbel descriptor before any seed (rejected), all bit-exact on synthetic heads and the real Qwen3-0.6B S2.0 head (greedy K 512 and Gumbel K 128 from firmware: 793 482 / 788 812 cycles, 3.17 / 3.16 ms per token at 250 MHz [sim]) (§3, §7.1, §7.4, §10, §11, §12).
- Supersedes A2 (`A2_BitSieve_Final_Architecture.md`) and its §7 change notes.
- Inputs: the A2 brainstorm, Day 1–2 and Runs 3–14 of the research runs, and the bit-exact models (**`model/golden/bitsieve_a3.py`**, the A3.1 golden model from Run 8; `model/bitsieve_accuracy.py`). The A2-era `model/golden/bitsieve_model.py` is kept for history only.
- **Figures:** the solid set S1–S10 (`diagrams/solid/`), being redrawn in the reference formats F1–F6 (`diagrams/solid_v2/`; S1 in Run 6, S3 in Run 7, S7 in Run 8, S5 in Run 9, S2 in Run 10, S4 in Run 11, S6 in Run 12, S8 in Run 13; S9 toolflow → F4 in Run 14).
- **Rule:** a research run that changes the design edits the affected section *and* adds a dated line to §12.

Number labels:
- **[sim]** simulated.
- **[meas]** measured in software on real weights.
- **[est]** estimate.
- **[spec]** a design decision, which may change during RTL.

---

## 1. What BitSieve is

BitSieve is a near-memory GEMV engine for batch-1 LLM decoding, attached to a PicoRV32 RISC-V SoC.

For every token and every input group (the matrices that share one input vector), it does three things:
1. It reads the activation vector once.
2. It picks the precision of every input column under an exact byte budget: **skip**, **base (4-bit)** or **refine (8-bit)**.
3. It turns that choice into a list of DRAM bursts over a bit-plane weight layout. It replays the list for every 1024-row tile, so it moves exactly the budgeted bytes.

Weight-streaming time then falls with the bytes:
- 2.00× at B = 2 b/w on DDR3 ×16 [sim, Run 3];
- 1.90× at B = 2 b/w on DDR4 ×64 [sim, Run 3].

| # | Contribution | Hardware | Fig |
|---|---|---|---|
| C1 | Budget-exact, per-column, per-token precision choice made **in near-memory hardware** over a bit-plane layout. Deterministic bytes and latency per token. | Front-end: \|x\| → log-bin histogram → top-down scan → admit counters → tier map | S4 |
| C2 | Residual-nested {8,4,skip} tiers without midpoint bias: N0 = INT4 sign-magnitude, N1 = signed residual nibble | Plane layout + two accumulators | S5, S7 |
| C3 | Per-matrix byte budgets (with an optional storage cap) compiled into descriptors by an offline allocator | Descriptor fields {mode, N_hi/d, N_any/d} | S8, S9 |
| C4 | Plan once, replay per tile across parallel slices; byte-proportional DRAM speed-up | Planner, coalescer, Plan RAM, replay AGUs | S6 |
| C5 | Multiplier-free lanes, RISC-V control and hardware counters | Operand table + lanes + DSP scale; PCPI `bs.*`; monitor | S3, S7, S8 |

Prior art that must be cited:
- **GRINQH** (arXiv 2606.23419): GPU, threshold-based. Required baseline.
- **SpAx** (2610.02598).
- **BitNest** (2610.02800): the nested residual format.
- **StrataFlux** (2611.08363, new in Run 7): low-bit base in GPU memory plus residual refinement bits fetched selectively per input channel from host RAM/SSD ("nested quantisation"). Closest to C1 + C2 on a GPU memory hierarchy; it differs from BitSieve in that its selection is software-driven and not budget-exact per token, with no near-memory hardware.
- **Any-Precision LLM**, **MatQuant**, **TEAL**.
- KV260 baselines: Li et al. (2502.10659), dense W4 at 84.5 % of DDR4 bandwidth; TeLLMe v2 (2510.15926).

## 2. Targets and fixed parameters [spec]

| Item | KV260 (main) | A7-Lite (secondary / bring-up) |
|---|---|---|
| Device | Kria K26 SOM: Zynq UltraScale+ XCK26 (256K logic cells, 1,248 DSP, 144 BRAM + 64 URAM, 26.6 Mb on-chip SRAM; quad Cortex-A53 + dual R5F) | Artix-7 XC7A35T (20.8k LUT, 90 DSP, 50 BRAM) |
| DRAM | 4 GB DDR4-2400 ×64 on the PS, 19.2 GB/s peak | 512 MB DDR3 ×16 via MIG, 1.6 GB/s peak |
| Engine ↔ DRAM | PS **AXI HP ports** (128 b each). One port per engine slice, **4 slices**. No MIG in the PL. | MIG 4:1 UI (128 b), 1 slice |
| Clock | One PL clock `pl_clk0` = **250 MHz** for PicoRV32, AXI, engine and VU. 4 ports × 16 B × 250 MHz = 16 GB/s, which matches the ≈ 16.2 GB/s measured dense on a KV260 (Li et al.) | `ui_clk` 100 MHz |
| Image load | The PS (A53, bare-metal or Linux) copies the DRAM image from SD/eMMC into a reserved DDR region, then releases the PicoRV32 | UART (only practical for SmolLM2-135M) |
| Storage cap (allocator) | **none** (4 GB) | ≤ 5 b/w (4.5 if the image does not fit) |
| Main model | Qwen3-0.6B, all modes including nested | SmolLM2-135M / 360M |

Common to both boards:
- **Tile:** T = 1024 output rows.
- **Chunk:** C = T·2 b / 8 = 256 B = 16 beats of 128 b (one 2-bit plane of one column over one tile).
- **Slice:** 64 lanes. Beat b of a chunk carries rows 64b … 64b+63, and lane l owns rows {l + 64b : b = 0…15}.
- **Scale group:** G = 128 input columns; one 8-bit scale per (row, group) plus one FP16 super-scale per row.
- **Activations:** INT8 per token, symmetric, \|x\| ≤ 127; scale s_x (fp32 in the VU since Run 15; the engine never uses it).
- **Weights:**
  - INT4 sign-magnitude t ∈ [−7, 7], planes P0 = {sign, m2} and P1 = {m1, m0};
  - nested residual r ∈ [−8, 7], planes R0 = {r3, r2} and R1 = {r1, r0}.
- **Coalescing:** Θ = 0 by default (counted in whole columns). Maximum burst = AXI 4 KB (= 8 columns of N0).
- **Accumulators:** ~~20-bit signed, 16 rows × {acc0, acc1} × 2 (ping-pong) per lane~~ **Run 21: one 24-bit signed accumulator a = 16·acc0 + acc1 per row, 16 rows × 2 (ping-pong) per lane** (§6.5). Run 8: acc0/acc1 worst case 18 b, real Qwen3 max 15 b [meas] → a ≤ 23 b.
- **Partial y and reduce: 36-bit signed** (Run 8; was 32 b). Worst case |y| at d_in 4096 needs 35 b (32 groups × 255 × 120 × 127 × 128); real Qwen3 max 27 b [meas]. The DSP48E2 P register (48 b) already holds it.
- **Scale stage:** 4 DSPs per slice (DSP48E2 on the KV260), 256 cycles per 1024-row group drain.

## 3. SoC (Figure S1; F6 redraw: `diagrams/solid_v2/S1v2_SoC_KV260_F6`, Run 6)

**KV260 build (main):**
- **PS (Cortex-A53):**
  - boot;
  - loading the DRAM image from SD/eMMC into a reserved region (≈ 0.6–1 GB);
  - UART console;
  - reading results.
- The PS does **no** inference work: control stays on the RISC-V, as in the thesis.
- **PL:**
  - **PicoRV32** (RV32IMC + PCPI) with 64 KB BRAM firmware.
  - The **BitSieve engine** (shared front-end + 4 replay slices, §6).
  - The **VU** (§3.1).
  - A dual-port scratchpad (64 KB since Run 11).
  - AXI-Lite CSRs.
  - The PS↔PL mailbox (start, done, token out).
- **Memory paths:**
  - Engine slices → S_AXI_HP0…3_FPD.
  - **Run 9 note:** HP1 and HP2 share one DDR-controller port (HP0 and HP3 have their own). Under saturation with equal QoS, HP1/HP2 each get about half the share of HP0/HP3 (Serrano-Cases et al., ECRTS 2021). For BitSieve each HP port is capped at 4 GB/s and dynamic dispatch absorbs slower slices, so we expect little loss [est], but bring-up must measure per-port bandwidth and, if needed, raise the HP1/HP2 read QoS (AFIFM registers).
  - VU bulk reads (KV cache K/V streams, LM-head pass-2 rows) → **the engine's HP0…3 in KV stream mode** (Run 11; §6.4, §7.1): the engine is idle during attention, so its 4 slices act as a 64 B/cycle DMA into the VU. A3.1 had the VU on S_AXI_HPC0 (one port, 4 GB/s): attention at context 512 then takes 7.5 ms per token instead of 1.9 ms, and the full token drops from 57.9 to 43.7 tok/s at N3.0 [sim, Run 11].
  - VU small traffic (KV append writes, norm γ vectors) → S_AXI_HPC0.
  - PicoRV32 → DDR window via HPC1 (descriptors, small data).
- **Addressing:** the descriptor bases are 32-bit **offsets** into the BitSieve DDR region. Its 40-bit base is a CSR written by the PS at boot.

**A7-Lite build (secondary):** as in A3.0. PicoRV32 + engine (1 slice) + VU + MIG DDR3 + UART, all on `ui_clk` 100 MHz.

| Address (PicoRV32 view) [spec] | Region |
|---|---|
| 0x0000_0000 – 0x0000_FFFF | Firmware BRAM (64 KB) |
| 0x1000_0000 | UART (A7-Lite) / PS mailbox (KV260) |
| 0x1100_0000 | BitSieve CSRs + monitor counters (AXI-Lite; same registers as `bs.stat`). **Run 30 (`rtl/bs_soc.sv`), PicoRV32 view:** 0x00 GSEED_LO, 0x04 GSEED_HI (a write starts the 21-cycle round-key FSM one cycle later), 0x08 TOK[13:0], 0x0C GSCALE[17:0], 0x10 GSH[4:0], 0x14 GSTAT {busy[3], err[2], seeded[1], rk_ok[0]} (read only); full-word writes, which wait (mem_ready low) while the engine is busy; the PS AXI-Lite view of the same registers is not built yet |
| 0x1200_0000 – 0x1200_FFFF | Scratchpad, **64 KB** (Run 11; was 32 KB): h, x, y, q, softmax blocks, VU temporaries. **Run 24 (`rtl/bs_soc.sv`):** 4 banks × 2 048 × 64 b; 64-b word q in bank q[5:4] at index {q[12:6], q[3:0]}, so the 4 y rows r + 16k written per cycle hit 4 banks; y row r = 64-b word r (y_dst is a 64-b word offset, x_src and the descriptor address 32-b word offsets); the CPU waits (mem_ready low) while the engine owns the scratchpad |
| 0x1300_0000 | VU control |
| 0x8000_0000 – 0xBFFF_FFFF | 1 GB DDR window into the BitSieve region (KV260: via HPC1 + base CSR; A7-Lite: 512 MB DDR3) |

### 3.1 VU sizing (new in A3.1)
At KV260 speeds, attention is no longer small. At 512 context it needs ≈ 58.7 M MACs and 29.4 MB of INT8 KV per token [est]:
- a 16-MAC/cycle VU takes ≈ 14.7 ms per token, almost as long as all the weight streaming (≈ 17 ms at B = 2);
- 128 MAC/cycle cuts this to ≈ 1.8 ms [est].

**Spec:** the KV260 VU has **≥ 64, target 128 INT8 MAC/cycle**, on DSP48E2s (the K26 has 1,248), plus LUT exp / rsqrt / SiLU. The A7-Lite VU stays at 16 MAC/cycle.

**Run 11 (full-token model, `sim/2026-12-08_run11_vu_token/`, `model/cycle/bitsieve_vu.py`) [sim, op-level VU + cycle-level engine]:**
- **Attention is bandwidth-bound, not MAC-bound.** Per layer and token it streams 2 × 8 × ctx × 130 B (INT8 K and V + FP16 scales). With KV stream mode (4 HP ports, 64 B/cycle) and GQA 2 (each K/V byte feeds 2 MACs) the ports deliver exactly enough for **128 MAC/cycle**: M = 256 gains nothing with INT8 KV, M = 64 loses 9 % of the token at ctx 512 and 24 % at ctx 2048. Attention ≈ 1.9 ms per token at ctx 512 (0.5 at 128, 7.5 at 2048).
- **Element lanes: E = 16** (FP16/fixed, with the SFU LUTs). All element-wise passes of a layer take ≈ 12 µs (0.33 ms per token); E = 4 costs only 2.5 % of the token, E = 64 gains 0.7 %.
- **VU command queue [spec]:** the PicoRV32 writes one command list per layer (VU ops and `bs` descriptors); the VU sequencer runs it. Saves ≈ 0.1 ms per token (firmware at ≈ 40 cycles per command otherwise).
- **Tile-streamed post-processing [spec]:** the VU scales / norms / RoPEs / SiLUs the outputs of tile τ while the engine streams tile τ+1 (qkv, gate;up); only the last tile's share is exposed (saves 0.16 ms per token).
- **Online softmax in 256-position blocks [spec]:** the scratchpad peak stays at ≈ 29 KB at any context (buffering the scores of all heads needs 47 KB at ctx 1024 and 142 KB at 4096). Scratchpad sized **64 KB** (2 URAM blocks) for headroom.
- **Run 15:** every VU number format is fixed in §7.5 (bit-exact golden `model/golden/vu_a3.py`).
- INT4 KV (time only): +0.2 % at M = 128; +5.7 % at ctx 512 and +32 % at ctx 4096 only with M = 256.

## 4. Data formats (Figures S5, S7)

**INT4 sign-magnitude** (all modes):
- w ≈ s·t, with t = (−1)^sign · (4·m2 + 2·m1 + m0).
- P0 = {sign, m2} and P1 = {m1, m0}. Zero stays zero.

**Nested residual INT8** (mode M1 only):
- w ≈ s·(t + r/16), with r = round(16·(w/s − t)) ∈ [−8, 7].
- R0 = {r3, r2} (two's complement: {0, 1, −2, −1}·4) and R1 = {r1, r0} (unsigned).
- **Code bit order (Run 8):** bit 1 of each 2-bit code is the first-named field (sign, m1, r3, r1); t = 0 is stored with sign = 0.
- **Scale format (Run 8):** S_i = fp16(max_g s_ig / 255), s8_ig = clip(⌈s_ig / S_i⌉, 1, 255); t and r are rounded against s8·S_i. Versus float scales this adds ≤ 1 % weight-error energy on every Qwen3 matrix (mean INT4 0.01507 vs 0.01499) [meas].
- **LM-head rule (Run 12) [spec]:** the head's screen planes use **one super-scale for the whole matrix** (S_i = S for every row; s8 still per row and group). Then the logit order equals the order of the reduce output y_int, and the top-K tracker needs no per-row S_i and no FP multiplier. Cost on the real Qwen3-0.6B head: +1.2 % weight-error energy, no s8 clamps at 1; two-pass KL 0.00731 vs 0.00729 with exact per-row ranking, FP argmax always in the top-128 (768 positions) [meas]. The row-major pass-2 copy keeps per-row S_i.
- The residual range assumes t = round(w/s). Any quantiser that moves t by more than half a step (e.g. GPTQ) makes r clip (Run 7: 22–31 % of weights) [meas]; see §8.

**Tiers per column j:**
- *hi* = the top N_hi columns by \|x_j\|;
- *lo* = the next N_any − N_hi;
- *skip* = the rest.

| Mode (2 b) | hi fetches | lo fetches | Bits/weight | Use |
|---|---|---|---|---|
| M0 {4,skip} | P0, P1 | (N_hi = N_any) | 4·N_any/d | Only where the allocator picks it: B ≤ 2.5, or under a storage cap. On Qwen3, down tolerates 25 % skipping at INT4 quality [meas, Run 6]. **Never below 3 b/w (more than 25 % skip) in any matrix when the model budget is B ≥ 3** (low-bit floor, Run 7). **LM-head pass-1 screen: S2.0 since Run 17** (the floor does not apply: the screen only ranks rows for pass 2, §6.6) |
| M1 nested {8,4,skip} | P0, P1, R0, R1 | P0, P1 | (8·N_hi + 4·(N_any − N_hi))/d | **Default for B ≥ 3** (Qwen3: 3.0 b/w halves dense-INT4 KL [meas, Run 6–7]); per-layer budgets 3.0–5.0 b/w at B = 3.5 (Run 7); LM head pass 1: **N3.0 screen** (Run 10; was N_hi = d → dense INT8); since Run 17 only in Gumbel mode; since Run 18 not used by the KV260 head (both modes use S2.0), still used by A7-Lite block refine |
| M2 {4,2,skip} | P0, P1 | P0 (→ {0, ±5.5}) | (4·N_hi + 2·(N_any − N_hi))/d | **Dropped from RTL v1 (Run 8):** it never won (Day 1, Day 2, Run 6) and needs a fractional operand. Mode code 2 is reserved |
| M3 dense | P0, P1 for all | — | 4 | Baseline |

## 5. DRAM layout (Figure S5; F2 redraw: `diagrams/solid_v2/S5v2_DRAM_Layout_KV260_F2`, Run 9)

- Each input group is **packed as one stacked matrix** (q;k;v → d_out = 4096; gate;up → 6144), with one descriptor, one plan and one budget.

Per group, per row tile τ (τ = 0 … n_tiles − 1):

```
N0 region : N0_base + τ·(d_in·512) + j·512 + {0: P0_j, 256: P1_j}       (all modes)
N1 region : N1_base + τ·(d_in·512) + j·512 + {0: R0_j, 256: R1_j}       (M1 only; separate region = Run-3 "sep")
Scales    : SC_base + τ·(n_groups·1024) + g·1024 + row                   (8-bit; 1 KB per group per tile)
Super-scale per row (FP16) : SS_base + 2·row_global
```

- **Inside a chunk:** beat b (16 B) holds rows 64b … 64b+63. Row 64b + l uses bits [2l+1 : 2l].
- **On the KV260, align each region to 4 KB.** Use the DDR controller's bank-group-interleaving address mapping (Run 3: the map changes dense efficiency by up to 17 points). The dense baseline uses the same best map.
- **Qwen3-0.6B footprint [est]:**
  - M0 layers + INT8 LM head (tied embedding) + 1 k-token INT8 KV cache ≈ 439 MB.
  - Fully nested (8 b/w stored for every layer) ≈ 660 MB.
  - Both fit the KV260 easily.
  - **Run 10:** the two-pass LM head adds a row-major INT8 copy of the head (per row: 1024 B q = 16t + r, 8 B s8, 2 B super-scale; ≈ 157 MB, 4 KB aligned, read by the VU through the engine's HP ports in KV stream mode since Run 11; was HPC0). KV260 only; it does not fit the A7-Lite image.
  - **Run 13 (A7-Lite head):** no row-major copy. Pass 2 re-reads the 64-row beat blocks of the top-K rows from the column planes themselves (**block refine**, §6.6): 64 KB per block, ≈ 90 blocks (5.9 MB) per token at K = 128, ≈ 25 blocks (1.6 MB) at K = 32 [meas block counts]; 0 MB extra storage. For SmolLM2 (the A7-Lite's main model) a row copy would fit (≈ 28 MB), so this matters mainly for Qwen3 on the A7-Lite.
  - **Run 15 (KV cache):** K and V stay INT8 per (position, kv head) with an FP16 scale (130 B per position and head), but K is stored **smoothed**: k' = k·(1/c_d) with a calibrated per-(layer, kv head, channel) factor c_d (§7.5). Tables c and 1/c: 2 × 8 × 128 fp32 per layer (8 KB; 224 KB for 28 layers), read with the layer's command list.
  - **Run 18 (KV260 head image):** both head modes now screen with S2.0 (P0/P1 + scales only) and pass 2 reads the row copy, so the head's N1 region (R0/R1, ≈ 79 MB) is not written to the KV260 image. The A7-Lite image keeps it (block refine reads R0/R1).
  - On the A7-Lite, every extra stored b/w adds ≈ 55 MB [est]: a 5 b/w cap gives ≈ 494 MB (fits); uncapped ≈ 600 MB (does not fit).

## 6. Engine microarchitecture (Figures S3, S4, S6, S7; S3 F6 redraw: `diagrams/solid_v2/S3v2_Engine_KV260_F6`, Run 7)

Overview: a **shared front-end** feeds **S replay slices** (S = 4 on the KV260, 1 on the A7-Lite). Each slice has its own AXI port, AGU, router, 64 lanes and 4-DSP scale stage.

### 6.1 Front-end: budget-exact tiering (once per token per input group)
1. **Load x:** the VU or CPU writes x (INT8, d_in ≤ 4096) to the scratchpad.
2. **Pass 1, histogram** at **4 columns/cycle** (four 15-bin histograms summed before the scan):
   - \|x\| = (x ⊕ s) + s;
   - bin = 0 if \|x\| = 0, else 2e + m (e = leading-one position, m = the next bit, m = 1 when e = 0);
   - 15 bins with lower edges {0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128}.
3. **Scan** (15 cycles), top-down from bin 14:
   - cum += hist[b];
   - the boundary bin b_hi is the bin where cum first exceeds N_hi;
   - all bins above it are taken whole, and r_hi = N_hi − cum(bins > b_hi) of its columns are admitted;
   - the same rule gives b_any and r_any;
   - **Run 11 option (hist_fused) [spec]:** the VU's INT8 quantise pass of x fills the 15-bin histogram at its own rate (16 columns/cycle; 16 log-bin encoders + an adder per bin), so pass 1 leaves the critical path and only the 15-cycle scan stays exposed (saves 0.2 ms per token, ≈ 1 % [sim]);
   - budgets: N_hi and N_any come from descriptor w7 as exact column counts (Run 8; see §7.1).
   - Encoding of the scan result (Run 8): b_full = the lowest bin taken whole (15 = none), r = columns admitted from bin b_full − 1.
4. **Pass 2, tier map**, in column order, at **4 columns/cycle** (Run 9: 1 column/cycle costs +0.6 % layer time [sim]):
   - hi if bin > b_hi, or bin = b_hi and admit_hi < r_hi (then admit_hi++);
   - the same rule with N_any gives non-skip;
   - the result matches `budget_masks_hw()` bit for bit.
5. **Overlap (new in A3.1):**
   - The planner consumes pass 2 group by group and emits plan entries in group order.
   - **Replay starts as soon as group 0's entries exist.** Only pass 1 + the scan are exposed.
   - Estimated exposed front-end [est, KV260, B = 2]: 1.0–5.8 % of a group's time (o and down are the worst). The A3.0 serial front-end would cost 11–42 %.
6. **RTL (Run 19, `rtl/bs_frontend.sv`) [spec + sim]:** pipeline = scratchpad read (1 cycle) → 4 log-bin encoders → **bin register** → 4 partial histograms (15 × 13 b flops) → Σ (1 cycle) → two scans (15 cycles) → **r = N − cum in its own cycle** → pass 2. Pass-2 admit: column k of a word is admitted from the boundary bin when (number of boundary-bin columns before it in the word) < admit counter; the counter drops by the word's count once per word (no serial decrement chain). Tier stream to the planner through a 4-entry FIFO with valid/ready. Measured in the RTL on 1 792 real cases [sim]: scan valid at d/4 + 19 cycles, **first Plan RAM entry at d/4 + 58** (replay may start), front-end done at d/2 + 31 … 157 (planner back-pressure); exposed front-end per token 0.227 ms = **1.96 % of the N3.0 engine time** (Run 9 model: 2.3 %). Yosys estimate: 2.6 k LUT, 1.2 k FF, 10 LUT levels [est, not Vivado]; the first version (serial admit, no bin register) had 15.

- **Run 22:** the tier FIFO also carries each word's 4 x bytes (`t_x`), so the top writes x and the tier code of 4 columns per cycle into the lane blocks' x / tier RAMs as the planner consumes the tier word (no separate x copy pass).

### 6.2 Planner and coalescer
- For each scale group g (128 columns), in order, it emits:
  1. a scale burst (1 KB; suppressed if the group is empty);
  2. N0 runs (maximal runs of consecutive non-skip columns);
  3. N1 runs (maximal runs of hi columns; M1 only).
- Gaps of ≤ Θ columns are merged (default Θ = 0). Runs never cross a group boundary.
- **Plan RAM entry (32 b):** [31:30] region (0 SC, 1 N0, 2 N1), [29:18] start_col, [17:10] ncols, [9:8] planes, [7] group_end, [6] last, [5:0] rsvd. An SC entry carries the group index in start_col and ncols = 0 (Run 8).
- Θ merging applies to N0 runs only; N1 runs use Θ = 0 (Run 8).
- Depth: ~~4096 entries~~ **4 128 entries, 13-b addresses (Run 23)**. Real Qwen3 maximum: 779 entries (down at N3.0) [meas, Run 8]; analytic worst case per group 1 SC + 64 N0 + 64 N1 runs = 129 (alternating hi / skip columns, M1, Θ = 0), so **32 × 129 = 4 128 at d_in 4 096** (24 × 129 = 3 096 only for d_in 3 072). The 4 096-entry RAM wrapped silently: on the max plan (2 tiles) entries 0–31 were overwritten before tile 1 re-read them (wrong y, 3 136 beats short) [sim, Run 23]; with one tile it passed by luck. A write to a full Plan RAM is refused and sets err (cannot happen for a descriptor that passes the §7.1 checks).
- **Promotion (PROMO_EN, needs Θ > 0):** an accuracy knob paid 1:1 in bytes; off by default.
- **RTL (Run 19, `rtl/bs_planner.sv`) [spec + sim + meas]:** collector (128-column shift registers of non-skip / hi bits) → when a group is loaded, run-start and run-end vectors s = c & ~(c≪1), e = c & ~(c≫1) → each cycle the lowest remaining start and end bits are found (log-depth prefix OR) and **cleared** → event register (SC / RUN / group end / matrix end) → **pending entry** that applies Θ merging (N0 only), group_end and last, then writes the Plan RAM. One entry per cycle; a group costs entries + 3 (M0/M3) or + 4 (M1) cycles. Real activations (1 792 matrix runs): mean 27–28 entries per group, max 51 → ≤ 55 cycles per group, inside the ≥ 64 cycles 4 slices take per group [meas]; the analytic worst case (129 entries) would take 133. Yosys estimate: 1.7 k LUT, 0.9 k FF, 11 LUT levels [est]; the first version (two chained linear priority searches from a position register) had 57 LUT levels and 4.2 k LUT.
- **Run 23 (Astra port) [spec + sim]:** (a) **empty plan**: when no entry is produced (every column skipped, e.g. N_any = 0), the planner pulses `empty` with done; the dispatcher then marks the plan complete with 0 units and finishes, the AGUs read nothing and the reduce writes **zero rows for every tile** (the Run-22 RTL hung). (b) **finishing**: at the matrix end the planner stays busy (and stops taking tier beats) until the last entry is accepted by the Plan RAM, then pulses done (Run 19 pulsed done while the word could still be refused); costs 1 cycle per matrix.

### 6.3 Replay slices → AXI (new in A3.1: S parallel slices)
- **Dynamic group dispatch (column split):**
  - Each scale group's plan entries (SC, N0, N1) form one work unit.
  - Each slice, when free, takes the next unit, **including units of the next tile** (Run 8: no per-tile barrier; slices wait only at the end of the matrix).
  - The slice accumulates its **partial** y in one of **two partial-y buffers (ping-pong by tile parity, 1024 × 36 b each)**.
  - When all units of tile τ are done, a 4-way adder reduces the S partial y vectors of τ (1024 × 36 b).
  - Run 8 [sim, unit-level, real Qwen3 activations]: slice efficiency 90.8 % with a per-tile barrier → **97.1 %** without it at N3.0 (qkv 87 → 98 %, gate;up 91 → 99 %); largest-unit-first ordering adds only 0.3 %. o (1 tile, 16 groups) stays at 91 %.
  - Real burst sizes (Run 8): mean 1.2–1.6 KB per AXI read at N3.0/N3.5/S2.5 vs 3.9 KB dense; ≈ 125 k reads per token at N3.0 vs 57 k dense. Input to the cycle-level model.
- **Why column split and not tile split:**
  - o and down have a single 1024-row tile, and T = 256 would mean 64-B chunks, which Run 3 showed hurt DDR4 ×64.
  - Dispatching whole groups keeps C = 256 B and balances load even though the bytes per group vary with the token.
- **Per slice:**
  - address = region base + τ·tile_stride + start offset;
  - **reads of 16 beats (256 B = one chunk)** (Run 9): the PS slices longer HP bursts into 16-beat bursts anyway, and each chunk is 256 B;
  - **16 outstanding reads per port** (HP issuing capability set to its maximum, 16; engine read queue 16 × 256 B per slice). Run 9 [sim, N3.0]: O = 4 reaches only 0.66 of the ideal at 300 ns HP latency, O = 8 reaches 0.91 up to 300 ns but 0.83 at 500 ns, O = 16 holds 0.90 up to 800 ns;
  - **look-ahead claim**: a slice claims its next unit when it has *issued* the last read of the current one, not when the data has arrived (+0.9 % vs claim-on-done [sim]).
- **Same plan for every tile:**
  - the front-end runs once per input group;
  - qkv: 4 tiles; o: 1; gate;up: 6; down: 1; LM head: 149.
- **RTL (Run 20, `rtl/bs_dispatch.sv`, `rtl/bs_agu.sv`, top `rtl/bs_replay.sv`) [spec + sim]:**
  - **Dispatcher:** builds a unit table (first Plan RAM address of each unit, ≤ 32 units) by snooping the planner's Plan RAM writes, so replay starts as soon as unit 0's group_end entry is written; grants one unit per cycle, tile-major, round robin over the asking slices. A slice asks in the cycle after its unit's last read address was accepted (look-ahead claim); a slice granted in the previous cycle is masked (the first version granted it twice and lost a unit). **New interface signal `tiles_done`** (from the reduce): a unit of tile τ is granted only while τ ≤ tiles_done + 1 (two partial-y buffers). Tile offsets τ·d_in·512 and τ·d_in·8 are formed by addition (no multiplier).
  - **Plan RAM:** ~~4096 × 32 b (4 RAMB36)~~ **4 128 × 32 b (Run 23; 9 RAMB18 in Yosys with the single enabled read port)**, one write port (planner) and **one read port shared by the 4 AGUs** through a round-robin arbiter (data the next cycle). An entry yields ≥ 2 reads (≥ 32 beats), so the port is lightly used: conflicts ≤ 0.09 % of cycles on real matrices [sim].
  - **AGU per slice:** FETCH (Plan RAM) → LOAD (tile base + col·512 or g·1024, own cycle for the 32-b add) → PREP (len = min(16, beats left, beats to the 4 KB boundary), registered) → ISSUE (AR; ≤ 16 outstanding; one 38-b tag per read: {τ, unit_end, len, region, offset[21:4]}). At most one read address every 2nd cycle, 8× what a 16-beat read stream needs. A region base that is not 4 KB / 256 B aligned is handled (reads start mid-chunk and are cut at 4 KB), checked on relocated cases.
  - Measured [sim, Icarus, real Qwen3-0.6B matrices, nominal BFM]: port utilisation 0.855 on average over 51 real matrix runs (o 0.77–0.79, qkv / gate;up 0.86–0.90); RTL vs the Run-12 behavioural read path with the golden forced assignment −1 to −2 points at the nominal and ideal profiles, +5 points at the harsh profile (dynamic dispatch absorbs slow ports), equal at O = 4 (0.42–0.45, the Run-9/12 result again). Yosys [est]: AGU 395 LUT / 282 FF, router 271 / 790, dispatcher 480 / 600; non-adder logic ≤ 9 LUT levels, the AGU's 13-level paths are plain 32-b additions (CARRY8 in Vivado).
- **Plan RAM read port (Run 23) [spec + est]:** the granted AGU's address is selected first, then one enabled synchronous read (`pr_data <= pram[read_index]` when any grant; no reset on the data register; `ram_style = "block"`). The Run-20 code (one read per slice inside the grant loop) mapped to 260 RAM64M8 LUTRAM primitives in Yosys; now 9 RAMB18 and no LUTRAM for the Plan RAM [est, Yosys, not Vivado]. Same cycles.
- **AGU next-entry prefetch (Run 22) [sim + est]: measured, not adopted.** Parameter PF in `bs_agu.sv` (0 = Run-20 pipeline, default; 1 = read the unit's next Plan RAM entry into a 32-b register while the current entry issues, entry change ISSUE → LOAD → PREP; 2 = also pre-form the next address, ISSUE → PREP). On the 3 real Run-8 cases × nominal / harsh / ideal profiles the matrix cycles change by −0.64 … +0.34 %, and on the 51 real matrices PF 1 gives the same port utilisation as Run 21 (0.8865 → 0.8862). A per-cycle attribution of every port cycle shows why: the entry pipeline with nothing outstanding is ≤ 0.04 % of slice-cycles, because 16 outstanding 256-B reads (256 data cycles) hide the 4–6-cycle entry change. The losses on real matrices are data in flight under back-pressure (5.2 % nominal), end-of-matrix imbalance (2.4 %; o 7.1 %) and the fixed 519-cycle tail (1.8 %); the ping-pong window and the lanes never stalled a slice. Cost [est, Yosys]: PF 1 +16 LUT, PF 2 +126 LUT / +58 FF per AGU.
- **Dispatch order (Run 26) [spec + sim + est]: largest unit first once the plan is complete (ORD 1, adopted; `rtl/bs_dispatch.sv`, default 1 in `bs_core`).** The dispatcher adds up each unit's beats from the snooped Plan RAM words (SC 64, N0/N1 32 per column; 32 × 16-b table), keeps a taken mask per tile, and a serial scanner (one unit per cycle, pick ready ≤ nu + 1 cycles after a grant, hidden by the look-ahead claim) offers the largest untaken unit of the current tile (ties → lower index). Before the plan is complete, units go out in plan order, so the front-end overlap is unchanged; unit sizes are the same in every tile, so all later tiles are largest-first. Measured on 36 real Qwen3-0.6B matrix runs (layers 0/13/27 × 4 groups × N3.0/N3.5/S2.5, nominal BFM) [sim]: end-of-matrix imbalance 4.35 → 2.05 % of slice-cycles, cycles −2.36 % on average (o −6.6 %, down −1.0 %, gate;up −1.1 %, qkv −0.7 %; 9 runs +0.05 … +0.63 %), port utilisation 0.875 → 0.896; per token ≈ −0.20 ms at N3.0 (−1.7 % of layer time) [est]. Cost [est, Yosys]: dispatcher 505 → 860 LUT, 634 → 1 094 FF, 9 LUT levels. Formal [bounded]: each unit once per tile and largest-first after plan completion (`sim/2026-12-16_run26_matrix_tail/formal/`). **Not adopted (backlog):** a Stream-K-style split of the matrix tail; a unit model fitted to the RTL (0.14 % error on ORD 1) gives only −1.8 points more on o and −2.2 on down, for a reduce change and a second scale-burst read.
- **Θ calibration at boot:** measure t_issue per port. Use Θ > 0 only if N_txn·t_issue > T_DRAM (Run 3).

### 6.4 Stream router (one per slice)
- In-order tags {region, plane, col} come from a FIFO of the slice's plan entries.
- SC beats go to the scale buffer; N0/N1 beats go to the operand path and lanes.
- **KV stream mode (Run 11) [spec]:** for a descriptor with mode = 2 (STREAM; the code freed by M2), the AGU reads one contiguous region (start, length) split over the 4 slices in 256-B reads, and the router sends every beat to the VU input FIFO (16 B per slice per cycle = 64 B/cycle) instead of the lanes. Used for the K and V streams of attention and the LM-head pass-2 rows. Cost: a 2:1 mux per router and a 64-B/cycle FIFO into the VU.
  - **Reorder contract (Run 12) [spec]:** read k (256 B, ARLEN = 15) is issued by slice k mod 4; start must be 256-B aligned (so no read crosses 4 KB). Each slice lands beats in a **staging buffer of 2 × 256 B** and holds RREADY low when no slot is free; the VU FIFO drains reads in global order k = 0, 1, 2 … , cut-through (64-B word w of read k leaves once beats 4w … 4w+3 are in). The VU therefore sees the region in plain address order whatever the port latencies. Golden: `stream_reads()`, `stream_fifo()`; vectors `sim/2026-12-08_run12_verif_kit/vectors/stream_*`. Run 12 [sim, Icarus, randomised BFM]: on a 256 KB stream with random 160–640 ns latency the VU gets 0.88 / 0.91 / 0.91 words per cycle with 1 / 2 / 4 staging slots (0.98 at a fixed 280 ns), so 2 slots. Short streams lose to start-up latency (16 KB: ≈ 0.6), so **one STREAM descriptor covers a whole layer's K (or V) for all kv heads** (contiguous in the [kv head][pos] layout), not one per head.
- **RTL (Run 20, `rtl/bs_router.sv`, `rtl/bs_stream_merge.sv`) [spec + sim]:** a 16-entry tag FIFO per slice (single AXI ID, in-order R, so no tag RAM; with several IDs the HP port could reorder and a tag RAM would be needed); each beat is labelled from the head tag and a beat counter: kind (SC / operand / STREAM), plane type {region = N1, plane}, column, beat (row block), SC row, tile τ, group end (last beat of a unit). RREADY = output register free (zero-bubble pass-through). The keep decision (planned or promoted column) moves to the lane block, which reads the tier map with x_j. STREAM staging is distributed RAM (per slice 4 banks × 8 words of 128 b; a 64-B word = the 4 banks at one address): as flops it cost 16 k FF + 6.6 k LUT [est]. VU words per cycle [sim]: 256 KB stream 0.96, 16 KB 0.61, 9 KB 0.48 (short streams are latency-bound, as in Run 12).
- No tag RAM.

### 6.5 Operand table and lanes (multiplier-free, per slice)
- **Per column j**, broadcast to the 64 lanes: operand bus {0, x, 2x, 3x}, with 3x = x + 2x.
- **Per beat, each lane:**
  1. takes its 2-bit code;
  2. decodes it with the per-plane LUT → (sel, neg, shl2, acc_id);
  3. 4:1 select → optional ≪2 → ±;
  4. adds into acc[acc_id][b].

| Plane | code → contribution | Into |
|---|---|---|
| P0 {sign, m2} | latch sign[b]; + (m2 ? 4x : 0), signed | acc0 |
| P1 {m1, m0} | ±{0, x, 2x, 3x} using latched sign[b] | acc0 |
| R0 {r3, r2} | {0, x, −2x, −x} ≪ 2 | acc1 |
| R1 {r1, r0} | {0, x, 2x, 3x} | acc1 |
| P0 alone (M2) | {0, ±5.5x} (1 fractional bit) | acc0 |

- **Per lane:** a 16-bit sign latch and ~~2 × 2 × 16 × 20-bit accumulator banks~~ **2 × 16 × 24-bit accumulator words (ping-pong by group parity; Run 21)**.
- **Throughput:** 1 beat per cycle per slice. On the KV260: 4 slices × 16 B × 250 MHz = 16 GB/s.
- **RTL (Run 21, `rtl/bs_lanes.sv`) [spec + sim + est]:**
  - **x / tier RAM** per slice (4 096 × {tier[1:0], x[7:0]}, registered read, BRAM), written by the front-end's tier stage; the lane block makes the keep decision (P planes: tier ≠ skip or promo_en; R planes: tier = hi). Accept → x read → one stage: operand bus (3x = x + 2x), 64 × (decode, 4:1 select, ≪2, ±) and the accumulator read-modify-write. Negation is folded into the accumulate adder (XOR + carry-in), not a separate negate.
  - **One accumulator per row (changed):** the lanes accumulate **a = 16·acc0 + acc1 directly** (P-plane contributions enter 4 bits up, R-plane contributions at bit 0) in a 24-b word, instead of two 20-b banks that the drain combines. Same result bit for bit (linear); 24 b covers the analytic worst case (acc0 18 b → a ≤ 23 b). Memory: 32 words {bank, beat} × 64 lanes × 24 b in LUTRAM, 1 write + 2 async reads (lane RMW, drain). Yosys [est]: LUTRAM 2 912 → 1 888 LUTs per slice (−35 %), logic LUTs unchanged.
  - **Fresh flags** 2 × 16 (bank, beat): a word not yet written in the current group reads as 0, so the bank swap needs no clearing pass (flags cleared when the drain finishes the bank).
  - **Run 22:** the x / tier RAM is 4 banks × 1 024 × 10 b (bank = column mod 4, one RAMB18 each, registered read per bank, then a 4:1 select) with a 4-column write port (one tier word per cycle from the front-end, `x_we4`) next to the 1-column test port; the read is unchanged (one column per beat). +1 RAMB18 per slice [est].
  - Sign latch 16 × 64 flops (P0 sets, P1 of the same column uses it 16 beats later). Beats of one chunk always arrive in beat order, so the single-stage RMW has no hazard.

### 6.6 Scale stage and output (per slice)
- At group end the lanes swap banks, and the 4 DSPs drain the full bank:
  - a_i = (acc0_i ≪ 4) + acc1_i (Run 21: the lanes accumulate a_i directly, §6.5);
  - y_i += s8_{i,g}·a_i;
  - this takes 256 cycles.
- **Stall rule:** if a group has fewer than 256 beats, the lanes wait (STALL_SCALE).
- **Tile end:** reduce the S partial y vectors (36 b) at **4 rows/cycle** (256 cycles; Run 9: 1 row/cycle costs +3.0 % layer time because the last tile's reduce is exposed in every matrix [sim]), then write y_tile to the scratchpad (for the LM head: to the top-K tracker below, Run 10). Run 9: two partial-y buffers per slice are enough (0 reuse conflicts on real plans [sim]).
- **Final scaling:** y_i ← s_x·S_i·y_i/16 (VU).
- **RTL (Run 21, `rtl/bs_lanes.sv` drain, `rtl/bs_reduce.sv`, top `rtl/bs_engine.sv`) [spec + sim + est]:**
  - **s8 buffer** per slice: 4 banks × 32 words {bank, w ≫ 2} × 128 b (LUTRAM); the SC beat of rows 16w … 16w + 15 goes to bank w mod 4 of the accumulating bank, so the next group's s8 bytes load while the previous group drains.
  - **Drain:** at the group-end beat the lanes swap banks and the drain reads the other bank for 256 cycles; multiplier k (k = 0 … 3, one DSP48 each) takes lane 16k + m of beat b in cycle 16b + m (a 16:1 select per multiplier, not 64:1). Pipeline: async read → register a, s8 → product (25 × 9 b) + partial-y read → write.
  - **Partial y:** 2 parities (tile τ mod 2) × 4 banks (one per multiplier) × 256 × 36 b = 8 RAMB18 per slice (SDP); one read port per bank, used by the drain on its own parity and by the reduce on the other. A **yval flag** per parity: the first drain of a tile in a slice writes s8·a instead of y + s8·a, a slice with no unit of the tile reads as 0, and the reduce clears the flag (`rr_clr`), so neither side needs a clearing pass.
  - **Reduce:** counts the slices' drain-done events per parity; when the count equals the units per tile (from the dispatcher, valid once the plan is complete) it reads the 4 slices' partial y of tile τ at 4 rows/cycle (256 cycles, 4-way adder tree), streams y_tile, then clears the parity and increments **`tiles_done`** (the dispatcher's window, §6.3).
  - **y_ready (Run 23) [spec + sim]:** the reduce output has a 4-entry queue {τ, row, 4 × 36 b}; a partial-y read is issued only when a slot is reserved (queue used + reads in flight < 4), so a consumer that is not ready (scratchpad port B, top-K tracker) pauses the reduce without losing a row; y_valid = queue not empty. The engine is otherwise unchanged (same cycles with y_ready = 1).
  - Measured [sim, all RTL from the Plan RAM to y_tile]: the exposed tail from the last beat to the last y_tile row is **519 cycles in every matrix** (drain 256 + reduce 256 + 7 pipeline cycles; the Run-9 cycle model assumed 512), 2.2 % of a real matrix on average. STALL_SCALE occurs only on the sparsest matrices (layer-27 down, units < 256 beats): ≤ 957 slice-cycles, ≤ 1.3 % of the slice-cycles. Port utilisation on 51 real matrix runs: 0.887 (Run 20 with behavioural lanes: 0.854; the behavioural consumer's random 95 % ready was pessimistic).
  - Yosys [est, not Vivado]: one lane block ≈ 10.9 k logic LUT + 1.9 k LUTRAM LUT + 11 RAMB18 + 4 DSP48; reduce ≈ 0.6 k LUT. **The 4 × 64 lanes are ≈ 83 % of the engine's logic (blocks 1–6 ≈ 52.5 k LUT, 45 % of the XCK26)**; to be checked in Vivado before the VU is added.
- **LM-head top-K tracker (Run 10) [spec]:** when the descriptor sets topk_en, the reduce output is not written to DRAM. A K-entry tracker (K = 2^log2K, default 128; BRAM min-heap behind a 4-wide threshold pre-filter, since only ≈ K·ln(V/K) ≈ 900 of 151 936 rows are inserted per token) keeps the K largest screen logits and their row ids, then writes them to the scratchpad. Pass 2 runs on the VU: for each of the K rows, read 1 034 B from the row-major copy, 1024 INT8 MACs with x, apply s8 per group and S_i → refined logit; the sampler uses the K refined logits (Run 13: the screen logits elsewhere are not stored, see the sampling rule below). Pass 2 costs ≈ 13 µs per token at K = 128 [est]. **Bit rules (Run 16) [spec]:** y2_i = Σ_g s8_ig·Σ_j q_ij·x_j (exact integer, q = 16t + r of the per-row-S copy), z_i = fp32(y2_i)·((s_x·2⁻⁴)·S_i) (the §7.5 final scale); greedy = max z_i over the K rows, ties → lower row id. On real data the two-pass greedy token equals the full INT8 head's at 1 980 / 1 980 positions [meas]; golden `sim/2026-12-10_run16_whole_token/headspec.py`, check `tb_vu.sv +HEAD`.
- **Tracker details (Run 12) [spec + sim]:**
  - **key:** with the uniform-S head (§4) the tracker compares y_int (36 b) directly; ordered key ok = y_int + 2^35, compared value {ok, ~row[17:0]} so **equal keys go to the lower row**. A3 as written (rank y_int with per-row S_i) is wrong: on real data it puts the FP argmax outside the top-128 at 0.8 % of positions (2.7 % at K = 32) and raises two-pass KL by 21 % [meas]. Fallback if a per-row-S head is ever needed: key = fp32(fp32(y_int)·fp32(S_i)) (RNE), S_i streamed per tile (2 KB), same ranking as exact on 768/768 positions [meas].
  - **structure:** fill phase writes the first K rows directly (4 per cycle), then one heapify (K/2·log2 K = 448 cycles); then a 4-wide pre-filter against the threshold register (= heap minimum) → **insert FIFO of 8** → BRAM min-heap with **≤ 8 cycles per insert** (one level per cycle).
  - **screen budget (Run 17) [spec + meas + sim]:** the head descriptor runs pass 1 as **M0 {4,skip} at B = 2.0 (S2.0: N_any = 512 of 1 024 columns, P0/P1 planes only)**, uniform super-scale as before, and normal mode uses **K = 512** (log2K = 9). On 1 980 real positions with every block at spec, the full-INT8-head argmax sits at screen rank ≤ 20 (N3.0: ≤ 8; S1.5: ≤ 131; S1.0: ≤ 588), so the hardware greedy token equals the full INT8 head's at every position for S2.0 with any K ≥ 32; K = 512 keeps the merged-logit KL within +2.5 % (wiki) / +1.9 % (code) of the N3.0 + K = 128 head. Pass 1 falls from 59.8 to 40.3 MB and from 3.83 to 2.63 ms per token [sim]. Tracker at K = 512: ≤ 1 887 replacements, ≤ 11.4 k stall cycles per token (≤ 46 µs, < 0.3 % of a token, not hidden any more) [sim]; heap 512 × 54 b = one BRAM36. The screen budget is a descriptor field, so N3.0 / K = 128 stays available. ~~Gumbel mode keeps the N3.0 screen~~ **Run 18: Gumbel mode also uses the S2.0 screen, with K = 128** (see the Gumbel-mode bullet). S1.0 / S1.5 rejected (greedy changes at 0.05–2.6 % of positions for K ≤ 128).
  - **load on real screens [sim]:** 517 mean / 612 max replacements per token after the fill (the random-order estimate above, ≈ 900, is pessimistic: Qwen3's high logits sit in the low token ids, so inserts stop after ≈ 20 of 149 tiles). Reduce stalls ≤ 3.2 k cycles per token, all in the first tiles and hidden inside one 6 443-cycle tile period; 16-cycle inserts reach 6.4 k (too close), so 8 is the limit.
  - golden: `topk_key()`, `topk_reference()`, `topk_tracker()`; vectors `sim/2026-12-08_run12_verif_kit/vectors/topk_*`.
  - **RTL (Run 27, `rtl/bs_topk.sv`, block 9) [spec + sim + est]:** inputs = the reduce stream (y_valid / y_ready / y_tau / y_row / 4 × 36 b; row = 1024τ + y_row + 16k) + log2k (K ≤ 2^LK, LK = 9), n_rows (rows ≥ n_rows, the last tile's padding, are ignored), n_tiles, o_base; output = one 64-b scratchpad word per cycle {[57:40] row, [39:0] ok} with o_valid / o_ready. Structure: a beat register whose lanes are pre-filtered against the root when the beat is accepted (a stale threshold only admits extra candidates; each FIFO key is compared again with the live root when popped), an 8-entry FIFO (all candidates of a beat at once), and a min-heap of K nodes: **root in a register, nodes {2p, 2p+1} as one 108-b word at address p − 1 of a simple dual-port RAM** (one read, one write with half-word enables). Sift-down reads the children's pair, does the three compares v > c0, v > c1, c0 > c1 in parallel, writes the parent and reads the next pair: **one level per cycle**. Phases and measured cost [sim]: **fill 1 row per cycle** (the spec said 4: one write port is enough, 519 cycles at K = 512, inside the first tile), Floyd heapify ≈ 1.1 k cycles at K = 512 (≈ 300 at K = 128; Run 12 assumed K/2·log2K), **insert = log2K + 1 cycles (8 at K = 128, 10 at K = 512**; Run 12 assumed ≤ 8), and an output of **K extract-min steps written min → o_base + K − 1 … max → o_base**, i.e. the golden `topk_reference` order used by HEAD_CRC (5.3 k cycles ≈ 21 µs per token at K = 512, 1.1 k at K = 128; exposed after the last tile, ≈ 0.13 % of a 62 tok/s token [est]). On 15 real head screens (prompts 'en' / 'code', S2.0 K = 512 normal mode, S2.0 Gumbel keys K = 128, N3.0 K = 128) the RTL insert count equals an exact replay in reduce order (1 286–1 662 at S2.0 K = 512, 420–592 at K = 128), reduce stalls are 7.9–10.2 k / 1.8–2.5 k cycles per token and **never delay the last tile** with the real tile periods (4 418 / 6 443 cycles). Yosys [est, not Vivado] at LK = 9: ≈ 2.6 k LUT, 1.2 k FF, **2 RAMB36E2**, 13 LUT levels (the read-address register has no reset so the pair RAM maps to block RAM; with a reset it became 64 RAM64M8 + read muxes, ≈ 4.9 k LUT, and chaining min-child → compare gave 18 levels). At LK = 7 Yosys keeps the 64-deep RAM in LUTRAM.
- **Sampling rule (Run 13) [spec + meas]:** with topk_en the screen logits outside the top-K are never stored, so the VU samples from the **K refined logits only**. On real Qwen3-0.6B (768 positions) this is exact for greedy, top-k ≤ K (Qwen3's own defaults T 0.6, top-k 20, top-p 0.95; and T 0.7, k 20, p 0.8) and min-p 0.1: total-variation distance to the FP-head sampler 0.031, equal to the full INT8 head [meas]. It is **not** exact for temperature-only or top-p ≥ 0.9 sampling at T = 1: the FP mass outside the top-128 is 9.8 % on average (median 4.5 %, p99 53 %; FP layers), and TV rises from 0.028 (INT8 head) to 0.105 (K = 32: 0.166; K = 512: 0.066) [meas].
- **Gumbel mode (Run 13) [spec]:** for full-vocabulary sampling at temperature T, a per-row Gumbel noise n_i = round(g_i·T/c) is added to y_int before the tracker (c = s_x·S/16 = logit per y LSB, computed by the firmware per token; g_i = −ln(−ln u_i), u_i from a 16-bit counter-based PRNG seeded by (seed, token, row), via a LUT; 4 noise units at the reduce rate; |n| ≤ 2^23 on real data, saturating 36-b add). The VU regenerates g_i for the K rows and returns argmax_i(z_i/T + g_i) over the refined logits. Golden-model check on real data (hardware integers, golden tracker, 4 096 draws): the sampled token equals the full-INT8-head Gumbel sample in **100 %** of draws at K = 32 and K = 128 (T = 1.0 and 0.7) [meas]; tracker load at K = 128 ≤ 656 inserts per token, stalls ≤ 3.1 k cycles (hidden, as Run 12); at K = 32 ≤ 180 inserts [sim]. **Default K = 32 in Gumbel mode** (N3.0 screen). **Run 18 [meas + sim]: Gumbel mode runs on the S2.0 screen with K = 128.** Over 1 980 real positions × 24 draws × T 0.7 / 1.0 / 1.5 (every block at spec, golden segmented-ROM noise) the full-vocabulary winner sits at perturbed-screen rank ≤ 46 with S2.0 (N3.0: ≤ 13; S2.5: ≤ 31); K = 32 misses it in 2 of 47 520 draws per T (4.2·10⁻⁵), K ≥ 64 in none (P(differ) < 2.1·10⁻⁵ at 95 %, pooled over T); K = 128 leaves a 2.8× margin over the deepest winner seen. Bound: TV(hardware, softmax(z/T)) ≤ P(differ) + TV(seg6 ROM) ≈ 2·10⁻⁵ + 5.3·10⁻⁵ (worst position 1.6·10⁻⁴), vs 0.028 for the INT8 head itself. Tracker at K = 128 on real Gumbel keys: ≤ 632 inserts, ≤ 3.2 k stall cycles per token, inside one S2.0 tile period (4 418 cycles) [sim]. Gumbel-mode token 57.9 → 62.3 tok/s at ctx 512 (46.2 at 2048) [sim]. With both modes on S2.0 the KV260 head never reads its N1 (R0/R1) planes: **drop them from the KV260 DRAM image (−79 MB)**; the A7-Lite keeps them for block refine. Golden `sim/2026-12-11_run18_gumbel_s2/gumbel_s2.py`. Top-p cannot be combined with Gumbel mode (it needs the sorted mass); use normal mode (top-k ≤ K) or Gumbel mode (T only, optionally with top-k ≤ K among the K rows).
- **Gumbel noise unit, bit-exact (Run 14) [spec + meas]:** golden `speck_round_keys`, `speck32`, `gn_v32`, `gn_seg_index`, `gn_lut_seg`, `gn_scale_csr`, `gn_noise`, `gn_key`, `gumbel_unit_seg`, `vu_gumbel_pick` in `model/golden/bitsieve_a3.py`.
  - **PRNG:** Speck32/64 (Beaulieu et al. 2013; 22 rounds, α 7, β 2) in counter mode: block = {TOK[13:0], row[17:0]} (x = upper word), key = GSEED (64 b, round keys computed once per seed). Output v = {x, y} (32 b). 22 pipelined ARX stages per unit, 4 units (one per reduce row); no state, so any row order and the VU's regeneration give the same v. u16 statistics over 2^22 counters equal numpy PCG64 (χ² z 0.83 vs 0.94) [meas].
  - **Segmented Gumbel ROM (replaces the flat u16 LUT of Run 13):** s = number of leading ones of v (≤ 31), m = the next 6 bits; ROM[(s ≪ 6) | m] = round(−ln(−ln u_mid)·2^11), u_mid = middle of the entry's u interval; 2 048 entries × 17 b (Q5.11, g ∈ [−1.71, 21.78]); 1 BRAM36 (dual port) per 2 units [est]. Reason: a flat ROM's top levels are coarse (g = 11.8, 10.7, 10.2 …) and with 151 936 competing rows the exact full-vocabulary TV to softmax(z/T) is 0.059 mean / 0.246 worst (u12) and 0.017 mean / 0.053 worst (u16) at T = 1; the segmented ROM gives 5.3·10⁻⁵ mean / 1.6·10⁻⁴ worst (b = 6; b = 8: 1.0·10⁻⁵) [meas, 16 real positions, exact computation, `sim/2026-12-09_run14_gumbel_blkagu/tv_full.py`]. For comparison the INT8 head itself is at TV 0.028 from the FP head (Run 13).
  - **Scale:** p = g × GSCALE (17 × 18 b, 1 DSP48E2), n = (p + 2^(GSH−1)) ≫ GSH (arithmetic, round half up), key = sat36(y_int + n). Firmware: GSCALE ∈ [2^17, 2^18), GSCALE/2^GSH ≈ (T/c)/2^11 (`gn_scale_csr`); real values GSCALE 1.3–2.6·10^5, GSH 9–12, |n| ≤ 3.4·10^6 at T = 1 [meas].
  - **VU pick:** score_i = fp32(fp32(z_i)·fp32(1/T)) + fp32(g_i·2^−11), token = argmax, ties → lower row. The tracker never changes the token (screen + tracker vs full-vocabulary LUT sample: 0 / 12 288 coupled draws differ, K = 32 and 128) [meas].
  - **Vectors / testbench (Run 14):** `gnu_speck` (published test vector 1918 1110 0908 0100 / 6574 694c → a868 42f2 + 1 023 random), `gnu_rom`, `gnu_real` (16 384 real rows), `gnu_edge` (4 096 rows, saturation, every GSH), `topk_gumbel_real` (the whole real screen through the Run-12 tracker); `tb_gumbel.sv`.
  - **RTL (Run 28, `rtl/bs_gumbel.sv`, block 10) [spec + sim + est]:** sits between the reduce output and `bs_topk` (same stream format in and out: valid / ready, τ, y_row, 4 × 36 b; out = keys). Per lane (4 lanes, one per reduce row, row = 1024τ + y_row + 16k) a fixed pipeline of **30 stages** with one enable: s0 block {TOK, row}, s1–s22 one Speck ARX round each, s23 leading-one count s, s24 index (s ≪ 6) | m, s25 ROM read (2 048 × 17 b, block RAM), s26 g × GSCALE (DSP48E2, 17 × 19 b signed), s27 q = p ⋙ (GSH − 1), s28 n = (q + 1) ⋙ 1 (= (p + 2^(GSH−1)) ⋙ GSH, the same bits with one adder less per stage; GSH = 0 → n = p), s29 key = sat36(y + n) with overflow taken from the top 4 bits of the 39-b sum. A valid shift register with reset, adv = !k_valid ∨ k_ready (= y_ready); y / row / τ travel in delay lines without reset (shift-register LUTs). gumbel_en = 0 → key = y with the same latency. **Key schedule:** `bs_gnu_ks`, an FSM that computes the 22 round keys in 21 cycles after a GSEED write (seed_load) into a 352-b shift register (rk_ok when done); the firmware writes GSEED once per seed, not per token. TOK / GSCALE / GSH / gumbel_en are static CSRs while the head runs. Measured [sim]: 9 lane runs (1 024 Speck vectors incl. the published one, 16 384 real + 4 096 edge rows, with 30 % stall) and the chain runs bit-exact (v, index, g, n, key; set and order of the top-K); on real S2.0 screens at T = 1 the tracker's candidates / inserts / stalls equal Run 27's (bs_topk alone on the golden keys) and the token finishes 30 cycles later (0.12 µs). Yosys [est, not Vivado]: unit ≈ 5.8 k LUT, 4.1 k FF, 170 SRL, 4 DSP48E2, 4 RAMB36 (one ROM per lane; two dual-port ROMs would halve it), 16 LUT levels in the LUT-only depth recipe = the 39-b saturating add (a carry chain in Vivado); key schedule 89 LUT. Faults 1–7 caught.
  - **In `bs_core` (Run 29, `rtl/bs_core.sv` TOPK = 1, `rtl/bs_ctrl.sv`) [spec + sim + est]:** with w0.topk_en the reduce stream goes to `bs_gumbel` (noise only when gumbel_en; otherwise y passes unchanged through the same 30-stage pipeline) and on to `bs_topk` (start = the descriptor's start pulse, K = 2^log2K, o_base = y_dst, n_rows = 1024·n_tiles − n_pad); scratchpad port B receives no y rows. The tracker's K words leave on a **new single-word port** (`sk_we / sk_addr / sk_wdata`, 64 b at y_dst + i, i = 0 the largest; shares port B's ready; `bs_soc` writes them into the 4-bank scratchpad). RUN ends only when the tracker has written its last word. The Gumbel CSRs are bs_core inputs (`g_seed` + `g_seed_load`, `g_tok`, `g_scale`, `g_sh`; `g_rk_ok` out); in `bs_soc` they are not CPU-mapped yet (tied off, so Gumbel descriptors are rejected there). Measured [sim, Icarus, Run-12 BFM ARREADY 70 % / RVALID 80 % / latency 40–160, real Qwen3-0.6B head, Run-16 uniform-S planes, FP-model hidden state]: S2.0 K = 512 ('en' position 37 and 'code' position 35) and S2.0 + Gumbel T = 1 K = 128 run 149 tiles, 2 517 504 beats and 157 344 reads (= golden) and finish at 793 437 / 793 551 / 789 029 cycles (**≈ 3.17 ms per token at 250 MHz**; the Run-17 cycle model gave 2.63 ms nominal / 3.56 ms pessimistic), port utilisation 0.79; the noise unit adds 30 cycles, the sorted output 5.3 k cycles at K = 512 (1.1 k at K = 128) after the last y; tracker inserts 1 595 / 1 503 / 527 per token = Run 27 / 28 (bs_topk alone); every result word equals the golden top-K (set and order). Four synthetic head descriptors (garbage in the padding rows, port-B back-pressure 40–70 %, harsh BFM, Gumbel with and without a testbench wait for rk_ok) pass; faults F4 (no noise), F5 (n_pad ignored), F6 (RUN ends before the tracker), F8 (result address + 1) are caught; F7 (START does not wait for rk_ok) is **not observable**: the first y beat reaches the noise unit thousands of cycles after the 21-cycle key schedule, so the wait is a safety interlock only. Yosys [est]: bs_ctrl ≈ 1.15 k LUT with the head fields (Run 28: 1.25 k in the same recipe; within run-to-run noise of the mapping), 20 levels (the 64-b counters).
- **Block refine (Run 13, A7-Lite) [spec]:** pass 2 without the row-major copy. The VU de-duplicates the K row ids into 64-row block ids (row ≫ 6); a block-refine descriptor (M1, all columns hi, blk_en) makes the AGU read only beat b of every column's P0, P1, R0, R1 chunks (16-B reads) plus the block's s8 bytes, and the ordinary lanes compute all 64 rows at INT8 (uniform-S planes; sampler TV within 0.0015 of the row copy [meas]). Cost [est]: A7-Lite DDR3 ×16 (one BL8 per read) 5.0 ms per token at K = 128 (pessimistic 11.3), 1.4 ms at K = 32, vs a 38.8-ms N3.0 screen [sim]; Qwen3 tok/s 4.7 (INT8 head) → **6.5** (K = 128) / 6.6 (K = 32). On the KV260 it would cost 1.46 ms (16-B reads waste ¾ of each DDR4 burst) vs 13 µs for the row copy (64.8 → 59.2 tok/s), so **the KV260 keeps the row copy**.
  - **Read list (Run 14) [spec]:** block list at w6 = {n_blocks, block ids}; per block b (τ = b ≫ 4, bb = b & 15), per scale group g: one 4-beat read of the 64 s8 bytes at SC_base + τ·n_groups·1024 + g·1024 + 64·bb, then per column j of g: P0, P1 (N0_base + τ·d_in·512 + j·512 + {0, 256} + 16·bb) and R0, R1 (same offsets in N1), one 16-B read each → 8 + 4 096 reads (66 048 B) per block of the head. Golden `blk_list`, `blk_descriptor`, `blk_agu`, `blk_refine`; real token (K = 32): 23 blocks, 94 392 reads, 1.52 MB [meas]; `tb_blkagu.sv` checks every address and the 64 rows of y per block (real weights) bit-exact.

### 6.7 Control FSM
- **Errors (Run 23, `rtl/bs_ctrl.sv`) [spec + sim]:** a sticky `err` (cleared by bs.cfg). (1) A descriptor that fails the §7.1 checks is rejected in START: no start pulse, no read, chain stopped, DONE with irq, not counted in JOBS. (2) Any accepted R beat with RRESP ≠ OKAY (new per-port `rresp` input) sets err: the job drains every response (no hang), bs_core discards its y writes from then on, it counts in JOBS, and the chain stops after it. DONE raises irq when err is set even without irq_en.

`IDLE → DESC → HIST (4 col/cycle) → SCAN → {TIER+PLAN ∥ REPLAY τ (S slices: STREAM ↔ DRAIN)} → REDUCE → FLUSH → DONE`.
- Groups are processed in sequence, because each group's input depends on the previous result.
- **RTL (Run 22, `rtl/bs_ctrl.sv`, top `rtl/bs_core.sv`) [spec + sim + est]:** IDLE → DESC (8 descriptor words from the scratchpad, one per cycle) → START (one pulse to the front-end, planner and engine) → RUN → FLUSH → next descriptor if w6 ≠ 0 (chain without the CPU) or DONE (irq if w0.irq_en). HIST / SCAN / TIER+PLAN / REPLAY / REDUCE are not controller states: each block has its own FSM, all start on the same pulse and overlap through the valid/ready streams. RUN ends when the engine is done (reads back, every tile reduced, lanes idle) and the front-end and planner are idle (**Run 29: and the top-K tracker has written its K words**). STREAM descriptors start only the engine. Scratchpad: port A (32-b read) serves the descriptor and the x words; port B writes y_int, 4 rows per cycle (rows r + 16k, so 4 banks by row[5:4]), row r of tile τ at y_dst + 1024τ + r. Measured [sim, 51 real matrices]: the first Plan RAM entry comes d/4 + 58 + 11 cycles after bs.run (11 = DESC + START); a whole matrix takes +2.3 % cycles over the engine-only testbench. Yosys [est]: ≈ 1.1 k LUT / 0.9 k FF, mostly the twelve 64-b counters; its deepest path is a 64-b counter add (CARRY8 in Vivado).

## 7. Programming model (Figure S8; F6 redraw: `diagrams/solid_v2/S8v2_ProgModel_KV260_F6`, Run 13)

### 7.1 Descriptor (32 B)
| Word | Fields |
|---|---|
| w0 | mode[1:0] (0 M0, 1 M1, **2 STREAM (Run 11, KV stream mode; Run 12 fields: w1 = n_reads (all 32 b), w2 = start offset (256-B aligned), w5[31:16] = VU consumer id (0 K, 1 V, 2 head rows), other words 0)**, 3 M3), promo_en[2], theta[5:3], frac_hi[15:8], frac_any[23:16] (informative only since Run 8), irq_en[24], **topk_en[25], log2K[29:26]** (Run 10; LM head only), **gumbel_en[30]** (Run 13; noise scale T/c and seed in CSRs), **blk_en[31]** (Run 13, A7-Lite block refine: w6 = scratchpad offset of the block-id list instead of next) |
| w1 | d_in[15:0], n_tiles[31:16] |
| w2 | N0_base (offset into the BitSieve DDR region) |
| w3 | N1_base (0 if no N1) |
| w4 | SC_base |
| w5 | x_src[15:0], y_dst[31:16] (scratchpad word offsets) |
| w6 | next (descriptor chain; 0 = end). **Run 29: the chain pointer is w6[15:0] (scratchpad word address); w6[31:16] = n_pad for topk_en descriptors** (rows of the last tile beyond the matrix, n_rows = 1024·n_tiles − n_pad; the Qwen3 head: 149 tiles, n_pad 640) |
| w7 | **N_hi[12:0], N_any[28:16], tag[31:29]** (Run 8: exact budgets. The 8-bit fractions cannot express N = d_in, e.g. dense INT8 for the LM head, and are off by up to 5 columns from the allocator's budgets) |

**Descriptor checks (Run 23) [spec]:** normal modes are rejected when d_in = 0, d_in > 4 096, d_in not a multiple of 128, n_tiles = 0 or > 4 096, N_hi > N_any, N_any > d_in, **M0 with N_hi ≠ 0** (the golden `budgets()` / `descriptor()` already give N_hi = 0 for M0; Astra uses the same rule), or N0_base / SC_base (and N1_base in M1) not 16-B aligned; STREAM is rejected when n_reads = 0 or the start is not 256-B aligned. Before Run 23 such descriptors ran (d_in not a multiple of 128 and n_tiles = 0 hung the engine). **Run 29 (head fields) [spec + sim]:** also rejected: blk_en (block refine is not in RTL v1), topk_en with STREAM, log2K = 0 or > 9, n_pad > 1 023, n_tiles > 256 with topk_en (row ids are 18 b), K > n_rows, topk_en when the tracker is not built (TOPK = 0), gumbel_en without topk_en or before any GSEED write since reset; a valid Gumbel descriptor waits in START until rk_ok. 9 / 9 such descriptors rejected in RTL (err, irq, no read, no write, JOBS 0).

**Gumbel-mode CSRs (Run 14) [spec]:** GSEED[63:0] (Speck key; Run 28: writing it starts the 21-cycle round-key FSM, status bit rk_ok; bs.run must wait for it), TOK[13:0] (token counter; re-seed after 16 384 tokens), GSCALE[17:0], GSH[4:0] (noise scale), INVT (fp32 1/T, VU). Written by the firmware per token (GSCALE/GSH from c and T). **Run 30 (CPU map + firmware) [spec + sim]:** the CSRs are registers in `bs_soc` at 0x1100_0000 (§3 table); bs_core keeps them as ports. Firmware order per token: (new seed only) GSEED_LO, GSEED_HI, poll GSTAT.rk_ok; then TOK, GSCALE, GSH; then bs.cfg / bs.run / bs.wait. Measured on the PicoRV32 [sim]: 3 CSR stores ≈ 60 cycles, a new seed + rk_ok poll ≈ 80 more (rk_ok already set at the first poll), bs.cfg + bs.run 14–21 cycles (firmware layout); a Gumbel descriptor issued before any GSEED write is rejected (err + irq, 0 beats, JOBS 0). Changing only TOK re-draws the noise without a re-seed (checked: different golden top-K, bit-exact). Real Qwen3-0.6B S2.0 head from firmware [sim]: greedy K 512 793 482 cycles and Gumbel T = 1 K 128 788 812 cycles from bs.run to the bs.wait return (3.17 / 3.16 ms at 250 MHz), every result word = golden, tracker inserts 1 595 / 527 (= Runs 27–29); firmware control 47 / 198 cycles per token (≤ 0.03 %). Planted CSR faults (HI write without key-schedule start, TOK ignored, GSEED halves swapped, GSH decoded onto GSCALE) all fail the testbench. Yosys [est]: CSR block + decode ≈ +203 LUT / +136 FF in the bs_soc glue.

### 7.2 PCPI custom instructions (custom-0, opcode 0001011, funct7 = 0)
| funct3 | Mnemonic | Semantics |
|---|---|---|
| 000 | `bs.cfg rs1` | Load the descriptor at rs1 |
| 001 | `bs.run rd` | Start the front-end + replay; rd = job id |
| 010 | `bs.wait rd` | Hold the CPU (pcpi_wait) until DONE; rd = status |
| 011 | `bs.stat rd, rs1` | rd = monitor counter[rs1] |

**Encodings (Run 24, `rtl/bs_pcpi.sv`) [spec + sim]:** R-type, other funct7 / funct3 values are left unanswered so the PicoRV32 traps them (illegal instruction). `bs.cfg`: rs1 = CPU address of the descriptor in the scratchpad window, bits [15:2] = scratchpad word address; clears err and the counters; ignored while busy. `bs.run`: rd = job id (1, 2, … since reset), or 0xFFFF_FFFF and no start when busy (no command queue in v1). `bs.wait`: pcpi_wait while busy; rd = {JOBS[15:0], 13'b0, irq seen since bs.run, err, done = 1}. `bs.stat`: rd = counter rs1[3:0], high half if rs1[4]. Every command answers in 2 cycles; bs.wait returns 2 cycles after the engine goes idle. Measured on one real layer (layer 13, N3.0, 4 matrices) [sim]: control cost per matrix = bs.cfg + bs.run 18 cycles + bs.wait return 2 + 8 × bs.stat 83 = **103 cycles, 0.39 % of the engine time** (20 cycles without the counter reads). A hardware chain (w6) saves only this CPU time: the descriptors of a chain do not overlap (qkv → o → down chain 65 382 cycles vs 65 385 as three runs). Yosys [est]: bs_pcpi ≈ 100 LUT / 86 FF; PicoRV32 (RV32I + PCPI + counters) ≈ 1.1 k LUT / 0.6 k FF.

### 7.3 Monitor counters (64-bit, per slice + totals)
- 0 CYC_BUSY
- 1 CYC_FRONT
- 2 BEATS_TOTAL
- 3 BEATS_PLANNED
- 4 BEATS_PROMO
- 5 AXI_TXN
- 6 STALL_DRAM
- 7 STALL_SCALE
- 8 SLICE_IDLE (new: load-balance check)
- 9 TRACE_CRC (Run 18, 32 b): CRC-32 (IEEE 802.3, reflected, = zlib.crc32; init/final XOR 0xFFFFFFFF, reset per layer) of the 1 024 fp32 words of the layer output h2 as the VU writes them, one word per cycle (off the critical path; ≈ 1 k cycles per layer of ≥ 80 k).
- 10 HEAD_CRC (Run 18, 32 b): CRC-32 of the K tracker row ids (u32) followed by the K refined logits z (fp32 bits), in tracker order.
- **12 TOPK_CAND, 13 TOPK_INS, 14 TOPK_STALL (cycles the reduce was held), 15 TOPK_CYC (Run 29, `bs_core`):** the tracker counters of the last head descriptor (32 b, per descriptor, not totals). Real S2.0 K = 512 token: 1 616 / 1 595 / 9 950 / 793 423 [sim].

**Trace log (Run 18) [spec + meas]:** after each layer the firmware appends TRACE_CRC to a per-token log in DRAM; after the head it appends HEAD_CRC and the token id (30 words per token). The PS compares the log with the golden list (`sim/2026-12-11_run18_gumbel_s2/trace_A.hex`, `trace_B.hex`); the first differing word names the first wrong layer or the head. Golden model, prompt A, 16 tokens [meas]: of four planted faults, the two that change a layer output (+1 LSB on one reduce output of layer 13 down; one VU residual-add lane one ulp low in layer 5) are named at the right layer at the first decode step while all 16 generated tokens stay identical; the two that only change values feeding an INT8 quantiser (one rmsnorm lane in layer 5; one gate;up row of layer 20 off by x₀) are absorbed by q8, so every output is bit-identical and the trace correctly shows nothing (`trace_hash.json`, `mask_check.json`). A token-only check would have missed all four. Cost [est]: one 32-b CRC unit (≈ 100 LUTs) and 30 words of DRAM per token.

**RTL (Run 22) [spec]:** counters 0–8 as listed, totals over all descriptors since the last bs.cfg; BEATS_TOTAL counts R beats on the 4 HP ports; BEATS_PLANNED adds, per finished tile, the plan's beats (SC entry 64, N0/N1 entry ncols·32; STREAM 16 per read); BEATS_PROMO reads 0 (promotion off in RTL v1; Θ-merged gap columns are inside the plan's ncols); STALL_DRAM = slice-cycles in RUN with a unit in hand but no R beat; SLICE_IDLE = slice-cycles in RUN with no unit and nothing outstanding; **new 11 JOBS** (descriptors completed). TRACE_CRC / HEAD_CRC are VU registers. In every tb_core run BEATS_PLANNED = BEATS_TOTAL = golden beats × jobs and AXI_TXN = golden reads × jobs [sim].

Derived figures:
- achieved BW = 16·BEATS_TOTAL / time;
- useful BW = 16·(PLANNED + PROMO) / time;
- UBR = useful / achieved.

### 7.4 Firmware: one decode step (per layer)
0. **(Run 11)** The PicoRV32 writes the layer's command list into the VU command queue; the VU sequencer issues the VU ops and `bs` descriptors in order, prefetching each descriptor during the preceding VU step.
1. VU: RMSNorm → x (the quantise pass also fills the engine histogram).
2. `bs` qkv.
3. VU: q/k head RMSNorm, RoPE (cos/sin row of the position, 512 B from DDR once per token), **K smoothing (Run 15: k·(1/c), q·c)**, KV append (HPC0 write), attention: K then V streamed through the engine's HP ports (STREAM descriptors), online softmax in 256-position blocks.
4. `bs` o → VU: residual add + RMSNorm.
5. `bs` gate;up → VU: SiLU·mul.
6. `bs` down → VU: residual add.
7. After the last layer: final norm (§7.5 rmsnorm, q8) → `bs` LM head pass 1 (S2.0 screen since Run 17, also in Gumbel mode since Run 18 with K = 128; 149 tiles, topk_en) → VU pass 2 (top-512 rows at INT8 from the row-major copy; Run 16: top-128) → argmax / sampling over the **K refined logits** (Run 13: the tail logits are not stored; normal mode for greedy / top-k ≤ K / min-p, Gumbel mode with K = 128 (Run 18; was 32 on N3.0) for temperature-only sampling; A7-Lite: block refine instead of the row copy). **Run 30:** before pass 1 in Gumbel mode the firmware writes TOK / GSCALE / GSH (and GSEED + rk_ok poll for a new seed) through the 0x1100_0000 CSR window, and reads registers 12–15 after bs.wait (`sim/2026-12-18_run30_soc_head/fw/main_head.c`).

On the KV260, the PS starts the first token through the mailbox and receives the tokens.

### 7.5 VU number formats, bit-exact (Run 15) [spec + meas]
Golden: `model/golden/vu_a3.py` (every function = one VU op); sim: `sim/2026-12-10_run15_vu_formats/`.
- **Element arithmetic:** IEEE fp32 on E = 16 lanes; **round-to-nearest-even on every op, results below 2^−126 flushed to a signed zero (FTZ), no fused multiply-add** (a·b + c is two roundings), no inf/NaN in normal operation (Xilinx Floating-Point operators in this mode). int → fp32 RNE; fp32 → int RNE (ties to even), then clip.
- **Sums** (RMSNorm Σh², softmax l): lane l adds elements l, l+16, l+32 … left to right (zero padded), then a halving tree (lane i + lane i+8, +4, +2, +1). **Max** is exact.
- **SFUs (one per 16 lanes; ROMs 3 × 256 × 32 b = 3 KB):**
  - rcp(a), a > 0: r0 = ROM_rcp[frac[22:15]]·2^−e (ROM = 1/(1 + (i+½)/256)), r1 = r0·(2 − a·r0). Max rel. error 3.9·10⁻⁶ [meas, every mantissa].
  - rsqrt(a): odd = e mod 2; r0 = ROM_rsq[odd·128 + frac[22:16]]·2^−(e−odd)/2, r1 = r0·(1.5 − (0.5·a)·(r0·r0)). Max rel. 5.8·10⁻⁶.
  - exp2(t), t ≤ 0: t < −126 → +0; n = ⌊t⌋, f = t − n, k = ⌊256 f⌋, d = f − k/256 (both exact), y = ROM_exp[k]·(1 + d·ln2), result y·2^n (FTZ). Max rel. 3.8·10⁻⁶ [meas, 2^24 inputs]. A 64-entry ROM without the linear term has 1.1·10⁻² (rejected).
- **Ops (in this order of roundings):**
  - quantiser q8(v): m = max|v|, s = m·fp32(1/127), k = rcp(m)·127, q = clip(rne(v·k), ±127); m = 0 → q = 0, s = 0. KV cache: the stored scale is fp16(s) (RNE).
  - final scale: c_i = (s_x·2⁻⁴)·S_i, y_i = fp32(y_int)·c_i.
  - RMSNorm: r = rsqrt(Σh²·(1/d) + ε) (1/d exact for d = 1024, 128; ε = fp32(10⁻⁶)), y = (h·r)·γ.
  - RoPE (rotate-half): o1 = x1·c − x2·s, o2 = x2·c + x1·s with the fp32 cos/sin row of the position (RNE of float64, stored in DDR).
  - **K smoothing (Run 15):** k' = k·(1/c), q' = q·c with c_d = max|k_d| over a calibration set (per layer, kv head, channel), normalised to geometric mean 1 per head; q'·k' = q·k up to rounding.
  - attention per head, blocks of 256 positions: cq = s_q·fp32(log2e/√128); sc_p = (fp32(q_int·k_int,p)·s_k,p)·cq (log2 units); per block m' = max(m, max sc), p = exp2(sc − m'), l = l·α + Σp with α = exp2(m − m') (first block: l = Σp); w = p·s_v,p, re-quantised to **UINT8 per block** (w_max = max w, kw = rcp(w_max)·255, w_q = clip(rne(w·kw), 0, 255)); o = o·α + fp32(Σ w_q·v_int)·(w_max·fp32(1/255)); out = o·rcp(l). QK and AV run on the 128-MAC integer array (INT8×INT8, UINT8×INT8, exact int32).
  - SiLU·mul: e = exp2(−|g|·log2e), r = rcp(1 + e), σ = r (g ≥ 0) or e·r (g < 0), out = (g·σ)·u. Max rel. 8.1·10⁻⁶.
  - residual: h + y.
- **Quality on real Qwen3-0.6B [meas, teacher forcing, 3 × 512 WikiText-2 tokens + 512 code tokens, KL to the FP model]:**
  - with FP weights (the VU's own error): INT8 K/V with one scale per (position, head) gives KL 0.083 wiki / 0.055 code; keeping q in fp32 does not help (0.080); with q, K, V unquantised the rest of the VU is exact to KL < 10⁻⁴. Cause: outlier key channels (max/median of max|k_d| per head: median 9.6, p90 28, max 100 [meas]). **With K smoothing: 0.0015 / 0.0013** (55× lower; α = 0.5: 0.0020).
  - with the N3.0 engine: ideal VU (FP K/V, the assumption of Runs 6–14) 0.203 / 0.194; draft formats without smoothing 0.256 / 0.283 (+26 % / +45 %); **§7.5 with K smoothing 0.216 / 0.194** (+7 % / 0 %; per-window differences −0.001 to +0.017, within the run-to-run spread of N3.0).
  - rejected element formats: fp16 overflows on Qwen3 activations (NaN); bf16 +8 % KL over fp32. P·V in fp32 instead of UINT8: no gain. Online-softmax blocks of 32: no change beyond noise.
- **Token-level check (Run 15):** real layers 0, 13, 27 at position 299 (context 300, 2 blocks): the decode step (golden engine replay + golden VU) equals the teacher-forced pass bit for bit; `sv/tb_vu.sv`, an independent fp32 RNE/FTZ reference written from this section, matches 59 490 values per case (3 PASS) and catches 5 planted faults and a missing smoothing step.

## 8. Offline toolflow (Figure S9)
1. HF safetensors (Qwen3-0.6B: GitHub release, `scripts/get_qwen3.sh`).
2. Quantise (the quantiser is pluggable; no hardware change):
   - INT4 sign-magnitude + residual; G = 128; 8-bit scales + FP16 super-scale.
   - **Rule (Run 7):** matrices in **M1 use RTN t** (r = round(16(w/s − t)) needs |w/s − t| ≤ ½). GPTQ-rounded t made r clip for 22–31 % of weights and raised nested KL by 59 % on held-out text [meas]. GPTQ is allowed only for M0/M3 matrices, and only with a calibration set that covers the target domains: with 2 048 WikiText-2 tokens, GPTQ INT4 cut held-out wiki KL by 38 % but raised code KL by 84 % [meas]. A residual-aware GPTQ (error feedback on the nested grid) is future work.
3. **Allocator** (Runs 4–7):
   - **sensitivity model:** measured block probes (4 layers × group at {4,skip} 2 b) scale a per-matrix output-error proxy from calibration text; the proxy alone is nearly flat across layers and carries little information (Run 7);
   - exact 2-D multiple-choice knapsack over every matrix (fetched bits ≤ B·N, stored bits ≤ cap·N; **no cap on the KV260**);
   - **low-bit floor (Run 7):** for B ≥ 3, no matrix may use M0 below 3 b/w. Without it the additive model under-predicts plans that skip 50 % of some matrices (×1.12–1.22) and the plan loses to uniform nested (+30 % KL held-out at 3.0 b/w);
   - joint validation on a held-out split and a domain-shift set; **keep the uniform/per-type plan if the per-layer plan does not win on held-out data** (Run 7: at 3.0 b/w the floored allocator returns uniform N3.0; at 3.5 b/w it gives −6 %; at 2.5 b/w −20 %; under the 5 b/w cap per-type stays).
   - **LM head (Run 12):** one super-scale for the whole screen matrix (§4); per-row S_i only in the row-major pass-2 copy.
4. **Packer:**
   - bit-plane chunks;
   - N0/N1/SC regions, 4 KB aligned.
5. Descriptor table.
6. DRAM image (.bin) + PicoRV32 firmware (.hex) + PS loader (KV260).
7. **(Run 15)** K-smoothing tables c, 1/c per layer from a calibration pass (`sim/2026-12-10_run15_vu_formats/kcal.py`), and the RoPE cos/sin table (fp32, one 512-B row per position).

The golden model generates per-block test vectors from the same image.

## 9. Expected performance: Qwen3-0.6B

**Run 9: cycle-level model (replaces the estimate below as the reference numbers)** [sim; real Qwen3-0.6B plans of 8 decode tokens; engine only, VU excluded; `sim/2026-12-07_run9_cycle_model/`, model `model/cycle/bitsieve_cycle.py`]. Nominal DRAM = 84.5 % of 19.2 GB/s sustained (Li et al.) + 3.8 ns per run start (calibrated to Run 3), HP latency 300 ns, 16 outstanding 256-B reads per port; optimistic / pessimistic bounds in brackets.

| Configuration | layers ms | + INT8 LM head tok/s | + INT4 LM head tok/s |
|---|---|---|---|
| Dense INT4 (D4) | 14.59 | **40.9** (40.9 / 40.8) | 51.1 |
| Nested N3.0 (thesis point) | 11.59 | **46.6** (47.0 / 42.0) | 60.4 |
| Nested N3.5 / per-layer 3.5 b/w plan | 13.29 / 13.28 | 43.2 (43.5 / 39.3) | 54.8 |
| {4,skip} S2.5 | 9.85 | 50.8 (51.3 / 45.4) | 67.5 |

- LM head (tied, 149 tiles): INT8 9.85 ms, INT4 4.96 ms. At N3.0 the INT8 head is **46 % of the token time**.
- N3.0 vs dense INT4: 1.26× on the layers (bytes 1.33×), **1.14× per token with the INT8 head** (1.03× pessimistic), 1.18× with INT4 heads.
- Layer-time efficiency vs bytes/16 GB/s: dense 0.96, N3.0 0.91. Losses at N3.0: DRAM run-start cost (the KV260's 4 HP ports ≈ the DRAM's sustained bandwidth, so DRAM inefficiency shows up as time), front-end 2.3 %, matrix tails 2.0 % (o and down ≈ 4 % each), slice imbalance at matrix end; scale stalls negligible (≈ 300 cycles per token).
- Adding the A3 §3.1 attention estimate (1.8 ms, 128-MAC VU, 512 context): dense 38.1, N3.0 43.0 tok/s.
- A7-Lite (1 slice, DDR3 ×16, Qwen3-0.6B for comparison only): dense INT4 + INT8 head 4.0 tok/s, N3.0 4.7, S2.5 5.1 [sim].

### Run 10: two-pass LM head [meas quality, sim time; `sim/2026-12-07_run10_lm_head/`]
Quality = KL to the FP model on real Qwen3-0.6B (40 wiki windows / 12 code windows); time = the Run-9 cycle model (nominal DRAM) with real head plans; pass 2 [est].

| Layers + head | head ms | tok/s (engine) | KL wiki / code |
|---|---|---|---|
| Dense INT4 + INT8 head | 9.85 | 40.9 | 0.486 / 0.296 |
| Dense INT4 + INT4 head | 4.96 | 51.1 | 0.517 / 0.321 |
| N3.0 + INT8 head (A3.1) | 9.85 | 46.6 | 0.236 / 0.147 |
| N3.0 + INT4 head | 4.96 | 60.4 | 0.272 / 0.174 |
| **N3.0 + two-pass head (N3.0 screen, K = 128)** | **3.84** | **64.8** (pessimistic 53.5) | **0.241 / 0.149** |

- **1.58× dense INT4 + INT8 head, 1.27× dense INT4 + INT4 head, at half their KL**; +2 % KL vs the INT8 head for 1.39× its speed.
- Head only (FP layers): the screen's top-32 always contains the FP argmax (2 912 positions); greedy top-1 = the INT8 head's.
- A per-token 8-b column choice beats a static outlier keep-list at equal bytes (KL 0.0158 vs 0.0177 at 4.25 b/w).

### Run 11: full token (engine + VU + attention + firmware) [sim; `sim/2026-12-08_run11_vu_token/`]
Engine: the Run-9 cycle model on real plans (nominal DRAM); head pass 1 from Run 10; VU, attention and firmware from the op-level model `model/cycle/bitsieve_vu.py` (E = 16 lanes, M = 128 MAC/cycle). Context 512.

| Layers + head | engine only | A3.1 VU (KV via HPC0) | Run-11 VU (KV via 4 HP ports + overlaps) |
|---|---|---|---|
| Dense INT4 + INT8 head | 40.9 | 30.9 | 38.1 |
| Dense INT4 + INT4 head | 51.1 | 36.4 | 46.8 |
| N3.0 + INT8 head | 46.6 | 34.1 | 43.0 |
| **N3.0 + two-pass head (thesis point)** | 64.8 | 42.8 | **57.9** |
| S2.5 + two-pass head | 73.1 | 46.2 | 64.4 |

- **Thesis point vs dense INT4 + INT8 head: 1.52× (engine only 1.58×); vs dense INT4 + INT4 head: 1.24×** at context 512.
- The speed-up **falls with context**, because BitSieve does not reduce KV bytes: at ctx 128 / 1024 / 2048 / 4096 the N3.0 point gives 63.0 / 52.3 / 43.8 / 33.0 tok/s, i.e. 1.57× / 1.47× / 1.40× / 1.30× over dense INT4 + INT8 head. State the context with every tok/s figure.
- Where the N3.0 token goes (17.3 ms): engine layers 11.35 ms, LM head 3.84, attention 1.90, VU element-wise 0.17, firmware ≈ 0.
- Fix ladder at N3.0 (tok/s): A3.1 42.8 → descriptor prefetch 42.8 → fused histogram 43.2 → tile-streamed VU 43.5 → command queue 43.7 → **KV via 4 HP ports 57.9**. The KV path is the only large fix.
- A7-Lite (Qwen3 for comparison, 16-MAC VU at 100 MHz): attention is MAC-bound (36.9 ms per token at ctx 512); N3.0 + INT8 head 4.0 tok/s at ctx 512 (4.4 at 128).

### Run 16: quality with every block at spec [meas; `sim/2026-12-10_run16_whole_token/`]
N3.0 layers + §7.5 VU + K smoothing + two-pass head (K = 128) + greedy, real Qwen3-0.6B, teacher forcing, 3 × 512 WikiText-2 + 512 code tokens (positions 16–510):

| Head on the same spec layers | KL wiki / code | top-1 wiki / code |
|---|---|---|
| FP head (Run 15) | 0.216 / 0.194 | 74.3 % / 83.6 % |
| full INT8 head | 0.222 / 0.196 | 72.9 % / 84.2 % |
| **two-pass K = 128 (A3)** | **0.225 / 0.199** | 72.9 % / 84.2 % |
| two-pass K = 32 | 0.228 / 0.202 | 72.9 % / 84.2 % |
| N3.0 screen only | 0.250 / 0.218 | 73.1 % / 82.2 % |

- Two-pass greedy = full-INT8-head greedy at every position; FP argmax in the top-128 at every position. Tok/s are unchanged (§9 Run 11: 57.9 tok/s at ctx 512 [sim]).
- **First positions (Run 16, corrected Run 17):** position 0 has 5–7× the KL of later positions under every weight format (N3.0 1.36, dense INT4 2.12); positions ≥ 4 are no worse than the rest. Run 17 showed that "FP weights + VU 0.0000" also removed the engine's INT8 activation quantiser: with FP weights and INT8 x at position 0 the KL is 0.92 (N3.0 spec 1.45, mean of 6 texts), and INT8 weights with a 16-bit x give 0.82, so neither the weights nor the activation alone explain it; a per-token budget boost of position 0 (N4.0 / N5.0 / INT8 weights) lowers position-0 KL only to 1.05–1.10 and leaves later positions unchanged [meas]. Not adopted: position 0 only predicts the first token after a 1-token prompt. A fixed sink prefix with offline KV (PrefixQuant idea) was rejected: it moves the FP model itself by KL 2.9–5.3 at position 0.
- Greedy generation through the decode path (2 prompts × 16 tokens): 31 / 32 tokens = FP argmax on the same prefix; the one flip is at a 0.04-logit near-tie.

### Run 17: LM-head screen budget, every block at spec [meas quality, sim time; `sim/2026-12-11_run17_head_screen/`]
Same text and spec path as Run 16; head screens on the same uniform-S planes; tok/s = Run-11 full-token model (KV via 4 HP ports, nominal DRAM):

| Head (pass 1 + pass 2) | pass 1 MB / ms | KL wiki / code | greedy = full INT8 head | tok/s ctx 512 / 2048 |
|---|---|---|---|---|
| one-pass INT8 head | 157.5 / 9.85 | 0.222 / 0.196 | — | 43.0 / — |
| N3.0 screen + K = 128 (Run 10–16) | 59.8 / 3.83 | 0.225 / 0.199 | 100 % | 57.9 / 43.8 |
| S2.5 screen + K = 512 | 50.0 / 3.23 | 0.227 / 0.200 | 100 % | 59.9 / 44.9 |
| **S2.0 screen + K = 512 (A3 from Run 17)** | **40.3 / 2.63** | **0.231 / 0.203** | **100 %** | **62.2 / 46.1** |
| S2.0 screen + K = 128 | 40.3 / 2.63 | 0.241 / 0.213 | 100 % | 62.3 / 46.2 |
| S1.0 screen + K = 512 | 20.8 / 1.39 | 0.275 / 0.231 | 99.95 % | 67.4 / 48.9 |

- Thesis point now **62.2 tok/s at ctx 512** (dense INT4 + INT8 head 38.1: **1.63×**; Run 11: 1.52×); pessimistic DRAM: S2.0 pass 1 3.56 ms vs N3.0 4.73 ms [sim].
- KL here is the merged-logit KL (screen logits in the tail); the hardware samples only the K refined rows (§6.6), so the greedy column is the one that matters for the demo.

### Earlier analytical estimate (A3.1, 5 Dec) [est]

**KV260 (main)** (`sim/2026-12-05_kv260_platform_estimate/`):
- Weight streaming at 16 GB/s, taken as min(4 HP ports × 4 GB/s, 19.2 GB/s × 84.5 % as measured dense on a KV260 by Li et al.).
- Sparse-plan DRAM efficiency from Run 3 [sim, DDR4 ×64].
- Scales included. Attention, KV and VU time excluded.

| Configuration | ms/token | tok/s |
|---|---|---|
| Dense INT4 layers + INT4 LM head | 18.9 | 52.9 |
| Dense INT4 layers + INT8 LM head | 23.8 | 42.1 |
| BitSieve B = 3 layers + INT8 LM head | 20.5 | 48.7 |
| BitSieve B = 2 layers + INT8 LM head | 17.3 | 57.9 |
| BitSieve B = 2 layers + 4-b-average LM head | 12.4 | 80.6 |

- Attention at 512 context adds ≈ 1.8 ms with a 128-MAC VU, or ≈ 14.7 ms with 16 MAC/cycle (§3.1).
- For comparison: Li et al. report LLaMA2-7B W4 at 4.9 tok/s on a KV260, a 7B model, so not like for like.

**Run 6 correction: quality limits the usable B on Qwen3-0.6B** [meas, real weights, RTN, LM head FP]:
- {4,skip} at B = 2: KL 1.57, WikiText-2 PPL 143 (FP 32.5, dense INT4 48.5). **The B = 2 rows above are a bandwidth ceiling, not a quality-feasible operating point.**
- Nested M1 at B = 3: KL 0.216 vs 0.437 for dense INT4 (PPL 38.4): better quality *and* ≈ 16 % more tok/s than dense INT4 (48.7 vs 42.1 [est]). B = 3.5: KL 0.138.
- Thesis operating point: **≈ 3 b/w nested on the KV260**; on the A7-Lite, the per-type plan under a 5 b/w cap at 3.0 b/w (INT4 quality, 4.8 b/w stored).
- **Run 7 confirmation (new windows, per-layer allocation):** uniform N3.0 stays the 3.0 b/w point (held-out KL 0.255 vs 0.469 dense INT4 RTN and 0.291 dense INT4 GPTQ). Per-layer plans add −6 % at 3.5 b/w and −20 % at 2.5 b/w; 2.5 b/w still does not reach INT4 quality. Remaining levers: the LM head and residual-aware rounding.

**A7-Lite (secondary)**, weight streaming at 96.3 % of 1.6 GB/s:
- dense INT4 + INT8 LM head: 4.1 tok/s;
- BitSieve B = 2 + INT8 LM head: 5.7 tok/s;
- BitSieve B = 2 + 4-b LM head: 8.0 tok/s.

**Findings:**
- The tied LM head is 41 % of the bytes at INT8, so it is the largest single lever.
- Quality per byte (GPT-2 [meas]):
  - uncapped (KV260): dense-INT4 quality at ≤ 3.0 b/w (≥ 25 % fewer layer bytes);
  - 5 b/w cap (A7-Lite): ≈ 3.1 b/w (≈ 22 %).

## 10. Verification hooks
- Every block has a golden-model function with the same widths in **`model/golden/bitsieve_a3.py`** (Run 8): abs8, lod_bin, histogram, budget_scan, tier_map, plan / plan_word, dispatch, agu, router (beat tags), lane_decode, drain, reduce, plus the packer.
- **Test vectors (Run 8):** `sim/2026-12-06_run8_golden_vectors/vectors/` ($readmemh files, format in `vectors/FORMAT.md`): exhaustive lane table, 44-case front-end suite, 4 synthetic and 3 real-Qwen3 full-chain cases. All pass in Icarus Verilog 12 against an independent SystemVerilog reference (`sv/`); a flipped DRAM bit is caught.
- **Run 12 kit** (`sim/2026-12-08_run12_verif_kit/`): golden `agu16()` (16-beat reads), STREAM (`stream_reads`, `stream_fifo`) and top-K tracker (`topk_key`, `topk_tracker`); vectors (`vectors/FORMAT_RUN12.md`); clocked SystemVerilog testbenches with a **randomised AXI read-slave BFM** for HP0–3 (`sv/axi_rd_bfm.svh`: random ARREADY, latency, RVALID gaps, RREADY; ARLEN ≤ 15, 4 KB, outstanding and RLAST checks; fault injection): `tb_engine_axi` (7 Run-8 cases, forced-assignment mode), `tb_stream_axi`, `tb_topk`. Regression (`sv/run_sv.sh`, Icarus 12): 138 PASS (7 engine cases × nominal / harsh / ideal / O = 4 profiles × seeds, 3 STREAM cases, the staging sweep, 4 tracker cases), and all 7 planted faults (swapped beats, flipped bit, early RLAST, wrong tie rule) FAIL. The RTL replaces the SV reference in the DUT slot from ~12 Dec.
- **Run 14 kit** (`sim/2026-12-09_run14_gumbel_blkagu/`): golden Gumbel noise unit (Speck32/64, segmented ROM, scale, sat36, VU pick) and block-refine AGU + lanes; vectors (`vectors/FORMAT_RUN14.md`); `tb_gumbel.sv`, `tb_blkagu.sv` (+ the Run-12 `tb_topk` on real Gumbel keys): 6 PASS, 9 planted faults FAIL. **CI:** `scripts/ci_sv.sh` + `.github/workflows/sv-regression.yml` run a short profile of the Run-8/12/14 testbenches (13 positive, 10 negative checks, ≈ 20 s) on every push.
- **Run 15 kit** (`sim/2026-12-10_run15_vu_formats/`): golden VU `model/golden/vu_a3.py`; vectors `vectors/sfu` (ROMs + 4 096-value suites for rcp, rsqrt, exp2, SiLU, final scale) and three real token cases `vectors/token_L{0,13,27}_p299` (one decoder layer through engine + VU; `vectors/FORMAT_RUN15.md`); `sv/tb_vu.sv` (independent fp32 reference): 3 PASS, 6 planted faults FAIL; added to `scripts/ci_sv.sh` (14 positive, 12 negative checks).
- **Run 16 kit** (`sim/2026-12-10_run16_whole_token/`): the **whole-token case** (prompt "The capital of France is", decode position 4): golden beat-level engine replay in all 112 matrices = int64 GEMV (10.54 M beats per token), decode path = teacher-forced pass bit for bit over 32 generated tokens; vectors for every layer in the Run-15 token format (`vectors/tokA_L<l>_p4`; the repo keeps layers 0, 13, 27, the rest are rebuilt by one command and checked against `vectors/MANIFEST_sha256.json`) and the head (`vectors/tokA_head`, `FORMAT_RUN16.md`). `tb_vu.sv` now takes the position as a parameter (`-Ptb_vu.P=4`) and has a `+HEAD=` mode (final norm, q8, pass-2 integer dot, final scale, greedy). Results [sim]: 28 / 28 layers PASS, 28 layer links PASS, tracker (Run-12 `tb_topk`) and head PASS, 3 planted faults FAIL. CI: 18 positive, 13 negative checks.
- **Run 19 RTL kit** (`sim/2026-12-12_run19_rtl_frontend/`): the first RTL in the DUT slot. Vectors from the golden model (`vectors/FORMAT_RUN19.md`: suite 220 cases, Run-8 7, real_mini 48 in git; real 1 792 rebuilt by `gen_vectors.py`); `sv/tb_fe_plan.sv` checks every tier word, the histograms, the scan and every Plan RAM entry with random Plan-RAM back-pressure, and writes per-case cycle counts. 2 019 / 2 019 cases PASS at 0 % and 30 % back-pressure, 6 / 6 planted faults FAIL [sim]. `synth/synth.sh`: Yosys resource / LUT-level estimate. CI: 20 positive, 19 negative checks.
- **Run 20 RTL kit** (`sim/2026-12-12_run20_rtl_replay/`): `rtl/bs_replay.sv` in the tb_engine_axi slot with the Run-12 BFM; vectors (`vectors/FORMAT_RUN20.md`: golden reads with unit ids for the Run-8 cases, 4 relocated synthetic cases, 48 + 3 real Qwen3-0.6B matrix runs rebuilt into `work/`, the Run-12 STREAM cases); `sv/tb_replay.sv` checks every read address and length, unit contiguity and claims, overlap with the plan writes, every beat label, the ping-pong window, and the final y through behavioural lanes. 117 / 117 runs PASS (466 789 reads, 7.46 M beats checked; synthetic, relocated, real and STREAM), 6 / 6 planted faults FAIL [sim]. CI: 26 positive, 25 negative checks.
- **Run 21 RTL kit** (`sim/2026-12-13_run21_rtl_lanes/`): `rtl/bs_engine.sv` (replay + lanes + drain + reduce) with the Run-12 BFM; reuses the Run-20 vectors (golden reads, y.hex); `sv/tb_engine.sv` checks every read, unit claims, the ping-pong window against the RTL `tiles_done`, and every y_tile row (exactly once, = golden y). Planted faults 7–10 (lane sign, s8 byte, partial-y fresh flag, early reduce) added to faults 1–6 of Run 20; in CI.
- **Run 22 RTL kit** (`sim/2026-12-14_run22_agu_prefetch/`): `rtl/bs_core.sv` (control + front-end + planner + engine) in `sv/tb_core.sv`: a 2-descriptor chain from the scratchpad, every tier word, Plan RAM write and y row checked against the golden vectors, the monitor counters against the plan, AXI under the Run-12 BFM; control faults 1–3; `sv/tb_engine.sv` = Run-21 testbench + PF parameter + per-cycle attribution of every port cycle (`attrib.csv`). In CI (34 positive, 32 negative checks).
- **Run 23 Astra-port kit** (`sim/2026-12-14_run23_astra_port/`): corner-case vectors from the golden model (`gen_vectors.py`: max plan d_in 4 096 with 4 128 entries, 1 and 2 tiles, rebuilt into `work/run23/`; empty plans M0 / M1 2 tiles in git); `sv/tb_core23.sv` (Run-22 tb_core + `+YBP` random scratchpad ready, `+RERR/+RERRID` RRESP = SLVERR from the BFM, `+BAD=1..8` invalid descriptors, `-DA23 -DA23R` for the new ports); `sv/tb_planner_hold.sv` (last plan word refused for 100 cycles). Every test was first run against the Run-22 RTL (`run_pre.sh`, all FAIL except the 1-tile max plan) and then against the fixed RTL (`run_post.sh`).
- **Run 24 SoC kit** (`sim/2026-12-15_run24_pcpi_firmware/`): `rtl/bs_soc.sv` with `rtl/third_party/picorv32.v` (YosysHQ, ISC licence); firmware `fw/` (C + start.S, riscv64-unknown-elf-gcc -march=rv32i) built per case; `gen_layer.py` packs one real layer (4 matrices) into one DRAM image with golden y and the firmware's data; `sv/tb_soc.sv` checks every y row per descriptor, every 17-word mailbox record (job id, status, BEATS_TOTAL, AXI_TXN, JOBS, firmware check word of y), no trap; PCPI faults 1–3. A synthetic small layer (`vectors/syn_layer`) runs in CI.
- **Run 25 formal kit** (`sim/2026-12-15_run25_formal_aqed/`): A-QED-style SymbiYosys harnesses (ABC bmc3) for `bs_planner` (two-copy functional consistency under independent back-pressure, response bound, every Plan RAM word well-formed, maximal runs, each non-skip column read exactly once, SC / group_end / last / empty flags; G reduced to 8 / 16), `bs_dispatch` (each (tile, unit) granted once, in order, only when complete; ping-pong window; exact tile offsets; response bound; real S = 4, MAXU = 32) and `bs_agu` (≤ 16 beats, no 4 KB crossing, contiguous complete entries, unit_end once, ≤ 16 outstanding). Bounded: no violation in the current RTL; both Run-22 bugs (planner done before the last word, empty-plan hang) and all 7 planted faults found in 3–37 s. The planner's guarantees are the dispatcher's / AGU's assumptions (interface contract between blocks 2 and 3).
- **Run 26 dispatch-order kit** (`sim/2026-12-16_run26_matrix_tail/`): `sv/tb_engine.sv` with `-Ptb_engine.ORDP=1` (per-port check: tiles non-decreasing; all other Run-22 checks), real A/B regression with attribution, planted FAULT 11 (scanner ignores the taken mask); `formal/fv_dispatch_ord.sv` (D2' each unit once per tile in any order, L1 largest-first after plan completion, symbolic unit beats); unit-level policy model `tailmodel.py`; in CI (2 positive, 1 negative).
- **Run 27 top-K tracker kit** (`sim/2026-12-16_run27_topk_rtl/`): `sv/tb_topk_rtl.sv` drives `rtl/bs_topk.sv` with the reduce stream in RTL order (tile period, random valid gaps, random result back-pressure, garbage in padding rows) and checks every result word against topk.hex (golden set and order, each address once); vectors: 8 synthetic cases in git (`vectors/syn_*`: random, ascending (every row inserts), descending, all equal, extremes, K = 2 … 512, partial tiles), the Run-12 / Run-14 tracker vectors, 15 real head screens rebuilt by `gen_vectors.py real` into `work/run27/`; planted faults 1–7 (tie-break, no re-compare on pop, right child ignored, heapify skips K/2, ascending output, padding not masked, FIFO overflow); in CI (3 positive + 7 negative checks).
- **Run 28 Gumbel noise-unit kit** (`sim/2026-12-17_run28_gumbel_rtl/`): `sv/tb_gnu_lane.sv` (one lane + key schedule against the Run-14 `gnu_*` vectors, every field, `+STALL`/`+GAP`), `sv/tb_gumbel_rtl.sv` (reduce stream → `bs_gumbel` → `bs_topk`, key monitor + top-K check), `gen_vectors.py` (syn + real raw screens with keys / top-K / cfg.hex), `synth/synth.sh`; CI +6 positive / +7 negative.
- **Run 29 LM-head-in-core kit** (`sim/2026-12-17_run29_head_core/`): `gen_vectors.py` (syn: 4 head descriptors with garbage padding rows; real: 4 full 149-tile Qwen3-0.6B head cases (S2.0 × 3 run; N3.0 pending) + shared DDR images in `work/run29/`), `sv/tb_head.sv` (bs_core with the Run-12 BFM: tier words, Plan RAM, no port-B y write, every result word = golden top-K, counters, irq; `+BAD=1..9`, `+SBR`, `+PREWAIT`; faults `FAULT_CTL` 4–8), `synth/synth.sh`; CI +4 positive / +4 negative.
- **Run 30 SoC head kit** (`sim/2026-12-18_run30_soc_head/`): `gen_head_soc.py` (syn: 3 Run-29 synthetic heads in one DDR image, 6-record program incl. a pre-seed Gumbel descriptor and a TOK-only change; real: the Run-29 'en' p37 S2.0 cases), `fw/main_head.c` (CSR writes, PCPI, 16-word mailbox records), `sv/tb_soc_head.sv` (every result word = golden, set and order; mailbox vs expect.hex; no CSR write while busy; `FAULT_CSR` 1–4, `FAULT_PCPI` 1–3), `synth/synth.sh`; CI +1 positive / +2 negative.
- Full-model check (Run 8): 112 matrices × 4 points × 2 tokens, 91 M beats, bit-exact against a numpy int64 GEMV [meas].
- The tier map must equal `budget_masks_hw()` bit for bit.
- y must equal the numpy GEMV on dequantised weights; it is integer-exact before the FP scale.
- The counters are checked against the plan: BEATS_PLANNED = 16·Σ chunks.
- Slice partial sums must reduce to the single-slice result.

## 11. Open items (ordered)
1. **Qwen3-0.6B validation.** Part 1 done (Run 6). Part 2 done (Run 7: per-layer plans with the full menu, low-bit floor, GPTQ test). Left: full WikiText-2, a mixed-domain calibration set, residual-aware GPTQ, a small downstream task check.
2. ~~Golden test-vector generator~~: done in Run 8 (`sim/2026-12-06_run8_golden_vectors/`). Randomised AXI back-pressure: done in Run 12 (clocked testbenches + BFM). CI job: done in Run 14 (Icarus on GitHub Actions). Token-level case and bit-exact VU op formats: done in Run 15 (§7.5). Whole-token case (28 layers + head + greedy): done in Run 16 (golden + vectors + SV reference). Left: the RTL into the tb_vu / tb_topk / tb_engine_axi slots, with the whole-token case as the top-level regression. Run 19–21: engine blocks 1–6 in RTL (front-end, planner, dispatcher, AGU, router, STREAM merge, lanes, drain, reduce), each bit-exact; left: top-K tracker, VU, PCPI decoder and the SoC top (Run 22: control FSM / descriptor fetch and the front-end → y top done). **Run 19: RTL started; blocks 1–2 (front-end, planner) done and in CI** (`rtl/`, `sim/2026-12-12_run19_rtl_frontend/`); **Run 20: blocks 3–4 (dispatcher, AGU + 4 KB splitter, router, STREAM merge) done and in CI** (`sim/2026-12-12_run20_rtl_replay/`); **Run 21: blocks 5–6 (lanes, drain, reduce) done and in CI** (`sim/2026-12-13_run21_rtl_lanes/`); **Run 22: block 7 (control) + `bs_core` top done and in CI** (`sim/2026-12-14_run22_agu_prefetch/`). **Run 23: Astra-port corner cases (Plan RAM capacity, empty plan, planner retirement, y_ready, Plan RAM port, descriptor / RRESP errors) fixed and in CI** (`sim/2026-12-14_run23_astra_port/`). **Run 24: block 8 (PCPI decoder) + PL control top `bs_soc` (PicoRV32 + firmware BRAM + scratchpad + mailbox) done and in CI; firmware runs a real layer** (`sim/2026-12-15_run24_pcpi_firmware/`). Left: top-K tracker, VU, the PS side (mailbox, DDR window, HP-port wrapper). Vivado OOC timing at 250 MHz still to run.
3. ~~**Cycle-level model of the KV260 engine**~~: done in Run 9 (`sim/2026-12-07_run9_cycle_model/`). Left: HP-port QoS and per-port bandwidth on the board (HP1/HP2 share a DDRC port), t_issue and latency measured in Week 6. VU time between matrices: done in Run 11 (§9). Original scope:
   - 4 slices on HP ports;
   - group-dispatch load balance (SLICE_IDLE; Run 8 gives the unit-level answer: 97 % without the tile barrier);
   - outstanding reads needed against HP latency;
   - exposed front-end;
   - scale stalls.
   - Output: tok/s.
4. ~~**LM-head study**~~: done in Run 10 (two-pass head). Run 12: tracker key (uniform-S head), structure and vectors fixed. Run 14: Gumbel noise unit and block-refine AGU bit-exact with vectors. Run 17: screen budget lowered to S2.0 with K = 512 (normal mode). Run 18: Gumbel mode exact on S2.0 with K = 128; head R planes dropped from the KV260 image. Run 27: top-K tracker RTL (`rtl/bs_topk.sv`). Run 28: Gumbel noise-unit RTL (`rtl/bs_gumbel.sv`). ~~Left: tracker + noise unit in bs_core~~ **Run 29: in bs_core; one real LM-head pass 1 bit-exact in RTL (3.17 ms per token [sim]).** ~~Left: Gumbel CSRs in the CPU map (`bs_soc`)~~ **Run 30: mapped at 0x1100_0000, firmware head runs bit-exact (greedy + Gumbel, real S2.0 head).** Left: VU pass 2. Sampling: done in Run 13 (normal mode over the K refined logits + Gumbel mode). A7-Lite head: done in Run 13 (block refine).
5. **VU design for 128 MAC/cycle** attention, and the KV-cache layout. Run 11: sizing and data path fixed (E = 16, M = 128, KV stream mode via the engine HP ports, online softmax, 64 KB scratchpad, command queue); KV layout [layer][kv head][pos][128] INT8 + FP16 scale per (pos, head). Run 15: number formats bit-exact (§7.5) and K smoothing for the INT8 K cache. Left: VU RTL; reducing KV bytes for long contexts (SparQ-style |q| channel selection, backlog).
6. **KV260 bring-up path:**
   - PS loader + mailbox;
   - HP port configuration;
   - DDR address mapping;
   - measure STREAM bandwidth and t_issue per port in Week 6.
7. **GRINQH baseline** at equal average bytes.
8. A7-Lite: MIG settings and XC7A35T fit (now secondary).

## 12. Change log
- 2026-12-05 A3.0: consolidated A2 + Day 1 (sign-magnitude, operand table), Day 2 (nested M1), Run 3 (Θ = 0, sep N1, C = 256 B, address-map rule) and Run 4 (per-matrix descriptor, mode per matrix).
  - New in A3.0: stacked input-group packing; group-ordered plan; ping-pong accumulator banks; descriptor bit map; memory map; the VU as an enabler; LM-head byte share.
- 2026-12-05 Run 5: storage-capped allocator (2-D knapsack, held-out validation); A7-Lite cap 5 b/w. Datapath unchanged.
- 2026-12-05 **A3.1 (chat session, the lab confirmed the KV260):**
  - The KV260 is the main board: PS DDR4 via 4 AXI HP ports, PL clock 250 MHz, image loaded by the PS, no storage cap.
  - **4 replay slices** with dynamic group dispatch and a tile-end reduction.
  - Front-end pass 1 at 4 columns/cycle, with pass 2 + plan overlapped with replay.
  - VU ≥ 64 (target 128) MAC/cycle.
  - Descriptor bases are offsets into a PS-reserved region.
  - SLICE_IDLE counter.
  - KV260 performance table.
  - A7-Lite kept as the secondary / bring-up board.
  - Estimates: `sim/2026-12-05_kv260_platform_estimate/` (repo).
- 2026-12-05 **Run 6 (Qwen3-0.6B, part 1):** §4 mode use (M1 default for B ≥ 3; M0 only where the allocator picks it); §8 pluggable quantiser (GPTQ-style rounding to test); §9 correction: B = 2 is not quality-feasible on Qwen3 with RTN, the operating point is ≈ 3 b/w nested; §11 item 1 updated. Datapath unchanged.
- 2026-12-06 **Run 7 (Qwen3-0.6B, part 2):** §8 allocator = probe-calibrated KL model + exact 2-D knapsack + **low-bit floor** (no M0 below 3 b/w at B ≥ 3) + "keep uniform unless per-layer wins held-out"; §8 quantiser rule: RTN for M1 planes (GPTQ t breaks the residual nibble), GPTQ only for M0/M3 with a domain-covering calibration set; §4 notes; §9 Run-7 confirmation; §1 StrataFlux added to prior art; §6 S3 v2 figure (F6). Datapath unchanged. Sim: `sim/2026-12-06_run7_qwen3_perlayer/`.
- 2026-12-06 **Run 8 (golden model + test vectors):** new A3.1 golden model `model/golden/bitsieve_a3.py`; §2/§6.6 partial y and reduce widened 32 → 36 b (worst case 35 b); §6.3 per-tile slice barrier removed (two partial-y buffers per slice; 90.8 → 97.1 % slice efficiency [sim]); §7.1 w7 carries exact N_hi/N_any (frac fields informative); §4 code bit order, scale-format rule, M2 dropped from RTL v1; §6.2 Plan RAM bit layout fixed, Θ only on N0 runs; §10 vectors and checks; §11 item 2 done; S7 v2 figure (F6). Sim: `sim/2026-12-06_run8_golden_vectors/`.
- 2026-12-07 **Run 9 (cycle-level model, KV260):** new `model/cycle/bitsieve_cycle.py` (event per 256-B read, real golden-model plans); §6.3 reads of 16 beats, 16 outstanding per HP port, look-ahead unit claim; §6.1 pass 2 at 4 columns/cycle; §6.6 reduce at 4 rows/cycle, two partial-y buffers confirmed; §3 HP1/HP2 DDRC-port sharing note; §9 simulated tok/s table (N3.0 + INT8 head 46.6 vs dense 40.9 tok/s; LM head 46 % of the token); §11 item 3 done; S5 v2 figure (F2). Rejected: half-group units for o/down (−0.3 % time, +0.7 % bytes), 8-DSP drain (−0.5 %), more than 4 slices (DRAM-bound: 8 slices −0.8 %). Sim: `sim/2026-12-07_run9_cycle_model/`.
- 2026-12-07 **Run 10 (LM-head study):** two-pass LM head = N3.0 screen of all 151 936 rows on the engine + top-K tracker on the reduce output (§6.6) + VU refinement of the top-128 rows at INT8 from a new row-major copy (§5, ≈ 157 MB, KV260 only); descriptor w0 topk_en / log2K (§7.1); firmware step 7 (§7.4); §4 M1 use; §9 Run-10 table (N3.0 + two-pass head 64.8 tok/s vs 46.6 with the INT8 head [sim], KL +2 % [meas]); §11 item 4 done. Rejected: static outlier keep-lists (lose to per-token choice), INT4 head alone (+15 % KL end to end). Sim: `sim/2026-12-07_run10_lm_head/`.
- 2026-12-08 **Run 11 (VU and inter-matrix time, full token):** new `model/cycle/bitsieve_vu.py` (op-level VU + token timeline) and cycle-model options desc_prefetch / hist_fused; §3 VU bulk reads move from HPC0 to the engine HP ports (**KV stream mode**), scratchpad 32 → 64 KB; §3.1 VU sizing confirmed by simulation (E = 16, M = 128; attention bandwidth-bound), command queue, tile-streamed post-processing, online softmax; §6.1 VU-filled histogram option; §6.4 KV stream mode in the router; §7.1 w0 mode 2 = STREAM; §7.4 firmware steps 0, 1, 3; §9 full-token table (N3.0 + two-pass head 57.9 tok/s at ctx 512 vs 38.1 dense INT4 + INT8 head; 33.0 vs 25.4 at ctx 4096) [sim]; §11 item 5 updated; S4 v2 figure (F5). Rejected: M = 256 with INT8 KV (no gain), E > 16 (< 1 %). Sim: `sim/2026-12-08_run11_vu_token/`.
- 2026-12-08 **Run 12 (pre-RTL verification kit):** §4/§8 LM-head rule: one super-scale for the head's screen planes (ranking by y_int is then exact; A3 ranked y_int with per-row S_i, which loses 0.8 % FP-argmax recall at K = 128 and +21 % two-pass KL [meas]); §6.6 tracker key {y_int + 2^35, ~row} (ties → lower row), fill + heapify, 4-wide pre-filter, insert FIFO 8, heap insert ≤ 8 cycles (real screens: ≤ 612 replacements per token, stalls hidden [sim]); §6.4 STREAM reorder contract (read k → slice k mod 4, 256-B aligned start, 2 × 256 B staging per slice, in-order cut-through drain); §7.1 STREAM fields (w1 n_reads, w2 start, w5 consumer id); §10 Run-12 kit (golden agu16 / stream / tracker, vectors, clocked SV testbenches with a randomised AXI BFM); §11 items 2 and 4; S6 v2 figure (F4). Rejected: ranking y_int with per-row S_i; 16-cycle heap inserts. Sim: `sim/2026-12-08_run12_verif_kit/`.
- 2026-12-09 **Run 13 (sampling after the two-pass head, A7-Lite head):** §6.6 sampling rule (the VU samples only the K refined logits; exact for greedy / top-k ≤ K / min-p, TV 0.031 = INT8 head; not for T-only or top-p 0.95 at T = 1: tail mass 9.8 %, TV 0.105 [meas]); §6.6 **Gumbel mode** (per-row Gumbel noise added to y_int before the tracker, argmax(z/T + g) on the VU; 100 % identical to the full-INT8-head sample in 4 096 golden-model draws [meas]; K = 32 default in this mode); §6.6/§5 **block refine** for the A7-Lite (pass 2 from 64-row beat blocks of the column planes, no row copy; Qwen3 A7-Lite 4.7 → 6.5 tok/s [sim + est]); §7.1 w0 gumbel_en[30], blk_en[31]; §7.4 step 7; §11 item 4. Rejected: block refine on the KV260 (59.2 vs 64.8 tok/s); storing tail logits / a tail-mass estimator (Gumbel mode makes it unnecessary). S8 v2 figure (F6). Sim: `sim/2026-12-09_run13_head_sampling/`.
- 2026-12-09 **Run 14 (Gumbel noise unit + block-refine AGU made bit-exact; CI):** §6.6 Gumbel noise unit = Speck32/64 counter-mode PRNG + **segmented Gumbel ROM** (2 048 × 17 b; the Run-13 flat u16 LUT gives exact full-vocabulary TV 0.017 mean / 0.053 worst at T = 1 on real logits, the segmented ROM 5.3·10⁻⁵ [meas]) + 1 DSP scale (GSCALE/GSH) + sat36; VU pick order fixed; §6.6 block-refine read list and list format fixed; §7.1 Gumbel CSRs; §10 Run-14 kit + CI job; §11 items 2 and 4; S9 v2 figure (F4). Rejected: flat Gumbel ROMs (u12, u16). Sim: `sim/2026-12-09_run14_gumbel_blkagu/`.
- 2026-12-10 **Run 15 (VU number formats bit-exact, token-level vectors):** new §7.5 (fp32 RNE/FTZ, no FMA, lane-ordered sums, rcp/rsqrt/exp2 SFU ROMs of 256 words, q8 quantiser, final scale order, RoPE from a DDR cos/sin row, block-wise online softmax with INT8 QK and UINT8 P·s_v); **per-channel K smoothing** (k·(1/c), q·c; calibrated c) because an INT8 K cache with one scale per (position, head) raised end-to-end KL by 26 % (wiki) / 45 % (code) on Qwen3 [meas]; with smoothing +7 % / 0 %; §2 s_x fp32; §3.1, §5 KV note, §7.4 step 3, §8 step 7, §10 Run-15 kit, §11 items 2 and 5. Rejected: fp16 and bf16 element formats, a 64-entry exp2 ROM without the linear term, fp32 P·V. Sim: `sim/2026-12-10_run15_vu_formats/`.
- 2026-12-10 **Run 16 (whole-token golden case):** one complete Qwen3-0.6B decode token (28 layers + final norm + two-pass head + greedy) bit-exact through all blocks at spec, checked by the independent SV reference; §6.6 pass-2 and greedy bit rules (z = fp32(y2)·((s_x·2⁻⁴)·S_i), ties → lower row); §7.4 step 7; §9 all-at-spec quality table (KL 0.225 / 0.199 with the two-pass head) and the first-position note; §10 Run-16 kit; §11 item 2. Rejected: a fixed sink prefix with offline KV rows (moves the FP model by KL 2.9–5.3 at position 0). Datapath unchanged. Sim: `sim/2026-12-10_run16_whole_token/`.
- 2026-12-11 **Run 17 (LM-head screen budget):** §6.6 head screen = M0 S2.0 (P0/P1 planes only, uniform super-scale) and K = 512 in normal mode (full-INT8-head argmax at screen rank ≤ 20 on 1 980 real positions; greedy unchanged; KL +2.5 % / +1.9 %; pass 1 59.8 → 40.3 MB, 3.83 → 2.63 ms; full token 57.9 → 62.2 tok/s at ctx 512 [meas + sim]); Gumbel mode keeps the N3.0 screen; §4 mode table; §7.4 step 7; §9 Run-17 table and corrected first-position note (position 0 is sensitive to the INT8 activation too; a per-token budget boost of position 0 lowers its KL only 1.45 → 1.05–1.10 [meas]); §11 item 4. Rejected: S1.0 / S1.5 screens (greedy flips), position-0 budget boost. Datapath unchanged. Sim: `sim/2026-12-11_run17_head_screen/`.
- 2026-12-11 **Run 18 (Gumbel mode on S2.0 + trace log):** §6.6 Gumbel mode moves to the S2.0 screen with K = 128 (deepest full-vocabulary winner at perturbed-screen rank 46 over 142 560 real draws; K = 32 misses 4.2·10⁻⁵, K ≥ 64 none; 57.9 → 62.3 tok/s at ctx 512 in Gumbel mode [meas + sim]); the KV260 head no longer needs its R0/R1 planes (−79 MB in DDR4; A7-Lite keeps them for block refine); §4 M1 row note; §7.3 monitor registers 9 TRACE_CRC and 10 HEAD_CRC + a 30-word per-token trace log for the board demo; §7.4 step 7; §11 item 4. Datapath unchanged.
- 2026-12-12 **Run 19 (RTL started: front-end + planner):** `rtl/bs_frontend.sv`, `rtl/bs_planner.sv` bit-exact with the golden model on 2 019 cases incl. 1 792 real Qwen3-0.6B matrix runs, with random back-pressure; 6 planted faults caught; in CI. §6.1 RTL notes (bin register, prefix-count admit, separate r cycle; first plan entry at d/4 + 58 cycles, exposed front-end 1.96 % of an N3.0 token [sim]); §6.2 RTL notes (run-start/end search with cleared bits, event register, pending entry; ≤ 55 cycles per group on real data [meas]); §10 Run-19 kit; §11 item 2. Rejected: linear priority run search (57 LUT levels), serial admit chain (15). No interface change. Sim: `sim/2026-12-12_run19_rtl_frontend/`.
- 2026-12-12 **Run 20 (RTL blocks 3–4: dispatcher, AGU, router, STREAM merge):** `rtl/bs_dispatch.sv`, `bs_agu.sv`, `bs_router.sv`, `bs_stream_merge.sv`, `bs_replay.sv` bit-exact with the golden model (reads = `agu16()`, beat labels, final y) under the Run-12 randomised AXI BFM on Run-8, relocated, 48 + 3 real Qwen3-0.6B and STREAM cases; 6 planted faults caught; in CI. §6.3 RTL notes: unit table snooped from the Plan RAM writes, **shared Plan RAM read port** with a round-robin arbiter, **new `tiles_done` input** (ping-pong window), double-grant mask, AGU FETCH/LOAD/PREP/ISSUE (address every 2nd cycle); §6.4 RTL notes: 38-b read tag, keep decision moved to the lanes, **STREAM staging in LUTRAM**; §10 Run-20 kit; §11 item 2. Rejected: STREAM staging in flops (16 k FF + 6.6 k LUT [est]); computing len, the 4 KB cut and the address add in one cycle, and the stream end test sk + S ≥ n (moved to registered stages; the AGU's remaining 13-level paths are plain 32-b adds). Sim: `sim/2026-12-12_run20_rtl_replay/`.
- 2026-12-13 **Run 21 (RTL blocks 5–6: lanes, drain, reduce):** `rtl/bs_lanes.sv`, `rtl/bs_reduce.sv`, top `rtl/bs_engine.sv` bit-exact with the golden model (every y_tile row) under the Run-12 randomised AXI BFM, with `tiles_done` from the RTL reduce; Run-8, relocated, 48 + 3 real Qwen3-0.6B and STREAM cases; planted faults caught; in CI. §2 / §6.5 changed: one 24-b accumulator per row (a = 16·acc0 + acc1) instead of two 20-b banks (−35 % accumulator LUTRAM [est]), negation as carry-in, fresh flags instead of a clearing pass, x / tier RAM in the lane block. §6.6 RTL notes: s8 buffer in 4 banks, 4-DSP drain with a 16:1 select per multiplier, partial y 2 × 4 RAMB18 with a yval flag, reduce from drain-done counts. Measured tail 519 cycles per matrix [sim]; lanes ≈ 83 % of the engine logic (≈ 52.5 k LUT for blocks 1–6) [est].
- 2026-12-14 **Run 22 (RTL block 7 + descriptor-to-y top; AGU prefetch measured):** new `rtl/bs_ctrl.sv` (FSM IDLE/DESC/START/RUN/FLUSH/DONE, descriptor fetch from the scratchpad with w6 chaining, monitor counters 0–8 + new 11 JOBS) and `rtl/bs_core.sv` (control + front-end + planner + engine): bit-exact from x in the scratchpad to y_int in the scratchpad on Run-8, relocated, real Qwen3-0.6B and STREAM cases with 2-descriptor chains (65 / 65 runs); counters equal the plan; in CI. §6.1 front-end passes x with each tier word (`t_x`); §6.5 x / tier RAM in 4 banks with a 4-column write port; §6.7 RTL notes; §7.3 counter rules; §6.3 AGU next-entry prefetch measured and rejected (no cycle change; entry pipeline ≤ 0.04 % of slice-cycles behind 16 outstanding reads); §10 Run-22 kit; §11 item 2. Sim: `sim/2026-12-14_run22_agu_prefetch/`.
- 2026-12-14 **Run 23 (Astra port: six RTL corner-case fixes):** from Khalid's Astra review (separate repo, to be merged by Khalid on 19–20 Dec): §6.2 Plan RAM 4 096 → **4 128** entries (13-b addresses; full → err), planner `empty` + dispatcher `plan_empty` (empty plan → zero rows, no hang), planner `finishing` (done after the last word is accepted); §6.3 Plan RAM read as one enabled block-RAM port; §6.6 reduce y_ready with a 4-entry queue; §6.7 / §7.1 sticky err, descriptor checks, RRESP bus errors, irq on error. Each fix has a test that fails on the Run-22 RTL and passes now (`sim/2026-12-14_run23_astra_port/`). Not ported: REUSE_X (energy only, BACKLOG), ZERO_ELIDE (changes budget-exact semantics; BACKLOG), `bs_refine_agu` (BACKLOG for the pass-2 work).
- 2026-12-15 **Run 24 (RTL block 8 + PL control top):** new `rtl/bs_pcpi.sv` (custom-0 decoder: bs.cfg / run / wait / stat) and `rtl/bs_soc.sv` (PicoRV32 RV32I + PCPI, 64 KB firmware BRAM, 64 KB scratchpad in 4 × 64-b banks, mailbox, bs_core); firmware runs one real Qwen3-0.6B layer (qkv, o, gate;up, down; a 3-descriptor chain; an invalid descriptor; recovery) bit-exact under the Run-12 BFM; PCPI faults 1–3 caught; in CI. §7.2 encodings (rs1 / rd / status), §3 scratchpad banking and CPU/engine sharing, §10 Run-24 kit, §11 item 2. Measured: PCPI control 103 cycles per matrix (0.39 % of the engine) [sim]; chaining saves no engine time. No change to blocks 1–7.
- 2026-12-15 **Run 25 (formal checks):** A-QED-style bounded model checking of the planner, dispatcher and AGU (§10 Run-25 kit); no RTL or datapath change; the planner → dispatcher → AGU interface contract written down as formal assumptions. Rediscovered both Run-22 bugs on the pre-Astra RTL in 4 s / 37 s [formal, bounded].
- 2026-12-16 **Run 26 (end-of-matrix imbalance):** §6.3 dispatch order = largest unit first once the plan is complete (`bs_dispatch` ORD 1, default in `bs_core`; ORD 0 kept as an option and as the default of the lower blocks for the Run-20–25 in-order tests): imbalance 4.35 → 2.05 % of slice-cycles, −2.36 % cycles on 36 real matrix runs (o −6.6 %) [sim]; +355 LUT / +460 FF [est]. Stream-K tail split evaluated in a model only (≤ 2 points more), not adopted. No datapath or interface change.
- 2026-12-16 **Run 27 (RTL block 9: LM-head top-K tracker):** new `rtl/bs_topk.sv`, bit-exact with the golden top-K (set + descending order) on 58 runs (synthetic, Run-12/14 vectors, 20 real Qwen3-0.6B head-screen runs) under random stream / result back-pressure; 7 planted faults caught; in CI. §6.6 changed: fill 1 row per cycle (was 4), insert = log2K + 1 cycles (10 at K = 512; was ≤ 8), heap as root register + sibling-pair RAM, sorted output in the golden order (5.3 k cycles exposed at K = 512 ≈ 21 µs per token [est]); reduce stalls on real screens stay inside the tile period [sim]. No interface change to blocks 1–8; integration into bs_core (topk_en) left.
- 2026-12-17 **Run 28 (RTL block 10: Gumbel noise unit):** new `rtl/bs_gumbel.sv` (`bs_gnu_ks` key-schedule FSM, `bs_gnu_lane` 30-stage lane, 4-lane `bs_gumbel`) between the reduce and `bs_topk`; bit-exact on the Run-14 vectors (Speck, 16 384 real + 4 096 edge rows, all fields) and chained with `bs_topk` on synthetic and real head screens (T = 0.7 / 1.0 / 1.5, bypass), tracker counters equal Run 27's on the same keys; §6.6 records the pipeline (rounding as ((p ⋙ (GSH−1)) + 1) ⋙ 1, overflow from the top bits), the 30-cycle latency and the hardware key schedule (21 cycles after the GSEED write; firmware waits for it before bs.run); Yosys ≈ 5.8 k LUT / 4 DSP / 4 RAMB36 [est] (§6.6, §7.1, §10, §11, §12).
- 2026-12-17 **Run 29 (LM-head pass 1 in bs_core):** `rtl/bs_core.sv` (TOPK = 1) routes the y stream through `bs_gumbel` → `bs_topk` for topk_en descriptors and writes the K result words through a new single-word port (`sk_*`, y_dst + i); `rtl/bs_ctrl.sv` decodes topk_en / log2K / gumbel_en and **n_pad = w6[31:16]** (chain pointer w6[15:0]), adds the head-field checks, waits in START for rk_ok and in RUN for the tracker; Gumbel CSRs as bs_core ports; monitor registers 12–15 = tracker counters; `rtl/bs_soc.sv` stores the result words. Three real full-head runs (S2.0 K = 512 × 2 prompts, S2.0 + Gumbel K = 128) bit-exact, S2.0 pass 1 ≈ 3.17 ms per token under the Run-12 BFM [sim]; 16 synthetic runs, 9 rejected descriptors, faults F4/F5/F6/F8 caught (F7 not observable by construction) (§6.6, §6.7, §7.1, §7.3, §10, §11, §12).
- 2026-12-18 **Run 30 (Gumbel CSRs in bs_soc + firmware head runs):** `rtl/bs_soc.sv` maps GSEED_LO / GSEED_HI (key-schedule start), TOK, GSCALE, GSH and GSTAT at 0x1100_0000 for the PicoRV32 (CSR writes wait while busy; `FAULT_CSR` 1–4); C firmware (`sim/2026-12-18_run30_soc_head/fw/main_head.c`) runs greedy and Gumbel LM-head descriptors through PCPI and reports registers 12–15; synthetic program bit-exact under 4 BFM settings, 7 / 7 planted faults caught, real S2.0 head from firmware (greedy K 512 + Gumbel K 128) bit-exact, 3.17 / 3.16 ms per token [sim] (§3, §7.1, §7.4, §10, §11, §12).
