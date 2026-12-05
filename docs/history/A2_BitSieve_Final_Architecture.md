# BitSieve: Final Architecture (brainstorm outcome, locked for Part B/C1)

**One-line claim.** BitSieve is a near-memory GEMV engine that decodes each token's activation vector once into fetch micro-ops (which weight bit-planes to read, coalesced into DRAM bursts). It replays them for every row tile, moving exactly a programmable byte budget per token with every fetched byte used.

**For the supervisor (CPU analogy).** Read it like a CPU front-end: the activation vector is the instruction stream. The budget scan plays the branch predictor (what matters), the tier encoder the decoders, and the Plan RAM the µop cache. The tile-replay loop is the loop cache, the stream router the scheduler, and the 64 lanes the execution ports.

---

## 1. Brainstorm: what was kept, what was dropped

| Idea | Verdict | Reason |
|---|---|---|
| Activation-steered bit-plane fetch (per column: skip / 2 b / 4 b) | **Keep (C1)** | Core idea; decides in hardware from real |x| |
| Budget-exact tiering (histogram + scan + admit counters) | **Keep (C2), new** | Same bytes every token: deterministic latency, one knob for the accuracy–speed curve |
| Plan once, replay per tile; Q-aware coalescing | **Keep (C3)** | Plan reused across all row tiles and sibling matrices (Q/K/V, gate/up) |
| Gap-fill promotion | **Keep (C3), new** | Bytes fetched only for DRAM efficiency become precision: UBR = 100 % by construction |
| Multiplier-free lanes + row-invariant fold | **Keep (C4)** | No multiply per weight; 4 shared DSPs for 64 lanes |
| PCPI custom instructions + bandwidth monitor | **Keep (C5)** | RISC-V is the control plane; thesis numbers come from hardware counters |
| Exact bound-guided LM-head top-1 (MSB-first) | **Dropped** | Tested: the worst-case bound is too loose, so 100 % of rows needed refinement |
| Lossless INT8 nibble + exception packing (Khalid) | **Dropped as a technique** | Rarely packs on realistic distributions and only competes with INT8, not INT4. Its *measurement method* is kept (see §4) |
| Shared weight stream for 2 requests (Khalid) | **Future work** | Needs batch ≥ 2 (effectively batching) |
| Same engine for P·V on the KV cache | **Stretch** | Same hardware; needs the KV cache written in plane layout |

## 2. Locked architecture

| # | Contribution | What the hardware does | Figure |
|---|---|---|---|
| C1 | Activation-steered fetch | Per column j: tier k_j ∈ {skip, 2 b = S0, 4 b = S0+S1}; q̂ = 4·S0 + S1 or 4·S0 + 2 (midpoint) | Arch1, Ckt-1c |
| C2 | Budget-exact tiering | \|x\| = (x⊕s)+s → LOD log-bin (15 bins) → histogram → 15-cycle top-down scan → boundary-bin admit counters. Exactly N4 4-b and N24 non-skip columns; fixed-τ mode kept | Ckt-1 |
| C3 | Plan & replay + promotion | need = ¬p·(k₁+k₀) + p·k₁; merge iff gap ≤ Θ ∧ len ≤ Lmax; burst list in Plan RAM. Router: keep = planned ∨ PROMO_EN (no tag RAM, no keep flop) | Ckt-2 |
| C4 | Multiplier-free lanes + fold | Broadcast {0,x,2x,3x}; lane = 4:1 mux, ≪2, add into a 16-row acc bank, clock-gated. Fold: C_g −= 6x (S0) / 2x (S1). y = s_x·Σ_g s_{i,g}(acc + C_g) on 4 shared DSPs | Ckt-3, Ckt-4 |
| C5 | RISC-V integration | custom-0: bs.cfg / bs.run / bs.wait / bs.stat via PicoRV32 PCPI; 6 monitor counters | Ckt-5 |

**Parameters:**
- T = 1024-row tile
- L = 64 lanes (16 rows each)
- G = 128-column groups
- chunk = T/4 = 256 B = 16 beats
- 4-bit offset binary, z = 8, φ = 2
- 8-bit double-quantised scales
- Θ from a boot microbenchmark
- PROMO_EN and fixed/budget mode as CSRs

T = 256 is the fallback if the Week-6 MIG test shows that 256-B chunks waste the budget.

## 3. Results from the bit-exact model (`model/bitsieve_model.py`)

- All circuits match the reference: abs (−128 → 128), the tier encoder truth table, the planner and coalescer, the tag-free router, and lanes + fold + scale including promoted beats.
- **Budget-exact tiering** (synthetic tokens, d = 2048, B = 1280 chunks): budget used 100 % for every token, and 87–97 % of the true top-N4 columns are captured. Fixed thresholds swing 0.0–1.9 × B per token.
- **Promotion lemma:** every burst starts at a needed chunk, so a gap S0 is always usable and a gap S1 always follows its own S0. 0 of 178,662 random gap chunks were unusable ⇒ UBR = 100 % with PROMO_EN = 1.
- **Fig-3 example** (16 columns, b_eff = 2.0): Θ = 1 cuts 8 → 5 bursts for 3 extra chunks, and all 3 are promoted (columns 2, 7, 12 become 4 b).
- **Qwen3-0.6B estimate:** weight streaming only, ideal 1.6 GB/s; an upper bound, not a measurement.
  - Dense INT4: ≈ 18.6 M cycles/token (≈ 5.4 tok/s).
  - BitSieve at b_eff = 2.0: ≈ 9.5 M cycles (≈ 10.5 tok/s).
  - Front-end overhead ≈ 3 %.
  - Accuracy at 2.0 b must be shown first (Part C4).

## 4. How Khalid's ideas are used

- **Q-cost model → Θ.** Merge a gap of g chunks iff g·t_Q ≤ t_ovh, i.e. Θ = ⌊t_ovh/t_Q⌋. The RISC-V measures t_ovh and t_Q at boot.
- **Three bandwidth numbers → hardware counters.** Peak (spec / STREAM test), achieved = 16 B·BEATS_TOTAL / time, and useful = 16 B·(PLANNED + PROMOTED) / time. FPGA and RTL simulation share the same counters.
- **Board-energy method** is kept for energy/token.
- **Exception packing** is dropped as a technique, and the **shared stream** moves to future work.

## 5. Risks / check first

1. **Accuracy vs b_eff** on Qwen3-0.6B (golden model) is the gate before RTL.
2. **MIG efficiency with 256-B chunks** (Week 6). With large chunks, Θ is likely 0–1.
3. **Attention/KV traffic and SFU time** are not accelerated, so report them separately; they grow with context length.
4. **XC7A35T fit:** MIG + PicoRV32 + engine (64 lanes, LUTRAM banks, 4 DSP).

## 6. Figures (draw.io, editable: `claude/fyp2/diagrams/final/`)

| File | Shows |
|---|---|
| Arch1_BitSieve_SoC_CPU_Style | Whole SoC in CPU-microarchitecture style: front-end / execution engine / memory, legend, contributions |
| Arch2_Engine_Pipeline_and_Timeline | Front-end pipeline, replay pipeline, scale pipeline, one Qwen3-0.6B layer vs dense INT4 |
| Ckt1_Budget_Exact_Tiering | Gate-level \|x\|/log-bin, histogram + scan, tier encoder with admit counters |
| Ckt2_Planner_Coalescer_Router | Need logic, Q-aware coalescer, keep/promote router, worked example |
| Ckt3_Operand_Broadcast_and_PlaneSerial_Lane | Operand generator, one lane with ICG, beat-by-beat table, numeric example |
| Ckt4_Correction_Fold_and_Shared_Scale | Fold unit, ping-pong snapshot + 4-DSP scale stage, equations, scale bandwidth |
| Ckt5_PCPI_Custom_Instructions_and_BW_Monitor | Instruction encoding, PCPI decoder gates, monitor counters |

**Changes vs the earlier proposal (Fig 1–7):**
- Fixed thresholds → budget-exact tiering.
- The tag FIFO and keep/drop logic are replaced by tag-free keep/promote.
- The plan is reused across tiles and sibling matrices.
- The LM-head top-k idea is dropped.

## 7. Change notes from the daily research runs (superseded by A3)

Where these conflict with §1–§6, the notes win. All of them are consolidated in [`docs/A3_BitSieve_Architecture_Spec.md`](../A3_BitSieve_Architecture_Spec.md).

- **2026-11-29 (Day 1):** 4-bit sign-magnitude weights (S0 = {sign, m2}, S1 = {m1, m0}) replace offset binary + midpoint (biased; broke GPT-2). An operand table replaces the fold unit. The tier set becomes an option. LM head stays ≥ 8-bit.
- **2026-11-30 (Day 2):** new tier-set mode nested {8,4,skip} (N0 = INT4 pair, N1 = residual pair; 8-bit = s4·q4 + s4/16·r). {4,2,skip} demoted. N1 has its own accumulator, added ≫ 4. Footprint 2×.
- **2026-12-04 (Run 3, Ramulator 2.1):** Θ default = 0 for C ≥ 256 B (Θ > 0 only if N_txn·t_issue > T_DRAM); promotion is an accuracy knob paid in bytes; C = 256 B confirmed; N1 stored in a separate region per tile; DDR4 uses a bank-group-interleaving map and the dense baseline uses its best map. Nested format is prior art (BitNest); 3-tier by |x| exists (SpAx).
- **2026-12-05 (Run 4):** per-matrix (input-group) descriptor fields {mode, N_hi/d, N_any/d} from an offline allocator; tier-set mode per matrix; C1 narrowed after GRINQH (budget-exact near-memory tiering, residual nesting, per-matrix budgets, byte-proportional DRAM speed-up).
