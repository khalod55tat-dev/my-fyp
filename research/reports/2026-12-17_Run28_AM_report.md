# BitSieve Run 28 · 2026-12-17 · AM — RTL block 10: the Gumbel noise unit (`rtl/bs_gumbel.sv`)

## 1. Summary

- **The Gumbel noise unit (A3 §6.6) now exists in RTL**, between the reduce output and the Run-27 top-K tracker. Each of its 4 lanes is a 30-stage pipeline: a Speck32/64 round per stage, then the segmented ROM, one DSP and a saturating add. A small FSM computes the Speck round keys in 21 cycles.
- **Bit-exact [sim].** One lane matches the Run-14 golden vectors in every field: 1 024 Speck vectors including the published one, 16 384 real rows and 4 096 edge rows, also with 30 % stall. Chained with `bs_topk`, all **30 / 30 runs pass, with 1 726 048 keys checked**. These include 10 real Qwen3-0.6B head screens (T 0.7 / 1.0 / 1.5 and normal-mode bypass). All 7 planted faults are caught.
- **No effect on the tracker's timing [sim].** On the same real screens, candidates and inserts equal Run 27's numbers exactly (`bs_topk` alone on the golden keys). The token finishes **30 cycles (0.12 µs) later**.
- **Cost [est, Yosys, not Vivado]:** ≈ 5.8 k LUT, 4.1 k FF, 170 SRL, 4 DSP48E2, 4 RAMB36. Most of the LUTs are the 4 × 22 Speck rounds. The deepest LUT-only path is 16 levels: the 39-b saturating add, which is a carry chain in Vivado.
- Decision (unattended): I took the noise unit first and left its integration into `bs_core` for the next run. The noise unit was self-contained and had golden vectors ready; the integration needs both blocks.

## 2. What I did

- **RTL** `rtl/bs_gumbel.sv`, three modules, plus the ROM file `rtl/bs_gumbel_rom.hex`, which `gen_vectors.py` checks against the golden `gn_lut_seg()`.
    - `bs_gnu_ks`: the Speck key schedule. A GSEED write (seed_load) starts it; one round key per cycle goes into a 352-b shift register; rk_ok is raised after 21 cycles.
    - `bs_gnu_lane`: one lane, 30 stages with one enable.
    - s0: the block {TOK, row}.
    - s1–s22: one ARX round each.
    - s23: leading-one count.
    - s24: ROM index.
    - s25: ROM (block RAM).
    - s26: g × GSCALE (DSP).
    - s27: shift by GSH − 1.
    - s28: +1 and ⋙ 1 (round half up).
    - s29: sat36(y + n).
    - y, row and the CSR copies travel in delay lines without reset (shift-register LUTs).
    - `bs_gumbel`: 4 lanes, with row = 1024τ + y_row + 16k. It has a valid shift register and one stall enable, adv = !k_valid ∨ k_ready (= y_ready). gumbel_en = 0 passes y through unchanged with the same latency. Its in/out stream format is the reduce stream, so `bs_topk` needs no change.
- **Verification** in `sim/2026-12-17_run28_gumbel_rtl/` (README with commands):
    - `sv/tb_gnu_lane.sv`: lane + key schedule against the Run-14 `gnu_*` vectors, checking every field.
    - `sv/tb_gumbel_rtl.sv`: reduce stream → `bs_gumbel` → `bs_topk`. A key monitor checks that every row appears once and that each key matches the golden key; it then checks the top-K set and order.
    - `gen_vectors.py`: 4 synthetic cases (random, saturation at ±2^35, GSH = 0, bypass), the Run-14 `gnu_real` rows as a chain case (keys equal Run 14's `exp.hex`), and 10 real head screens rebuilt into `work/run28/`.
    - `synth/synth.sh` (Yosys), `analyse.py`, `charts.py`, `worked_example.py`. CI: `scripts/ci_sv.sh` +6 positive / +7 negative checks.
- **First synthesis pass, then two fixes** [est]:
    - The key schedule first wrote its round keys through an index decoder: 1.1 k LUT. As a shift register it costs 89 LUT.
    - The round + shift + saturation stage was first one stage. It is now split into shift, then round, then add with overflow taken from the top 4 sum bits. Latency 29 → 30 cycles.
    - Yosys's LUT-level count stayed at 16 because the limiting path is the 39-b adder (see §4).

## 3. Results
All cycle numbers are [sim], Icarus 12, RTL. "real" = Qwen3-0.6B tied head, S2.0 screen, golden front-end, FP-model hidden states (Run-27 prompts). Seed 1918 1110 0908 0100, TOK = position, GSCALE / GSH from `gn_scale_csr(T, c)`.

| check | runs | result |
|---|---|---|
| lane: 1 024 Speck vectors (new key per vector through the RTL key schedule) | 1 | PASS (published test vector a868 42f2 included) |
| lane: gnu_real 16 384 rows / gnu_edge 4 096 rows (99 saturated), stall 0 % and 30 % + 20 % bubbles, 3 seeds | 8 | PASS, every field |
| chain: synthetic + r14_gnu_real, back-to-back and stressed (gaps 30 %, result ready 40 %, 3 seeds) | 20 | PASS |
| chain: real screens (T 1.0 × 5 positions, T 0.7 / 1.5 × 2, bypass K = 512) | 10 | PASS |
| planted faults 1–7 | 24 | all caught |

| real case (K = 128 unless noted) | T | GSCALE / GSH | max abs n [LSB] | inserts RTL | inserts Run 27 | done − Run 27 |
|---|---|---|---|---|---|---|
| code p18 | 1.0 | 141 852 / 10 | 4 275 646 | 429 | 429 | +30 |
| code p35 | 1.0 | 164 365 / 11 | 2 255 845 | 579 | 579 | +30 |
| en p19 | 1.0 | 202 932 / 11 | 2 194 202 | 592 | 592 | +30 |
| en p37 | 1.0 | 249 146 / 11 | 3 477 339 | 527 | 527 | +30 |
| en p4 | 1.0 | 144 899 / 10 | 3 658 275 | 513 | 513 | +30 |
| en p37 / code p35 | 0.7 | 174 402 / 11, 230 111 / 12 | 2.4 M, 1.6 M | 511, 553 | – | – |
| en p37 / code p35 | 1.5 | 186 859 / 10, 246 548 / 11 | 5.2 M, 3.4 M | 557, 627 | – | – |
| en p37 bypass, K = 512 | off | – | 0 | 1 595 | 1 595 | +30 |

- **Noise range.** Every |n| stays below 2^23 (≤ 5.2 M at T = 1.5), so no real key saturated; the saturation path is exercised only by `syn_g_sat` and `gnu_edge`.
- **Stalls.** Tracker stalls are 1.8–2.5 k cycles per token (unchanged from Run 27). The reduce side sees 45–63 cycles fewer, because the 30-stage pipeline absorbs short stalls.
- **Noise values.** Over 759 680 real rows (T = 1), the ROM values the RTL used follow the Gumbel law and reach g = 15.07 (Figure R28.3). A flat u16 LUT stops at 11.78, which is why Run 14 replaced it.
- **Worked example** (en p37, T = 1). The screen's top row ' to' stays first after noise (n = +235 278). ' in' moves from screen rank 7 to key rank 2, and ' daily' from rank 6 to rank 3. The VU makes the final pick after pass 2.

| Yosys 0.33, xcup [est] | LUT | FF | SRL | DSP | RAMB36 | LUT levels |
|---|---|---|---|---|---|---|
| bs_gumbel (4 lanes + key schedule) | 5 799 | 4 115 | 170 | 4 | 4 | 16 |
| one lane (static CSRs) | 1 429 | 930 | 36 | 1 | 1 | 16 |
| key schedule | 89 | 423 | 0 | 0 | 0 | 7 |
| for scale: Run-27 bs_topk (LK 9) | ≈ 2 600 | ≈ 1 200 | 0 | 0 | 2 | 13 |

Caveats:

- These are Yosys estimates, not Vivado. In the LUT-only depth recipe a carry chain counts as LUT levels, so the 39-b add shows as 16 levels.
- The unit costs ≈ 5 % of the XCK26's 117 k LUTs. Most of that is Speck, and it is only needed if the thesis demo uses temperature sampling (Run 14 note).
- The real cases cover 10 screens, not a statistical sample. The sampling quality itself was established in Runs 14 and 18; this run checks that the RTL reproduces the golden unit bit for bit.

## 4. Design changes
There is no change to the datapath, to the interface of blocks 1–9, or to the golden model. A3 was edited in the project and in the repo `docs/`: version line, §6.6 new "RTL (Run 28)" bullet, §7.1 Gumbel CSRs, §10 Run-28 kit, §11 item 4, and §12.

- **§6.6, how the unit is built:**
    - 30-stage lane;
    - rounding computed as ((p ⋙ (GSH−1)) + 1) ⋙ 1, which gives the same bits as (p + 2^(GSH−1)) ⋙ GSH;
    - saturation detected from the top 4 bits of the sum;
    - one ROM per lane (4 RAMB36; A3 estimated 2 with dual-port sharing, now in BACKLOG).
- **§7.1, hardware key schedule:** writing GSEED starts a 21-cycle FSM and sets the status bit rk_ok. The firmware must wait for rk_ok before bs.run. The firmware writes GSEED once per seed, not per token.

## 5. New in this run

- **Maene & Verbauwhede, "Single-Cycle Implementations of Block Ciphers", NIST Lightweight Cryptography Workshop 2015** — [link](https://csrc.nist.gov/csrc/media/events/lightweight-cryptography-workshop-2015/documents/papers/session7-maene-paper.pdf).
    - Fully unrolled Speck32/64 on a Virtex-6 costs 1 513 LUT, with a 40.3 ns combinational path. The modular adders are the slow part.
    - Why it matters: an independent check that our ≈ 1.1–1.4 k LUT per pipelined lane is in the expected range, and that Speck's cost is the adders. It supports the BACKLOG item on a cheaper PRNG.
- **Lee, Villasenor, Luk & Leong, "A Hardware Gaussian Noise Generator Using the Box-Muller Method and Its Error Analysis", IEEE Trans. Computers (2006)** — [link](https://cel.eng.sydney.edu.au/wp-content/uploads/2019/01/bm_tc06.pdf).
    - It evaluates −ln(u) with a leading-zero detector for range reduction plus piecewise polynomials, faithfully rounded, at 375 MHz on a Virtex-4.
    - Why it matters: it is prior art for our segmented ROM, which applies the same range reduction (leading ones of v) without the polynomial. It belongs in the thesis's Gumbel-unit section.
- **Lou et al., "NPU Design for Diffusion Language Model Inference" (DART), arXiv 2601.20706 (v2, Apr 2026)** — [link](https://arxiv.org/abs/2601.20706).
    - It profiles sampling at up to 71 % of GPU latency for diffusion LLMs and gives sampling its own streaming top-k unit and Stable-Max datapath.
    - Why it matters: it is a related-work row arguing for sampling hardware. In BitSieve, top-K + Gumbel noise run on the reduce stream for +30 cycles per token.
- **Patel & Singh, "AI Hardware Accelerators for Large Language Models: Architectures and the Memory Wall", arXiv 2608.28048 (Aug 2026)** — [link](https://arxiv.org/abs/2608.28048).
    - A survey that argues decode is memory-bound and that processing-in-memory is the most promising near-term answer.
    - Why it matters: background for Chapter 2 and for the open near-memory vs DDR-traffic framing question (Run 23).
- All four are in BACKLOG "Ideas to evaluate" (the Maene paper in the new Gumbel-area item).

## 6. Figures
<!-- FIGURES -->

## 7. What I need from Khalid

- **Nothing blocking.** Run 28 adds only new files for your 19–20 Dec merge: `rtl/bs_gumbel.sv`, `rtl/bs_gumbel_rom.hex` and `sim/2026-12-17_run28_gumbel_rtl/`, plus a CI block.
- If you run Vivado, please add `bs_gumbel.sv` and check two things:
    - whether the four ROMs map to block RAM (the ROM file is read with `$readmemh`; keep it next to the source or set ROM_FILE);
    - whether the 39-b saturating add meets 250 MHz.
- One choice for the demo: if it only uses greedy or Qwen3's default top-k sampling, `bs_gumbel` can stay out of the first board build (−5.8 k LUT [est]).
- For Dr Arnidza: the temperature sampler's noise generator is now RTL and bit-exact on real Qwen3-0.6B head screens. It adds 30 cycles per token and does not change the tracker's work [sim].

## 8. Next steps

- Next main item: wire `bs_gumbel` → `bs_topk` into `bs_core` (descriptor topk_en / log2K / gumbel_en, Gumbel CSRs with rk_ok, y → noise unit → tracker → scratchpad), and test a synthetic multi-tile head in normal and Gumbel mode through `tb_core`.
- Then:
    - the Gumbel-unit area items: ROM sharing and the PRNG choice;
    - `bs_topk` depth;
    - hiding the tracker's sorted output.
- Week-3 digest on Saturday 19 Dec PM.

## 9. Sources

- Beaulieu et al., "The SIMON and SPECK Families of Lightweight Block Ciphers", IACR ePrint 2013/404 — https://eprint.iacr.org/2013/404
- Maene & Verbauwhede, NIST LWC 2015 — https://csrc.nist.gov/csrc/media/events/lightweight-cryptography-workshop-2015/documents/papers/session7-maene-paper.pdf
- Lee, Villasenor, Luk & Leong, IEEE TC 2006 — https://cel.eng.sydney.edu.au/wp-content/uploads/2019/01/bm_tc06.pdf
- DART, arXiv 2601.20706 — https://arxiv.org/abs/2601.20706
- Patel & Singh, arXiv 2608.28048 — https://arxiv.org/abs/2608.28048
- Run 14 (Gumbel unit golden model, `sim/2026-12-09_run14_gumbel_blkagu/`), Run 18 (Gumbel mode on S2.0), Run 27 (`rtl/bs_topk.sv`).
