# BitSieve Run 31 · 2026-12-21 · AM · LM-head pass 2 in RTL (block 11, `rtl/bs_refine.sv`)

**Labels:** [sim] Icarus Verilog 12 with the Run-12 randomised AXI BFM · [meas] measured on real Qwen3-0.6B weights · [est] Yosys 0.33 (not Vivado) or arithmetic on simulated numbers. Real cases use real weights; synthetic cases use random rows.

**Decisions (unattended).**
- Main item: the Run-29/30 next item, **VU pass 2 in RTL**. I built it as a **separate block beside the engine** (`bs_refine`, block 11), not inside the VU. The VU has no RTL yet, and pass 2 only needs the engine's 4 HP ports, which are idle after pass 1.
- **Row-copy layout changed** (A3 §5): one Q region (1 024 B per row) plus one scale region (16 B per row). The A3.1 record of 1 034 B per row cannot be fetched with 256-B-aligned reads. Astra's 1 040-B stride needs 5 bursts per row that cross 256-B and 4 KB boundaries. With the split layout, each row is exactly one 256-B read per HP port plus one 16-B beat.
- This run is a block test. Wiring `bs_refine` into `bs_core` (descriptor fields, HP-port mux, row list taken straight from `bs_topk`) is the next item.
- **Week-3 digest:** the Saturday 19 Dec PM run did not take place. None of the runs from 18 Dec PM to 20 Dec PM left a log entry, so this is Run 31. The digest will be built on Sat 26 Dec PM as a combined Week 3–4 digest.
- Repo: no catch-up needed (Run 30 was complete at 8cee65d). Khalid's Astra merge has not reached `main` yet.

## Summary
- **The LM-head pass 2 is now RTL and bit-exact.** The K tracker rows are re-read, refined with 64 INT8 MACs, scaled to fp32 exactly as A3 §7.5 and picked (greedy, or Gumbel with the noise regenerated from {TOK, row}).
  - 100 / 100 positive runs PASS: 33 synthetic, 22 stress, 16 perf, and 28 real Qwen3-0.6B head runs (14 cases × nominal / harsh BFM).
  - 9 / 9 planted faults are caught, and an RRESP error is flagged in 2 / 2 runs [sim].
- **Time:** the block runs at the port rate.
  - 16.36 cycles per row with ideal ports (bound 16.25), 20.7 with the randomised BFM.
  - **K 512: 42.4 µs per token; K 128: 11.0 µs** at 250 MHz [sim]. That is 1.3 % of the head (pass 1 = 3.17 ms) and 0.26 % of a 62 tok/s token.
- **Row lists offered every ≤ 20 cycles cost nothing** [sim]. Pass 2 can therefore consume the tracker's sorted output as it is extracted (10 cycles per row at K 512). This would hide the 5.3 k-cycle sorted output that Run 27 found exposed (≈ 21 µs per token [est]).
- **Found with the real data:** 71 % of the head's per-row FP16 super-scales S_i are fp16 **subnormals**, and so are 38–87 % in layers 0 / 13 / 27 [meas].
  - The first RTL flushed them wrongly: every real case was off by exactly 2×.
  - A3 §7.5 now requires the fp16 → fp32 conversion to keep subnormals. Planted fault F9 checks this.
  - Storing S·2¹⁰ instead would change weight error by ≤ 0.03 % [meas], so the format stays.
- **Resources:** ≈ 7.8 k LUT, 7.7 k FF, 71 DSP48E2 (64 of them for the INT8 MACs), 1 RAMB36 [est]. The depth is 41 LUT levels, because the fp32 operators are written as single-cycle behavioural code. They must be pipelined, or replaced by Vivado Floating-Point IP, before 250 MHz.

## What I did
- **RTL** `rtl/bs_refine.sv` (block 11; FAULT 1–9):
  - list intake (≤ 24 rows in flight; row FIFO, 4 request FIFOs, one `bs_gnu_lane` that gives g 30 cycles later);
  - 4 port slices: AR issue (scale beat, then Q chunk), ≤ 16 outstanding reads, kind FIFO, 2-stage MAC pipeline (16 products → adder tree → group sums), output FIFOs of 4 entries, R back-pressure only when they are full;
  - stage A: y2 = Σ_g s8_g·P_g, one 9 × 22-b multiply per cycle;
  - stage B: i2f, fmul, fadd with RNE and flush-to-zero results; fp16 → fp32 exact; total-order compare with −0 = +0 and ties → lower row.
- **Golden** (`model/golden/bitsieve_a3.py`, Run-31 section): `refine_records`, `refine_reads` and `refine_ref` (uses `vu_a3.final_scale` and `vu_gumbel_pick`).
- **Study folder** `sim/2026-12-21_run31_vu_pass2/`:
  - `gen_vectors.py syn|real` writes sparse DDR images that contain only the listed rows;
  - `sv/tb_refine.sv`: row list paced like the tracker (+RLP / +RLG), random result ready (+ZR), RRESP injection; checks every {row, z} word, the pick, the reads per port and the BFM protocol;
  - `sv/run_sv.sh`, `s_subnormal.py`, `analyse.py`, `charts.py`, `synth/synth.sh`.
  - Yosys gotcha: the SAT `share` pass runs out of memory (> 5 GB) on the fp32 functions, so the script skips it.
- **CI:** `scripts/ci_sv.sh` gains 3 positive checks (ties with ZR 60, Gumbel with RLP 10, subnormal S under the harsh BFM) and 3 negative checks (F5, F6, F9).
- **Real cases:**
  - prompts 'en' and 'code' (as in Runs 27–30), positions 37 / 19 / 4 and 35 / 18;
  - S2.0 screen and golden tracker order;
  - greedy K 512 at every position; Gumbel K 128 at T = 1 everywhere, plus T 0.7 / 1.5 at the last position;
  - seed 1918111009080100, TOK = position.

## Results
| case | K | ideal ports | nominal BFM | harsh BFM | ≤ 4 outstanding | µs nominal @ 250 MHz |
|---|---|---|---|---|---|---|
| greedy | 512 | 8 378 cyc (16.36 / row) | 10 588 (20.7 / row) | 17 615 (real) | 22 964 | 42.4 |
| Gumbel | 128 | 2 139 (16.7 / row) | 2 745 (21.4 / row) | 4 700 (real) | 5 817 | 11.0 |

[sim] List-period sweep (cycles for K 512 at a list period of 1 / 5 / 10 / 16 / 20 / 25 cycles per row): 10 588 / 10 675 / 10 615 / 10 598 / 10 654 / 12 964. The block is port-bound up to a period of 20 cycles.

**Real cases** [sim; the picks are checked by the golden model]. Every {row, z} word and the pick are bit-exact in all 28 runs. The two-pass pick equals the full INT8 head's pick in 14 / 14 cases (for Gumbel, with the same noise on all 151 936 rows) [meas, golden]. Picks:
- 'en' p37: ' to' (row 311), in greedy and in Gumbel at all 3 temperatures. Its refined z = 20.124514; next are ' from' 19.42 and ' by' 18.25.
- 'en' p19: greedy 323; Gumbel T 1 picked row 9396.
- 'en' p4: 269. 'code' p35: 2750. 'code' p18: 5035.

On the real head, |y2| ≤ 2^26 (the 36-b accumulator has 9 b of margin); the synthetic max case reaches 33 b.

**Planted faults** (FAIL = caught):
- F1 (x word index), F2 (group boundary), F3 (i2f truncation), F4 (fmul truncation), F7 (wrong Q chunk) and F8 (s8 order) fail in every case.
- F5 (ties → higher row) fails only in the ties case, F6 (g scale) only in Gumbel cases, and F9 (fp16 subnormal flush) only in the subnormal case and in the real data. These faults are visible only in those situations, which is why the CI keeps one targeted case for each.

**fp16-subnormal S_i** [meas, real weights; 16 384 head rows, all rows of layers 0 / 13 / 27]:
- share of subnormal S_i: head 70.9 %; layer 0 qkv / o / gu / down 62.7 / 55.3 / 58.8 / 65.5 %; layer 13 78.4 / 86.8 / 73.7 / 48.5 %; layer 27 60.3 / 55.0 / 54.2 / 37.5 %;
- weight-error energy change with S·2¹⁰ storage: −0.020 … +0.033 %.

**Caveats.**
- The BFM latency is a model, not the KV260 PS (bring-up must measure it).
- Pass 2 has not yet been run inside `bs_core`, so no HP-port arbitration with the engine is simulated.
- The fp32 operators are behavioural and single-cycle, so the timing and DSP numbers are Yosys estimates only.
- The real cases are 5 positions of 2 prompts.

## Design changes
A3 edited in the project and in repo `docs/`: version line, §5, §6.6, §7.5, §10, §11 item 4 and §12.
- **§5:** the row-major copy is split into a Q region (row r at q_base + 1 024 r) and a scale region (row r at sc_base + 16 r: s8 × 8, S_i fp16, 6 B zero). 1 040 B per row, 158.0 MB for the head.
- **§6.6:** pass 2 is RTL block 11, beside the engine. Read schedule: Q chunk c on port c, and the scale beat on port k mod 4. Stage A / stage B rules as above; output {row, z} per row plus the token.
- **§7.5:** the fp16 → fp32 conversion of S_i is exact, including fp16 subnormals.
- No change to blocks 1–10 or to `bs_core`.

## New in this run (papers and tools)
- **OCP Microscaling (MX) spec v1.1.0** (Open Compute Project, Oct 2026). MX block scales are E8M0, i.e. pure powers of two with no subnormals. This is the reference point for our finding that FP16 per-row super-scales mostly sit in the subnormal range. https://www.opencompute.org/wp-content/uploads/2026/10/OCP_MicroXcaling_Spec_v1.1.0.pdf
- **Fasoli et al. (IBM), "Is Finer Better? The Limits of Microscaling Formats in LLMs"** (arXiv 2601.19026). With FP8 UE4M3 block scales, the limited scale range hurts low-magnitude blocks ("perplexity inversion"); they propose UE5M3 scales. Same mechanism as our fp16-subnormal S_i, which is why the scale's dynamic range belongs in the thesis' format discussion. https://arxiv.org/abs/2601.19026
- **FIGFLEX** (Tahmasebi et al., UC Irvine, arXiv 2610.30480). Multiplier-free, bit-parallel radix-4 FP-INT GEMM whose throughput rises as weight precision falls (NanGate 15 nm, 1.42–1.56× FIGLUT / AxCore per area). A related-work row for our operand-table lanes. https://arxiv.org/abs/2610.30480
- **NanoSpec** (Chen et al., PKU / BUPT, arXiv 2605.26444). Per-step context-aware active vocabularies (< 3 k tokens) for the draft model's LM head; 1.17–1.29× over EAGLE-2/3 on an H20. A contrast for our full-vocabulary two-pass head, and an option for the self-speculative draft idea. https://arxiv.org/abs/2605.26444

## Figure list
- **Figure R31.1 (format F6):** bs_refine in the CPU-microarchitecture style. Inputs and the split DDR layout, the block (slices, stage A, stage B), and the results with the real 'en' p37 worked example. Charts R31_2 and R31_3 are embedded.
- **Figure R31.2 (chart):** (a) cycles per row against the list period (ideal / nominal / ≤ 4 outstanding); (b) head time per token, pass 1 against pass 2 and the sorted output.
- **Figure R31.3 (chart):** (a) positive runs; (b) planted-fault matrix; (c) share of fp16-subnormal S_i per matrix.
- Solid-set redraw: none left (S1–S10 were all done by Run 15).

<!-- FIGURES -->

## What I need from Khalid
- **Nothing blocking.**
- **For the Astra merge (if it is still pending):** Run 31 adds only new files: `rtl/bs_refine.sv`, `sim/2026-12-21_run31_vu_pass2/`, a CI block, the golden functions and the A3 text. The row-copy layout in A3 §5 changed to Q region + scale region. If Astra's `bs_refine_agu` assumes the 1 040-B interleaved stride, keep my layout or tell me which one to keep.
- **Vivado (when convenient):** fp32 operators in the §7.5 mode (RNE, no FMA, flush-to-zero results), with the **fp16 input conversion keeping subnormals**. Please check whether the Floating-Point IP's fp16 → fp32 conversion does this.
- **For Dr Arnidza:** the complete two-pass LM head is now RTL and bit-exact on real Qwen3-0.6B data. Pass 2 adds 42 µs per token at K 512 (1.3 % of the head) [sim].

## Next steps
1. Put `bs_refine` into `bs_core`:
   - descriptor or CSR fields for q_base / sc_base / s_x / 1/T;
   - HP-port mux after pass 1;
   - the row list taken directly from `bs_topk`'s extract stream, so the sorted output is hidden;
   - a full-head run from firmware (pass 1 + pass 2 → token).
2. Pipeline the stage-B fp32 operators (≤ 10 LUT levels), and pack 2 INT8 MACs per DSP (71 → ≈ 39 DSP [est]).
3. Week 3–4 digest on Sat 26 Dec PM.

## Sources
- OCP MicroXcaling Spec v1.1.0: https://www.opencompute.org/wp-content/uploads/2026/10/OCP_MicroXcaling_Spec_v1.1.0.pdf
- Fasoli et al., arXiv 2601.19026: https://arxiv.org/abs/2601.19026
- FIGFLEX, arXiv 2610.30480: https://arxiv.org/abs/2610.30480
- NanoSpec, arXiv 2605.26444: https://arxiv.org/abs/2605.26444
- Earlier runs reused: Run 16 headspec (two-pass head bit rules), Run 27 bs_topk (sorted output 5.3 k cycles), Run 29/30 pass-1 timing (3.17 ms), Run 12 BFM.

**Repo:** see the LOG entry for the commit.
