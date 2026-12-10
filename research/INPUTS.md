# Inputs from Khalid (files, links, decisions)

The daily runs read this file. Khalid (or a chat session with him) adds entries here.

## Decisions from Khalid
- **2026-12-06: scheduled runs now push to the repo.** The research task was re-created from a chat that has `khalod55tat-dev/my-fyp` with push access; the old task is disabled (kept, not deleted, so the Run 6/7 sessions and bundles stay available). Khalid then uploaded the Run 6 and Run 7 bundles; both original commits are merged into main (d101df7), so the repo is complete.
- **2026-12-05: KV260 confirmed.** The lab says Khalid can use a KV260.
  - Board: the **KV260 Vision AI Starter Kit**, a Kria K26 SOM with 4 GB DDR4-2400 ×64 (19.2 GB/s).
  - Tools: Khalid has **the latest Vivado** (exact version still to be confirmed). Target the current Vivado/Vitis release, and use the Kria KV260 board files from the Vivado board store.
  - **The KV260 is now the main board. The A7-Lite is secondary (bring-up).**
  - The architecture is updated to **A3.1** (`claude/fyp2/A3_BitSieve_Architecture_Spec.md`):
    - PS DDR4 via 4 AXI HP ports, PL at 250 MHz;
    - 4 replay slices with dynamic group dispatch;
    - front-end at 4 columns/cycle, overlapped with replay;
    - VU of 64–128 MAC/cycle or more;
    - **no storage cap** for the allocator on the KV260.
  - Estimates: repo `sim/2026-12-05_kv260_platform_estimate/` (Qwen3-0.6B ≈ 42 tok/s dense INT4 → ≈ 58 tok/s BitSieve at B = 2, weight streaming only).
- **2026-12-05: RTL starts about 12 Dec 2026.** Research and simulation continue until then.
- **2026-12-05: how the runs work:**
  - simulation work is done as Claude Code work in the GitHub repo (`sim/`);
  - diagrams follow the reference formats F1–F6 (`STYLE_GUIDE_ZAFRI.md`).

## Notes for the daily runs
- **Architecture:** A3.1 is the canonical version. If a result changes the design, edit the affected A3 section (in the project and in the repo `docs/`) and add a dated line to §12.
- **Repo:** `khalod55tat-dev/my-fyp`; push works from the scheduled runs since 6 Dec. It is the working copy for code, simulation results, diagrams and reports.
  - **Complete as of 6 Dec (d101df7):** Runs 6–7 (original commits from the bundles: PDFs, charts, R6.1/R7.1, S1 v2/S3 v2) and the Day 2 – Run 5 backfill (`model/runs/`, `tools/runs/`, `diagrams/daily/`). Nothing is pending. Run 8 pushed directly (12d6f2b), Run 9 too (ebe6db0), Run 10 too (a4d75b2 + bb0b7bb), Run 11 too (5b885d6 + b9a3c28), Run 12 too (08f9f8f + 434991e), Run 13 too (4fcd450 + 5917e94), Run 14 too (f42309a + d327360), Run 15 too (945443b), Run 16 too (dbc9ba8 + 4155444).
  - **LOG mirror (Run 15):** the repo now has `research/LOG.md`, a copy of the project LOG.md. A run can build the new LOG locally from it (and then `project_write` with `local_path`), instead of re-typing the whole log. Keep both in step. **INPUTS mirror (Run 16):** `research/INPUTS.md` is a copy of this file, for the same reason.
  - **CI (Run 14, extended Runs 15–16):** `.github/workflows/sv-regression.yml` runs `scripts/ci_sv.sh` (Icarus; short Run-8/12/14/15/16 testbench profile, 18 positive + 13 negative checks) on every push that touches `sim/`, `model/golden/`, `rtl/` or the script. New testbenches should be added to `scripts/ci_sv.sh`; the RTL from ~12 Dec goes into the same checks.
- **Golden model (Run 8):** `model/golden/bitsieve_a3.py` is the A3.1 golden model; RTL test vectors are in `sim/2026-12-06_run8_golden_vectors/vectors/` and the Icarus testbenches in `sv/` (Icarus Verilog installs with `apt-get update && apt-get install iverilog`). Later studies (cycle-level model, LM head) should reuse its `plan()`, `units()` and `agu()` for real burst lists.
- **Verification kit (Run 12):** `sim/2026-12-08_run12_verif_kit/`: golden `agu16()`, STREAM (`stream_reads`, `stream_fifo`) and top-K tracker (`topk_key`, `topk_tracker`); new vectors (`vectors/FORMAT_RUN12.md`); clocked testbenches with a reusable randomised AXI read-slave BFM (`sv/axi_rd_bfm.svh`, `tb_engine_axi`, `tb_stream_axi`, `tb_topk`; `sv/run_sv.sh` ≈ 40 min, 138 PASS, 7 planted faults FAIL). The RTL goes into the DUT slot from ~12 Dec. **LM head rule:** the head's screen planes use one super-scale, so the tracker ranks y_int directly.
- **Gumbel unit + block refine (Run 14):** `sim/2026-12-09_run14_gumbel_blkagu/`. The noise unit is Speck32/64 in counter mode + a **segmented Gumbel ROM** (2 048 × 17 b) + GSCALE/GSH + sat36 (golden `gumbel_unit_seg`, `vu_gumbel_pick`); the Run-13 flat u16 LUT was not exact enough (exact full-vocabulary TV 0.017 mean / 0.053 worst at T = 1). For any future sampler change, use `tv_full.py` (exact TV over the full vocabulary, one FFT) rather than coupled Monte-Carlo. Block refine: golden `blk_agu` / `blk_refine`, vectors `blk_syn` / `blk_real`. Note: running two `tv_full.py` at once on the 6–7 GB sandbox killed both processes once (fixed with smaller chunks).
- **VU formats (Run 15):** `model/golden/vu_a3.py` is the bit-exact VU (A3 §7.5: fp32 RNE/FTZ, lane-ordered sums, rcp/rsqrt/exp2 ROMs, q8, attention in 256-position blocks with INT8 QK and UINT8 P·s_v). **The K cache needs per-channel K smoothing** (k·(1/c), q·c; factors from `sim/2026-12-10_run15_vu_formats/kcal.py` → `work/run15/kmax.npy`, α = 1): without it the INT8 K cache costs +26 % / +45 % KL. `hwlin.py` there is the reusable Qwen3 forward with the A3 engine + VU (`lin_spec`, `layer_spec`, `hidden_spec`; `exact=True` for an integer-exact engine); `token_case.py` makes token-level vectors, `sv/tb_vu.sv` is the independent fp32 reference (+KSM=1). On N3.0, per-window KL moves ±8 % between variants that differ only by tiny roundings: compare VU options with FP weights.
- **Whole token (Run 16):** `sim/2026-12-10_run16_whole_token/`. `headspec.py` is the bit-exact two-pass head (screen, tracker, pass 2, greedy) and `whole_token.py` the complete decode path (prefill + `decode_layer` + head); `e2e_quality.py` scores any change with **every block at spec** (use it for head / VU / allocator changes from now on: KL 0.225 wiki / 0.199 code at the thesis point). `tb_vu.sv` takes the position as a parameter (`iverilog -Ptb_vu.P=4`) and has a `+HEAD=` mode. The repo keeps layers 0/13/27 of the whole-token vectors; rebuild all 28 with `PROMPT_KEYS=A NGEN=1 OUTJSON=regen.json python3 .../whole_token.py`. Gotcha: `hwlin.py` puts the Run-7 folder (which has its own `study.py`) on sys.path, so import Run-15 `study.py` by file path (see `e2e_quality.py`). Position 0 of a sequence has 5–7× the KL of later positions under every weight format; studies that start at 16 miss it.
- **Cycle-level model (Run 9):** `model/cycle/bitsieve_cycle.py` (one event per 256-B read; use `sim/2026-12-07_run9_cycle_model/common.py` for plans and configs). The LM-head study should report tok/s with it (nominal DRAM config from `calib.json`).
- **LM head (Run 10):** the A3 head is now **two-pass** (N3.0 screen on the engine + top-128 rows at INT8 on the VU from a row-major copy). Captured head inputs and the head-variant code are in `sim/2026-12-07_run10_lm_head/` (`headlib.py`, `head.py`); thesis tok/s at the operating point: 64.8 [sim, engine only]. Follow-ups are in BACKLOG ("Two-pass head follow-ups").
- **Sampling (Run 13):** `sim/2026-12-09_run13_head_sampling/`. The VU only has the K refined logits (the tail is never stored): exact for greedy / top-k ≤ K / min-p (Qwen3's own defaults), not for T = 1 full sampling. **Gumbel mode** (noise added to y_int before the tracker, VU argmax(z/T + g), K = 32) equals the full-INT8-head sample in 4 096 / 4 096 golden-model draws. A7-Lite: **block refine** (pass 2 from 64-row beat blocks of the column planes, no row copy). Reuse `sampling.py` / `gumbel_check.py` for any later sampler question.
- **Full token (Run 11):** `model/cycle/bitsieve_vu.py` (op-level VU + token timeline; per-matrix engine times from `sim/2026-12-08_run11_vu_token/engine.py`). Thesis point **57.9 tok/s at context 512** (N3.0 + two-pass head, engine + VU + attention) vs 38.1 dense INT4 + INT8 head [sim]; quote the context with every tok/s figure (1.57× at 128 → 1.30× at 4096). A3 now has **KV stream mode** (descriptor mode 2 = STREAM: the engine's 4 HP ports feed K/V and pass-2 rows to the VU), a VU command queue, a 64 KB scratchpad and online softmax.
- **Solid figure set S1–S10:**
  - It is in the repo under `diagrams/solid/`, with generators in `tools/solid/`.
  - It has been redrawn in the F1–F6 formats into `diagrams/solid_v2/`, one figure per run (S1 Run 6, S3 Run 7, S7 Run 8, S5 Run 9, S2 Run 10, S4 Run 11, S6 Run 12, S8 Run 13, S9 Run 14, S10 → chart Run 15). **All of S1–S10 are redrawn**; from Run 16 the per-run solid redraw step has nothing left (a run may refresh one with new numbers if useful).
  - **S1 (SoC) and S3 (engine) must show the KV260 version:** PS + 4 HP ports + 4 slices.
- **Cycle-level engine model:** done in Run 9; VU time between matrices done in Run 11. Open follow-ups: HP1/HP2 share a DDRC port (QoS); measured HP latency at bring-up.
- **Bring-up flow (proposed; decide in the cycle-level/bring-up item):**
  - The PS loads the DRAM image from the SD card, either with a bare-metal Vitis app or under Linux, then releases the PicoRV32 through the mailbox.
  - Prefer bare-metal for the first board test (fewer moving parts).
  - Run 9 adds: set the HP-port read issuing capability to 16 and check per-port bandwidth (HP1/HP2 share a DDRC port).
- **Qwen3 allocator runs are uncapped** (KV260). Also report the 5 b/w cap result for the A7-Lite.
- **Quantiser (Run 7):** nested (M1) planes use RTN t; GPTQ breaks the residual nibble.

## Model weights and datasets
**Status: Qwen3-0.6B is available (2026-12-05). SmolLM2 and the full WikiText-2 are still pending** (Runs 6–7 used the first 131 KB of the WikiText-2 raw test split from a public GitHub copy).
- Release page: https://github.com/khalod55tat-dev/my-fyp/releases/tag/Qwen3-0.6B
- Download with `bash scripts/get_qwen3.sh` in the repo, or `curl -L -o <file> https://github.com/khalod55tat-dev/my-fyp/releases/download/Qwen3-0.6B/<file>`.
- model.safetensors:
  - 1 503 300 328 B, sha256 f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b;
  - 311 BF16 tensors;
  - the file stores a separate `lm_head.weight` although the config says the embeddings are tied; check whether it equals `model.embed_tokens.weight`. **Checked in Run 6: it is equal (tied).**
- Shapes:
  - hidden size 1024, 28 layers;
  - attention: q 16 × 128, kv 8 × 128 (GQA), with q_norm / k_norm per head;
  - FFN 3072 (SwiGLU);
  - rope_theta 1e6;
  - vocabulary 151 936.
- Loading:
  - bf16 → fp32 in numpy: `np.frombuffer(buf, np.uint16).astype(np.uint32) << 16`, then `.view(np.float32)`;
  - tokenise with `pip install tokenizers`;
  - fp32 for all layers needs ≈ 2.4 GB of RAM.
- Never put weights in the project or in git.

| What | Release URL |
|---|---|
| Qwen3-0.6B (main model) | https://github.com/khalod55tat-dev/my-fyp/releases/tag/Qwen3-0.6B |
| SmolLM2-135M (bring-up) | (pending) |
| WikiText-2 raw, test split | (pending) |
| Project repo (push works from chat and from the scheduled runs) | https://github.com/khalod55tat-dev/my-fyp (may be renamed `BitSieve`; GitHub redirects) |

## Requests from the daily runs to Khalid
(Add here, and also mention them in the daily message.)
- **2026-12-10 (Run 16): confirm the board-demo target before RTL starts.** The first RTL top-level target is the whole-token case `sim/2026-12-10_run16_whole_token/vectors/tokA_*`: prompt "The capital of France is", decode position 4, all 28 layers + the two-pass head + greedy → token 7407 " located" (bit-exact in the golden model and the independent SV reference). Through the hardware path the 16-token continuation is " located in the city of Paris. The capital of France is located in the city" (FP model: " Paris. The capital of Italy is Rome. …"); the first token is FP's second choice at a 0.04-logit near-tie [meas]. If you want a demo that matches the FP model token for token, use "def fibonacci(n):" (identical for all 16 tokens). For Dr Arnidza: with every block at spec the thesis point has KL 0.225 (wiki) / 0.199 (code) to the FP model, and the two-pass head's greedy token equals a full INT8 head's at every one of 1 980 positions [meas].
- **2026-12-10 (Run 15): confirm the VU number formats and K smoothing before RTL starts** (A3 §7.5, §5, §7.4): fp32 element lanes with round-to-nearest-even and flush-to-zero, no fused multiply-add (Xilinx Floating-Point operators in that mode; please check your Vivado's FP IP offers it), sums in the fixed 16-lane order, three 256-word SFU ROMs (rcp, rsqrt, exp2; ≤ 8·10⁻⁶ rel. error [meas]), attention with INT8 QK and UINT8 P·s_v per 256-position block. **New finding:** the INT8 K cache (one scale per position and head) raised KL by 26 % (wiki) / 45 % (code); **per-channel K smoothing** (k·(1/c), q·c, c calibrated offline, 8 KB per layer) removes it (VU-only KL 0.083 → 0.0015 [meas]). The token-level vector case (real layers 0/13/27) passes bit-exact in an independent SV reference and is in CI.
- **2026-12-09 (Run 14): confirm the Gumbel noise unit before RTL starts** (A3 §6.6, §7.1): Speck32/64 counter-mode PRNG (block {TOK, row}, key GSEED), the **segmented Gumbel ROM** (leading ones of the 32-b output + 6 bits, 2 048 × 17 b; replaces Run 13's flat u16 LUT, which gave exact full-vocabulary TV 0.017 mean / 0.053 worst at T = 1 [meas]; segmented 5.3·10⁻⁵ / 1.6·10⁻⁴), the GSCALE/GSH scale (1 DSP) and the VU pick rule. If the thesis demo only uses greedy or Qwen3's default top-k sampling, the whole Gumbel mode can stay out of RTL v1. (GitHub Actions: nothing needed; the new workflow `sv-regression` passed on d327360.)
- **2026-12-09 (Run 13): confirm the Run-13 LM-head sampling changes before RTL starts** (A3 §6.6, §7.1, §7.4): the sampler works on the **K refined logits only** (exact for greedy and Qwen3's default top-k 20 / top-p 0.95 / T 0.6: TV 0.031 = full INT8 head [meas]); an optional **Gumbel mode** for temperature-only sampling (per-row noise added to y_int before the tracker; w0 gumbel_en[30], CSRs for T/c and the seed; 4 PRNG + LUT units; = INT8-head sample in 4 096 / 4 096 draws [meas]); and **block refine** for the A7-Lite (w0 blk_en[31]; no 157 MB row copy; Qwen3 on the A7-Lite 4.7 → 6.5 tok/s [sim + est]). If the thesis demo only uses greedy or Qwen3's default sampling, the Gumbel mode can stay out of RTL v1. (Run 14: the noise ROM must be segmented; see above.)
- **2026-12-08 (Run 12): confirm the LM-head rule before RTL starts** (A3 §4, §6.6, §8): the head's screen planes are quantised with **one super-scale for the whole matrix**, so the top-K tracker compares the 36-bit reduce output y_int directly (no S_i stream, no FP multiplier). A3.1 ranked y_int with per-row S_i, which is wrong: FP argmax outside the top-128 at 0.8 % of positions, +21 % two-pass KL [meas]. The uniform-S head costs +0.3 % KL [meas]. Fallback if you prefer per-row S: an fp32 key (4 FP multipliers + a 2 KB S_i read per tile). Also confirm the tracker sizing (insert FIFO 8, ≤ 8-cycle heap inserts) and the STREAM contract (read k → slice k mod 4, 2 × 256 B staging per slice, in-order drain, one descriptor per layer's K or V). And, still open from Run 8: **which simulator** (xsim, VCS or Questa); the Run-8/12 testbenches are plain SV-2012 and pass in Icarus 12.
- **2026-12-08 (Run 11): confirm the Run-11 spec changes before RTL starts** (A3 §3, §3.1, §6.4, §7.1, §7.4, §12): **KV stream mode** (the VU reads K/V and the LM-head pass-2 rows through the engine's 4 HP ports; descriptor mode 2 = STREAM, the code M2 freed); scratchpad 32 → 64 KB; a VU command queue; online softmax in 256-position blocks; the optional VU-filled histogram. Without KV stream mode, attention through HPC0 costs 7.5 ms per token at context 512 and the thesis point drops from 57.9 to 43.7 tok/s [sim]. Also: **which context length the thesis quotes tok/s at** (suggestion: 512 as the headline plus the 128–4096 sweep, because the speed-up over dense INT4 + INT8 head falls from 1.57× to 1.30×).
- **2026-12-07 (Run 10): confirm the two-pass LM head before RTL starts** (A3 §5, §6.6, §7.1, §7.4): a top-K tracker on the reduce output (K = 128 default), a ≈ 157 MB row-major INT8 copy of the head in DDR4 (KV260 only), and a VU pass 2 that recomputes the top-K rows. Simulated speed at the thesis point rises from 46.6 to 64.8 tok/s for +2 % KL [sim + meas]. For Dr Arnidza: N3.0 + two-pass head 64.8 tok/s vs dense INT4 40.9 (INT8 head) / 51.1 (INT4 head), at half the KL. (Run 11: with the VU and attention included, 57.9 vs 38.1 / 46.8 tok/s at context 512.)
- **2026-12-07 (Run 9): confirm the Run-9 spec changes before RTL starts** (A3 §12): one 256-B read per chunk with **16 outstanding reads per HP port** (4 reach only 66 % of the ideal at 300 ns latency [sim]); look-ahead unit claim; tile-end reduce at 4 rows/cycle; pass 2 at 4 columns/cycle. Also note for Dr Arnidza: the per-token speed-up at 3 b/w is 1.14× with an INT8 LM head (1.26× on the layers) [sim]; the LM head (46 % of the token) is the next study. (Run 10: the two-pass head raises this to 1.58× over dense INT4 + INT8 head.) (Run 12: the clocked testbench independently shows O = 4 halves port utilisation.)
- **2026-12-06 (Run 8): confirm the Run-8 spec changes before RTL starts** (A3 §12): partial y / reduce widened to 36 b (the 32-b reduce can overflow in the worst case); no per-tile slice barrier (two partial-y buffers per slice; 90.8 → 97.1 % slice efficiency [sim]); exact budgets in descriptor w7; M2 {4,2,skip} dropped from RTL v1. Also: which simulator you will use (Vivado xsim, VCS or Questa); the Run-8 testbenches are plain SV-2012 and run on Icarus.
- **2026-12-06 (Run 7): confirm the quantiser framing.** The thesis uses RTN nested planes (the residual nibble needs RTN t); the comparison with GPTQ dense INT4 is still favourable (held-out KL 0.255 vs 0.291 at 3 vs 4 b/w; code 0.239 vs 0.656).
- **2026-12-05 (Run 6): full WikiText-2 raw test split** as a release asset (only the first 131 KB was reachable from a public copy). Also SmolLM2-135M when convenient. Run 7 adds: needed to confirm the small 3.5 b/w per-layer gain.
- **2026-12-05 (Run 6): confirm the new operating point.** On Qwen3-0.6B, 2 b/w is not quality-feasible (PPL 143 vs 48.5 for INT4); the thesis point becomes ≈ 3 b/w nested (KL half of INT4, ≈ 16 % faster than dense INT4 [est]). Please confirm this framing before meeting Dr Arnidza (Week-1 digest, open question 3). Run 7 confirms uniform N3.0 as the 3.0 b/w plan. Run 9 refines the speed: 14 % faster per token with an INT8 LM head [sim]. Run 10: 64.8 vs 40.9 tok/s with the two-pass head [sim]. Run 11: 57.9 vs 38.1 tok/s for the full token at context 512 [sim].
- **2026-12-05 (Run 5): WikiText-2.** Needed for a real domain-shift check of the allocator.
- **2026-12-05 (Run 4): GRINQH and the C1 wording.** Please read the abstract (https://arxiv.org/abs/2606.23419) and confirm or adjust the narrowed C1 claim before meeting Dr Arnidza. Run 7 adds StrataFlux (https://arxiv.org/abs/2611.08363) as further prior art for C1 + C2.
- **2026-12-05 (A3.1): still open for the KV260.**
  - The exact Vivado version: Help → About, or `vivado -version`.
  - Whether the kit came with an SD card.
- **Closed:**
  - scheduled-run push access (fixed 6 Dec: task re-created with the repo; Run 8 pushed directly);
  - Run 6/7 bundles (uploaded and merged 6 Dec);
  - weights (Qwen3 provided 5 Dec);
  - KV260 access (confirmed 5 Dec; KV260 Vision AI kit);
  - GitHub access (linked 5 Dec);
  - A7-Lite MIG settings: now low priority, because the A7-Lite is secondary.
