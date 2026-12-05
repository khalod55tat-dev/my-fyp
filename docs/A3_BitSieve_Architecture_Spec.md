# BitSieve A3: Architecture Specification (implementation baseline)

**Version:** A3.0, 2026-12-05.
- Supersedes A2 (`A2_BitSieve_Final_Architecture.md`) and its §7 change notes.
- Its inputs are the A2 brainstorm, Day 1–2 and Runs 3–4 of the daily research, and the bit-exact model (`model/bitsieve_model.py`, `model/bitsieve_accuracy.py`).
- **Figures:** the solid set S1–S10 in `claude/fyp2/diagrams/solid/`. The generator scripts are in `claude/fyp2/tools/solid/`.
- **Rule:** a daily run that changes the design edits the affected section *and* adds a dated line to §12.

Number labels:
- **[sim]** simulated
- **[meas]** measured in software on real weights
- **[est]** estimate
- **[spec]** a design decision, which may change during RTL

---

## 1. What BitSieve is

BitSieve is a near-memory GEMV engine for batch-1 LLM decoding, attached to a PicoRV32 RISC-V SoC.

For every token and every input group (the matrices that share one input vector), it does three things:
1. It reads the activation vector once.
2. It picks the precision of every input column under an exact byte budget: **skip**, **base (4-bit)** or **refine (8-bit)**.
3. It turns that choice into a list of DRAM bursts over a bit-plane weight layout. It replays the list for every 1024-row tile, so it moves exactly the budgeted bytes.

Weight-streaming time then falls in proportion to the bytes, **[sim]** Run 3: 2.00× at B = 2 b/w on DDR3 ×16.

| # | Contribution (wording after Runs 3–4) | Hardware | Fig |
|---|---|---|---|
| C1 | Budget-exact, per-column, per-token precision choice made **in near-memory hardware** over a bit-plane layout. Deterministic bytes and latency per token. | Front-end: \|x\| → log-bin histogram → top-down scan → admit counters → tier map | S4 |
| C2 | Residual-nested {8,4,skip} tiers without midpoint bias: N0 = INT4 sign-magnitude, N1 = signed residual nibble | Plane layout + two accumulators | S5, S7 |
| C3 | Per-matrix byte budgets compiled into descriptors by an offline allocator | Descriptor fields {mode, N_hi/d, N_any/d} | S8, S9 |
| C4 | Plan once / replay per tile; byte-proportional DRAM speed-up | Planner, coalescer, Plan RAM, replay AGU | S6 |
| C5 | Multiplier-free lanes, RISC-V control and hardware counters | Operand table + 64 lanes + 4-DSP scale; PCPI `bs.*`; monitor | S3, S7, S8 |

Prior art that must be cited:
- **GRINQH** (arXiv 2606.23419): same idea on GPU, threshold-based. It is a required baseline.
- **SpAx** (2610.02598): 3-tier by \|x\|, GPU offload.
- **BitNest** (2610.02800): the nested residual format with separate planes.
- **Any-Precision LLM**, **MatQuant** and **TEAL**.

## 2. Targets and fixed parameters [spec]

| Item | Value |
|---|---|
| Main board | MicroPhase A7-Lite: XC7A35T-FGG484, 512 MB DDR3 ×16 (MT41K256M16) |
| DRAM rate / UI | DDR3-800 (400 MHz), MIG 4:1 → `ui_clk` = 100 MHz, 128-bit UI = 16 B/beat, 1.6 GB/s peak. **Confirm on the vendor example (INPUTS.md).** |
| Clock domains | One: everything runs on `ui_clk` (100 MHz). PicoRV32, AXI, engine and VU are synchronous; no CDC. |
| Optional board | KV260 (DDR4 ×64, 4 GB) for the nested mode on Qwen3-0.6B |
| Tile | T = 1024 output rows |
| Chunk | C = T·2 b / 8 = 256 B = 16 beats (one 2-bit plane of one column over one tile) |
| Lanes | L = 64; beat b of a chunk carries rows 64b … 64b+63. Lane l owns rows {l + 64b : b = 0…15} |
| Scale group | G = 128 input columns; one 8-bit scale per (row, group) plus one FP16 super-scale per row |
| Activations | INT8 per token, symmetric, \|x\| ≤ 127; scale s_x (FP16) kept by firmware |
| Weights | INT4 sign-magnitude t ∈ [−7, 7] (planes P0 = {sign, m2}, P1 = {m1, m0}); nested residual r ∈ [−8, 7] (planes R0 = {r3, r2}, R1 = {r1, r0}) |
| Coalescing | Θ = 0 by default (counted in whole columns). Max burst = AXI 4 KB (= 8 columns of N0) |
| Accumulators | 20-bit signed: 16 rows × {acc0, acc1} × 2 (ping-pong) per lane |
| Scale stage | 4 DSP48 (25×18), 256 cycles per 1024-row group drain |

## 3. SoC (Figure S1)

Blocks:
- **PicoRV32** (RV32IMC, PCPI enabled) at 100 MHz. Boot and firmware run from 64 KB BRAM.
- **BitSieve engine:** an AXI4 read master (weights, scales, descriptors), an AXI4-Lite slave (CSRs and counters, also reachable via PCPI), and an activation/output scratchpad port.
- **Vector/SFU unit (VU), enabler.** RMSNorm, RoPE, softmax, SiLU·mul, residual add, and attention (QKᵀ, P·V) over the INT8 KV cache through its own AXI read/write master.
  - Minimal design: 16 INT8 MAC lanes plus LUT exp / rsqrt / SiLU.
  - Phase 1 bring-up runs these steps in firmware: slow, but correct for SmolLM2-135M.
- **Shared scratchpad** (dual-port BRAM, 32 KB): x (INT8), y (INT32), VU temporaries.
- **AXI4 interconnect** (3 masters: engine, VU, CPU; 1 slave: MIG), **MIG DDR3**, **UART** (load DRAM image and print counters), and **GPIO/LEDs**.

| Address [spec] | Region |
|---|---|
| 0x0000_0000 – 0x0000_FFFF | Boot / firmware BRAM (64 KB) |
| 0x1000_0000 | UART |
| 0x1100_0000 | BitSieve CSRs + monitor counters (AXI-Lite; same registers as `bs.stat`) |
| 0x1200_0000 – 0x1200_7FFF | Scratchpad (x, y, VU temporaries) |
| 0x1300_0000 | VU control |
| 0x8000_0000 – 0x9FFF_FFFF | DDR3 512 MB: descriptors, weights (N0/N1/scales), embedding / LM head, KV cache, logits |

## 4. Data formats (Figures S5, S7)

**INT4 sign-magnitude** (all modes):
- w ≈ s·t, with t = (−1)^sign · (4·m2 + 2·m1 + m0).
- P0 = {sign, m2} and P1 = {m1, m0}. Zero stays zero, which removes the Day-1 bias.

**Nested residual INT8** (mode M1 only):
- w ≈ s·(t + r/16), with r = round(16·(w/s − t)) ∈ [−8, 7].
- R0 = {r3, r2} (two's complement: {0, 1, −2, −1}·4) and R1 = {r1, r0} (unsigned).

**Tiers per column j:**
- *hi* = top N_hi columns by \|x_j\|;
- *lo* = the next N_any − N_hi;
- *skip* = the rest.

| Mode (2 b) | hi fetches | lo fetches | Bits/weight | Use |
|---|---|---|---|---|
| M0 {4,skip} | P0, P1 | (N_hi = N_any) | 4·N_any/d | B < 3, MLP-down |
| M1 nested {8,4,skip} | P0, P1, R0, R1 | P0, P1 | (8·N_hi + 4·(N_any − N_hi))/d | B ≥ 3; LM head (N_hi = d → dense INT8) |
| M2 {4,2,skip} (optional) | P0, P1 | P0 (→ {0, ±5.5}) | (4·N_hi + 2·(N_any − N_hi))/d | Kept for comparison; lost on GPT-2 |
| M3 dense | P0, P1 for all | — | 4 | Baseline |

## 5. DRAM layout (Figure S5)

- Each input group is **packed as one stacked matrix** (q;k;v → d_out = 4096; gate;up → 6144). It has one descriptor, one plan and one budget.

Per group, per row tile τ (τ = 0 … n_tiles − 1):

```
N0 region : N0_base + τ·(d_in·512) + j·512 + {0: P0_j, 256: P1_j}       (all modes)
N1 region : N1_base + τ·(d_in·512) + j·512 + {0: R0_j, 256: R1_j}       (M1 only; separate region = Run-3 "sep")
Scales    : SC_base + τ·(n_groups·1024) + g·1024 + row                   (8-bit; 1 KB per group per tile)
Super-scale per row (FP16) : SS_base + 2·row_global
```

- **Inside a chunk:** beat b (16 B) holds rows 64b … 64b+63. Row 64b + l uses bits [2l+1 : 2l].
- **Qwen3-0.6B footprint [est]:**
  - M0 layers + INT8 LM head (tied embedding) + 1 k-token INT8 KV cache ≈ 439 MB. This fits the A7-Lite.
  - The Run-4 3.0 b mixed plan (6.9 b/w stored) ≈ 599 MB. This needs a footprint cap or the KV260.

## 6. Engine microarchitecture (Figures S3, S4, S6, S7)

### 6.1 Front-end: budget-exact tiering (once per token per input group)
1. **Load x:** the CPU or VU writes x (INT8, d_in ≤ 4096) to the scratchpad.
2. **Pass 1, histogram** (d_in cycles at 1 column/cycle; 4/cycle optional):
   - \|x\| = (x ⊕ s) + s.
   - bin = 0 if \|x\| = 0, else 2e + m, where e is the leading-one position and m is the next bit (m = 1 when e = 0). This gives 15 bins with lower edges {0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128}.
   - hist[bin]++ (15 × 13-bit counters).
3. **Scan** (15 cycles), top-down from bin 14:
   - cum += hist[b].
   - The boundary bin b_hi is the bin where cum first exceeds N_hi. All bins above it are taken whole, and r_hi = N_hi − cum(bins > b_hi) of its columns are admitted. The same rule gives b_any and r_any.
   - Budgets: N_hi = ⌊frac_hi·d_in/256⌉ and N_any = ⌊frac_any·d_in/256⌉.
4. **Pass 2, tier map** (d_in cycles, column order):
   - hi if bin > b_hi, or bin = b_hi and admit_hi < r_hi (then admit_hi++). See the worked example in S4.
   - The same rule with N_any gives non-skip.
   - Output: 2-bit tier per column into the Tier RAM (d_in × 2 b).
   - The result matches `budget_masks_hw()` bit for bit.

### 6.2 Planner and coalescer (streams the tier map, ~d_in cycles)
- For each scale group g (128 columns), in order, emit:
  1. a scale burst (1 KB; suppressed if the group has no non-skip column);
  2. N0 runs: maximal runs of consecutive non-skip columns;
  3. N1 runs: maximal runs of hi columns (M1 only).
- Gaps of ≤ Θ columns are merged (default Θ = 0). Runs never cross a group boundary.
- **Plan RAM entry (32 b):** {region[1:0] (SC/N0/N1), start_col[11:0], ncols[7:0], planes[1:0] (P0P1 / P0 only), group_end, last, rsvd}.
- Depth: 4096 entries (4 BRAM36). The worst case at d_in = 3072 is about 3.1 k entries.
- **Promotion (PROMO_EN, needs Θ > 0):** columns inside a merged gap are fetched anyway and used as lo/hi. Bytes are paid 1:1 (Run 3), so it is an accuracy knob, off by default.

### 6.3 Replay AGU → AXI
- For tile τ = 0 … n_tiles − 1: for each plan entry, address = region base + τ·tile_stride + start offset. Split at 4 KB and issue INCR bursts (≤ 256 beats). Up to 4 outstanding reads.
- **Same plan for every tile:** the front-end runs once per input group (e.g. 4 tiles for qkv, 6 for gate/up, 149 for the LM head).
- **Θ calibration at boot:** measure t_issue. Use Θ > 0 only if N_txn·t_issue > T_DRAM (Run 3).

### 6.4 Stream router
- The read-data beats carry an in-order tag {region, plane, col} from a small FIFO of plan entries; AXI read data is in order for a single ID.
- Routing:
  - SC beats → scale buffer (ping-pong, 1 KB each);
  - N0/N1 beats → operand path + lanes.
- No tag RAM (A2 §2 C3).

### 6.5 Operand table and lanes (multiplier-free)
- **Per column j** (broadcast to all 64 lanes): operand bus {0, x, 2x, 3x}, where 3x = x + 2x (one shared adder).
- **Per beat, each lane:**
  1. take its 2-bit code;
  2. a per-plane decode LUT gives (sel, neg, shl2, acc_id);
  3. 4:1 select → optional ≪2 → ±;
  4. add into acc[acc_id][b].

| Plane | code → contribution | Into |
|---|---|---|
| P0 {sign, m2} | latch sign[b]; + (m2 ? 4x : 0), signed | acc0 |
| P1 {m1, m0} | ±{0, x, 2x, 3x} using latched sign[b] | acc0 |
| R0 {r3, r2} | {0, x, −2x, −x} ≪ 2 | acc1 |
| R1 {r1, r0} | {0, x, 2x, 3x} | acc1 |
| P0 alone (M2) | {0, ±5.5x} (1 fractional bit) | acc0 |

- **Per lane:** a 16-bit sign latch (one bit per beat row) and 2 × 2 × 16 × 20-bit accumulator banks in LUTRAM (ping-pong by group parity).
- **Throughput:** 1 beat per cycle = 64 weights per cycle, the full 1.6 GB/s.

### 6.6 Scale stage and output
- At group end the lanes swap banks. The scale stage drains the full bank: a_i = (acc0_i ≪ 4) + acc1_i (24 b). The 4 DSPs then compute y_i += s8_{i,g}·a_i (y: 32-bit, in the output buffer, 1024 × 32 b per tile).
- The bank is cleared on read.
- **Stall rule:** if a group needs fewer than 256 beats (fewer than 8 columns at 4-bit), the lanes wait for the drain. This is counted in STALL_SCALE.
- **At tile end:** y_tile is written to the scratchpad (or to DRAM for the LM head logits).
- **Final scaling:** y_i ← s_x·S_i·y_i/16 (FP) by the VU or firmware.

### 6.7 Control FSM
`IDLE → DESC (fetch 32 B) → HIST → SCAN → TIER → PLAN → {REPLAY tile τ: STREAM ↔ DRAIN} → FLUSH → DONE (irq/flag)`.
- The front-end and replay do not overlap across input groups: each group's input depends on the previous result.
- Front-end cost ≈ 3·d_in + 15 cycles, about 3 % of streaming time **[est]** (A2).

## 7. Programming model (Figure S8)

### 7.1 Descriptor (32 B, in DDR or the scratchpad)
| Word | Fields |
|---|---|
| w0 | mode[1:0], promo_en[2], theta[5:3], frac_hi[15:8], frac_any[23:16], irq_en[24] |
| w1 | d_in[15:0], n_tiles[31:16] |
| w2 | N0_base |
| w3 | N1_base (0 if no N1) |
| w4 | SC_base |
| w5 | x_src[15:0], y_dst[31:16] (scratchpad word offsets) |
| w6 | next (descriptor chain; 0 = end) |
| w7 | tag / reserved |

### 7.2 PCPI custom instructions (custom-0, opcode 0001011, funct7 = 0)
| funct3 | Mnemonic | Semantics |
|---|---|---|
| 000 | `bs.cfg rs1` | Load the descriptor at address rs1 (the engine fetches 32 B) |
| 001 | `bs.run rd` | Start the front-end + replay on the loaded descriptor (chain); rd = job id |
| 010 | `bs.wait rd` | Hold the CPU (pcpi_wait) until DONE; rd = status |
| 011 | `bs.stat rd, rs1` | rd = monitor counter[rs1] |

### 7.3 Monitor counters (64-bit, also memory-mapped)
| Idx | Counter | Meaning |
|---|---|---|
| 0 | CYC_BUSY | Engine busy cycles |
| 1 | CYC_FRONT | Front-end cycles |
| 2 | BEATS_TOTAL | All read beats |
| 3 | BEATS_PLANNED | Beats of planned planes |
| 4 | BEATS_PROMO | Promoted beats |
| 5 | AXI_TXN | Read transactions |
| 6 | STALL_DRAM | Lanes waiting for data |
| 7 | STALL_SCALE | Lanes waiting for the drain |

Derived figures:
- Achieved bandwidth = 16·BEATS_TOTAL/time.
- Useful bandwidth = 16·(PLANNED + PROMO)/time.
- UBR = useful / achieved.

### 7.4 Firmware: one decode step (per layer)
1. VU: RMSNorm(h) → x.
2. `bs.cfg` qkv; `bs.run`; `bs.wait`.
3. VU: RoPE(q, k), append k and v to the KV cache, attention → a.
4. `bs` o → VU: residual add → RMSNorm → x2.
5. `bs` gate;up → VU: SiLU(g)·u → x3.
6. `bs` down → VU: residual add.
7. After the last layer: final norm, then `bs` LM head (149 tiles) → argmax (VU).

## 8. Offline toolflow (Figure S9)

Steps:
1. HF safetensors.
2. Quantise: INT4 sign-magnitude + residual, G = 128, 8-bit scales + FP16 super-scale.
3. **Allocator** (Run 4): probe → exact multiple-choice knapsack under the byte (and footprint) budget → joint validation. Output: per input group {mode, frac_hi, frac_any}.
4. **Packer:** bit-plane chunks, N0/N1/SC regions.
5. Descriptor table.
6. DRAM image (.bin) + firmware (.hex) → UART load.

The golden model (`bitsieve_model.py`) generates per-block test vectors from the same image.

## 9. Expected performance: Qwen3-0.6B on the A7-Lite [est] (Figure S10)
Weight streaming only, at 96.3 % of 1.6 GB/s (the Run-3 DDR3 efficiency, [sim]). Scales included. Attention, KV and VU time excluded.

| Configuration | MB/token | tok/s |
|---|---|---|
| Dense INT4 layers + INT4 LM head | 302.6 | 5.1 |
| Dense INT4 layers + INT8 LM head | 380.4 | 4.1 |
| BitSieve B = 3 layers + INT8 LM head | 325.4 | 4.7 |
| BitSieve B = 2 layers + INT8 LM head | 270.3 | 5.7 |
| BitSieve B = 2 layers + 4-b-average LM head | 192.5 | 8.0 |

**Finding:** the 155.6 M-parameter tied LM head is 41 % of the bytes at INT8, which makes the LM-head study (backlog) the largest single speed lever. Attention at 512 context: about 29 MB of INT8 KV and 59 M MACs per token [est].

## 10. Verification hooks
- Every block has a golden-model function with the same widths:
  - abs8, lod_bin, budget_scan, tier, plan, router, lane, scale.
- The tier map must equal `budget_masks_hw()` bit for bit.
- y must equal the numpy GEMV on dequantised weights within the integer-exact tolerance (exact before the FP scale).
- The counters are checked against the plan: BEATS_PLANNED = 16·Σ chunks.

## 11. Open items (ordered)
1. **Weights:** Qwen3-0.6B / SmolLM2 / WikiText-2 release URLs. Confirm the per-type behaviour on SwiGLU.
2. **LM-head study:** precision, keep-list and tiering of the tied head (largest lever, §9).
3. **MIG settings of the A7-Lite** (data rate, address map). Measure t_issue and STREAM bandwidth in Week 6.
4. **Footprint-capped allocator** for the A7-Lite, or confirm KV260 access.
5. **XC7A35T fit:** MIG + PicoRV32 + engine + minimal VU. Measure after the first synthesis.
6. **GRINQH baseline** at equal average bytes (per-token byte variance vs budget-exact).

## 12. Change log
- 2026-12-05 A3.0: consolidated A2 + Day 1 (sign-magnitude, operand table), Day 2 (nested M1), Run 3 (Θ = 0, sep N1, C = 256 B, MIG map rule), Run 4 (per-matrix descriptor, mode per matrix).
  - New in A3:
    - stacked input-group packing;
    - group-ordered plan (SC, N0, N1 per group);
    - ping-pong accumulator banks instead of a snapshot copy;
    - the descriptor bit map;
    - the memory map;
    - the VU as an explicit enabler;
    - the LM-head byte share (§9).
