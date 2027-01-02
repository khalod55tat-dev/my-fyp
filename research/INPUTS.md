# Inputs from Khalid, and notes for the daily runs

The daily runs read this file first. Khalid, or a chat session with him, adds entries here. Older per-run notes and requests are in the repo in `research/archive/INPUTS_to_2026-12-24.md`; open that file when you work on a block described there (it holds the gotchas of Runs 6 to 36).

## Decisions from Khalid

- **29 Dec 2026: architecture first.** In his words: "focus on architectural improvement not just rtl improvement use opus 5.6 for every thing make research and software modeling then rtl implementation abd then rtl optimization make the architecture achieve higher speed without going out of the scope of nmp". So every cycle goes **research → software model on real weights → RTL → RTL optimisation**, aims at speed, and stays near-memory. RTL-only items (extra checks, formal steps, small depth fixes) wait unless a modelled architecture gain needs them. Model: Opus 5.6.

- **24 Dec 2026, evening: focus on near-memory processing.** In his words, the recent work was "making a general purpose accelerator". **Pause the vector unit, sampling and other general-decoder blocks** (Run 38's planned VU element pass included). The near-memory items at the top of BACKLOG come first. The order and content of those items are Claude's proposal; Khalid has only set the direction.

- **24 Dec 2026: take ideas from his ChatGPT-built repo.** `khalod55tat-dev/BitSieve-FPGA-LLM-Decoding` (the former Astra) may be **read only**. Never push to it, never change it. Improvements go into `my-fyp`. What was compared and taken over: `docs/COMPARISON_CHATGPT_REPO.md`.
- **6 Dec 2026: the runs push to `khalod55tat-dev/my-fyp`.** It is the working copy for everything.
- **5 Dec 2026: the KV260 is the main board** (Kria K26, 4 GB DDR4-2400, 19.2 GB/s peak), the A7-Lite is secondary. Khalid has the latest Vivado.
- **5 Dec 2026: how the runs work.** Simulation is Claude Code work in the repo (`sim/`). Diagrams follow the reference formats F1 to F6 (`STYLE_GUIDE_ZAFRI.md`).
- Do not change the thesis title or the near-memory framing. Report findings about it; Khalid and Dr Arnidza decide.

## State on 31 Dec 2026: first board results, and R3

- Khalid ran his ChatGPT-built design (BS37 / R2, K = 1) on the KV260: Qwen3-0.6B layer 27 `down`, one token, nine cases, all bit-exact. Core 908 µs at 50 MHz, 472 µs at 100 MHz; with the host 1 122 and 687 µs; ARM kernel 867 µs (1 thread), 339 µs (4 threads) [meas]. Vivado 2025.2 closes 100 MHz with +0.583 ns; system 41 754 LUT. Power has only an estimate.
- **`kv260_r3/`** is a faster drop-in core for that design (same registers, images, x9 and y37): 47 201 → 3 946 cycles at 100 MHz, 12.0x [sim]. It has not been through Vivado or on the board. Read its README first; the reasons for every choice are in `kv260_r3/docs/BitSieve_R3_Engineering_Report.pdf`. In the nine board cases the bit budget never binds (mostly zero activations), so do not quote them as a test of the budget.
- **R3 revision 2 is merged with Khalid's R3P** (his own redesign, 2.0x to 2.7x over R2 at board latency; R3 is 3.8x to 6.1x faster still). In real QKV and O matrices the bit budget binds: A5 2.7 steered is 1.41x faster than INT4 on the same hardware [sim]. R3 has run-time read controls (register 0x90) to measure this on the board. Accuracy still has to be shown next to it.
- **HP read latency on the board, fitted from the 18 measured medians: 16 PL cycles + 140 ns** (23 cycles at 50 MHz, 30 at 100; replay error ≤ 0.8 %). Use it in place of the assumed latency in the models.
- Host overhead is 213 µs per job in his Python script. 109 µs of it are two cache-sync calls for a buffer that is not cached (52 µs per call, whatever the size). `kv260_r3/host/` has a C path, about 20 µs [est].
- `kv260_r3/sim/` needs his R2 archive (weights inside, not in git), so the runs cannot rebuild its cases. Do not change its RTL without them.
- Useful next for the runs, model first: x and y over several ports, starting the next matrix's x while y leaves, fp16 y (Run 46) in R3, then A5's read-aware codes on this format.

## Khalid's results page, 2 Jan 2027 (250 MHz, newest)

- `Activation_Steered_Bit_Plane_Fetching.pdf` (4 pages, no raw data, no Vivado report seen). First layer's `down`, 11 inputs x 2 budgets (2.7 and 3.3 bits combined by geometric mean), 250 MHz, whole-module INA260 power [meas]. About 83 % of the inputs are non-zero (from his read bytes), so this fixes the sparse layer-27 case.
- | | core µs | request µs | read kB | W | µJ |
  |---|---|---|---|---|---|
  | INT4, everything read | 132.69 | 158.59 | 1 576.35 | 6.030 | 954.50 |
  | INT4, zeros skipped | 106.54 | 132.79 | 1 304.55 | 6.013 | 792.17 |
  | steered, cache off | 80.09 | 106.12 | 1 045.23 | 6.062 | 642.27 |
  | steered, cache on | 79.70 | 112.77 | 932.91 | 5.907 | 617.77 |
- ARM: 4 411.87 µs (1 thread), 2 238.70 µs (3 threads). Simulated, all 28 layers, projections only: 1.52x (2.7 bits), 1.37x (3.3), 1.35x (fixed 4 bits) over an INT4 accelerator behind a link. So 1.13x / 1.01x of it is steering over his own fixed-4-bit design.
- The ratios were recomputed and are right. Open points given to him: cache on is slower per request (112.77 against 106.12 µs) but faster under load (9 575 against 9 455 jobs/s); cache off is the cleaner headline (1.49x and 1.25x per request); budgets should be reported separately; no accuracy on the page; the cache must be tested without repeated inputs.
- DDR on the board [meas]: 11.7 to 13.1 GB/s during the core time, 73 to 82 % of the four ports at 250 MHz and 61 to 68 % of the DDR4 peak. Use about 12 GB/s as the board's limit in the models.

## Earlier final board result and defence plan from Khalid, 1 Jan 2027

- **Defence: Monday 11 January 2027.** Measurements stop Thu 7 Jan, 6 pm; slides Fri 8, rehearsal Sat 9, mock defence Sun 10. His plan: keep the 150 MHz result; Sat 2 / Sun 3 a packed INT4 reference reader and its simulation; Mon 4 the matched board run; Tue 5 all planes against selective planes, scale reuse, energy if possible; Wed 6 contingency. 200 MHz (R4D) only if it closes, 250 MHz optional. Software quality on at least 4 096 held-out predictions: done in Run 52 (11 880), see the next point.
- **R4C K1, mode 7, 150.079 MHz, final run** (`BitSieve_R4C_150MHz_Final.pdf`, `bs37_bound_20270101_103014`; quote these, not the earlier 66.57 µs). Layer 27 `down`, 3 inputs x 3 formats, all exact [meas]: core **26.41 µs**, full request **59.97 µs**, ARM 847.67 µs (1 thread) and 323.16 µs (4 threads): **14.1x and 5.39x** (3.6x to 7.7x per case).
- By format, core / request [meas]: D4 32.79 / 66.81, 2.7 bits 23.31 / 56.32, 3.3 bits 24.09 / 57.31 µs. So 2.7 bits against the INT4 format on the same hardware: **1.41x core, 1.19x request**. D4 skips zero activations (checked in the R4C RTL), so this is steering against a zero-skipping INT4; the R3 simulation gave 1.41x too.
- **Quality for the slides (Run 52)** [meas KL, sim speed of whole layers]. Plain codes as in the board test: INT4 0.372, 2.7 bits 0.169 (ratio 0.45, 90 % range 0.44 to 0.47) at 1.30x, 3.3 bits 0.087 at 1.10x. **Do not say "faster and better than INT4" without "plain":** with tuned codes on both sides and an exact first word INT4 has 0.101, 2.7 bits 0.131, 3.0 bits 0.095 at 1.19x, 3.3 bits 0.070 at 1.10x. So the fair claim is 1.19x at equal quality. 3.0 bits is not in the bitstream.
- Size [Vivado]: 29 476 LUT, 28 137 FF, 65 BRAM, 32 DSP; setup slack +0.713 ns, hold +0.011 ns.
- Limits: one matrix with mostly zero activations; 2.7 and 3.3 bits take the same core time on x2, so the budget hardly matters there. For QKV and O, R3 simulates 1.36x (2.7 bits) and 1.11x (3.3 bits) over zero-skipping INT4. Not in this repo: CSV files, Vivado reports.
- **`kv260_r4/`**: his R4C RTL plus read controls (R4M, register 0x90 bits 4:3), which R4C had dropped; for his tests of Mon 4 and Tue 5 Jan. Simulated only. Read its README before touching the RTL. Synthetic and real test cases no longer need his R2 archive (`kv260_r4/sim/fmt.py`).

## State on 29 Dec 2026: shared fetch (A5 draft)

- `docs/A5_Shared_Fetch_Draft.md` is the current direction: one plane read serves K tokens; one cut, precision 0 / 2 / 4 / 6 / 8 bits per column; ±1-digit weight code. RTL in `rtl/sf/` (engine only: no descriptor, no LM head, no board layer), tests in `sim/2026-12-29_arch1_rtl/`, study in `sim/2026-12-29_arch1_energy_basis/`.
- Numbers to quote [sim unless noted]: K = 4 at 3.5 b/w, KL 0.178 / 0.185 / 0.159 against 0.206 / 0.201 / 0.176 today [meas]; one channel, ctx 512: prompt 75 → 255 tok/s, four users 62 → 163 in total (3.6 b/w, because different texts share less), one user with text lookup 62 → 109 on average (70 to 153). Always say that the one-user gain depends on the text.
- Run 47: read-aware codes (`readcode.py`) save another 0.1 b/w at equal KL: budgets 2.6 / 3.1 / 3.4 for K = 1 / 2 / 4, 3.5 for four users; 260 / 165 / 111 tok/s. The code files are in `work/run47/` (not in git, 25 min to rebuild).
- Run 48: LM head by word clusters (`rtl/sf/bsf_head.sv`, `sim/2026-12-30_run48_cluster_head/`): one user 111 → 120 tok/s [sim], top word changed at 0.1 to 0.2 % of positions, KL over the full vocabulary 0.199 → 0.217 to 0.231 [meas]. Not for four different users.
- Run 49: marks from the text fix the misses of that head: KL 0.196 (K = 4) to 0.205 (K = 1) against 0.192 with all rows, top word changed at 0.03 to 0.05 % [meas], one user 120 tok/s at equal KL [sim, est] (now 128, Run 50). Do not quote the Run-48 head alone: it missed the end-of-answer word 34 of 35 times. The 13 test windows are now frozen in `sim/2026-12-31_run49_head_misses/ev13_ids.json`: use them instead of LOG.md, A3 and A4, which change.
- Run 50: passes with guesses need 3.0 instead of 3.4 b/w, with a shift per token (`x_sh` of `bsf_engine`: 1 for guesses after a 1- or 2-word match). One user **128 tok/s** on one channel, 566 with 8 units [sim], KL per word 0.077 against 0.078 for today's engine on 16 real answers [meas]. Say that most of it (4.5 of 6.2 %) is a corrected budget. Test guess passes with `flow50.py` (wrong guesses included), not with ordinary text.
- Run 51: prompt passes use 4.6 → 2.2 b/w from layer 0 to 27, and only K and V from layer 21 on, with a fitted map: prompt 261 → **309 tok/s**, 1 307 with 8 units [sim], KL of the answer 0.085 → 0.079 with the whole engine quantised [meas]. No RTL change. The pass of the first answer word gets 4.6 b/w. Tested up to 690 prompt tokens only. Settings that looked best on the 16 selection texts failed on fresh windows: always keep fresh texts aside. Use `fast51.py` (C column choice) and the layer-by-layer weight loader of `prompt51.py`; do not hold all weights in RAM with many variants.
- **Run 52: INT4 must be tuned before any comparison, and the calibration must include the first words of each text** (`tune52.py u`). Run 47's codes left them out, and its "dense 4-bit does not profit from tuning" is not valid. Compare A5 with the tuned INT4 at equal quality.
- **Run 53 (A5-20): the numbers to quote for several words per read** [meas KL, sim speed, equal quality, the 4-bit read tuned and shared too]: one channel +18 % (one word per pass), **+14 % (one user with guesses, 120 against 106 tok/s)**, +7 % (K = 2), +3 % (prompt), +1 % (four users); 8 units -2 to -6 %. Say with every "today → A5" number whether the INT4 shares its reads too. Judge by KL of the whole model: single matrices had the wrong sign for 3-bit codes. RTL: `dense` and `st2` inputs of `bsf_engine` (`st2 = 1` for passes of 2 to 4 tokens); both off by default. Codes: `tune53.py`, in `work/run53/` (not in git, 35 min).
- Dropped with reasons (A5 §5): rotating the residual stream, mean subtraction, low-budget self-drafts, ordering columns by read frequency (Run 47).
- Working data in `work/arch1/` is not in git; `calib.py`, `means.py` and `acts.py` rebuild it.

## State on 24 Dec 2026

- RTL blocks 1 to 11 are done in `rtl/` (overview: `rtl/README.md`), `bs_soc` runs firmware, and `rtl/board/` is new: `bs_core` behind AXI-Lite for the first board run, with bus guards, DDR base address, C driver (`sw/`) and Vivado scripts (`fpga/`).
- Near-memory: NM1 placement study done (Run 38, `sim/2026-12-25_run38_nm_placement/`): one unit per channel gains only when the link is slower than the DDR (≈ 16 GB/s) or ≥ ≈ 1 µs RTT; attention must be memory side. NM2 done (Run 39, `sim/2026-12-25_run39_nm2_ranks/`): one unit per rank / DIMM with row slices gives 5.5× (Qwen3-0.6B) to 7.2× (Qwen3-8B, proxy activations) at 8 units [sim]; needs a tile height h < 1 024 in the RTL. NM3 done (Run 40, `sim/2026-12-26_run40_nm3_a4/`): A4 draft `docs/A4_BitSieve_NearMemory_Draft.md` (units apply the final scale and send fp16, run attention for their head-aligned qkv rows and SiLU·mul for paired gate / up rows; the host keeps norms, residual, q8 and the token pick; link 3.39 → 0.67 MB per token [sim]). Tile height h in the RTL done (Run 41, `sim/2026-12-26_run41_tile_height/`: w6[27:26], bit-exact at h 1 024–128 [sim]); Run 42 checked the engine model against that RTL (≤ 0.5 %) and found 16 outstanding reads enough for the NM2 table [sim]. Run 43 put hs into the board layer (`bs_dcheck`, driver `bs_desc_height`, BUILD bit 18; 69 / 69 Run-41 jobs bit-exact through bs_shell + bs_core [sim], `sim/2026-12-27_run43_board_hs/`), so a KV260 bitstream can run a rank unit's row slice. Run 44 made cycle counts independent of earlier jobs (bs_dispatch's round-robin pointer now restarts every job; `sim/2026-12-28_run44_job_state/`), so the board-bench cycle budget is exact. Run 45 checked formally (two copies, `sim/2026-12-28_run45_formal_start/`) that no control register survives a start; it found `bs_agu`'s tile register in STREAM read tags (fixed, no result change). Run 46 added the fp16 Y writer (`rtl/bs_ywr.sv`, w0.y16_en[7], `sim/2026-12-29_run46_y16_writer/`): the unit applies the final scale and returns fp16 rows (S_i from an SS region after SC, s_x after x); bit-exact on synthetic and real cases, +11 cycles per matrix [sim]; real Qwen3-0.6B outputs peak at 5 803, 11× below the fp16 limit [meas]. Next: Y16 in the board layer, toolflow per-unit packing, NM4 link emulator; HP read latency on the board.
- Nothing from `rtl/` has run in Vivado, Design Compiler or on a board (his own R2 design has, see 31 Dec). The VU has one RTL block (`rtl/bs_vu_norm.sv`, RMSNorm, Run 37); the rest of the VU has no RTL.
- Numbers to quote: 62.2 tok/s at context 512 against 38.1 for dense INT4 [sim]. Always give the split: two-pass head 1.23x, column choice 1.33x. N3.0 KL 0.216 against 0.437 for INT4 [meas]. N3.0 stores 8 bits per weight.

## Rules for the runs

- Pin `tokenizers==0.23.3`: version 1.0 has no `Tokenizer.encode`. Judge quality by KL on many windows (`kl47.py`, `more`), not by the error of single matrices.
- A result that changes the design is edited into the affected A3 section and gets a dated line in §12, in the repo and in the project.
- **README, `rtl/README.md` and this file stay short.** Replace what is out of date instead of adding a status section per run. Details go into the study's own README and the run report.
- New testbenches go into CI: Icarus ones into `scripts/ci_sv.sh` (parts 1 to 5, each well under 30 min), Verilator ones next to `sim/2026-12-24_board_shell/run.sh`.
- `bash scripts/lint.sh` must stay at zero warnings. Memories are written in `always_ff` blocks without reset.
- **Use the Verilator bench for anything long.** `sim/2026-12-24_board_shell/` runs the real 149-tile LM head in about 6 s (25 to 40 CPU-min in Icarus): `pip install verilator==5.54.0`, `build.sh shell`, then `obj_shell/bench head <case> <ddr.hex>` from `rtl/`. To compare two RTL versions cycle by cycle, build the bench in two trees and `cmp` the output of `bench cases` for several `SEED`s.
- Reuse the golden models: `model/golden/bitsieve_a3.py` (engine, head), `model/golden/vu_a3.py` (vector unit), `model/cycle/` (token time).
- Never put weights in the project or in git.

## Model weights and data

- Qwen3-0.6B: `bash scripts/get_qwen3.sh` ([release](https://github.com/khalod55tat-dev/my-fyp/releases/tag/Qwen3-0.6B)), sha256 f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b. 28 layers, hidden 1 024, q 16 x 128, kv 8 x 128, FFN 3 072, vocabulary 151 936, tied head.
- bf16 to fp32 in numpy: `(np.frombuffer(buf, np.uint16).astype(np.uint32) << 16).view(np.float32)`. All layers in fp32 need about 2.4 GB of RAM.
- Still missing: the full WikiText-2 raw test split (runs used the first 131 KB), SmolLM2-135M.

## Open requests to Khalid

0. **(2 Jan) What is the main claim?** Column choice (14 to 18 % over a tuned INT4 for one user on one channel), one read for several words (much larger, but works with INT4 too), or both. Decide with Dr Arnidza.
0b. **(29 Dec) Is the shared-fetch engine the thesis engine?** It changes the claim from "fewer bytes for one token" to "one read for K tokens at a fixed budget". Decide with Dr Arnidza; until then A3 and A5 stand side by side.

1. **(31 Dec) R3 on the board:** the four steps under "What to run" in `kv260_r3/README.md`; push the CSV files and Vivado reports.
1b. **Vivado for the blocks in `rtl/`.** Follow `fpga/README.md` step 1 (`bs_lanes`, `bs_planner`, `bs_refine`, then `bs_kv260`; if possible also `bs_vu_norm`, whose fp32 adders are the VU's area question) and push `work/vivado/ooc.csv` with the reports, or paste the error.
3. **Speed table for the thesis:** use the split 1.23x / 1.33x instead of the single 1.63x? Decide with Dr Arnidza.
4. **What "near-memory" means in this thesis.** Proposal: one BitSieve unit per memory rank or DIMM, with the KV260 as a prototype of one unit. Decide with Dr Arnidza. (Run 39: this gives 5.5–7.2× at 8 units in simulation, but assumes a rank-level NMP DIMM in which each unit has its rank's data path to itself, as in RecNMP; please confirm that this hardware model is acceptable. Run 41 / 42: at tile height 128 with single-column runs, 16 outstanding reads per port cost 8–14 % on one matrix at 500–600 ns latency, but ≤ 1.5 % on the N = 8 token [sim], so 32 are not required.)
5. The full WikiText-2 raw test split as a release asset.
6. (Run 38) Optional: give the scheduled runs read access to `BitSieve-FPGA-LLM-Decoding` (add it to the routine's repositories) so its near-memory numbers can be compared line by line; today only `my-fyp` is reachable.
