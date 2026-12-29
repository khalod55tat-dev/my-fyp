# BitSieve Run 46 — 29 Dec 2026 (AM): fp16 Y writer at the reduce output

*Daily research run for Khalid's UTM FYP2 (KV260 main board). Labels: [meas] real Qwen3-0.6B weights through the golden
model; [sim] Icarus Verilog 12 RTL simulation with the Run-12 randomised AXI BFM; [est] Yosys 0.33, not Vivado; [arith]
plain arithmetic. No board, no Vivado.*

## Summary
- **New RTL block 13, `rtl/bs_ywr.sv`:** with descriptor bit w0.y16_en[7] a unit applies the A3 §7.5 final scale to its own
  rows and writes **fp16** (the A4 Y packet, 2 B per row) instead of 36-b y_int in 64-b words. The host's final-scale pass
  disappears and the unit → host bytes for Qwen3-0.6B fall from 2.75 to 0.69 MB per token [arith].
- **Bit-exact in RTL:** tb_core46 passes 40 / 40 runs (20 synthetic cases incl. saturation / subnormal / flush
  edges, scratchpad back-pressure, harsh BFM, and 8 real Qwen3-0.6B matrices incl. layer-0 qkv as 32 tiles of 128 rows and
  layer-2 down at position 0, the massive-activation row) [sim]; all 6 planted faults are caught; the y_int path is
  cycle-identical to the Run-45 RTL (16 / 16 Run-41 synthetic chains give identical cycle lines) [sim].
- **fp16 is safe on real data:** over all 112 matrices and 132 positions, the largest output is 5 803 (layer-2 down,
  position 0), 11× below the fp16 limit; 0 of 45.4 M rows saturate, relative error ≤ 2⁻¹¹ [meas]. The KL between the fp32
  and fp16 paths (0.105 / 0.118) is the same size as a random 1-ulp flip (0.113 / 0.075), and KL to the FP model does not
  move (0.202 → 0.204, 0.213 → 0.210) [meas].
- **Cost:** +11 cycles per descriptor (the s_x read and the 9-cycle pipeline; the S_i load hides behind the front-end) [sim];
  ≈ 4.2 k LUT, 2.1 k FF, 19 DSP48E2, 8 RAMB36 [est].

## What I did
Decision (unattended): the Run-45 report named the fp16 Y writer (A4 §7 item 2) as the next main item; it is also the only
remaining near-memory item that changes what a unit sends to the host. The two formal hardening items above it in BACKLOG
(two-copy check for the other blocks, planner start ordering) stay queued; the HP-latency item needs the board. Push check
OK; nothing to catch up (Run 45 complete at e939e02 / b948d57). Tuesday: no digest (Week-5 digest Sat 2 Jan PM).

1. **Golden model** (`model/golden/bitsieve_a3.py`, Run-46 section): `ss_base`, `ss_region` (SS layout), `f32_to_f16_sat`
   (integer fp32 → fp16 with saturation), `ywr_ref`, `y16_words`. `sim/2026-12-29_run46_y16_writer/check_f2h.py` checks the
   integer conversion against numpy on 3.1 M values (random bit patterns, the fp16 range, every halfway case ± 1 ulp,
   edges): 0 mismatches [meas].
2. **Real data** (`realdata.py`): Qwen3-0.6B with every linear layer on the hardware path (q8 → N3.0 tiers → exact integer
   GEMV → final scale), the Run-19 'en' and 'code' prompts, every position. Pass A returns fp32 z (today's host VU), pass B
   fp16 (the Y writer), pass C fp32 with a random last-bit flip (control).
3. **RTL:** `rtl/bs_ywr.sv` (SS loader on the 4 HP ports, 4 SS banks, 4-lane pipeline, `bs_fp_f2h`, FIFO + credits),
   `rtl/bs_ctrl.sv` (y16_en, s_x as a 9th descriptor word, checks, bounds), `rtl/bs_core.sv` (HP mux loader → engine →
   refine, Y words on the sk port). All bs_core build scripts now list `bs_ywr.sv`; lint 0 warnings.
4. **Vectors and testbench:** `gen_vectors.py` (20 synthetic + 8 real cases), `sv/tb_core46.sv` (copy of tb_core41 with
   +Y16 / +SBR), `sv/run_sv.sh` (syn, bp, harsh, real, yint, faults, cost). CI part 2: +3 positive / +2 negative.
5. **Yosys estimate** (`synth/synth.sh`), analysis (`analyse.py` → `tables.md`), chart (`charts.py` → R46_2), Figure R46.1
   (`tools/runs/r46_fig1.py`).

## Design decisions
- **Where the operands come from (no new descriptor word):** s_x is the fp32 word right after x in the scratchpad (the A4 X
  packet "INT8 x + fp32 s_x" exactly as drawn); S_i live in a new **SS region right after SC** (SS_base = SC_base +
  n_tiles·(d_in/128)·h), split into 4 bank sub-regions so HP port k fills SS bank k without bank conflicts.
- **When S_i arrive:** a loader reads the SS region at start, before the engine's first read (which comes d/4 + 69 cycles
  later); the engine sees ARREADY = 0 meanwhile. On every tested case the load was hidden.
- **fp16 rule:** round to nearest even, fp16 subnormals kept, overflow **saturates** to ±65 504 (no inf on the link, so one
  bad row cannot turn into NaN at the host), −0 kept.
- **Output layout:** one 64-b word per reduce beat (rows r, r+16, r+32, r+48), so the writer needs no reordering buffer;
  the host un-permutes with a fixed table.

## Results
### RTL [sim]
| set | what | runs | bit-exact |
|---|---|---|---|
| syn | 20 cases (M0 / M1 / M1 moved / M3 × hs 0–3; saturation, subnormal, flush, subnormal-S_i edges), 2-descriptor chain | 20 | 20 |
| bp | scratchpad ready 70 % / 30 % (FIFO + credits) | 8 | 8 |
| harsh | moved regions, harsh BFM | 4 | 4 |
| real | Qwen3-0.6B: L13 o h 1 024–128, L0 qkv h 128 (32 tiles), L2 down pos. 0, L27 down S2.5, L13 gate;up N3.5 (6 144 rows) | 8 | 8 |

Planted faults (each must FAIL): FAULT_YW=1: 2 of 2 runs FAIL -> DETECTED; FAULT_YW=2: 1 of 1 runs FAIL -> DETECTED; FAULT_YW=3: 3 of 3 runs FAIL -> DETECTED; FAULT_YW=4: 2 of 2 runs FAIL -> DETECTED; FAULT_YW=5: 2 of 2 runs FAIL -> DETECTED; FAULT_YW=6: 2 of 2 runs FAIL -> DETECTED. FAULT_YW 1 wrong SS bank, 2 inf instead of saturation, 3 subnormals flushed, 4 q4 missing, 5 y_int addressing, 6 last SS word missing.

yint: 16 Run-41 synthetic runs (y_int path), 16 PASS with the Run-46 RTL, cycle lines different from the Run-45 RTL: 0. CI part 2 locally: 24 positive, 6 negative, 0 unexpected (437 s). Lint 0 warnings. Board shell `run.sh quick`: PASS (exact 12-job cycle budget, 0 over 1.00 ×: bs_ywr is built in but idle when y16_en = 0).

### Real Qwen3-0.6B matrix outputs [meas]
- 45,416,448 rows (112 matrices × 132 positions): **0 saturated**, 4250 fp16-subnormal, 2 flushed to 0; max |z| 5803; relative error ≤ 4.88e-04; |y_int| ≤ 29 b.
- largest |z| (all positions / position 0 / positions ≥ 1): 2.down 5803.4 / 5803.4 / 3.5; 27.down 4896.5 / 4896.5 / 163.9; 27.gu 278.0 / 278.0 / 122.6; 26.down 194.4 / 194.4 / 69.6.

| prompt | tokens | KL(A‖B) fp32→fp16 | KL(A‖C) 1-ulp control | KL(FP‖A) | KL(FP‖B) | KL(FP‖C) | top-1 A=B |
|---|---|---|---|---|---|---|---|
| en | 59 | 0.105 | 0.113 | 0.202 | 0.204 | 0.222 | 83 % |
| code | 73 | 0.118 | 0.075 | 0.213 | 0.210 | 0.248 | 93 % |

Caveats: the KL numbers come from 132 positions of two short prompts; the "1-ulp control" shows that the quantised model
moves by KL ≈ 0.1 under any last-bit change, so these runs can only show that fp16 is not worse than that noise, not a
precise fp16 cost (Run 40 measured fp16 on the FP model alone: KL 2·10⁻⁶). The 11× headroom is for Qwen3-0.6B; larger
models have larger massive activations (Gemma-3 overflows fp16, Owen et al. 2025), which is why the writer saturates.

### Cost [sim, est]
| case (ideal BFM, one descriptor) | y_int cycles | Y16 cycles | added |
|---|---|---|---|
| syn_m0_d256_hs0 | 3012 | 3023 | +11 (0.37 %) |
| syn_m1_d512_hs0 | 4170 | 4181 | +11 (0.26 %) |
| syn_m1_d512_hs3 | 3575 | 3586 | +11 (0.31 %) |
| syn_m3_d256_hs2 | 2692 | 2703 | +11 (0.41 %) |
| en.0.qkv.p58.N3.0.hs3 | 25648 | 25659 | +11 (0.04 %) |
| en.13.o.p58.N3.0.hs0 | 14127 | 14138 | +11 (0.08 %) |
| en.13.o.p58.N3.0.hs1 | 13695 | 13706 | +11 (0.08 %) |
| en.13.o.p58.N3.0.hs2 | 13496 | 13507 | +11 (0.08 %) |
| en.13.o.p58.N3.0.hs3 | 13372 | 13383 | +11 (0.08 %) |
| en.2.down.p0.N3.0.hs0 | 22341 | 22352 | +11 (0.05 %) |
| en.27.down.p58.S2.5.hs2 | 17235 | 17246 | +11 (0.06 %) |

The S_i load (2·d_out B = 0.17–0.51 % of the bytes the engine reads on the 8 real matrices) finished before the engine's first read in every case; the 11 cycles are the s_x read (1) and the pipeline latency (9 + 1).

Yosys [est, not Vivado]: bs_ywr ≈ 4 168 LUT, 2 078 FF, 19 DSP48E2, 8 RAMB36, 6 RAM32M16; 21 LUT levels in the LUT-only
recipe, where the 24 × 24 multipliers count as LUT logic (they are DSP48E2 in Vivado). bs_ctrl 1 345 → 1 399 LUT, 20 levels
(unchanged). A first version mapped the SS banks to 134 k flip-flops (a 2-D memory read in one loop); rewritten as one
memory per bank → 8 RAMB36.

## Design changes
A3 edited (version line, §5 SS layout, §6.6 new "fp16 Y writer" bullet, §7.1 w0.y16_en[7] + checks / bounds, §10 Run-46
kit, §11 item 9, §12) and A4 §7 item 2 marked built, in the repo `docs/` and in the project. RTL: new `rtl/bs_ywr.sv`;
`rtl/bs_ctrl.sv`, `rtl/bs_core.sv` changed; the y_int path (y16_en = 0) is unchanged. Not done: Y16 through the board
shell (`bs_dcheck` does not know w0[7], the s_x word or the SS region) → new BACKLOG item.

## New in this run
- **Owen, Chowdhury, Kumar, Güra, "A Refined Analysis of Massive Activations in LLMs"** (arXiv 2503.22329, 2025,
  <https://arxiv.org/abs/2503.22329>). Massive activations sit in GLU models' FFNs in early and late layers; Gemma-3's exceed
  the fp16 range (inf / NaN), so they ran it in fp32. Why it matters: it is the counter-evidence for "fp16 is always safe"
  and the reason the Y writer saturates; our Qwen3-0.6B peak (5 803 in layer-2 down at position 0, late-layer 4 897 in
  layer-27 down) matches their early / late pattern.
- **Tajdari, Shekar, Skadron, Dwarkadas, "Tailoring LLM Weight Compression for PIM Architectures"** (MLArchSys @ ISCA 2026,
  <https://www.cs.virginia.edu/~skadron/Papers/LLM_compression_PIM_MLArchSys26.pdf>). Bank-level PIM with BF16 weights:
  exponent dictionary (lossless, −24 %) or delta (lossy, −25 %, +0.2–0.4 % perplexity), +9–10 % gates. Why it matters: a
  recent bank-PIM design that keeps BF16 end to end; a related-work row and a contrast to BitSieve's per-token column
  budget (they compress every weight the same way).
- Already in the backlog and re-used here: CD-PIM (arXiv 2601.12298) broadcasts input sub-vectors to banks like the A4 X
  packet.

<!-- FIGURES -->

## What I need from Khalid
Nothing new for this item. The open requests stand (INPUTS: Vivado OOC results first; the near-memory definition and the
speed-table split with Dr Arnidza).

## Next steps
- Y16 through the board layer: `bs_dcheck` accepts w0[7], checks the s_x word and the SS region, driver `bs_desc_y16`,
  Verilator bench cases (new BACKLOG item, small).
- Then the queued hardening items: two-copy start check for the remaining blocks (now incl. bs_ywr), planner start order.
- HP read latency and NM4 wait for the board.

## Sources
- Owen et al., A Refined Analysis of Massive Activations in LLMs, arXiv 2503.22329: <https://arxiv.org/abs/2503.22329>
- Tajdari et al., Tailoring LLM Weight Compression for PIM Architectures, MLArchSys 2026: <https://www.cs.virginia.edu/~skadron/Papers/LLM_compression_PIM_MLArchSys26.pdf>
- CD-PIM, arXiv 2601.12298: <https://arxiv.org/abs/2601.12298>
- Repo: `sim/2026-12-29_run46_y16_writer/`, `rtl/bs_ywr.sv`, `docs/A3_BitSieve_Architecture_Spec.md`, `docs/A4_BitSieve_NearMemory_Draft.md`
