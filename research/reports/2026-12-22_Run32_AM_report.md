# BitSieve Run 32 · 2026-12-22 · AM · The two-pass LM head in one bs_core descriptor (bs_refine wired in)

**Labels:** [sim] Icarus Verilog 12 with the Run-12 randomised AXI BFM · [meas] measured on real Qwen3-0.6B weights (golden model) · [est] Yosys 0.33 (not Vivado) or arithmetic on simulated numbers. Real cases use real weights. Synthetic cases use random weights and random pass-2 rows.

**Decisions (unattended).**

- Main item: the Run-31 next item, **bs_refine in bs_core**. Both LM-head passes now run as **one descriptor**. A new descriptor bit, w0.refine_en[6], switches pass 2 on (bit 6 was unused). The tracker's words are streamed straight into pass 2.
- The four pass-2 parameters are **CSRs, not descriptor words**: RQ_BASE, RSC_BASE, RSX (s_x) and RINVT (1/T), at 0x1100_0018–0x24 in `bs_soc`. All 8 descriptor words are already used by head descriptors. s_x changes per token, like TOK, so the firmware writes it in the same place.
- **Result layout:** the tracker words stay at y_dst + i (as in Run 29). The refine word for the same row goes to y_dst + K + i. Two token words go to y_dst + 2K and y_dst + 2K + 1.
    - Found while building it: the tracker emits its rows by extract-min, smallest first (i = K−1 first). Run 31 assumed descending order. bs_core therefore writes the k-th refine word to y_dst + 2K − 1 − k.
- **Not done this run:** the firmware run on `bs_soc`. The CSRs are mapped and the Run-24/30 SoC testbenches still build, but no firmware runs refine_en yet. This is the next item.
- Repo: no catch-up needed (Run 31 was complete at f8e2b3e). The push dry-run was accepted.

## Summary

- **One descriptor now runs the whole LM head in RTL:** x → S2.0 screen of 149 tiles → top-K → INT8 refine of the K rows on the same 4 HP ports → token in the scratchpad.
    - **24 / 24 runs are bit-exact:** 20 synthetic runs and 4 real Qwen3-0.6B head runs (greedy K 512 on two prompts, Gumbel K 128 at T 1.0 and T 0.7).
    - 4 / 4 invalid refine descriptors or CSRs are rejected. 2 / 2 runs with a pass-2 bus error finish cleanly (err, irq, no token word).
    - 6 / 6 planted faults (FAULT_CTL 9–13) are caught [sim].
- **Pass 2 overlaps the tracker's sorted output.** On the real head in greedy K 512 mode (prompt 'en', position 37):
    - the token is written **798 699 cycles after bs.run, 3.19 ms per token at 250 MHz** [sim];
    - that is +5 262 cycles over pass 1 alone (Run 29: 793 437) and 5 326 cycles less than pass 1 + pass 2 run in series (Run 29 + Run 31: 804 025).
    - Refine words start 221 cycles after the engine finishes. Only **343 cycles** remain after the last tracker word.
    - On the 'code' prompt (greedy K 512): 798 825 cycles, +5 274 over pass 1 alone.
    - In Gumbel mode (K 128, T 1.0): 790 690 cycles, +1 661 over pass 1 alone.
- **The tokens equal the full INT8 head's picks** (same noise) in 4 / 4 real cases: row 311 ' to' for 'en' in greedy and both Gumbel cases, row 2750 ' values' for 'code' [meas, golden; RTL bit-exact].
- **The pass-2 rate is unchanged:** 16.5–17.2 cycles per row with ideal ports, ≈ 21 nominal, ≈ 43 under the harsh BFM. The tracker's output is now paced by pass 2 (≈ 20 cycles per row instead of 10). The 5.3 k-cycle sorted output that Run 27 found exposed has disappeared into pass 2.
- **Cost:** bs_core glue + bs_ctrl grows from 1 486 to 1 987 LUT and from 933 to 1 089 FF [est, Yosys, sub-blocks as black boxes]. bs_refine itself adds ≈ 7.8 k LUT and 71 DSP (Run 31).

## What I did

- **RTL** (`rtl/`):
    - `bs_core.sv` (parameter REFINE = 1, new ports `rf_qbase / rf_scbase / rf_sx / rf_invt`, faults 9–13). It adds:
        - **x snoop**: the front-end's port-A x words are assembled four at a time into the refine x buffer, so there is no extra read;
        - **row hand-off**: a tracker word goes to the scratchpad and to the refine row list in the same cycle, and the tracker waits while the list is full;
        - **HP-port mux**: the ports switch from the engine to bs_refine once the engine is done;
        - **sk-port arbitration**: tracker word, then refine word, then token words;
        - the **token words**;
        - **RUN waits for pass 2**: the tracker, bs_refine and both token words must finish before RUN ends.
    - `bs_ctrl.sv`: decodes refine_en and adds 4 new checks.
    - `bs_gumbel.sv`: exports its round keys (`rk_o`) for the pass-2 noise lane.
    - `bs_soc.sv`: 4 new CSRs.
    - The five older build scripts that compile bs_core now include `bs_refine.sv`.
- **Simulation** `sim/2026-12-22_run32_refine_core/`:
    - `gen_vectors.py syn|real`: Run-29 pass-1 files plus rf.hex, exp.hex, tok.hex and a sparse rfd.hex that holds only the K rows' Q and scale records. The pass-2 golden is `refine_ref` (Run 31). Real cases go into `work/run32/`.
    - `sv/tb_head2.sv`: checks every tier word and Plan RAM write, then all 2K + 2 result words (each address exactly once, bit-exact), and the counters.
        - BEATS_TOTAL must equal pass 1 + 65·K and AXI_TXN pass 1 + 5·K. BEATS_PLANNED must equal pass 1 only.
        - Options: `+BAD=10..13`, `+P2ERR` (SLVERR on a pass-2 read), `+LIMIT`.
    - `sv/run_sv.sh syn|bad|p2err|faults|real`, `analyse.py`, `charts.py`, `synth/synth.sh`.
- **CI:** `scripts/ci_sv.sh` gains 3 positive and 3 negative checks.
- **Diagram:** `tools/runs/r32_fig1.py` → `diagrams/daily/R32_1_TwoPass_Head_One_Descriptor_F6`.

## Results

**Real Qwen3-0.6B head** (S2.0 screen on the Run-16 uniform-S planes, Run-16 per-row-S INT8 copy for pass 2, FP-model hidden state, nominal BFM seed 7) [sim]:

| case | Run 29 pass 1 | Run 29 + Run 31 (serial) | Run 32 one descriptor | ms per token | over pass 1 | saved vs serial |
|---|---|---|---|---|---|---|
| 'en' p37 greedy K 512 | 793 437 | 804 025 | **798 699** | 3.195 | +5 262 | 5 326 |
| 'en' p37 Gumbel T 1.0 K 128 | 789 029 | 791 774 | **790 690** | 3.163 | +1 661 | 1 084 |
| 'code' p35 greedy K 512 | 793 551 | 804 139 | **798 825** | 3.195 | +5 274 | 5 314 |
| 'en' p37 Gumbel T 0.7 K 128 | — | — | **790 712** | 3.163 | — | — |

- All 4 runs are bit-exact: 512 / 128 tracker words, the same number of refine words, and both token words. Beats are 2 550 784 = 2 517 504 (pass 1) + 33 280 (pass 2), and reads 159 904 = golden.
- Pass 2 takes 10 595 cycles (20.7 per row) at K 512 and 2 747 cycles at K 128. Run 31 measured 10 588 and 2 745 for the block alone.
- Token: row 311 ' to' (z = 20.124514). It equals the pick of the full INT8 head with the same noise.
- 'code' p35 picks row 2750 ' values' and 'en' p37 Gumbel T 0.7 picks row 311; both equal the full INT8 head [meas].

**Synthetic set** (d_in 1 024, 2–3 tiles with garbage rows in the padding, 50 % fp16-subnormal S_i; K 16 / 64 / 128 / 256, greedy and Gumbel) [sim]:

| BFM | runs | PASS | pass-2 cycles per row (mean) |
|---|---|---|---|
| ideal (100 % ready, fixed latency 40) | 4 | 4 | 17.6 (K 16: 19.9; K ≥ 64: 16.5–17.2) |
| nominal (ARREADY 70 %, RVALID 80 %, latency 40–160) | 8 | 8 | 24.1 (K 16: 30–31; K ≥ 64: 21–23) |
| nominal + port-B ready 70 % | 4 | 4 | 24.2 |
| harsh (30 % / 40 %, latency 100–400) + port-B ready 40 % | 4 | 4 | 49.0 (K ≥ 64: 42–45) |

- **Rejected descriptors / CSRs**, 4 / 4 (err, irq, no read, no write, JOBS 0):
    - refine_en without topk_en;
    - d_in = 512;
    - RQ_BASE + 0x200 (not 1 KB aligned);
    - RSC_BASE + 8 (not 16-B aligned).
- **Pass-2 SLVERR**, 2 / 2: err is set, one irq, JOBS 1, no hang, and the token word is not written.
- **Planted faults**, 6 / 6 FAIL:

| fault | what it does | how it was caught |
|---|---|---|
| F9 | refine words written over the tracker words | 192 mismatches |
| F10 | x snoop one word off | 66 mismatches |
| F11 | the tracker advances without the refine unit's ready | rows lost: wrong refine words and a timeout |
| F12 | pass 2 picks greedily in Gumbel mode | wrong token in both Gumbel cases |
| F13 | RUN ends before pass 2 | 23 mismatches |

- **Caveats:**
    - Only the HP ports and the scratchpad are modelled.
    - The fp32 operators are still single-cycle behavioural code (41 LUT levels, Run 31), so 250 MHz is not shown.
    - One RTL fix came after the first two real runs had started. While bs_refine's busy drops with its done pulse, bs_core now keeps reporting busy, so the token words are always written before RUN ends. With port-B back-pressure the first version could end RUN before the two token words (seen at SBR 40 in a synthetic run).
        - The synthetic set was re-run after the fix.
        - The first two real runs ('en' greedy and Gumbel T 1.0) used the earlier version with port-B ready 100 %. All their words were written and checked; their done cycle can differ by at most 1–2 cycles. The 'code' and T 0.7 runs used the final RTL.

![timeline](../../sim/2026-12-22_run32_refine_core/R32_2_head_timeline.png)

## Design changes
A3 was edited in the project and in the repo `docs/`: version line, §3 CSR row, §6.6 new bullet "Both passes in one descriptor", §7.1 w0 refine_en[6], §10 Run-32 kit, §11 item 4, §12.

- **§7.1:** w0.refine_en[6] is valid only with topk_en.
- **§6.6:**
    - x snoop, row hand-off, HP mux and sk arbitration as described above;
    - result words at y_dst + K + i (same row as tracker word i), y_dst + 2K and y_dst + 2K + 1;
    - RUN waits for pass 2;
    - BEATS_TOTAL and AXI_TXN include pass 2.
- **§3:** pass-2 CSRs at 0x1100_0018–0x24.
- **New checks:** refine_en without topk_en, without the unit built, with d_in ≠ 1024, or with misaligned bases.
- No change to blocks 1–11 internally. The only block change is the extra `rk_o` output of bs_gumbel.

## New in this run (papers and tools)

- **AMD WP486, "Deep Learning with INT8 Optimization on Xilinx Devices"** ([page](https://www.edge-ai-vision.com/2016/11/deep-learning-with-int8-optimization-on-xilinx-devices/)). Two INT8 products that share one operand fit in one DSP48E2 (27 × 18 multiplier). Why it matters: bs_refine uses 64 of its 71 DSPs for INT8 MACs, but each beat's products share no operand. Packing would need a slice to work on two rows at once, which costs a second row FIFO per port. BACKLOG item updated.
- **Sommer et al., "DSP-Packing: Squeezing Low-precision Arithmetic into FPGA DSP Blocks"** ([arXiv 2203.11028](https://arxiv.org/abs/2203.11028)). A general packing method with error correction. It is the standard reference for the option above.
- **Bornträger et al. (FAU / AMD), "Arithmetic Packing on Wide Integer Datapaths in DSP Primitives of Modern FPGA Devices"** ([arXiv 2606.11065](https://arxiv.org/abs/2606.11065)).
    - Soft-vectorised packing on DSP48E2 for matrix-vector products: the pre-adder handles signed operands, and LUTs track the lane spill-overs.
    - For INT8 it matches 2 MACs per DSP. The gains are only below 8 b.
    - Why it matters: it bounds what packing can save for bs_refine (≈ 71 → 39 DSP) and suggests it would help the 4-bit planes more than pass 2.
- **Yang et al., "Cruella: A Unified Microscaling and Floating-Point Dot-Product Unit for LLM Inference on FPGAs"** ([arXiv 2611.27323](https://arxiv.org/abs/2611.27323)).
    - One DSP array and reduction serve both MXFP4×BF16 and BF16×BF16 on an Alveo U55C: −23 % DSP and −36 % LUT against two separate units, and 1.15–1.87× decode with MXFP4.
    - Why it matters: the same argument applies to sharing bs_refine's INT8 MACs with the future VU attention MACs (128 INT8 MAC/cycle). Both are idle at different times of the token. Added to BACKLOG as a related-work row.

## Figure list

- Figure R32.1 (format F6): the two-pass head in one descriptor, with embedded R32.2 and R32.3.
- Figure R32.2 (chart): end-of-token timeline on the real head vs the serial sum, and pass-2 cycles per row by BFM setting.
- Figure R32.3 (chart): verification summary.

<!-- FIGURES -->

## What I need from Khalid

- **Nothing blocking.**
- For your Astra merge: Run 32 changes `rtl/bs_core.sv` and `rtl/bs_soc.sv` again.
    - New bs_core inputs: `rf_qbase`, `rf_scbase`, `rf_sx`, `rf_invt`.
    - New bs_core parameter: REFINE.
    - New bs_soc CSRs at 0x18–0x24.
    - w0 bit 6 is now refine_en, so any descriptor builder must keep it 0 for normal descriptors.
    - bs_gumbel has a new output `rk_o`.
- If Astra's SoC uses 0x1100_0018–0x24, tell me which map to keep.
- When convenient, run Vivado on `bs_core.sv` with REFINE = 1. This would show whether the fp32 stage of bs_refine needs the Floating-Point IP before 250 MHz.
- For Dr Arnidza: the complete LM head (screen of 151 936 rows, top-512, INT8 refine, token) now runs as one hardware command, bit-exact on real Qwen3-0.6B data, in 3.19 ms per token. Pass 2 adds only 0.66 % to pass 1 because it overlaps the tracker's output [sim].

## Next steps
1. **Firmware run of the one-descriptor head on `bs_soc`:** the CSR writes, one refine_en descriptor, the token in the mailbox, and a real head from firmware. Add CSR faults for the four new registers.
2. Pipeline the bs_refine fp32 stage (or use the Floating-Point IP model), and try 2-row DSP packing.
3. **Week 3–4 digest on Sat 26 Dec PM.**

## Sources

- Run 29 / 30 / 31 reports and RTL (`sim/2026-12-17_run29_head_core/`, `sim/2026-12-18_run30_soc_head/`, `sim/2026-12-21_run31_vu_pass2/`).
- [AMD WP486 (reproduced on edge-ai-vision.com)](https://www.edge-ai-vision.com/2016/11/deep-learning-with-int8-optimization-on-xilinx-devices/)
- [DSP-Packing, arXiv 2203.11028](https://arxiv.org/abs/2203.11028)
- [Arithmetic Packing on Wide Integer Datapaths in DSP Primitives, arXiv 2606.11065](https://arxiv.org/abs/2606.11065)
- [Cruella, arXiv 2611.27323](https://arxiv.org/abs/2611.27323)
