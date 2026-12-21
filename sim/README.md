# sim/: simulation workspace (Claude Code)

All simulation and modelling work runs here, in the repo. It is code-first and reproducible.

**Conventions**
- One folder per study: `sim/<YYYY-MM-DD>_run<N>_<topic>/` containing:
  - the scripts;
  - a `README.md` with the exact command lines, the inputs (model, dataset, seed), what each number means, and labels (measured / simulated / estimate);
  - small result files (`results.json`, CSV, PNG plots).
- Weights and datasets are never committed. Fetch them with `scripts/get_qwen3.sh` (Qwen3-0.6B release) or `scripts/daily_setup.sh` (GPT-2), into `models/` or `work/` (both git-ignored).
- Shared, reusable code goes to `model/` (accuracy and golden models) and `tools/` (figures).
- Results that change the design are written into `docs/A3_BitSieve_Architecture_Spec.md` (§12 change log).

**Planned for the last research week (RTL starts about 12 Dec 2026)**
1. ~~Qwen3-0.6B validation~~: done in Run 6 (`2026-12-05_run6_qwen3_validation/`) and Run 7 (`2026-12-06_run7_qwen3_perlayer/`).
2. ~~Golden test-vector generator~~: done in Run 8 (`2026-12-06_run8_golden_vectors/`, golden model `model/golden/bitsieve_a3.py`).
3. ~~Cycle-level engine model~~: done in Run 9 (`2026-12-07_run9_cycle_model/`, model `model/cycle/bitsieve_cycle.py`).
4. ~~LM-head study~~: done in Run 10 (`2026-12-07_run10_lm_head/`).
5. ~~VU / inter-matrix time~~: done in Run 11 (`2026-12-08_run11_vu_token/`).
6. ~~Testbench upgrades (randomised AXI back-pressure, STREAM + top-K vectors)~~: done in Run 12 (`2026-12-08_run12_verif_kit/`).

**Studies so far**
| Folder | Study |
|---|---|
| `2026-12-05_kv260_platform_estimate/` | KV260 weight-streaming tok/s estimate (A3.1) |
| `2026-12-05_run6_qwen3_validation/` | Run 6: Qwen3-0.6B tier sets, nested INT8, per-type allocation |
| `2026-12-06_run7_qwen3_perlayer/` | Run 7: per-layer allocation, low-bit floor, GPTQ planes |
| `2026-12-06_run8_golden_vectors/` | Run 8: A3.1 golden model, RTL test vectors, Icarus testbenches, full-model bit-exact replay |
| `2026-12-07_run9_cycle_model/` | Run 9: cycle-level KV260 engine model on real Qwen3 plans → tok/s, outstanding reads, dispatch, reduce/front-end rates |
| `2026-12-07_run10_lm_head/` | Run 10: LM-head study on real Qwen3-0.6B hidden states: INT8 / INT4 / keep-list / per-token / tiered heads and the two-pass head, with KV260 cycle-model times |
| `2026-12-08_run11_vu_token/` | Run 11: full decode-token time (engine cycle model + op-level VU, attention, KV stream, firmware), context sweep, VU sizing, KV stream mode |
| `2026-12-09_run13_head_sampling/` | Run 13: sampling after the two-pass LM head (TV per sampler, tail mass, Gumbel-tracker option checked in hardware integers) and the A7-Lite head without a row copy (block refine) |
| `2026-12-09_run14_gumbel_blkagu/` | Run 14: Gumbel noise unit (Speck32/64 + segmented ROM) and block-refine AGU made bit-exact; exact full-vocabulary TV of the noise ROM designs; vectors, Icarus testbenches, CI profile |
| `2026-12-08_run12_verif_kit/` | Run 12: pre-RTL verification kit: golden agu16 / STREAM / top-K tracker, LM-head ranking study (uniform-S head), new vectors, clocked SV testbenches with a randomised AXI BFM (138 PASS, 7 planted faults FAIL) |
| `2026-12-10_run15_vu_formats/` | Run 15: VU number formats made bit-exact (A3 §7.5, golden `model/golden/vu_a3.py`); quality of 14 VU variants on Qwen3 (INT8 K cache needs per-channel K smoothing); token-level vector case (real layers 0/13/27, one decode step) + independent SV fp32 reference `tb_vu.sv` |
| `2026-12-10_run16_whole_token/` | Run 16: the whole-token golden case: one Qwen3-0.6B decode token (28 layers + final norm + two-pass LM head + greedy) bit-exact at spec, 2 × 16 generated tokens (decode = teacher forced), vectors + SV checks (tb_vu `-Ptb_vu.P`, `+HEAD`; tb_topk), all-at-spec quality (KL 0.225 / 0.199), first-position study, sink prefix (rejected) |
| `2026-12-11_run17_head_screen/` | Run 17: LM-head screen budget with every block at spec (7 screens × K 32–1 024, 1 980 positions; pass-1 time + full-token tok/s + tracker load): S2.0 + K = 512 adopted (greedy unchanged, KL +2.5 %, 62.2 tok/s at ctx 512); first-token study (budget boost, weights vs INT8 activation; not adopted) |
| `2026-12-11_run18_gumbel_s2/` | Run 18: Gumbel mode on the S2.0 screen (1 980 positions × 24 draws × 3 T; winner rank ≤ 46, K = 128 adopted, 62.3 tok/s at ctx 512) + CRC-32 trace log for the board demo (golden logs trace_A/B.hex, 4 planted faults) |
| `2026-12-12_run19_rtl_frontend/` | Run 19: **first RTL** — `rtl/bs_frontend.sv` + `rtl/bs_planner.sv` bit-exact vs the golden model on 2 019 cases (1 792 real Qwen3 matrix runs), random back-pressure, 6 planted faults; cycle counts (first plan entry at d/4 + 58, 1.96 % of an N3.0 token); Yosys estimate (≤ 11 LUT levels) |
| `2026-12-12_run20_rtl_replay/` | Run 20: **RTL blocks 3–4** — `rtl/bs_replay.sv` (dispatcher, AGU + 4 KB splitter, router, STREAM merge) bit-exact under the Run-12 randomised AXI BFM: 117 / 117 runs (51 real Qwen3 matrix runs), 6 planted faults; port utilisation 0.855 on real matrices; Yosys ≈ 3.9 k LUT for 4 slices |
| `2026-12-13_run21_rtl_lanes/` | Run 21: **RTL blocks 5–6** — `rtl/bs_lanes.sv` (operand bus, 64 lanes, one 24-b accumulator per row, 4-DSP drain, partial y) + `rtl/bs_reduce.sv`, top `rtl/bs_engine.sv`: Plan RAM → y_tile all RTL, 117 / 117 runs bit-exact (51 real Qwen3 matrix runs), 10 planted faults; real port utilisation 0.887, tail 519 cycles per matrix; Yosys: lanes ≈ 83 % of the engine's ≈ 52.5 k LUT |
| `2026-12-14_run22_agu_prefetch/` | Run 22: **RTL block 7 + `bs_core` top** — `rtl/bs_ctrl.sv` (FSM, descriptor fetch + chaining, monitor counters) + `rtl/bs_core.sv` (control + front-end + planner + engine): descriptor → x → y_int bit-exact, 65 / 65 tb_core runs (51 real Qwen3 matrices, 11 descriptor chains), counters = plan, 3 control faults; **AGU next-entry prefetch measured and rejected** (−0.6 … +0.3 % cycles); per-cycle port attribution: 90.1 % beats, 5.2 % in flight, 2.4 % imbalance, 1.8 % tail on real matrices |
| `2026-12-14_run23_astra_port/` | Run 23: **Astra port** — six RTL corner-case fixes from Khalid's Astra review, each with a test that fails on the Run-22 RTL first: Plan RAM 4 128 entries (max plan d_in 4 096), empty plan → zero rows, planner done after the last word is accepted, reduce y_ready (4-entry queue), Plan RAM as one block-RAM read port, descriptor checks + RRESP bus errors in bs_ctrl; `tb_core23.sv`, `tb_planner_hold.sv`, golden corner-case vectors |
| `2026-12-15_run24_pcpi_firmware/` | Run 24: **RTL block 8 + PL control top** — `rtl/bs_pcpi.sv` (custom-0: bs.cfg / run / wait / stat) + `rtl/bs_soc.sv` (PicoRV32 + firmware BRAM + 4-bank scratchpad + mailbox + bs_core); C firmware (`fw/`) runs real Qwen3-0.6B layers 0 / 13 / 27 (4 matrices, a 3-descriptor chain, an invalid descriptor, recovery) bit-exact under the Run-12 BFM; control 103 cycles per matrix (0.38 % of the engine) [sim]; PCPI faults 1–3 caught; synthetic layer in CI |
| `2026-12-15_run25_formal_aqed/` | Run 25: **A-QED-style bounded formal checks** (SymbiYosys + ABC bmc3) of `bs_planner` (two-copy FC, RB, every word / column), `bs_dispatch` (each unit once, in order, complete; window; offsets; RB) and `bs_agu` (≤ 16 beats, no 4 KB crossing, entries read once, unit_end once); no violation in the current RTL [formal, bounded]; both Run-22 bugs found in 4 s / 37 s, 7 / 7 planted faults in 3–6 s |
| `2026-12-16_run26_matrix_tail/` | Run 26: **end-of-matrix imbalance** — `bs_dispatch` ORD 1 (largest unit first once the plan is complete, adopted in `bs_core`): on 36 real matrix runs imbalance 4.35 → 2.05 % of slice-cycles, cycles −2.36 % (o −6.6 %) [sim]; unit-level policy model (Stream-K split ≤ 2 points more, not adopted); formal L1 largest-first property; Yosys +355 LUT [est] |
| `2026-12-16_run27_topk_rtl/` | Run 27: **RTL block 9, LM-head top-K tracker** (`rtl/bs_topk.sv`): 58 / 58 runs bit-exact (set + order) incl. 20 on real Qwen3-0.6B head screens (S2.0 K 512, Gumbel K 128, N3.0 K 128), 7 / 7 planted faults; inserts log2K + 1 cycles, reduce stalls hidden in the tile period, sorted output 5.3 k cycles at K 512 [sim]; Yosys ≈ 2.6 k LUT, 2 RAMB36 [est] |
| `2026-12-17_run28_gumbel_rtl/` | Run 28: **RTL block 10, Gumbel noise unit** (`rtl/bs_gumbel.sv`): lane bit-exact on the Run-14 vectors (Speck, 16 384 real + 4 096 edge rows, every field, 30 % stall); chained with `bs_topk` bit-exact on synthetic + real head screens (T 0.7 / 1.0 / 1.5, bypass), tracker counters = Run 27; 7 / 7 planted faults caught; Yosys ≈ 5.8 k LUT / 4 DSP / 4 RAMB36 [est] |
| `2026-12-17_run29_head_core/` | Run 29: **LM-head pass 1 in `bs_core`** (blocks 9 + 10 integrated: topk_en / log2K / gumbel_en / n_pad = w6[31:16], new `sk_*` result port, registers 12–15): 3 real full 149-tile Qwen3-0.6B head runs bit-exact (S2.0 K 512 × 2 prompts, S2.0 + Gumbel K 128), ≈ 3.17 ms pass 1 per token under the Run-12 BFM [sim]; 16 synthetic runs, 9 rejected descriptors, faults F4/F5/F6/F8 caught; CI +4 / +4. |
| `2026-12-18_run30_soc_head/` | Run 30: **Gumbel CSRs in the bs_soc CPU map + firmware LM-head runs** (0x1100_0000: GSEED_LO / GSEED_HI with key-schedule start, TOK, GSCALE, GSH, GSTAT): C firmware runs greedy, Gumbel (new seed, TOK-only change), N3.0 Gumbel and a pre-seed Gumbel descriptor (rejected) bit-exact; real Qwen3-0.6B S2.0 head from firmware (greedy K 512, Gumbel K 128) bit-exact, 3.17 / 3.16 ms per token [sim]; 7 / 7 planted faults; +203 LUT [est]; CI +1 / +2. |
| `2026-12-21_run31_vu_pass2/` | Run 31: **RTL block 11, LM-head pass 2** (`rtl/bs_refine.sv`): split row-major copy (Q 1 024 B + scale 16 B per row), Q chunk c on HP port c, 64 INT8 MACs, fp32 final scale + Gumbel score + pick; 100 / 100 positive runs bit-exact (33 synthetic, 22 stress, 16 perf, 28 real Qwen3-0.6B head runs), 9 / 9 planted faults; 16.4 cycles per row ideal, 42.4 µs per token at K 512 [sim]; 71 % of the head's fp16 S_i are subnormal [meas]; Yosys ≈ 7.8 k LUT / 71 DSP [est] |
