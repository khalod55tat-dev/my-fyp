STATUS: ACTIVE — daily research runs until Khalid says execution has started (then replace this line with: STATUS: EXECUTION STARTED)

## Run 53 · 2027-01-02 · PM · Steered or dense reads when several words share one (A5-20)

**Model** (measured: Qwen3-0.6B, numpy, 9-bit x, all 112 layer matrices, every format tuned with one method and text, first word exact, LM head, norms and softmax in float; 24 frozen windows of Run 52, 11 880 predictions, and the 16 real answers with guess passes, 3 598 words; simulated: Run-39 engine model + Run-11 token model, Verilator bench of `rtl/sf`)
- Decision (unattended): A5-20, top item. Rule before the test: below 5 % use steering only for K = 1 and 2. Result: 3 % (prompt) and 1 % (four users) at K = 4, but 14 % for one user with guesses, so both modes stay. Saturday PM: Week 5 digest. `add_repo` not available; the repo was cloned and the push works. INPUTS: no one-time job. Heavy compute about 2.5 h instead of 75 min.

**Key numbers**
- KL [meas]: INT4 15 levels 0.097, dense 4 bits with 16 levels 0.092, dense 3 bits 0.309; steered K = 4 at 3.0 / 3.4 / 3.7 / 4.0 b/w 0.238 / 0.139 / 0.092 / 0.066, K = 2 at 3.0 / 3.4 0.159 / 0.097, four texts at 3.4 0.153.
- Equal quality with dense 4 bits: 3.0 / 3.4 / 3.7 b/w at K = 1 / 2 / 4. Real answers: budgets of Run 50 + 0.3 b/w, KL 0.060 against 0.062, ratio 0.97 (0.90 to 1.06).
- **Speed at equal quality, steered against dense [sim]:** one channel +18 % (one word per pass), **+14 % (one user with guesses, 120 against 106 tok/s)**, +7 % (K = 2), +3 % (prompt), +1 % (four users); 8 units -3 / -2 / -6 / -6 / -5 %.
- Ladder steps 0, 2, 6, 10 for K > 1: KL x0.91 (0.88 to 0.94), lower in 20 of 24 windows.
- RTL [sim]: 129 / 129 runs bit-exact, 14 / 14 faults, 36 / 36 runs on six real matrices with today's codes, head bench 48 / 48, lint 0. Dense mode +50 LUT, front-end K = 4 1 478 → 1 500 LUT [est].

**Findings**
1. Sharing a read helps a tuned INT4 as much; the column choice adds 14 to 18 % for one user on one channel and little for prompts and several users.
2. With 8 units a column plane is half a burst and the choice waits for all of x: 5 % fewer bytes, 12 % more engine time.
3. Single matrices gave the wrong sign for dense 3-bit codes (30 % less error in qkv and gate/up, 30 % more KL).
4. Dropped: dense 3 bits, its mix with steering (KL 0.173 against 0.090 on real answers), dense 4 bits mixed with steering, INT4 with optional finer planes, fixed bits per column. The RTL for 3 bits was built before the whole-model result and removed again.

**Limits:** one small model, 512-word windows, 16 answers from 8 prompts; two weight files for best quality in both modes; budget for four users moved along the curve [est]; K = 1 from Run 52; sloped prompt budgets not repeated.

**Design:** A5 §2 to §8. `bsf_engine`: inputs `dense` and `st2`, new `bsf_fixplan`.

**New papers:** activation and KV sparsity (2609.33889), Mixture-of-Quants (2612.23031), CMPQ (2410.13056), SharQ (2606.26587), DepthQuant (2612.36908), Platinum (2511.21910). Not opened (fetch limit): 2612.43237.

**Next main item:** A5-10, steering that pays with 8 units. New: A5-23, A5-24, A5-25.

**Repo:** pushed, commit 5796900 (https://github.com/khalod55tat-dev/my-fyp/commit/579690017c7ef9e1dd39501d5d7e356ec9acc393).

**Files:** `sim/2027-01-02_run53_shared_int4/`, `diagrams/daily/R53_1_Steered_Or_Dense_F6.*`, `tools/runs/r53_fig1.py`, `research/reports/2027-01-02_Run53_PM_report.md`, `reports/BitSieve_Run53_2027-01-02_PM.pdf`, `research/reports/BitSieve_Week5_Digest.md`, `reports/BitSieve_Week5_Digest.pdf`; bench of 29 Dec extended; A5, BACKLOG, INPUTS, README.

## Run 52 · 2027-01-02 · AM · DEF-1: quality of the board formats, and a fair INT4

**Model** (measured: Qwen3-0.6B, numpy, number formats of R4C / R4M with K = 1, all 112 layer matrices, LM head, norms and softmax in float; 24 fresh windows, 11 880 predictions, 90 % range from resampling windows; simulated: Verilator bench of `kv260_r4`, mode 7, latency 30, 4 matrix types x 5 layers x 3 tokens)
- Decision (unattended): DEF-1, top item; a tuned INT4 (A5-12) was added because the claim depends on it. Rule before the test: drop "faster and better" if a tuned INT4 matches. It does: claim narrowed. Saturday AM: digest is for the PM run. `add_repo` not available; the repo was cloned and the push works. INPUTS: no one-time job. Heavy compute about 2 h instead of 75 min.

**Key numbers**
- Plain codes [meas]: INT4 KL 0.372, 2.7 b/w 0.169, 3.3 b/w 0.087; 2.7 / INT4 0.45 (0.44 to 0.47), lower in 24 of 24 windows. Perplexity 16.66 / 13.66 / 13.05, full precision 12.34. 9-bit x alone 0.007.
- Tuned codes, first word exact [meas]: INT4 0.101, 2.7 0.131, **3.0 0.095**, 3.3 0.070; ratios 1.30 (1.24 to 1.36), 0.94 (0.89 to 1.00), 0.69 (0.66 to 0.72). Tuned INT4 without the exact first word 0.123.
- Speed of a whole layer against INT4 [sim]: 2.7 1.30x, 3.0 1.19x (RTL copy with another budget constant), 3.3 1.10x. Tuned and plain codes: same cycles and bytes in 180 / 180 cases. 900 + 900 + 300 runs bit-exact.
- Word 0, qkv output error [meas]: INT4 tuned without the first words 0.137 (later words 0.004), with them 0.020; 2.7 b/w 0.004.

**Findings**
1. Plain INT4 is a weak baseline; tuning and an exact first word take its KL down by 73 %.
2. At equal quality steering at K = 1 is worth 1.19x against a tuned INT4, not 1.30x.
3. The ladder protects the first word by itself, because it reads huge inputs at 8 bits.
4. Calibration without the first words (Run 47) spoils a 4-bit format; the dense 4-bit result of Run 47 is not valid.
5. Dropped: skipping the smallest 10 % of the inputs of INT4 (KL equal, only 2 % fewer bits).

**Limits:** one small model, 512-word windows, teacher forcing; codes made here, not Khalid's files; the K = 4 consequence compares two separate runs.

**Design:** A5 §3, §4, §7 (dated note). No RTL change.

**New papers:** IntactKV (2403.01241), Qift (2606.02823), Kameleo (2611.25971); re-read GRINQH (2606.23419), Qwen3 quantisation (2505.02214), MatGPTQ (2602.03537). Not opened (fetch limit): 2612.48589.

**Next main item:** A5-20, steering against a tuned INT4 at K = 2 and 4. New: A5-20, A5-21, A5-22.

**Repo:** pushed, commit 1ebfff9 (https://github.com/khalod55tat-dev/my-fyp/commit/1ebfff9e6732426ad94d584f3a6e6453a309865d).

**Files:** `sim/2027-01-02_run52_board_quality/`, `diagrams/daily/R52_1_board_quality.png`, `research/reports/2027-01-02_Run52_AM_report.md`, `reports/BitSieve_Run52_2027-01-02_AM.pdf`; README, A5, BACKLOG, INPUTS, `kv260_r4/README.md`.

## Run 51 · 2027-01-01 · PM · Prompt passes: bits over depth, late layers only store K and V (A5)

**Model** (measured: Qwen3-0.6B, numpy, hardware formats, read-aware codes; prompt quantised, answer in full precision or in the guess passes of Run 50; 8 prompts with 16 answers + 8 windows, 5 further windows kept aside; LM head, norms and attention in float; simulated: Run-39 engine model + Run-11 token model, Verilator bench of `rtl/sf`)
- Decision (unattended): A5-16, top item. Rule before the test: drop if the KL of the answer rises by more than 3 %. The item as written failed; another form was adopted. Friday: no digest. `add_repo` not available; the repo was cloned and the push works. INPUTS: no one-time job. Heavy compute about 2.5 h instead of 75 min.

**Key numbers**
- KL caused by the prompt [meas, 4 622 words]: 3.4 b/w 0.0305, 3.0 0.0488, 2.6 0.0736; at 2.6 on average 3.4 → 1.8 over depth 0.0470, 1.8 → 3.4 0.1473.
- **Adopted: 4.6 → 2.2 b/w, K and V only from layer 21 with a fitted map**: ratio 0.88 (0.80 to 0.97) on the 16 texts, 0.97 (0.86 to 1.11) on 5 fresh ones; whole engine 0.0854 → 0.0794 per word, ratio 0.93 (0.85 to 1.01), today's engine 0.0897.
- Prompt speed [sim]: one channel 261 → **309**, 8 units 1 084 → **1 307 tok/s**; 512 tokens 1.96 → 1.66 s.
- First answer word, 24 chat prompts [meas]: its pass at 2.6 → 4.6 b/w: 0.51 → 0.32 (old prompt pass), 0.67 → 0.41 (new); +6.6 ms per prompt [sim].
- RTL unchanged [sim]: 22 / 22 runs bit-exact (K and V tiles only, 2.0 to 4.8 b/w, a fill map); model within 3 %.

**Findings**
1. Same bytes, three times less error when the bits are in the early layers.
2. Settings chosen on the 16 texts (4.8 → 1.6 with map, 4.6 → 1.4 without) were 14 and 26 % worse on fresh texts; the gentler slope held.
3. The first answer word has about six times the average KL in every version.
4. Dropped: lower uniform budget, K and V only from layer 18, state copied without a map, last 16 prompt tokens in full.

**Limits:** prompts of 30 to 690 tokens; long prompts and fact lookup not tested; a small loss on the first word is possible (1.3, range 0.9 to 1.8); the slope was picked on the 5 fresh windows and then checked on the other 16 texts.

**Design:** A5 §3 to §8. No RTL change.

**New papers:** RidgeFill (2611.09709), SwiftKV (2410.03960), SEED (2611.06084), PMPD (2410.13461), NestMSQ (2611.39201, prefill part). Not opened (fetch limit): 2612.50393.

**Next main item:** DEF-1, software quality of the board formats on at least 4 096 held-out predictions (Khalid's defence plan, pushed during this run); then A5-18, bits over depth for the words of the answer, and A5-19, long prompts.

**Repo:** pushed, commit d5aeac4 (https://github.com/khalod55tat-dev/my-fyp/commit/d5aeac41429118221f772de71918ce28c48c5a38).

**Files:** `sim/2027-01-01_run51_prompt_budget/`, `diagrams/daily/R51_1_Prompt_Pass_F3.*`, `tools/runs/r51_fig1.py`, `research/reports/2027-01-01_Run51_PM_report.md`, `reports/BitSieve_Run51_2027-01-01_PM.pdf`; A5, BACKLOG, INPUTS, README.

## Run 50 · 2027-01-01 · AM · Guessed words count less in the shared read; budget for guess passes (A5)

**Model** (measured: Qwen3-0.6B, numpy, hardware formats, read-aware codes; exact replay of the 16 real answers of gen.json cut into text-lookup passes, wrong guesses included, KL on the 3 582 used tokens; head, norms and attention in float; simulated: Run-39 engine model + Run-11 token model, Verilator bench of `rtl/sf`)
- Decision (unattended): new item A5-15 before A5-2b, because the head is only about 8 % of a pass after Run 49 and the layers are the rest. Rule before the test: drop below +3 % at equal quality. Friday: no digest. `add_repo` not available; the repo was cloned and the push works. INPUTS: no one-time job.

**Key numbers**
- Guesses used after a one-word match (half of the guess passes) [meas]: 29 / 19 / 14 %; after 9 or more words 91 / 84 / 80 %.
- KL per token [meas]: today's engine 0.0785, A5 one token per pass 0.0756; guess passes 3.4 b/w 0.0646, 3.0 b/w 0.0824, **3.0 b/w with guesses at half weight 0.0769**. Paired: shift against none 0.933 ± 0.034 (97 % of resamples), against today 0.980 ± 0.059.
- One user with lookup [sim]: 120 → **128 tok/s** (plain sum at the same KL, 3.11 b/w: 126); 8 units 555 → 566. Layer weights 94 → 86 MB per token.
- RTL [sim]: 97 / 97 runs bit-exact, 13 / 13 faults; head bench 48 / 48 runs, 10 / 10 faults; lint 0. Front-end K = 4 1 252 → 1 478 LUT, 8 levels, no extra cycle [est].

**Findings**
1. Most of the gain (4.5 of 6.2 %) is a corrected budget: 3.4 b/w was tuned on text where all four tokens count.
2. The shift alone gives 1.7 %, below the 3 % rule; kept because it costs 226 LUT and no cycles.
3. KL per token is about 0.14 without a match and 0.02 to 0.03 after a long one, but a saved bit costs about the same in every class.
4. Dropped: largest + half of the rest as score (2 % less matrix error, KL 0.985 ± 0.039; built in RTL, removed), budgets per match length, choice by the certain token only.

**Limits:** one small model, 16 answers; 1 % of the tokens hold 22 % of the KL; the 8-unit passes (two matching words) not measured separately.

**Design:** A5 §2 to §6, §8. `bsf_frontend`, `bsf_engine`: input x_sh (2 bits per token).

**New papers:** sparse verification (2512.21911), CORE-DRAFT (2612.06332), QSpec (2410.11305), greedy decoding across precisions (2609.26621).

**Next main item:** A5-16, fewer bits while reading the prompt; then A5-2b. New: A5-16, A5-17.

**Repo:** pushed, commit 2dc278a (https://github.com/khalod55tat-dev/my-fyp/commit/2dc278aee6ae8e60f54cffc29866b7d2ebd09e7d).

**Files:** `sim/2027-01-01_run50_guess_weights/`, `diagrams/daily/R50_1_Guess_Weights_F1.*`, `tools/runs/r50_fig1.py`, `research/reports/2027-01-01_Run50_AM_report.md`, `reports/BitSieve_Run50_2027-01-01_AM.pdf`; bench of 29 Dec extended; A5, BACKLOG, INPUTS, README.

## Run 49 · 2026-12-31 · AM · Hints from the text remove the missed words of the word-cluster LM head (A5)

**Model** (measured: Qwen3-0.6B, numpy, hardware formats, 13 held-out windows with inputs from the quantised engine (A5 codes, K = 4, 3.5 b/w), 6 396 positions; 16 real answers of gen.json, 3 598 positions, and 40 new windows, 19 680 positions, with full-precision hidden states; calibration 52 windows of Run 48 + 64 new ones (code, notes); simulated: Run-39 engine model + Run-11 token model, Verilator bench of `rtl/sf/bsf_head.sv`)
- Decision (unattended): A5-13, top item. Rule before the test: drop if the KL stays above 0.205. Result 0.2054 / 0.2030 / 0.1958 at K = 1 / 2 / 4: adopted for one user (K = 1 a hair above, kept for the speed at equal KL). Thursday: no digest. `add_repo` not available; the repo was cloned and the push works.

**Key numbers**
- Hardware formats, 13 windows [meas], K = 1 / 2 / 4: tiles 89 / 144 / 207 → 99 / 118 / 165; top word changed 11 / 9 / 7 → 3 / 2 / 2 of 6 396; KL 0.221 / 0.220 / 0.212 → 0.205 / 0.203 / 0.196 (all rows 0.192 / 0.193 / 0.192).
- Real answers [meas]: changed words K = 1 17 → 1 of 3 598, K = 4 5 → 1 of 3 588; tiles 47 → 56 and 133 → 90.
- End-of-answer word, one token per pass [meas, float probes]: Run-48 head missed 34 of 35, with marks 0 of 35.
- One user with lookup at equal KL [sim, est]: 116 → 120 tok/s (all rows 111), 8 units 545 → 554 (527). Head K = 4 1.67 → 1.36 ms, 23 → 19 MB.
- RTL [sim]: 60 / 60 runs bit-exact (48 synthetic, 6 real heads x 2 memories), 10 / 10 faults, lint 0. Tile choice K = 4 4 276 → 4 462 LUT [est].

**Findings**
1. Missed words are mostly predictable from the text: word endings after their first half, words already used, code symbols, the end-of-answer word.
2. A table with the 8 tiles that often follow a word (16 bytes, one beat) removes most of what the words of the text leave.
3. More varied calibration text helps, but alone it does not find the end-of-answer word.
4. Dropped: two probe rows per tile, chats in the probe fit, marks from earlier likely words, 2 or 3 lookup continuations in one pass (1.81 to 1.87 against 1.89 tokens per pass).

**Limits:** texts up to about 950 tokens; follow table only for the 5 716 test words; limits chosen on the test texts; the 40 new windows are of the same kinds as the new calibration text.

**Design:** A5 §3 to §8. `bsf_tilesel`, `bsf_head`: ports f_clr, f_we, f_next, f_tile, f_bon, f_busy. Test windows frozen (`ev13_ids.json`).

**New papers:** NanoSpec (2605.26444), DynaSpec (2510.13847), Optimistic query routing (2405.12207), Duet (2612.35933).

**Next main item:** A5-2b, rest of the token on the shared-fetch engine; new: A5-14 (long texts).

**Repo:** pushed, commit 0bc98f1 (https://github.com/khalod55tat-dev/my-fyp/commit/0bc98f1d3770c2d9bc987252dc5ac4d9596da10b).

**Files:** `sim/2026-12-31_run49_head_misses/`, `diagrams/daily/R49_1_Text_Hints_Head_F1.*`, `tools/runs/r49_fig1.py`, `research/reports/2026-12-31_Run49_AM_report.md`, `reports/BitSieve_Run49_2026-12-31_AM.pdf`; bench of Run 48 extended; A5, BACKLOG, INPUTS, README.

## Run 48 · 2026-12-30 · AM · LM head by word clusters: fewer rows read, draft option (A5)

**Model** (measured: Qwen3-0.6B, numpy, hardware formats; head inputs from the quantised engine (A5 codes, K = 4, 3.5 b/w); 13 held-out windows, 3 224 positions; calibration 40 wiki + 12 code windows; simulated: Run-39 engine model + Run-11 token model, Verilator bench of `rtl/sf/bsf_head.sv`)
- Decision (unattended): A5-2 split. The LM head is the part of the whole token with a speed gain, so it came first (A5-2a); trackers, re-read, descriptor and controller are A5-2b. `add_repo` was not available in the session; the repo was already cloned and the push works. Wednesday: no digest.
- Rule before the test: drop below +5 % on one channel at equal quality, or above 1 % changed words. Result +7.9 % by words, +4.6 % at equal KL [est]: kept as a draft option, not the default.

**Key numbers**
- Right tile missing after 64 of 594 tiles [meas, 1 token, 2 145 positions]: clusters by direction + mean 8.1 %, by expected logit difference + mean 1.0 %, + fitted probe 0.23 %.
- Whole head [meas]: tiles read 90 / 146 / 210 (K = 1 / 2 / 4); top word changed 0.19 / 0.16 / 0.09 %; KL to the FP model 0.231 / 0.223 / 0.217 against 0.199; sampler distance 0.021 / 0.020 / 0.020 against 0.019. Four texts: 309 tiles, 0.14 %, KL 0.223 against 0.200.
- Head time, one channel [sim]: 2.13 / 2.52 / 2.91 → 0.81 / 1.23 / 1.69 ms; bytes 31 / 37 / 44 → 10 / 16 / 23 MB.
- One user with lookup [sim]: N = 1 110.9 → 119.6 (equal KL 116.0), N = 8 527 → 556 (543). One token per pass 68.8 → 75.8 (72.0). Four users 165 → 168 (164).
- RTL [sim]: 44 / 44 runs bit-exact (6 real heads x 2 memories), 6 / 6 faults; list complete 410 to 470 cycles after job 2 starts (first version with bs_topk 4 400); real K = 4 pass 351 k to 368 k cycles; model / RTL 1.17 to 1.24.
- Yosys [est]: tile choice K = 4 12 201 → 4 276 LUT, 3 009 FF, 17 BRAM18, 16 DSP; dispatcher 496 → 654 LUT + 1 DSP with the list.

**Findings**
1. Clusters must follow the logits the model really produces, not the direction of the word vectors; a fitted probe then beats the tile mean by a factor of 4.
2. The remaining KL comes from rare misses, mostly in code and notes windows.
3. Four different texts need half of all tiles: no gain.
4. Dropped: probes trained with a softmax loss (no gain at equal tiles), tiles of 128 rows (fewer misses per row, 25 % more cycles).

**Design:** A5 §3 to §8. New `rtl/sf/bsf_tilesel.sv`, `rtl/sf/bsf_head.sv`; `bs_dispatch` / `bs_replay` / `bsf_engine` parameter TL (tile list, default 0 = as before). CI: shared-fetch job runs the new bench.

**New papers:** FlashHead (2603.14591), vector index head (2608.27460), CSV-Decode (2511.21702), learned cluster routing (2404.11731), HiDRA (ICLR 2026 workshop), Weights That Stay (2611.00506).

**Next main item:** A5-13, fewer misses in the word-cluster head; then A5-2b.

**Repo:** pushed, commit ac93063 (https://github.com/khalod55tat-dev/my-fyp/commit/ac93063f111f21c8cf2fa9e27aee060d78ad1bf2).

**Files:** `sim/2026-12-30_run48_cluster_head/`, `diagrams/daily/R48_1_Word_Cluster_Head_F1.*`, `tools/runs/r48_fig1.py`, `research/reports/2026-12-30_Run48_AM_report.md`, `reports/BitSieve_Run48_2026-12-30_AM.pdf`; A5, BACKLOG, INPUTS, README.

## Run 47 · 2026-12-29 · PM · Hot-column order dropped, read-aware weight codes adopted (A5)

**Model** (measured: Qwen3-0.6B, numpy, hardware formats, KL to full precision on 13 held-out 512-token windows, 8 of them new; calibration 40 wiki + 12 code windows; simulated: `speed.py` of the A5 study, Verilator bench of `rtl/sf` K = 4)
- Decision (unattended): A5-1 first; it failed its 2 % rule in the model, so the run went on to the stored codes. Push check OK. INPUTS one-time job done (LOG and BACKLOG copied to the project). Tuesday: no digest.

**Key numbers**
- Column order [sim]: +0.2 / +0.1 % tok/s (N = 1, K = 1 / 4), +0.5 / +0.4 % (N = 8); one order per matrix ≤ 0.7 %; bound with a perfect order per read 5.7 / 2.5 / 15.1 / 5.3 %. Calibration mean explains 22 to 37 % of the variance of planes per column [meas]. KL 0.191 / 0.186 / 0.180 against 0.178 / 0.188 / 0.155 unsorted.
- Groups by weight size: `down` output error -13 %, but KL worse (0.194 / 0.211 / 0.177) and 2.5 % slower: dropped.
- **Read-aware scales + codes, K = 4, 3.5 b/w [meas]: mean KL 0.180 → 0.156, ratio 0.868 ± 0.033, better in 12 of 13 windows**; scales only 0.897 ± 0.024 (11 of 13); at 3.4 b/w 0.956 ± 0.031 (wiki 0.94, code 0.90, notes 1.06).
- K = 1 at 2.6 b/w = 0.987 of 2.7; K = 2 at 3.1 = 0.896 of 3.2 (5 windows); four users 3.5 against 3.6 b/w: 0.166 / 0.152 / 0.155 against 0.184 / 0.163 / 0.163.
- Ablation, 12 matrices [meas]: error passed on by read mix -13 %, plain average of 2 / 4 / 6 / 8 b +66 %, 8 b only -4 %, 4 b only +38 % output error against scales only.
- Speed at equal KL [sim], ctx 512: N = 1 prompt 255 → 260, four users 163 → 165, one user 109 → 111 tok/s; N = 8 1 071 → 1 083, 797 → 804, 520 → 527. K = 3 budget interpolated.
- RTL [sim]: 6 real matrices × old / new codes × 2 memories = 24 / 24 bit-exact; 3.4 b/w takes 0.2 to 5.2 % fewer cycles.

**Findings**
1. Which columns are hot depends on the token, so a fixed layout cannot make long bursts.
2. A nested code must be rounded for its real reads; averaging the precisions equally makes it worse.
3. The error of single matrices (-22 %) overstates the KL gain (-13 %).
4. Our ±1 code at a flat 4 b/w gives KL 0.67 (plain INT4 0.50): not a fair INT4 baseline. A tuned INT4 is open (A5-12).

**Design:** A5 §3, §4, §5, §7, §8. No RTL change.

**New papers:** MatGPTQ (2602.03537), NestMSQ (2611.39201), Any-Rate (2611.34402), PermuQuant (2605.09503), Ripple (2410.19274), VLM in a Flash (2511.18692).

**Next main item:** A5-2, whole token on the shared-fetch engine (token model first). New: A5-10, A5-11, A5-12.

**Repo:** pushed, commit fa9e481 (https://github.com/khalod55tat-dev/my-fyp/commit/fa9e481255a44215f04c3be43b375ebd02a68fcf).

**Files:** `sim/2026-12-29_run47_column_order/`, `diagrams/daily/R47_1_Read_Aware_Codes_F4.*`, `tools/runs/r47_fig1.py`, `research/reports/2026-12-29_Run47_PM_report.md`, `reports/BitSieve_Run47_2026-12-29_PM.pdf`; A5, BACKLOG, INPUTS, README.

## Chat session · 2026-12-29 · A5 shared fetch (architecture step 1)

**Asked by Khalid:** architecture before RTL detail; research, software model, RTL, RTL optimisation; more speed inside the near-memory scope.

**Key numbers**
- Token time [sim]: weight reads 87 % at N = 1, 78 % at N = 8.
- Dropped [meas]: rotated residual basis (90 % of qkv energy in 183 instead of 753 columns, but INT4 worse there, net error -6 to -15 % on qkv, about 0 on gate/up); mean shift (35 to 70 % of input energy, no KL gain with the ladder); low-budget self-drafts (KL doubles per half bit).
- Ladder {2, 4, 6, 8, skip} with one cut and a ±1-digit prefix code: K = 1 equal quality at 2.6 to 2.7 b/w instead of 3.0 [meas].
- **K tokens per fetch [meas]:** 3.2 (K 2), 3.5 (K 4), 3.7 b/w (K 8) at KL 0.178 to 0.190 on wiki, today 0.206; the {8, 4, skip} rule with K = 4 gives 0.360.
- Speed [sim], ctx 512: N = 1 prompt 75 → 255 tok/s, four users (3.6 b/w: different texts share less) 62 → 163, one user with text lookup 62 → 109 (16 outputs, 1.89 tokens per pass). N = 8: 362 → 520 for one user.
- RTL [sim]: `rtl/sf/` 71 / 71 runs bit-exact, 12 / 12 faults; model / RTL cycles 1.00 to 1.06 on large matrices, 1.12 to 1.28 on scattered ones.
- Yosys [est]: lanes per slice 6 882 (today) → 2 924 / 5 514 / 10 695 LUT for K = 1 / 2 / 4; front-end 2 623 → 1 252.

**Findings**
1. One token's bytes are near their floor; reuse of the read is the lever that is left.
2. Sharing works only with graded precision. Skip-or-read fails because the union of columns grows.
3. The earlier rejection of a 2-bit tier (Day 1 to Run 6) was a property of its {0, ±5.5} decode, not of 2 bits.

**Design:** new `docs/A5_Shared_Fetch_Draft.md`; A3 unchanged. `SF` parameter in `bs_replay`, `bs_dispatch`, `bs_agu`, `bs_router` (default 0 = as before).

**Next main item:** A5-1 hot-column order (BACKLOG).

## Run 46 · 2026-12-29 · AM · fp16 Y writer at the reduce output (RTL block 13, A4 §7 item 2)

**Model** (measured: real Qwen3-0.6B weights, every linear layer on the hardware path (q8 → N3.0 tiers → exact integer GEMV → final scale) in the numpy model, Run-19 'en' + 'code' prompts, all 132 positions incl. position 0; passes fp32 z / fp16 / fp32 with a random 1-ulp flip; simulated: Icarus Verilog 12, `bs_core` in the new `tb_core46` (copy of tb_core41, +Y16, +SBR) with the Run-12 randomised AXI BFM (nominal / harsh / ideal), 20 synthetic cases + 8 real (Qwen3-0.6B weights × activations of an FP forward pass, q8 at the matrix input); y_int path vs the Run-45 RTL (git worktree b948d57); board-shell Verilator `run.sh quick`; estimated: Yosys 0.33, not Vivado; no board)
- Decision (unattended): main item = fp16 Y writer (Run-45 next item; the near-memory item that changes what a unit sends); the two Run-45 formal hardening items stay queued, HP latency needs the board. Push check OK, no catch-up needed (Run 45 complete at e939e02 / b948d57). Tuesday: no digest (Week 5 digest Sat 2 Jan PM). Descriptor bit w0[7] (unused); s_x = scratchpad word after x; S_i from a new SS region after SC (no new descriptor word); fp16 overflow saturates to ±65 504.

**Key numbers**
- RTL [sim]: **40 / 40 tb_core46 runs bit-exact** (20 synthetic chains incl. saturation / fp16-subnormal / flush / subnormal-S_i edges, 8 with scratchpad ready 70 / 30 %, 4 harsh, **8 / 8 real** incl. L0 qkv h 128 = 32 tiles, L13 gate;up 6 144 rows, L2 down at position 0); FAULT_YW 1–6 caught 12 / 12 runs; y_int path: 16 / 16 Run-41 chains cycle-identical to the Run-45 RTL; CI part 2 24 / 6, 0 unexpected; board shell quick PASS (exact budget); lint 0.
- Cost [sim]: **+11 cycles per descriptor** on an ideal BFM in all 11 cases (s_x read + 9-cycle pipeline; SS load = 0.17–0.51 % of the engine's bytes, hidden behind the front-end); 0.04–0.41 %.
- Real outputs [meas]: 45.4 M rows of 112 matrices: **max |z| 5 803** (layer-2 down, position 0; layer-27 down 4 897) = 11× below 65 504, **0 saturated**, 4 250 fp16-subnormal, 2 flushed, rel. error ≤ 2⁻¹¹, |y_int| ≤ 29 b. KL fp32 → fp16 0.105 / 0.118 (en / code) vs 1-ulp control 0.113 / 0.075; KL to FP 0.202 → 0.204, 0.213 → 0.210.
- Link [arith]: Qwen3-0.6B unit → host 2.75 MB (y_int words) → 0.69 MB (fp16) per token. fp32 → fp16 reference = numpy on 3.1 M values [meas].
- Yosys [est]: bs_ywr ≈ 4 168 LUT, 2 078 FF, 19 DSP48E2, 8 RAMB36 (first version: SS banks in 134 k FF, rewritten), 21 LUT levels (multipliers as LUTs); bs_ctrl 1 345 → 1 399 LUT, 20 levels.

**Findings**
1. A unit can return finished fp16 rows: the §7.5 final scale + fp16 conversion fits a 9-cycle pipeline at the reduce rate and costs 11 cycles per matrix.
2. fp16 has 11× headroom on Qwen3-0.6B even at the massive-activation row; saturation (not inf) is kept as protection for larger models (Gemma-3 overflows fp16, Owen et al. 2025).
3. The quantised model's KL moves ≈ 0.1 under any 1-ulp change of a matrix output (INT8 x + budget scan are discontinuous), so fp16 cannot be told apart from noise end to end; Run 40's FP-model KL 2·10⁻⁶ stays the clean number.

**Design changes** (A3 edited: version line, §5 SS layout, §6.6 new "fp16 Y writer" bullet, §7.1 w0.y16_en[7] + checks / bounds, §10 Run-46 kit, §11 item 9, §12; A4 §7 item 2 built; project and repo `docs/`): new `rtl/bs_ywr.sv` (block 13, `bs_fp_f2h`); `rtl/bs_ctrl.sv` (y16_en, s_x as a 9th word, checks); `rtl/bs_core.sv` (YWR / SSMAX / FAULT_YW, HP mux loader → engine → refine, Y words on the sk port); every bs_core build script lists `bs_ywr.sv`. y_int path unchanged.

**New in this run:** Owen et al. massive activations (arXiv 2503.22329), Tajdari et al. BF16 PIM weight compression (MLArchSys @ ISCA 2026).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** Y16 in the board layer (bs_dcheck w0[7] / s_x / SS region, driver, bench) — new BACKLOG item; then the two-copy check for the remaining blocks (+ bs_ywr) and planner start ordering; HP read latency waits for the board.

**Repo:** pushed, commit ce319f7 (https://github.com/khalod55tat-dev/my-fyp/commit/ce319f7523385c11356d2284e439a69a34b6d4b4) and a LOG-mirror follow-up. No catch-up needed (Run 45 complete at e939e02 / b948d57).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_ywr.sv` (new), `rtl/bs_ctrl.sv`, `rtl/bs_core.sv`, `rtl/README.md`; model: `model/golden/bitsieve_a3.py` (Run-46 section)
- sim: `sim/2026-12-29_run46_y16_writer/` (README.md, check_f2h.py/.json, realdata.py/.json/.log, gen_vectors.py, vectors/syn (20 cases), vectors_summary.json, gen_real.log, worked_example.py/.json, sv/ (tb_core46.sv, build.sh, run_sv.sh), sv_results.txt, cycles.csv, synth/, analyse.py, analysis.json, tables.md, charts.py, R46_2_y16_writer.png, ci_part2.txt, ci_board_quick.txt); build scripts of Runs 22 / 23 / 24 / 29 / 30 / 32 / 34 / 41 (+ bs_ywr.sv); `sim/README.md`
- CI: `scripts/ci_sv.sh` (part 2 +3 positive / +2 negative)
- docs: `docs/A3_BitSieve_Architecture_Spec.md`, `docs/A4_BitSieve_NearMemory_Draft.md`
- tools: `tools/runs/r46_fig1.py`, `tools/report/figs_run46.json`
- diagrams: `diagrams/daily/R46_1_fp16_Y_Writer_F6.{drawio,png}`
- reports: `research/reports/2026-12-29_Run46_AM_report.md`, `reports/BitSieve_Run46_2026-12-29_AM.pdf`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`
- project: `claude/fyp2/daily/2026-12-29_Run46_AM_report.md`, A3, A4, BACKLOG, LOG, INPUTS

## Run 45 · 2026-12-28 · PM · Formal check "nothing survives a start": two-copy harnesses for the control blocks, bs_agu tau fixed

**Model** (formal, bounded: SymbiYosys (yosys-0.33 tag) + Yosys 0.33 + ABC bmc3; two copies of the unchanged RTL block, FREE = free initial state of every flip-flop / memory word, start at cycle 0; HIST = reset + 8 cycles of independent free inputs, common start at 8; identical symbolic inputs after the start; start contract on outputs; every output compared (data while valid); blocks bs_dispatch (MAXU 8, ORD 0 / 1), bs_agu (OUT 4), bs_router (OUT 4), bs_reduce, bs_planner (G 8), bs_stream_merge, bs_ctrl; Run-43 bs_dispatch and Run-44 bs_agu copies for failing-first; symbolic inputs, not real-weight data; regression after the RTL change: simulated, Icarus CI part 1 + Verilator board shell quick; no board)
- Decision (unattended): main item = top unchecked near-memory BACKLOG item "Formal check: nothing survives a start" (Run 44); the HP-latency item needs the board. Push check OK, no catch-up needed (Run 44 complete at 282f45d / e3653d2). No weights downloaded (not needed). Monday PM: no digest (Week 5 digest Sat 2 Jan PM). bs_replay not checked (4 128-word Plan RAM too large for BMC).

**Key numbers**
- Failing-first [formal]: Run-43 bs_dispatch FAIL at start + 3 (gnt) in 3 s, FREE and HIST; current bs_dispatch clean to start + 19 (HIST, PASS) / + 16 (FREE, time-out), ORD 1 FREE + 12.
- **New [formal]: bs_agu kept tau (tile of its last unit) across a start; STREAM read tags carried the previous matrix's tile** (Run-44 AGU: FAIL at start + 1 in FREE and HIST). Fixed (`tau <= 0` at start): FREE clean to + 20, HIST + 19.
- FREE-only (HIST clean to + 10 … + 17): router (wp ≠ rp with empty FIFO), reduce (read in the sum pipeline; contract quiet 3 cycles), planner (pending event register while idle overrides the start in the same cycle), bs_ctrl with the engine contract (fr_on while idle). bs_ctrl without the contract: BEATS_PLANNED takes engine events while idle with the last job's pb (FREE and HIST) → contract "engine events only between start and job_done", then HIST clean to + 16. AGU without its contract: outstanding reads change arvalid (by design). Stream merge clean to + 12 / + 11.
- Regression [sim]: CI part 1 34 positive / 32 negative, 0 unexpected; board shell `run.sh quick` PASS (exact budget, 12 jobs, 0 over 1.00 ×); lint 0 warnings.

**Findings**
1. The two-copy check finds history state by construction: Run 44's bench-found rr bug in 3 s, plus one the bench could not see (tau only reaches a tag field the merge ignores).
2. Every other counterexample is an unreachable state or a start contract the controller already guarantees; the contracts are now written down (AGU idle, router no read wanted, reduce quiet 3 cycles, planner / ctrl not busy, engine events only inside a job).
3. Rule (extends Run 44): no register that reaches an output may survive a start unless the start contract makes it unreachable.

**Design changes** (A3 edited: version line, §6.3 dispatch-order bullet, §10 Run-45 kit, §11 item 9, §12; project and repo `docs/`): `rtl/bs_agu.sv` tau <= 0 at start; results and cycles unchanged.

**New in this run:** AutoCC (MICRO 2023), UPEC (DATE 2019, arXiv 1812.04975), Wistoff et al. full temporal partitioning / fence.t (arXiv 2202.12029).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** fp16 Y writer at the reduce output (A4 §7.2); new BACKLOG items: two-copy check for the remaining blocks + formal CI step, planner start-ordering hardening; HP read latency waits for the board.

**Repo:** pushed, commit e939e02 (https://github.com/khalod55tat-dev/my-fyp/commit/e939e02ec80760869782c072bafeb7052986762a) and a LOG-mirror follow-up. No catch-up needed (Run 44 complete at 282f45d / e3653d2).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_agu.sv`
- sim: `sim/2026-12-28_run45_formal_start/` (README.md, formal/ (gen_ns.py, fv_ns_*.sv, ns_*.sby, fvrun.sh, run_all.sh, vcd_diff.py, run_*.log, cex/, bs_dispatch_r43.sv, bs_replay_r43.sv, bs_agu_r44.sv, .gitignore), analyse.py, analysis.json, tables.md, charts.py, R45_2_start_checks.png, ci_part1.txt, ci_board_quick.txt); `sim/README.md`
- docs: `docs/A3_BitSieve_Architecture_Spec.md`
- tools: `tools/runs/r45_fig1.py`, `tools/report/figs_run45.json`
- diagrams: `diagrams/daily/R45_1_Nothing_Survives_Start_F5.{drawio,png}`
- reports: `research/reports/2026-12-28_Run45_PM_report.md`, `reports/BitSieve_Run45_2026-12-28_PM.pdf`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`
- project: `claude/fyp2/daily/2026-12-28_Run45_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 44 · 2026-12-28 · AM · Why bench cycle counts depended on earlier jobs: round-robin pointers restart every job, exact cycle budget

**Model** (simulated: Verilator 5.054, `bs_shell` + `bs_core` board bench of 24 Dec driven by `sw/bitsieve.h`, DDR = the bench's 4-port model with assumed timings fast / nominal / harsh (not KV260), per-job memory streams; E1 69 synthetic jobs (16 Run-41 tile-height, 3 Run-8, 4 Run-32 LM-head cases × 3 timings) in list order / reversed / alone, seeds 1 / 2, four RTL variants from copies of rtl/; E2 Run-43 job set (16 synthetic + 7 real Qwen3-0.6B × Run-19 activations, `work/run41/real` regenerated) with an exact budget, FAULT 17; Icarus CI part 2; estimated: Yosys 0.33, not Vivado; no board)
- Decision (unattended): main item = top unchecked near-memory BACKLOG item "Bench cycle counts depend on earlier jobs" (Run 43). Push check OK, no catch-up needed (Run 43 complete at 85370f4 / d016c66; d1c3625 diagrams index present). iverilog / yosys installed from apt (missing in the container). Monday: no digest (Week 5 digest Sat 2 Jan PM).

**Key numbers**
- Bisection [sim]: a PL reset before every job (`RESETJOB=1`) removes the spread → RTL state. Run-43 RTL: 45 / 43 of 69 jobs differ between orders (seeds 1 / 2, max 4.73 / 5.53 %); Plan RAM arbiter prr cleared: identical to Run 43 in every job; **dispatcher rr cleared: 0 / 69 both seeds**, = reset per job in 69 / 69.
- Exact budget (1.00 ×), Run-43 set [sim]: unchanged RTL 0 / 69 over in list order and reversed, 0 / 12 for the CI subset alone; **FAULT 17 54 / 54 h < 1 024 jobs over, 0 / 15 false alarms at h 1 024** (Run 43 at 1.03: 33 / 54); smallest overrun 0.17 %, 22 jobs < 3 %.
- Fix effect [sim]: 68 / 138 jobs change by −4.4 … +5.5 %, mean −0.02 % (a convention, not a speed-up). Yosys bs_dispatch ORD 1 473 → 491 LUT, 10 → 10 levels [est].
- Regression [sim]: board-shell `run.sh quick` PASS (dcheck 1 M, cases, probe, faults, kv260, inj 1–10 caught, exact 12-job budget); Icarus CI part 2 21 / 4, 0 unexpected (tb_core41 chains within +CYCMAX); lint 0 warnings.

**Findings**
1. bs_dispatch's round-robin pointer carried a job's history into the next job; every later job's first grants depended on it.
2. With every job starting from the same control state, one cycle reference serves any order or subset of its jobs, so the CI budget is exact and catches a 0.17 % performance fault.
3. Rule for the RTL: no arbitration or rotation state survives from one descriptor to the next (matters for rank units that run descriptor streams without resets, and for comparing board cycles with the model).

**Design changes** (A3 edited: version line, §6.3 dispatch-order bullet, §10 Run-44 kit, §11 item 9, §12; project and repo `docs/`): `rtl/bs_dispatch.sv` rr <= 0 at start, `rtl/bs_replay.sv` prr <= 0 at start; results unchanged. Bench: `RESETJOB`, `RTLDIR=… build.sh shell_v<name>`; `run.sh` budget exact, `cycles_ref_ci.txt` regenerated.

**New in this run:** AMMA (arXiv 2604.26103), Endor (DATE 2026), Larson et al. arbiter performance verification (2010).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** HP read latency on the board (timestamping STREAM probe); new BACKLOG item: formal "nothing survives a start" check; then fp16 Y writer (A4 §7.2), toolflow per-unit packing, NM4.

**Repo:** pushed, commit 282f45d (https://github.com/khalod55tat-dev/my-fyp/commit/282f45d787ddca8d6fb9165789bd6ac9588711a9) and a LOG-mirror follow-up. No catch-up needed (Run 43 complete at 85370f4 / d016c66).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_dispatch.sv`, `rtl/bs_replay.sv`
- bench: `sim/2026-12-24_board_shell/` (cpp/bench.cpp, build.sh, run.sh, cycles_ref_ci.txt, results.txt)
- sim: `sim/2026-12-28_run44_job_state/` (README.md, variants.sh, order.sh, order/, order_an.py, order.json, budget.sh, cycles_ref44.txt, ref44_cases.txt, exact_*.txt, base_seed1.txt, ci_part2.txt, ci_part2_full.log, ci_board_quick.txt, synth/, analyse.py, analysis.json, tables.md, charts.py, R44_2_job_state.png); `sim/README.md`
- docs: `docs/A3_BitSieve_Architecture_Spec.md`
- tools: `tools/runs/r44_fig1.py`, `tools/report/figs_run44.json`
- diagrams: `diagrams/daily/R44_1_Job_State_Search_F4.{drawio,png}`
- reports: `research/reports/2026-12-28_Run44_AM_report.md`, `reports/BitSieve_Run44_2026-12-28_AM.pdf`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`
- project: `claude/fyp2/daily/2026-12-28_Run44_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 43 · 2026-12-27 · PM · Tile height hs in the KV260 board layer (bs_dcheck, driver, Verilator bench)

**Model** (simulated: Verilator 5.054, `bs_shell` + `bs_core` (board-shell bench of 24 Dec) driven by the real host driver `sw/bitsieve.h`, DDR = the bench's 4-port model with the assumed timings fast / nominal / harsh (not KV260 measurements); inputs = the 16 synthetic + 7 real Run-41 cases (Qwen3-0.6B weights × Run-19 activations, `work/run41/real` regenerated) + the 10 h-1 024 board-shell cases; `bs_dcheck` against an independent C++ reference (20 M random descriptors); planted faults FAULT 16 / 17 (private rtl/ copies), shell fault 10; estimated: Yosys 0.33, not Vivado; no board)
- Decision (unattended): main item = top unchecked near-memory BACKLOG item "hs in the board layer"; hs advertised as BUILD bit 18 (ID unchanged, old host programs keep working); CI budget 1.03 × (exact equality gives false alarms, see findings). Push check OK, no catch-up needed. Sunday: no digest (Week 5 digest Sat 2 Jan PM).

**Key numbers**
- Board layer [sim]: **69 / 69 Run-41 jobs bit-exact** (23 cases × 3 timings, incl. L0 qkv h 128 = 32 tiles, L13 gate;up h 512 = 6 144 rows); **h 1 024: 30 / 30 board-shell jobs with cycle lines identical to 24 Dec**; bus / host fault suite PASS (+2 new bad w6 descriptors); CI `run.sh quick` PASS.
- Real L13 o, one engine, fast / nominal / harsh [sim]: h 1 024 14 187 / 16 448 / 22 999; h 512 13 744 / 16 205 / 22 510; h 256 13 557 / 15 997 / 22 392; h 128 13 449 / 16 313 / 25 786 cycles (AXI reads 3 136 → 5 144).
- bs_dcheck [sim]: 20 M descriptors, 0 differences to the C++ reference, ≤ 24 cycles, 11.5 M accepted (1.91 M with h < 1 024); with hs ignored 10.9 % wrong. Yosys [est]: 754 → 778 LUT, 426 → 445 FF, 13 → 13 levels.
- Faults [sim]: FAULT 16 54 / 54 h < 1 024 jobs wrong y; shell fault 10 3 / 3; FAULT 17 (results exact) 33 / 54 over a 1.03 budget, 0 false alarms; exact budget 54 / 54 but 2 false alarms at h 1 024.

**Findings**
1. The board shell (the top Vivado gets) can now run a rank unit's row slice with the simulation's host code; the change costs no cycle at h 1 024.
2. The short-read penalty at h 128 (Run 41) appears through the whole board layer too: +12 % over h 1 024 with the harsh DDR model, ≈ 0 with the fast one.
3. In the bench a job's cycle count depends by 1.5–5 % on the jobs before it (cause not found), so cycle budgets compare identical job sequences with 3 % slack; FAULT 17 costs < 1.5 % on large real matrices and escapes that budget.

**Design changes** (A3 edited: version line, §7.1 w6 row, §10 Run-43 kit, §11 item 9, §12; project and repo `docs/`): `rtl/board/bs_dcheck.sv` (sizes ≫ hs registered in D_SIZE, result region n_tiles·h, n_tiles ≤ 256 bounded by the region, normal w6[31:28] / [25:16] = 0, input nohs), `rtl/board/bs_shell.sv` (BUILD bit 18, inj 10); driver `bs_desc_height` / `bs_desc_rows` / `BS_BUILD_HS`, `bs_case.h` rows n_tiles·h. bs_core unchanged.

**New in this run:** Galimberti et al. DDR4 FPGA benchmark (arXiv 2501.15582), Samsung AXDIMM (Hot Chips 33 / IEEE Micro 2022), Ai et al. 3D-stacked NMP systolic array (arXiv 2604.04253); Duet (2612.35933) closed: not found, DuetServe (2511.04791) not relevant.

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** HP read latency on the board (prepare a timestamping STREAM probe until the KV260 is up); then fp16 Y writer (A4 §7.2), toolflow per-unit packing, NM4.

**Repo:** pushed, commit 85370f4 (https://github.com/khalod55tat-dev/my-fyp/commit/85370f4ae1fb9fe43ae4675eec78aa33941d81ef) and a LOG-mirror follow-up. No catch-up needed (Run 42 complete at b29c60b / 86d4fa5).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/board/bs_dcheck.sv`, `rtl/board/bs_shell.sv`; sw: `sw/bitsieve.h`, `sw/bs_case.h`
- bench: `sim/2026-12-24_board_shell/` (cpp/bench.cpp, cpp/dcheck.cpp, sv/bench_dcheck.sv, build.sh, run.sh, cycles_ref_ci.txt, README.md)
- sim: `sim/2026-12-27_run43_board_hs/` (README.md, run_hs.sh, hs_cases.txt, cycles_ref.txt, budget_ok*.txt, budget_f17*.txt, fault16.txt, inj10.txt, base_seed1.txt, faults.txt, dcheck.txt, ci_quick.txt, synth/ (synth.sh, *_stat.txt, *_depth.txt, synth_summary.txt), analyse.py, analysis.json, tables.md, charts.py, R43_2_board_hs.png); `sim/README.md`
- docs: `docs/A3_BitSieve_Architecture_Spec.md`
- tools: `tools/runs/r43_fig1.py`, `tools/report/figs_run43.json`
- diagrams: `diagrams/daily/R43_1_Board_Layer_Tile_Height_F6.{drawio,png}`
- reports: `research/reports/2026-12-27_Run43_PM_report.md`, `reports/BitSieve_Run43_2026-12-27_PM.pdf`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`
- project: `claude/fyp2/daily/2026-12-27_Run43_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 42 · 2026-12-27 · AM · Tile-height follow-ups: dispatcher strides, cycle budget, engine model checked against the RTL

**Model** (simulated: Icarus Verilog 12, `bs_core` in the Run-41 `tb_core41` (+ new `+CYCMAX` cycle budget) with the Run-12 randomised AXI BFM (nominal 90 % / 95 % / 40–160, harsh 40 % / 50 % / 100–400); the 30 Run-41 runs (synthetic + 7 real Qwen3-0.6B cases × Run-19 activations, `work/run41/real` regenerated) and faults 5 / 16 / 17 / CTL 15; engine model `nm_cycle42.py` = Run-39 model + BFM memory mode + ORD 1 dispatch (DDR mode = Run 39, self-test), fitted to the 7 real O-16 RTL runs, checked on 8 O-32 / 64 runs; NM2 token table (Run-39 `nm2_engine` / `nm2_token`, Qwen3-0.6B real plans, Qwen3-8B proxy activations) at O 16 / 32 × HP latency 300 / 500 / 600 ns; estimated: Yosys 0.33, not Vivado; no board)
- Decision (unattended): main item = top unchecked near-memory BACKLOG item "Tile-height follow-ups", parts (a), (c), (d); (b) (hs in the board layer) moved to its own item. Cycle budget = 1.03 × Run-41 cycles (not exact equality, for simulator robustness). Push check OK, no catch-up needed. Not a Saturday (Week 5 digest Sat 2 Jan PM).

**Key numbers**
- RTL [sim]: **30 / 30 PASS, 30 / 30 cycle counts identical to Run 41** with the registered dispatcher strides; FAULT 5 / 16 / CTL 15 4 / 4 FAIL, FAULT 17 (results correct, drain 256 addresses) **3 / 4 FAIL** with the budget (h 512: 8 440 vs 8 453, +2.8 %). CI part 2 locally 305 s, 21 positive / 4 negative, 0 unexpected. Yosys [est]: bs_dispatch ORD 0 / 1 **11 → 10 LUT levels**, LUT unchanged (328 / 473); remaining path = window compare τ ≤ tiles_done + 1.
- Model vs RTL [sim]: Run-39 model −11.2 … +1.3 %; BFM memory in plan order up to +6.1 % (single-tile o: ORD 1 missing); **BFM memory + ORD 1, pipe 2 cycles: MAE 0.19 %, max 0.50 % over 15 runs** (incl. the unfitted O 32 / 64 runs).
- L13 o one engine, calibrated model in DDR mode [sim]: h 128 (mean read 9.8 beats) O 16 / 32: 13 576 / 13 502 (300 ns), **14 642 / 13 602 (500 ns), 15 568 / 13 652 (600 ns)**; h 1 024 O 16 = O 32 up to 800 ns; O 8 too few at ≥ 500 ns for every h.
- NM2, ctx 512, N = 8, Qwen3-0.6B N3.0 [sim]: Run 39 341.3 → ORD 1 344.9 tok/s; O 16 at 500 / 600 ns 340.0 / 336.9, O 32 341.6 / 339.6; Qwen3-8B 38.9 → 39.1–39.2 in every case [proxy act.]. Dense INT4 N = 8 315.4 (Run 39) / 302.7–315.5 (O 32 slower in the model's single FCFS queue).

**Findings**
1. The tile-height engine model is now validated against the RTL (≤ 0.5 %); the Run-41 gap was the bench's longer effective latency (≈ 100 cycles) and the missing ORD 1.
2. 16 outstanding reads per port are enough for the NM2 table up to 600 ns (≤ 1.5 % at N = 8): only o / down use h 128 and their column runs are mostly ≥ 2 columns. Rule: O × mean read length ≥ latency in cycles.
3. A cycle budget turns pure performance faults into failures; exact cycle equality (deterministic BFM) catches all four FAULT 17 runs.

**Design changes** (A3 edited: version line, §6.3 tile-height bullet, §9 Run-39 note, §10 Run-42 kit, §11 item 9, §12; project and repo `docs/`): `rtl/bs_dispatch.sv` strides registered at start (no interface / cycle change). Not adopted: ≥ 32 outstanding reads as a rank-unit requirement (Run 41 proposal).

**New in this run:** DuoPD (arXiv 2610.26131), KARAT (arXiv 2608.03555), Li et al. FPGA memory under Vitis (arXiv 2010.08916); Duet (arXiv 2612.35933) seen, not read (fetch limit).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** hs in the board layer (bs_dcheck, sw, Verilator bench at h 512 / 128); then fp16 Y writer (A4 §7.2), toolflow per-unit packing, NM4.

**Repo:** pushed, commit b29c60b (https://github.com/khalod55tat-dev/my-fyp/commit/b29c60bce9c43de91248e88e636a22a9c550a180) and a LOG-mirror follow-up. No catch-up needed (Run 41 complete at 6614fc8 / c48081a).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_dispatch.sv`
- sim: `sim/2026-12-27_run42_tile_followups/` (README.md, cycle_budget.csv, sv/run_sv.sh, sv_results.txt, cycles.csv, fault_detail.txt, run_all.log, synth/ (synth.sh, *_stat.txt, *_depth.txt, synth_summary.txt), nm_cycle42.py, calib_bfm.py, calib_bfm.json, calib_bfm.log, lat_sweep.py, lat_sweep.json, nm2_o42.py, nm2_o42.json, nm2_o42.log, analyse.py, analysis.json, tables.md, charts.py, R42_2..R42_3 PNGs); `sim/2026-12-26_run41_tile_height/sv/tb_core41.sv` (+CYCMAX); `sim/README.md`
- CI: `scripts/ci_sv.sh` (part 2 +2 positive / +1 negative)
- docs: `docs/A3_BitSieve_Architecture_Spec.md`
- tools: `tools/runs/r42_fig1.py`, `tools/report/figs_run42.json`
- diagrams: `diagrams/daily/R42_1_Model_RTL_Calibration_F4.{drawio,png}`
- reports: `research/reports/2026-12-27_Run42_AM_report.md`, `reports/BitSieve_Run42_2026-12-27_AM.pdf`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`
- project: `claude/fyp2/daily/2026-12-27_Run42_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 41 · 2026-12-26 · PM · Tile height h in the RTL (NM2 row slices) + Weeks 3–4 digest

**Model** (simulated: Icarus Verilog 12, `bs_core` (control + front-end + planner + engine) in the new `tb_core41` with the Run-12 randomised AXI BFM (nominal ARREADY 90 % / RVALID 95 % / latency 40–160, harsh 40 % / 50 % / 100–400); inputs synthetic (random weights, d_out 1 024, M0 / M1 / M3, regions moved off 4 KB) and real (Qwen3-0.6B weights × Run-19 real activations, prompt 'en': L13 o N3.0 at h 1 024 / 512 / 256 / 128, L0 qkv N3.0 h 128, L27 down S2.5 h 256, L13 gate;up N3.5 h 512); golden = new Run-41 section of `model/golden/bitsieve_a3.py` (= Run-8 functions at h 1 024, asserted); Run-39 cycle model on the same tier map; estimated: Yosys 0.33, not Vivado; no board)
- Decision (unattended): Saturday PM → Weeks 3–4 digest (Runs 21–41); main item = top unchecked near-memory BACKLOG item "Tile height h in the RTL". Push check OK, no catch-up needed. Descriptor field chosen as w6[27:26] (unused in normal descriptors; head descriptors already require w6[31:26] = 0).

**Key numbers**
- Verification [sim]: **30 / 30 bs_core runs bit-exact** (19 synthetic nominal incl. 2-descriptor chains, 4 harsh BFM with moved regions, 7 real); h 1 024: Run-22 tb_core cycle lines identical Run 40 vs Run 41 RTL on 7 / 7 Run-8 cases; FAULT 16 (router ignores hs) and FAULT_CTL 15 (y tile stride 1 024) FAIL 3 / 3 at h < 1 024; FAULT 17 (drain always 256) results exact, +33 % cycles only; CI parts 1 / 2 / 4 locally 0 unexpected (part 3 not rerun).
- Real L13 o, one engine [sim]: **14 857 / 14 436 / 14 242 / 15 293 cycles at h 1 024 / 512 / 256 / 128**; AXI reads 3 136 → 5 144 (16.0 → 9.8 beats each); Run-39 model predicted 1.000 / 0.950 / 0.921 / 0.912. With 32 outstanding reads (above the HP limit) h 128 → 14 180; L0 qkv h 128 29 003 → 27 063. AGU prefetch PF 2 at h 128 −0.5 % / 0.0 %.
- Synthetic d_in 256 (2 units per tile): 3 311 → 1 903 cycles at h 1 024 → 512 (slice fill) [sim].
- Yosys [est]: router 45 → 66 LUT (5 → 6 levels), AGU 420 → 509, dispatcher 280 → 324 (9 → 11 levels), bs_ctrl 1 250 → 1 345, lanes 6 876 → 6 881, reduce unchanged.

**Findings**
1. The tile height is a 2-bit descriptor field: replay side scales addresses / lengths, lanes and reduce walk h/4 addresses; front-end and planner unchanged; bit-exact at every h.
2. Down to h 256 a smaller tile is faster on one engine (short tail, better slice fill); at h 128 one-column runs are 4-beat reads and 16 outstanding reads per port no longer hide the latency (≈ 7 %), which the Run-39 cycle model does not see.
3. A rank unit should allow ≥ 32 outstanding reads; the KV260 prototype is capped at 16 by the HP ports.

**Design changes** (A3 edited: version line, §6.3 new "Tile height h" bullet, §7.1 w6[27:26], §10 Run-41 kit, §11 item 9, §12; A4 §7 item 1 marked built; project and repo `docs/`): RTL `bs_dispatch`, `bs_agu`, `bs_router`, `bs_lanes`, `bs_reduce`, `bs_replay`, `bs_engine`, `bs_ctrl`, `bs_core` gained input hs (default 0). Not adopted: AGU prefetch at small h.

**New in this run:** BitAcc (arXiv 2612.09494), UMDAM (arXiv 2511.03293), MVDRAM (arXiv 2503.23817).

**Weekly digest:** `reports/BitSieve_Week3_4_Digest.pdf` (Runs 21–41 + 24-Dec chat session, 21 diagrams, decisions, 5 questions for Dr Arnidza, papers); figures downscaled to 1 900 px for size.

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** tile-height follow-ups (dispatcher strides, hs in the board shell), fp16 Y writer (A4 §7.2), toolflow per-unit packing, NM4.

**Repo:** pushed, commit 6614fc8 (https://github.com/khalod55tat-dev/my-fyp/commit/6614fc8ce0729c91a990b70c512f72d20980ae9b) and a LOG-mirror follow-up. No catch-up needed (Run 40 complete at 7d94d9c / 23bb7f1).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_dispatch.sv`, `bs_agu.sv`, `bs_router.sv`, `bs_lanes.sv`, `bs_reduce.sv`, `bs_replay.sv`, `bs_engine.sv`, `bs_ctrl.sv`, `bs_core.sv`, `rtl/README.md`; model: `model/golden/bitsieve_a3.py` (Run-41 section)
- sim: `sim/2026-12-26_run41_tile_height/` (README.md, gen_vectors.py, vectors/syn (16 cases), vectors_summary.json, gen_real.log, sv/ (tb_core41.sv, build.sh, run_sv.sh, run_pf.sh, run_out.sh), sv_results.txt, pf_results.txt, out_results.txt, fault_results.txt, same_h1024.txt, cycles.csv, ci_local.txt, synth/, analyse.py, analysis.json, tables.md, charts.py, R41_2 PNG); `sim/README.md`
- docs: `docs/A3_BitSieve_Architecture_Spec.md`, `docs/A4_BitSieve_NearMemory_Draft.md`
- tools: `tools/runs/r41_fig1.py`, `tools/report/figs_run41.json`
- diagrams: `diagrams/daily/R41_1_Tile_Height_RTL_F6.{drawio,png}`
- reports: `research/reports/2026-12-26_Run41_PM_report.md`, `reports/BitSieve_Run41_2026-12-26_PM.pdf`, `research/reports/BitSieve_Week3_4_Digest.md` (+ figs json), `reports/BitSieve_Week3_4_Digest.pdf`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`
- project: `claude/fyp2/daily/2026-12-26_Run41_PM_report.md`, `claude/fyp2/daily/BitSieve_Week3_4_Digest.md`, A3, A4, BACKLOG, LOG, INPUTS

## Run 40 · 2026-12-26 · AM · NM3: architecture draft A4 (host side vs memory side, link packets)

**Model** (simulated: Run-39 token model without link (`nm2_token.token`: cycle-level engine on real Qwen3-0.6B plans, Qwen3-4B / 8B shapes with proxy activations, Run-11 VU, attention by kv head) + a new per-packet link model (`a4_packets.py`) for placements P0 (= Run 39) … P4, N 1–8, ctx 512 / 4096, link 2–64 GB/s × RTT 100 / 500 / 1 000 ns, x broadcast / unicast, plan in unit / from host; element-wise VU time kept at the Run-11 host value; measured: real Qwen3-0.6B (numpy model), Run-7 text 8 wiki + 4 code windows, positions 4–127, KL to the FP model: link formats with FP weights + INT8 x (E1), without INT8 x + an fp32 last-bit-noise control (E1c), o / down split by input columns with N3.0 weights (E1b); no RTL change, no board)
- Decision (unattended): BACKLOG NM3 as the main item; "narrow y" and "rank broadcast" answered inside it. Saturday AM: the Week 3–4 digest belongs to the PM run. Push check OK, no catch-up needed.

**Key numbers**
- N = 8, ctx 512, 16.2 GB/s, RTT 100 ns [sim]: Qwen3-0.6B P0 341.3 → P1 (fp16 y) 358.0 → P2 (head-aligned qkv, local attention) 361.1 → **P3 (paired gate / up, local SiLU·mul) 362.5 tok/s** (no link 369.5); link **3.39 → 0.67 MB** per token, 141 → 113 round trips; P4 (o / down column split) 345.5 (1.04 MB, 57 round trips). Qwen3-8B 38.9 → 39.9 (13.0 → 2.7 MB). 2 GB/s link: 0.6B 226 → 328 tok/s.
- Options at N = 8, P3 [sim]: x unicast 351.4 (−3 %), plan from the host 361.1 (−0.4 %).
- Link format [meas]: FP model y fp16 KL 2·10⁻⁶, bf16 8·10⁻⁵, INT8 per unit slice 0.011; with INT8 x: A8 0.0366 / 0.0270, fp16 0.0323 / 0.0274, bf16 0.0351 / 0.0247 (within spread; last-bit noise alone moves the A8 model by KL 0.033), INT8 per unit slice +25 % / +37 %, INT8 per token +79 % / +89 %.
- Column split (P4), N3.0 [meas]: KL 0.239 / 0.234 → 0.258 / 0.235 (fp32 partials), 0.248 / 0.254 (fp16 partials).

**Findings**
1. The host only needs what uses the whole vector (RMSNorm, residual, q8 scale, token pick); everything local to a unit's rows or heads moves memory side, cutting link bytes 5× and one round trip per layer.
2. fp16 on the link is free; INT8 is not (one scale per slice or per token loses 25–89 % KL).
3. On the shared DDR4 channel the A4 split is worth +6 % (0.6B) / +3 % (8B) at N = 8; it matters for narrower links (+45 % at 2 GB/s). The Megatron-style column split of o / down does not pay at batch 1.

**Design changes** (A3 edited: version line, new §9 "Run 40" table, §10 Run-40 kit, §11 item 9, §12; project and repo `docs/`): new **`docs/A4_BitSieve_NearMemory_Draft.md`** (draft 0) [proposed]: final scale + fp16 Y in the unit; head-aligned qkv rows with q/k norm, RoPE, KV append and attention in the unit; paired gate / up rows with SiLU·mul in the unit; plan in every unit; x broadcast; packets CMD / X / Y / ATT / HEAD; 4 round trips per layer; rejected: INT8 y, o / down column split. No RTL change.

**New in this run:** LoL-PIM (arXiv 2412.20166), Megatron-LM (arXiv 1909.08053), CD-PIM (arXiv 2601.12298), PUD-LLM (arXiv 2611.02401, preprint); seen: arXiv 2604.04253.

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** Week 3–4 digest Sat 26 Dec PM; then tile height h in the RTL (A4 §7.1), fp16 Y writer, NM4.

**Repo:** pushed, commit 7d94d9c (https://github.com/khalod55tat-dev/my-fyp/commit/7d94d9c7d109107a2c59a48b608d36858173e792) and a LOG-mirror follow-up. No catch-up needed (Run 39 complete at 43fdc8d / 2d9851b).

**Files** (repo khalod55tat-dev/my-fyp)
- sim: `sim/2026-12-26_run40_nm3_a4/` (README.md, a4_packets.py, ynarrow.py, ydiag.py, colsplit.py, run_quality.sh, analyse.py, charts.py, a4_packets.json, ynarrow.json, ydiag.json, colsplit.json, logs, analysis.json, tables.md, R40_2..R40_3 PNGs); `sim/README.md`
- docs: `docs/A4_BitSieve_NearMemory_Draft.md` (new), `docs/A3_BitSieve_Architecture_Spec.md`
- tools: `tools/runs/r40_fig1.py`, `tools/report/figs_run40.json`
- diagrams: `diagrams/daily/R40_1_A4_Host_Memory_Split_F6.{drawio,png}`
- reports: `research/reports/2026-12-26_Run40_AM_report.md`, `reports/BitSieve_Run40_2026-12-26_AM.pdf`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`
- project: `claude/fyp2/daily/2026-12-26_Run40_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 39 · 2026-12-25 · PM · NM2: one BitSieve unit per rank / DIMM (row slices, shared host link)

**Model** (simulated: Run-9 cycle-level engine model generalised to a tile height h (`nm_cycle.py`, identical to Run 9 at h 1 024), one KV260-class unit per rank on its own DDR4-2400 x64 data path (19.2 GB/s × 0.845), the busiest unit simulated; Qwen3-0.6B real plans (token 0, 28 layers), Qwen3-4B / 8B shapes from their config.json with proxy activations (0.6B activations concatenated, 7 sampled layers); Run-11 VU model, attention split by kv head, local top-K head; shared host link = the DDR4 channel 16.2 GB/s, RTT 100 ns; Ramulator 2.1 (DDR4-2400R x64, FR-FCFS, MOP4CLXOR) on one unit's real stream; no RTL change, no board)
- Decision (unattended): BACKLOG NM2 as the main item, with the x / y overlap item as a link mode. Not a Saturday: Week 3–4 digest Sat 26 Dec PM. Push check OK, no catch-up needed.

**Key numbers**
- ctx 512, N3.0 [sim]: Qwen3-0.6B HOST (one engine on the channel) 62.2 → N = 1 / 2 / 4 / 8 units 61.4 / 115.8 / 204.5 / **341.3 tok/s (5.5×)**; Qwen3-4B 9.7 → 67.3 (6.9×); Qwen3-8B 5.4 → **38.9 (7.2×)** [proxy act.]. ctx 4096: 0.6B 34.3 → 219, 8B 4.6 → 33.5.
- BitSieve / dense INT4 at equal N [sim]: 0.6B 1.18 / 1.17 / 1.12 / 1.08×, 4B 1.26 → 1.20×, 8B 1.27 → 1.23×.
- Whole 1 024-row tiles instead of row slices [sim]: 0.6B N = 8 145 vs 341 tok/s (72 % idle unit-time); 8B N = 8 29.5 vs 38.9.
- Ramulator [sim]: N3.0 94.0 / 93.8 / 94.2 / 94.8 % of peak at h 1 024 / 512 / 256 / 128, dense 93.6–94.6 %; Run-9 rule 81.9 → 67.5 % (pessimistic for short runs; tables use it, flat rule +1–4 %).
- Link at N = 8 [sim]: 0.6B 226 / 341 / 361 tok/s at 2 / 16.2 / 64 GB/s; y fp16 +5 %, x unicast −3 % (16.2 GB/s); link bytes 3.3 MB (0.6B) / 13 MB (8B) per token for any N. Plan words 175 KB vs x 201 KB per token [meas]. Local top-K vs split pass 2: 341.3 vs 344.7 tok/s.

**Findings**
1. Rank-level units give the bandwidth the host cannot see: 5.5–7.2× at 8 units over one engine on the channel; larger models scale better.
2. Rows must be sliced (tile height h < 1 024), not dealt out as whole tiles (o / down have one tile).
3. Column choice still pays inside each unit (1.08–1.23× at N = 8), shrinking for small models because fixed cycles do not shrink with h; host VU + link reach 19 % of the token for Qwen3-0.6B at N = 8.

**Design changes** (A3 edited: version line, new §9 "Run 39: NM2" table, §10 Run-39 kit, §11 item 9, §12; project and repo `docs/`): no RTL change; proposed for A4: per-descriptor tile height h (drain / reduce h/4), plan in every unit + x broadcast, local top-K head merged at the host, attention per unit by kv head.

**New in this run:** RecNMP (ISCA 2020, arXiv 1912.12953), Sangam (arXiv 2511.12286), RH+ (arXiv 2606.05511), AQPIM (arXiv 2604.18137).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** Run 40 = NM3, architecture draft A4 (memory / host split, packets, tile height h, rank broadcast; F6 figure); Week 3–4 digest Sat 26 Dec PM.

**Repo:** pushed, commit 43fdc8d (https://github.com/khalod55tat-dev/my-fyp/commit/43fdc8d00d61673a9278287b95856ecb16608b69). No catch-up needed (Run 38 complete at cc1e071 / de0290e).

**Files** (repo khalod55tat-dev/my-fyp)
- sim: `sim/2026-12-25_run39_nm2_ranks/` (README.md, nm_cycle.py, nm2_engine.py, ram_check.py, nm2_token.py, analyse.py, charts.py, nm2_engine.json, nm2_engine.log, ram_check.json, nm2_token.json, analysis.json, tables.md, R39_2..R39_3 PNGs); `sim/README.md`
- tools: `tools/runs/r39_fig1.py`, `tools/report/figs_run39.json`
- diagrams: `diagrams/daily/R39_1_NM2_Rank_Units_Hierarchy_F2.{drawio,png}`
- reports: `research/reports/2026-12-25_Run39_PM_report.md`, `reports/BitSieve_Run39_2026-12-25_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`
- project: `claude/fyp2/daily/2026-12-25_Run39_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 38 · 2026-12-25 · AM · NM1: placement study, the same engine at the memory side vs the host side of a host link

**Model** (simulated: (E1) `bs_core` + board shell in Verilator 5.054 with a new host-link model on the AXI R channel (`LINK_BPC` rate, `LINK_LAT` extra delay; default off), nominal bench DDR model (13.5 GB/s), Run-8 real Qwen3-0.6B matrices (L0 qkv N3.0, L13 o N3.5, L27 down S2.5) + 3 synthetic cases × 11 rates × 5 latencies × 2 seeds; (E1b) the real Run-32 LM head (S2.0 + K 512, one descriptor) at 10 link settings; memory side = no-link job + serial link transfer of descriptor / x / y (model); (E2) Run-9 cycle model on real plans of 2 decode positions + Run-11 VU model, KV260 DDR4 16.2 GB/s sustained, N3.0 and D4 layers, S2.0 / K 512 head planned on a proxy input (layer-27 input-norm activation), ctx 512 / 4096, 13 link rates × 5 RTTs; no board measurement)
- Decision (unattended): Khalid's 24-Dec direction (near-memory first, VU / sampling paused) → BACKLOG NM1 as the main item; the planned VU element pass dropped. INPUTS one-time job done (repo BACKLOG copied to the project, section removed). The ChatGPT repo's NM study could not be re-read (scheduled session's GitHub scope = `my-fyp` only). Not a Saturday: Week 3–4 digest Sat 26 Dec PM.

**Key numbers**
- Verification [sim]: **672 / 672 RTL jobs and 10 / 10 real LM-head runs bit-exact** under every link setting (head token row 311 every time); board-shell quick regression with the changed bench (link off): PASS.
- RTL host side [sim]: real matrices 6.2–6.3× the no-link cycles at 2 GB/s, 1.60–1.63× at 8 GB/s, equal from 56 B/cycle (14 GB/s); memory side 1.07–1.14× at 2 GB/s (10–17 KB of x / y per matrix vs 0.83–1.04 MB of weights). +2 µs link delay: host side 2.05–2.11× even at 16 GB/s. Real head: 3.03 ms no link, 10.21 ms at 4 GB/s, 3.04 / 4.04 / 6.43 ms at 16 GB/s with 0.5 / 1 / 2 µs.
- Token model, N3.0 + S2.0/K512 [sim]: ctx 512 at 4 GB/s HOST **16.4** / MEM-A (attention at host, KV over the link) **44.5** / MEM-B (KV stream + attention memory side) **59.1** tok/s; 1 GB/s 4.2 / 21.2 / 51.5; 16 GB/s 61.5 / 61.4 / 61.3; no link 62.1. RTT 1 µs: HOST capped at 47.7 for any rate. ctx 4096 at 4 GB/s 8.8 / 13.4 / 33.4 (no link 34.3).
- Link bytes per token [sim]: HOST 246 MB (ctx 512) / 454 MB (4096); MEM-A 33 / 242 MB; MEM-B 3.3 MB (83 % y as 64-b words). D4 host side 303 MB.

**Findings**
1. With one engine behind one DDR channel, the memory side wins only when the link is slower than the DDR's sustained rate (crossover ≈ 16.2 GB/s token model / 14 GB/s bench) or adds ≥ ≈ 1 µs round trip (16 outstanding 256-B reads × 4 ports = 16 KB in flight); above that it is 0.1–1.0 % slower (serial x / y).
2. Attention must be memory side with the engine: with the KV stream over the link the ctx-4096 gain mostly disappears.
3. A near-memory bandwidth gain therefore needs several units (one per rank / DIMM) → NM2; y on the link should be narrowed (fp16 / INT8, ≈ 1.3 MB per token [est]).

**Design changes** (A3 edited: version line, new §9 "Run 38: placement" table, §11 item 9, §12; project and repo `docs/`): none to the RTL / datapath; new verification hook `LINK_BPC` / `LINK_LAT` / `bench place` in `sim/2026-12-24_board_shell/cpp/bench.cpp` (software twin of NM4); proposals for NM3: attention memory side, narrowed y, one RTT per matrix.

**New in this run:** CENT (ASPLOS 2025, arXiv 2502.07578), Hermes NDP-DIMM (arXiv 2502.16963), L3 DIMM-PIM (arXiv 2504.17584), PNM KV cache for 1M tokens (arXiv 2511.00321).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** Run 39 = NM2, one unit per rank / DIMM (Ramulator 2.1, 1–8 units, row split, x / plan broadcast, y collection); Week 3–4 digest Sat 26 Dec PM.

**Repo:** pushed, commit cc1e071 (https://github.com/khalod55tat-dev/my-fyp/commit/cc1e071e1a3dfeae0bbff1d4b3e9bf20100d5c73) and a LOG-mirror follow-up. No catch-up needed (Run 37 complete at ebf76be; chat commits 199bc0d / be06327 present).

**Files** (repo khalod55tat-dev/my-fyp)
- sim: `sim/2026-12-25_run38_nm_placement/` (README.md, rtl_sweep.sh, rtl_head.sh, token_place.py, analyse.py, charts.py, rtl_sweep.txt, rtl_head.txt, token_place.json, token_place.log, analysis.json, tables.md, R38_2..R38_3 PNGs); `sim/2026-12-24_board_shell/cpp/bench.cpp` (link model, `bench place`); `sim/README.md`
- tools: `tools/runs/r38_fig1.py`, `tools/report/figs_run38.json`
- diagrams: `diagrams/daily/R38_1_Placement_Storyboard_F1.{drawio,png}`
- reports: `research/reports/2026-12-25_Run38_AM_report.md`, `reports/BitSieve_Run38_2026-12-25_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`
- project: `claude/fyp2/daily/2026-12-25_Run38_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 37 · 2026-12-24 · PM · First vector-unit RTL block: RMSNorm on 16 fp32 lanes (`rtl/bs_vu_norm.sv`)

**Model** (simulated: Icarus Verilog 12 and Verilator 5.054 (`--binary --timing`), new `tb_vu_norm` with an ideal 2-read / 1-write vector memory; inputs synthetic (syn_edge 5 jobs, syn_rand1/2 45 random jobs) and real (Qwen3-0.6B Run-15 token vectors, layers 0 / 13 / 27 at position 299: input norm, post-attention norm, 16 q and 8 k head norms = 15 jobs; no weights needed); golden = `model/golden/vu_a3.py` rmsnorm, asserted = the stored Run-15 x / x2 / qn / kn; measured: sum-order numerics against float64; estimated: Yosys 0.33 (synth_xilinx xcup, ltp depth with the products as DSPs), not Vivado; token time = Run-17 62.2 tok/s with the Run-11 RMSNorm cycles replaced)
- Decision (unattended): the BACKLOG "order of work from 24 Dec" comes first; no Vivado results pushed, so its second item (VU RTL first block) is the main item; the Run-36 next item (depth audit) is deferred. INPUTS one-time job done (repo A3 / BACKLOG / LOG copied to the project with this run's edits; section removed). Not a Saturday: Week 3–4 digest Sat 26 Dec PM.

**Key numbers**
- Verification [sim]: **65 / 65 jobs bit-exact in both simulators** (5 + 22 + 23 + 15 jobs; 4 259 y beats, each written once, no stray write); FAULT 1–5 (tree order, no Newton step, no ε, stale accumulator, ROM odd bit) **FAIL in 20 / 20 case runs on both**.
- Cycles [sim]: 1 × 1 024 **676**, 8 × 128 **305**; formula 8·nbeat + n_vec·nbeat + 89 + 11·n_vec exact on all 65 jobs. Run-11 model: 184 / 440 (24 heads).
- Per token [sim cycles, est token]: RMSNorms 64 152 cycles vs 22 808 in the Run-11 model → **62.2 → 61.6 tok/s** at ctx 512; with Σh² fused into the residual add 29 592 cycles → 62.1 tok/s [est].
- Sum order [meas]: Σh² relative error vs float64 7.6·10⁻⁸ (real) / 2.5·10⁻⁷ (random) in the A3 order, 7.6·10⁻⁸ / 1.7·10⁻⁷ in a 16 × 8 interleaved order; y ≤ 5 ulp apart.
- Yosys [est]: first version 29.5 k LUT (accumulators as flip-flops + 128:1 muxes) → **17 199 LUT, 12 566 FF, 70 DSP48E2, 48 RAM32M16, 12 LUT levels**; 17 bs_fp_add ≈ 10.8 k LUT, 34 bs_fp_mul ≈ 4.6 k, glue 3.4 k.

**Findings**
1. The VU's element datapath (16 lanes × 2 fmul + 1 fadd) and RMSNorm exist in RTL, bit-exact on real Qwen3-0.6B norms.
2. A sum in the A3 lane order is a loop-carried chain on a 7-cycle adder: a single vector gets one beat per 8 cycles, so the Run-11 model under-estimated RMSNorm 2.8× (−0.6 tok/s if left so).
3. Accumulating Σh² where h is produced (residual add) removes most of it without changing the bit-exact spec; the order itself is numerically irrelevant.

**Design changes** (A3 edited: version line, §3.1 Run-37 bullet, §7.5 RMSNorm RTL note, §10 Run-37 kit, §11 item 5, §12; project and repo `docs/`): new block 12 `rtl/bs_vu_norm.sv`; rule [proposed] lane-ordered sums accumulated in the producing pass or over ≥ 8 interleaved vectors. No change to the engine, LM head or §7.5 number rules.

**New in this run:** LightningRMS (GLSVLSI 2026, RMSNorm accelerator, Kintex UltraScale+), Paidimarri et al. (FCCM 2009, single-cycle fp32 accumulation), Uguen & de Dinechin (2017, Kulisch accumulator on FPGA), MIVE (arXiv 2606.17781, re-used).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** Run 38 = VU element-pass block (residual add with fused Σh², final scale, q8) on the bs_vu_norm lanes; Week 3–4 digest Sat 26 Dec PM.

**Repo:** pushed, commit ebf76be (https://github.com/khalod55tat-dev/my-fyp/commit/ebf76be4666a63bcde75d9b425b83275dda59536) and a LOG-mirror follow-up. No catch-up needed (chat-session commits up to 1b4a601 present; Run 36 complete).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_vu_norm.sv` (new), `rtl/README.md`
- sim: `sim/2026-12-24_run37_vu_rmsnorm/` (README.md, gen_rom.py, gen_vectors.py, order.py, analyse.py, charts.py, analysis.json, order.json, tables.md, synth_parsed.json, vectors_summary.json, sv_results_icarus.txt, sv_results_verilator.txt, R37_2..R37_3 PNGs, `vectors/` (syn_edge, syn_rand1, syn_rand2, real), `sv/` (tb_vu_norm.sv, run_sv.sh), `synth/` (synth.sh, hier.sh, *_stat.txt, depth, summary))
- CI: `scripts/ci_sv.sh` (part 5 +2 positive / +2 negative), `.github/workflows/sv-regression.yml` (Verilator step)
- tools: `tools/runs/r37_fig1.py`, `tools/report/figs_run37.json`
- diagrams: `diagrams/daily/R37_1_VU_RMSNorm_Lanes_F6.{drawio,png}`
- reports: `research/reports/2026-12-24_Run37_PM_report.md`, `reports/BitSieve_Run37_2026-12-24_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-24_Run37_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Chat session · 2026-12-24 · midday · Comparison with the ChatGPT-built repo, core clean-up, KV260 board layer

Requested by Khalid: compare `my-fyp` with `BitSieve-FPGA-LLM-Decoding` (read only, unchanged at bf31e9b) and take over what is useful.

**Comparison** (`docs/COMPARISON_CHATGPT_REPO.md`): the other repo is ahead on board integration, bus protection, Verilator, reproduction and README; its engine is this repo's Run-31 RTL with three patches; it has no LM head, RISC-V control or new accuracy results. Its regression was repeated in a copy: 76 / 76 jobs on both interfaces.

**Core RTL** (4d2eea8): FIFO memories without reset, explicit widths, drain selector as 16:1 muxes. Verilator width warnings 41 → 0. bs_router 270 LUT / 790 FF → 45 / 182 + 3 RAM32M16 per slice, bs_lanes 7 769 → 6 876 LUT, bs_refine 10 166 / 8 643 → 8 957 / 5 411, bs_dispatch 496 / 634 → 282 / 218 [est]; about 5 900 LUT and 6 200 FF less in total. Results and cycle counts identical to Run 36: CI parts 1 to 4, 240 bench runs (8 seeds), 4 real LM heads [sim].

**Board layer** (d70e41e): `rtl/board/` (AXI-Lite shell, 4 bus guards with DDR base and window, descriptor check, scratchpad, Vivado top), `sw/` (C driver, case loader, Linux program), `fpga/` (OOC and block-design scripts, runbook, dry run in tclsh), `asic/dc.tcl`, Verilator bench `sim/2026-12-24_board_shell/`. All cases bit-exact, bus faults recover or quarantine, 20 M random descriptors agree with a C++ reference, 9 / 9 planted faults caught [sim]. Guards cost < 1 % of the cycles on real cases. Real LM head ≈ 6 s of simulation.

**Docs:** README and `rtl/README.md` rewritten, INPUTS shortened (old text in `research/archive/`), A3 §3 / §10 / §11 / §12, BACKLOG order of work. CI: new Verilator job with lint.

**Not done:** no Vivado, Design Compiler or board run.

## Run 36 · 2026-12-24 · AM · bs_refine timing: LM-head pass-2 stage B as a pipeline of fp32 operators

**Model** (simulated: Icarus Verilog 12, Run-12 randomised AXI BFM; the same 129 runs on the Run-36 RTL and on a `git worktree` of 253b1d9 (Run-35 RTL): tb_refine (Run 31) syn 33, stress 22, perf 16, SLVERR 2, faults F1–F9 × 4 cases, tb_head2 (Run 32) 4 synthetic heads × 5 BFM settings; equivalence tb of the new operators vs the Run-31 functions (600 000 random operand sets); real = Qwen3-0.6B tied head ('en' p37, Run-16 uniform-S planes for the S2.0 screen, per-row-S INT8 copy, FP-model hidden state; `work/run32` regenerated, same picks) through tb_head2 on the new RTL; estimated: Yosys 0.33 (synth_xilinx xcup, ltp depth), not Vivado; measured: local CI wall time)
- Decision (unattended): the Run-35 next item (bs_refine timing, review finding 2) as the main item; DSP packing left for later; not a Saturday, so no digest (Week 3–4 digest Sat 26 Dec PM).

**Key numbers**
- Equivalence [sim]: bs_fp_mul / bs_fp_add / bs_fp_i2f (EX 0, −11) and s_x·2⁻⁴ = Run-31 functions on **600 000** operand sets, 0 mismatches.
- Before/after [sim]: **129 / 129 identical verdicts** (100 positive PASS on both; F1–F9 FAIL in the same 27 / 36 runs); Δ = **+14 / +15 cycles** with deterministic timing (49 runs), +10 … +21 under result back-pressure, tb_head2 +11 … +15.
- Real head, Run-36 RTL [sim, real weights]: greedy K 512 **798 721 cycles** (Run 35 798 706, +15), Gumbel K 128 T 0.7 **790 713** (790 699, +14); row 311 ' to', every tracker / refine / token word = golden.
- Faults [sim]: FAULT 10 (credit check off) FAIL 3 / 3 at result ready 3 %; FAULT 11 (g delay one cycle short) not observable (6 / 6 PASS; stage A holds a row's operands ≥ 9 cycles).
- Yosys [est]: bs_refine LUT levels **41 → 20**; operators 8 (fmul without its DSP product) / 8 (i2f) / 11 (fadd); LUT 7 776 → 10 140 (top-level LUT6 1 916 → 5 663, MUXF7 301 → 2 041; cause not found), FF 7 689 → 8 643, DSP 71 → 71.
- CI [meas, local]: part 4 23 / 27, part 2 19 / 3, 0 unexpected; part 4 +2 positive / +1 negative.

**Findings**
1. Stage B no longer has a single-cycle fp32 operation; the deepest remaining bs_refine path (20 levels [est]) is outside stage B.
2. Pipelining costs only latency (+13 cycles per row, ≈ +15 per head) because stage A delivers at most one row per 9 cycles.
3. Yosys reports +2.4 k LUT for the new version, all in the top level's multiplexers, not in the operators; Vivado must settle the area.

**Design changes** (A3 edited: version line, §6.6 new "Stage B pipeline (Run 36)" bullet, §10 Run-36 kit, §12; project and repo `docs/`): `rtl/bs_refine.sv` stage B = free-running 18-cycle pipeline of `bs_fp_mul` (3) / `bs_fp_i2f` (4) / `bs_fp_add` (7) + 8-entry result FIFO + credits, `f_q4` exact s_x·2⁻⁴, FAULT 10 / 11. Ports unchanged.

**New in this run:** de Dinechin & Pasca (FloPoCo, IEEE D&T 2011), Istoan & de Dinechin (DATE 2017, automated datapath pipelining), Harmonia (arXiv 2602.04595, BFP activations + 4-b KV), Hsieh et al. (arXiv 2512.24713, N:M sparse INT4 on FPGA).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** Run 37 = depth audit (bs_topk 13 → ≤ 10 levels, locate the 20-level bs_refine path, explain the Yosys LUT growth); Week 3–4 digest Sat 26 Dec PM.

**Repo:** pushed, commit d317eb2 (https://github.com/khalod55tat-dev/my-fyp/commit/d317eb237f7f12e37b48a44377a7d2e3e53efe4d) and a LOG-mirror follow-up. No catch-up needed (Run 35 complete at 253b1d9).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_refine.sv`, `rtl/README.md`
- sim: `sim/2026-12-24_run36_refine_pipe/` (README.md, analyse.py, charts.py, analysis.json, tables.md, cmp_results.txt, real_results.txt, fault_results.txt, equiv_results.txt, ci_local.txt, R36_2..R36_3 PNGs, `sv/` (run_cmp.sh, run_real.sh, run_faults.sh, tb_fp_equiv.sv, build_equiv.sh, fp_ref_funcs.svh, fp_pipe_modules.svh), `synth/` (synth.sh, run35/, run36/, run35_summary.txt, synth_summary.txt))
- CI: `scripts/ci_sv.sh` (part 4 +2 positive / +1 negative)
- tools: `tools/runs/r36_fig1.py`, `tools/report/figs_run36.json`
- diagrams: `diagrams/daily/R36_1_Refine_StageB_Pipeline_F6.{drawio,png}`
- reports: `research/reports/2026-12-24_Run36_AM_report.md`, `reports/BitSieve_Run36_2026-12-24_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-24_Run36_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 35 · 2026-12-23 · PM · Review left-overs (a) + (b): LM-head ready chain (credit FIFO in bs_gumbel) and the reduce sum pipeline

**Model** (simulated: Icarus Verilog 12, Run-12 randomised AXI BFM; the same 46 runs on the Run-35 RTL and on a `git worktree` of 3629fed (Run-34 RTL): tb_head2 (Run 32) 4 synthetic heads × 5 BFM settings, tb_core23 (Run 23) 2 matrices × scratchpad ready 100 / 70 / 30 %, tb_head (Run 29) 4 heads × port-B 100 / 40 %, tb_gumbel_rtl (Run 28 chain) 2 cases × tracker ready 100 / 60 / 20 % × input gaps 0 / 30 %; real = Qwen3-0.6B tied head ('en' p37, Run-16 uniform-S planes for the S2.0 screen, per-row-S INT8 copy, FP-model hidden state; `work/run32` regenerated, identical picks) through tb_head2 on the new RTL; estimated: Yosys 0.33 (synth_xilinx xcup, ltp depth, clock-enable fanout from a JSON netlist), not Vivado; measured: local CI wall time)
- Decision (unattended): the Run-34 next item (review left-overs (a) / (b)) as the main item; not a Saturday, so no digest (Week 3–4 digest Sat 26 Dec PM).

**Key numbers**
- Before/after [sim]: **46 / 46 PASS on both RTL versions** (tb_head2 20, tb_core23 6, tb_head 8, chain 12); Δ = **+2 cycles** with the deterministic BFM, −1.27 … +0.59 % with random BFMs (draws shift); chain tb without input gaps 0 / +1 cycle, with 30 % gaps **29–144 cycles shorter** (the FIFO absorbs bursts).
- Real head, Run-35 RTL [sim, real weights]: greedy K 512 **798 706 cycles** (Run 32 798 699), Gumbel K 128 T 0.7 **790 699** (790 712); row 311 ' to', every tracker / refine / token word = golden.
- Faults [sim]: bs_reduce FAULT 15 (R2 read not reserved) FAIL 4 / 4 with scratchpad back-pressure (PASS 2 / 2 without, as expected); bs_gumbel FAULT 7 (credit check off) FAIL 6 / 6.
- Yosys [est]: bs_gumbel largest clock-enable net **8 607 FF bits (adv, the tracker-driven stall) → 336** (key schedule, static during a head); 5 799 → 5 709 LUT + 13 RAM32M16; bs_reduce 586 → 595 LUT, 89 → 402 FF, 15 → 14 LUT levels; reduce → gumbel → topk longest path 16 levels both (fanout not modelled).
- CI [meas, local]: parts 1–4 34/32, 19/2, 2/5, 20/26, 0 unexpected; +1 positive (part 4) / +1 negative (part 2).

**Findings**
1. The tracker's ready no longer reaches the reduce or enables the noise unit's ≈ 8.6 k flip-flop bits in the same cycle, at +2 cycles per head and no output change on real Qwen3-0.6B data.
2. A free-running pipeline with a credit FIFO is not only a timing fix: under bursty input it is slightly faster than the global stall (−29 … −144 cycles in the chain tb).
3. LUT-level estimates cannot show the gain (fanout / routing); only Vivado can confirm 250 MHz (literature: 1.5–2× Fmax for the same change in HLS pipelines, Guo et al. DAC 2020).

**Design changes** (A3 edited: version line, §6.6 new "Ready chain and sum pipeline (Run 35)" bullet, §10 Run-35 kit, §12; project and repo `docs/`): `rtl/bs_reduce.sv` R2 pair sums + R3 add, reservation used + a1 + a2 < 4, FAULT 15; `rtl/bs_gumbel.sv` en = 1 lanes + 32 × 170-b output FIFO + credit counter, y_ready = !cnt[5], latency 30 → 31, FAULT 7 redefined. Ports unchanged.

**New in this run:** Guo et al. (DAC 2020, implicit broadcasts in FPGA HLS, skid-buffer pipelines +53 % Fmax), Murray & Betz (FPGA 2014, cost of latency-insensitive communication), Carloni (ENTCS 2006, back-pressure in latency-insensitive systems), Intel Hyperflex handbook (skid buffers / high-fanout clock enables).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** Run 36 = bs_refine timing (pipeline the single-cycle fp32 stage B, 41 LUT levels [est]) with the head regressions; elastic-pipeline audit of the other blocks (new BACKLOG item); Week 3–4 digest Sat 26 Dec PM.

**Repo:** pushed, commit 7790471 (https://github.com/khalod55tat-dev/my-fyp/commit/779047166ecac047e79ea029463cdc50a6d419bc) and a LOG-mirror follow-up. No catch-up needed (Run 34 complete at 3629fed).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_reduce.sv`, `rtl/bs_gumbel.sv`, `rtl/README.md`
- sim: `sim/2026-12-23_run35_ready_chain/` (README.md, analyse.py, charts.py, analysis.json, tables.md, cmp_results.txt, tgc_results.txt, real_results.txt, fault_results.txt, ci_local.txt, R35_2..R35_3 PNGs, `sv/` (run_cmp.sh, run_tgc.sh, run_real.sh, run_faults.sh), `synth/` (synth.sh, fanout.sh, fanout.py, chain_top.sv, run34/, run35/))
- CI: `scripts/ci_sv.sh` (part 2 +1 negative, part 4 +1 positive)
- tools: `tools/runs/r35_fig1.py`, `tools/report/figs_run35.json`
- diagrams: `diagrams/daily/R35_1_LMHead_Ready_Chain_F6.{drawio,png}`
- reports: `research/reports/2026-12-23_Run35_PM_report.md`, `reports/BitSieve_Run35_2026-12-23_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-23_Run35_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 34 · 2026-12-23 · AM · Firmware runs of the one-descriptor LM head on bs_soc (pass-2 CSRs, bounds, real head)

**Model** (simulated: Icarus Verilog 12, new `tb_soc_refine` = `rtl/bs_soc.sv` (PicoRV32 + bs_pcpi + CSRs at 0x1100_0000 incl. RQ_BASE / RSC_BASE / RSX / RINVT + bs_core REFINE = 1) with only the 4 HP ports modelled (Run-12 randomised AXI BFM: nominal seeds 1 / 2, harsh seed 7, real seed 7 tb defaults); C firmware `fw/main_refine.c` (riscv64-unknown-elf-gcc 13.2, rv32i); inputs synthetic (the four Run-32 synthetic heads packed at 8 MB offsets in one DDR image, random pass-2 records) and real (Qwen3-0.6B tied head, Run-16 uniform-S planes for the S2.0 screen, per-row-S INT8 copy for pass 2, FP-model hidden state, prompt 'en' position 37; work/run32 regenerated this run, identical picks); golden = Run-32 vectors)
- Decision (unattended): the Run-32/33 next item (firmware run of the one-descriptor head) as the main item. The container restarted once during the run (the first real Gumbel run was killed and rerun; results unaffected).

**Key numbers**
- Synthetic 7-record program [sim]: **PASS** at seeds 1 / 2 and harsh BFM: misaligned RQ_BASE → rejected (status 0x7, 0 reads, 0 words, JOBS 0); k64 greedy row 584; g16 Gumbel T 0.7 (new seed, rk_ok after 1 poll) row 666; **k256 with y_dst 7 678 (results end at the last scratchpad word) accepted, y_dst 7 679 rejected** (Run-33 bounds); g128 Gumbel T 1.5 row 720; k64 again with RINVT / Gumbel CSRs left set = record 1 (same check word). BEATS = pass 1 + 65 K, AXI reads = pass 1 + 5 K in every record; bs.run → wait 10 522–16 874 cycles nominal, 16 133–26 247 harsh.
- Real head from firmware [sim, real weights]: greedy K 512 **798 321 cycles bs.run → bs.wait (3.19 ms)**, pass 2 10 590, row 311 ' to', z 20.1245 (Run-32 bs_core tb 798 699 / 10 595); Gumbel K 128 T 0.7 **790 504 cycles (3.16 ms)**, pass 2 2 770, row 311 (Run 32: 790 712 / 2 766); RSC_BASE + 8 → rejected. Every tracker / refine / token word = golden, each once.
- Faults [sim]: FAULT_CSR 5 (RQ_BASE ignored), 6 (RSC_BASE → RQ_BASE), 7 (RSX ignored), 8 (RINVT ignored; caught only at the first Gumbel record) **4 / 4 FAIL**.
- Control [sim]: 156 CPU cycles per record with the four pass-2 CSRs, 295 with new seed + TOK / GSCALE / GSH, bs.cfg + bs.run 14; ≤ 309 per record (< 0.04 % of a real head).

**Findings**
1. The complete LM head (screen, top-K, INT8 refine, token) runs from C firmware as one hardware command, bit-exact on synthetic programs and the real Qwen3-0.6B head; firmware adds nothing measurable to the Run-32 head time.
2. The Run-33 bounds check works with refine results: a K 256 result region that ends exactly at word 8 191 runs, one word further is rejected.
3. Monitor registers 12–15 keep the last *accepted* head descriptor's values after a rejected descriptor (counters 0–11 read 0): firmware must detect rejection from the bs.wait status (A3 §7.4 rule; no RTL change).

**Design changes** (A3 edited: version line, §7.4 step 7, §10 Run-34 kit, §11 item 4, §12; project and repo `docs/`): none to the datapath / interfaces; `rtl/bs_soc.sv` FAULT_CSR 5–8 (verification only). CI part 3 +1 positive / +2 negative.

**New in this run:** SECDA-LLM (Univ. Glasgow, KV260 llama.cpp offload accelerator, up to 2.4× vs the board CPU), CHESSY (arXiv 2604.10093, SystemC + FPGA hybrid emulation of a RISC-V SoC, up to 2500× vs RTL sim), SpeedLLM (HPDC 2025, U280), He et al. (arXiv 2603.29002, top-k retrieval on an Alveo next to a GPU).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** Run 35 = review left-overs (a)/(b): register the bs_topk → bs_gumbel → bs_reduce ready chain and the reduce's 4-way sum, re-run the head regressions; then bs_refine fp32 pipelining; Week 3–4 digest Sat 26 Dec PM.

**Repo:** pushed, commit b1f009f (https://github.com/khalod55tat-dev/my-fyp/commit/b1f009fa1c77c550fc9951fab27f3c0cb6f8330c) and a LOG-mirror follow-up. No catch-up needed (Run 33 complete at edc6c69).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_soc.sv` (FAULT_CSR 5–8)
- sim: `sim/2026-12-23_run34_soc_refine/` (README.md, gen_soc_refine.py, analyse.py, charts.py, analysis.json, tables.md, sv_results.txt, `mb/` (mailbox logs), R34_2..R34_3 PNGs, `fw/` (main_refine.c, build.sh), `sv/` (tb_soc_refine.sv, build.sh, run_sv.sh), `vectors/syn_soc/` (fw.hex, fw_data.h, expected files; ddr.hex / rfd.hex regenerated))
- CI: `scripts/ci_sv.sh` (part 3: +1 positive, +2 negative)
- tools: `tools/runs/r34_fig1.py`, `tools/report/figs_run34.json`
- diagrams: `diagrams/daily/R34_1_Firmware_OneDescriptor_Head_F6.{drawio,png}`
- reports: `research/reports/2026-12-23_Run34_AM_report.md`, `reports/BitSieve_Run34_2026-12-23_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-23_Run34_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 33 · 2026-12-22 · PM · Review follow-ups: CI in 4 parallel parts, one-adder pipelined lane, scratchpad bounds check

**Model** (simulated: Icarus Verilog 12, Run-21 `tb_engine` and Run-23 `tb_core23` (Run-12 randomised AXI BFM), Run-32 RTL (commit 328cb23) vs Run-33 RTL; inputs synthetic (Run-8 / Run-20 relocated, STREAM, review fuzz generator) and the committed real Qwen3-0.6B Run-8 cases (L0 qkv N3.0, L13 o N3.5, L27 down S2.5); model: exhaustive Python check of the lane update; measured: local CI wall time and the GitHub Actions run list; estimated: Yosys 0.33, not Vivado)
- Decision (unattended): the 22-Dec independent review (`claude/fyp2/daily/2026-12-22_Review_Opus56.md`) found CI cancelled at 20 min since Run 30, a lane ≈ 31 % larger than needed, and silent scratchpad wrap; Run 33 acts on these three findings (cheap, in-repo; Vivado is Khalid's). The Run-32 next item (firmware run of the one-descriptor head) moves to Run 34. No new real-head runs (no weights downloaded this run). The fuzz was stopped after 17 of 40 planned cases for time.

**Key numbers**
- CI [meas, local, 2 CPUs]: part 1 (Runs 8–22) 285 s, 34 / 32 checks; part 2 (Runs 23 + 26 + bounds) 229 s, 19 / 2; part 3 (Run-24 SoC firmware layer) 1 784 s (shared CPU), 1 / 3; part 4 (Runs 27–32) 425 s, 20 / 26; **74 positive + 63 negative, 0 unexpected**. GitHub before: 10–11 min to Run 28, 19.9 min Run 29, cancelled at 20.3 min for 48a9020 / 730d2e9 / 328cb23 / d17ea66.
- Lane [model]: **33 562 624 updates, 0 mismatches** (plane × code × x × sign × fresh × 4 096 words). [sim]: **26 / 26** Run-33 runs bit-exact (14 tb_engine base, 9 real Run-8 runs nominal / harsh / ideal, 3 tb_core23 chains with scratchpad ready 80 %), lane faults 7–9 caught, **17 / 17** bs_core fuzz cases (seeds 100–116); cycles +2 in 18 runs, +0 in 3 STREAM runs, −25 … +25 in 5 runs where random draws shift (≤ 0.14 %). Icarus ≈ 30 % slower on the new lane (simulator only).
- Yosys [est]: lane block **11 286 → 7 769 LUT**, 599 → 2 014 FF, levels 14 → 14 (pipelining not visible in the estimate); bs_ctrl 1 159 → 1 250 LUT (bounds check), levels 20.
- Bounds [sim, tb_core23 syn_m1_d256]: BAD 9 (y_dst 0xFE00) and BAD 10 (x_src 0xFFF0) **FAIL on Run 32** (descriptor ran, 392 reads, y wrapped / descriptors read as x), **PASS on Run 33** (rejected in 11 cycles, nothing read or written), FAIL again with FAULT_CTL 14 (check off); BAD 11 (y_dst 0x1E00, SPY 8 192) PASS; 4-tile qkv at SPY 8 192 and the 2-descriptor chain PASS.

**Findings**
1. The review's one-adder lane is a pure win in the estimate (−3.5 k LUT per slice, ≈ −14 k over 4 slices) at +2 cycles per matrix and +1.4 k FF per slice; whether it helps 250 MHz needs Vivado (LUT levels unchanged in Yosys).
2. Before Run 33 a descriptor with a y or x region past the scratchpad ran to completion and silently corrupted x / descriptors / results; now it is a rejected descriptor like the Run-23 checks.
3. CI had been red (cancelled) for four runs whose reports listed new CI checks; the split restores a passing signal; the Run-24 SoC firmware layer is the long pole (part 3).

**Design changes** (A3 edited: version line, §6.5 one-adder lane bullet, §7.1 "Scratchpad bounds" paragraph, §10 Run-33 kit + CI parts, §11 item 4 note, §12; project and repo `docs/`)
- §6.5: S1 → SA → SB → SC, one 25-b add per lane, a = ((o ≪ 1 | 1) + (dr ≪ 1 | nr)) ≫ 1. §7.1: y_end / x_end ≤ SPY / SPX (bs_soc 8 192 / 16 384), FAULT_CTL 14. bs_lanes ports unchanged; bs_ctrl / bs_core gain parameters only.

**New in this run:** Geens et al. (KU Leuven, arXiv 2604.25183, LUT-based MatMul gains little with INT8 activations), SA4 (FPL 2024, 6 × 4-b products per DSP48E2, naive integration LUT-bound), cocotb CI on GitHub Actions (2023), HDLRegression (FDF CERN 2025).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** Run 34 = firmware run of the one-descriptor LM head on bs_soc (also checks the 8 Ki bounds with K 512 refine results); then bs_refine fp32 pipelining (review finding 2) and the topk → gumbel → reduce ready chain; Week 3–4 digest Sat 26 Dec PM.

**Repo:** pushed, commit 64a975d (https://github.com/khalod55tat-dev/my-fyp/commit/64a975d042c73afaace0ad79a6379dea21ae30a7) and a LOG-mirror follow-up. No catch-up needed (Run 32 complete at ec8d335; review commit d17ea66 present).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_lanes.sv` (one-adder pipeline), `rtl/bs_ctrl.sv` (SPY / SPX bounds, FAULT 14), `rtl/bs_core.sv` (SPY / SPX), `rtl/bs_soc.sv` (8 192 / 16 384), `rtl/README.md`
- sim: `sim/2026-12-22_run33_review_fixes/` (README.md, run_bounds.sh, run_lane.sh, lane_equiv.py, fuzz_core.py, analyse.py, charts.py, analysis.json, tables.md, bounds_results.txt, lane_results.txt, fuzz_results.txt, lane_equiv.json, ci_local.txt, gh_runs_before.tsv, R33_2..R33_3 PNGs, `synth/` (synth.sh, *_stat.txt, *_depth.txt)); `sim/2026-12-14_run23_astra_port/sv/tb_core23.sv` (+BAD 9–11, SPY, -DA33), `build23.sh`
- CI: `scripts/ci_sv.sh` (PART=1..4, +3 positive / +1 negative), `.github/workflows/sv-regression.yml` (4-part matrix, 45 min)
- tools: `tools/runs/r33_fig1.py`, `tools/report/figs_run33.json`
- diagrams: `diagrams/daily/R33_1_Review_Fixes_Lane_Pipeline_F6.{drawio,png}`
- reports: `research/reports/2026-12-22_Run33_PM_report.md`, `reports/BitSieve_Run33_2026-12-22_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-22_Run33_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 32 · 2026-12-22 · AM · Two-pass LM head in one bs_core descriptor (bs_refine wired in, refine_en)

**Model** (simulated: Icarus Verilog 12, `tb_head2` = `rtl/bs_core.sv` with REFINE = 1 (blocks 1–7 + 9 + 10 + 11) on the Run-12 randomised AXI BFM (nominal seeds 3 / 5 / 7 / 11, ideal 100 % / fixed 40, harsh 30 % / 40 % / 100–400 + port-B ready 40 %); inputs synthetic (d_in 1 024, 2–3 tiles with garbage padding rows, random pass-2 records incl. 50 % fp16-subnormal S_i; K 16 / 64 / 128 / 256, greedy + Gumbel) and real (Qwen3-0.6B tied head, Run-16 uniform-S planes for the S2.0 screen, Run-16 per-row-S INT8 copy for pass 2, FP-model final hidden state, 'en' p37 and 'code' p35, greedy K 512, Gumbel K 128 at T 1.0 / 0.7, seed 1918111009080100); measured: golden full-INT8-head picks; estimated: Yosys 0.33 glue with sub-blocks as black boxes, not Vivado)
- Decision (unattended): the Run-31 next item (bs_refine in bs_core) as the main item; descriptor bit w0.refine_en[6]; pass-2 parameters as CSRs (RQ_BASE, RSC_BASE, RSX, RINVT at 0x1100_0018–0x24) because all 8 descriptor words are used by head descriptors; firmware run on bs_soc left for Run 33.

**Key numbers**
- Regression [sim]: **24 / 24 positive runs bit-exact** (20 synthetic = 4 cases × 5 BFM settings; 4 real), every tracker word, refine word {row, z} and both token words, each address once; BEATS_TOTAL = pass 1 + 65 K, AXI_TXN = pass 1 + 5 K, BEATS_PLANNED = pass 1; 4 / 4 bad refine descriptors / CSRs rejected; 2 / 2 pass-2 SLVERR runs clean (err, irq, JOBS 1, no token word); planted faults FAULT_CTL 9–13 **6 / 6 caught**. CI +3 positive / +3 negative.
- Real head, one descriptor [sim]: greedy K 512 'en' **798 699 cycles = 3.19 ms per token** (Run 29 pass 1 alone 793 437; pass 1 + Run-31 pass 2 in series 804 025), 'code' 798 825 (793 551 / 804 139); Gumbel K 128 T 1.0 790 690 (789 029 / 791 774), T 0.7 790 712; pass 2 10 595 cycles at K 512 (20.7 per row), 2 747 at K 128; refine words start 221 cycles after the engine finishes; **343 cycles after the last tracker word**; the tracker's output is now paced by pass 2 (≈ 20 cycles per row; sorted output 10.3 k cycles instead of 5.3 k, all inside pass 2).
- Tokens [meas, golden; RTL bit-exact]: row 311 ' to' ('en' greedy, Gumbel T 1.0 and 0.7), row 2750 ' values' ('code'); = full INT8 head's pick (same noise) 4 / 4.
- Synthetic pass-2 cycles per row [sim]: ideal 16.5–17.2 (K ≥ 64), nominal 21–23, harsh 42–45.
- Yosys [est]: bs_core glue + bs_ctrl 1 486 → 1 987 LUT, 933 → 1 089 FF (+501 / +156); bs_refine itself ≈ 7.8 k LUT, 71 DSP (Run 31).

**Findings**
1. The whole two-pass LM head runs from one descriptor in RTL; pass 2 adds only 0.66 % to pass 1 because it overlaps the tracker's sorted output, which no longer costs anything on its own.
2. The tracker emits extract-min (smallest key first, address y_dst + K − 1 first); Run 31 assumed descending list order. bs_core writes the k-th refine word at y_dst + 2K − 1 − k, so refine word i belongs to tracker word i.
3. A busy flag that drops with the done pulse let RUN end before the token words under port-B back-pressure (found at SBR 40); fixed by holding busy through done. The first two real runs used the pre-fix RTL at port-B ready 100 % (outputs unaffected); the 'code' and T 0.7 runs used the final RTL.

**Design changes** (A3 edited: version line, §3 CSR row, §6.6 new "Both passes in one descriptor" bullet, §7.1 w0 refine_en[6], §10 Run-32 kit, §11 item 4, §12; project and repo `docs/`)
- §7.1 w0.refine_en[6] (topk_en only); §6.6 x snoop on port A, tracker → refine row hand-off, HP-port mux after the engine is done, sk arbitration tracker > refine > token, result words y_dst + K + i / 2K / 2K + 1, RUN waits for pass 2; §3 pass-2 CSRs in bs_soc; new checks (refine_en without topk_en / unit, d_in ≠ 1024, misaligned bases). `bs_gumbel` exports its round keys (rk_o). No other block change.

**New in this run:** AMD WP486 (two INT8 products per DSP48E2), DSP-Packing (2203.11028), Arithmetic packing on DSP48E2 (2606.11065), Cruella (2611.27323).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** firmware run of the one-descriptor head on bs_soc (CSR writes, refine_en descriptor, token in the mailbox, one real head from firmware, CSR faults); then the pipelined fp32 stage / DSP packing; Week 3–4 digest Sat 26 Dec PM.

**Repo:** pushed, commit 328cb23 (https://github.com/khalod55tat-dev/my-fyp/commit/328cb238bfd7f3d0fb9dc318d72e46f74bf52c28) and a LOG-mirror follow-up. No catch-up needed (Run 31 was complete at f8e2b3e). Run-30 tb_soc_head (synthetic) re-run with the new bs_soc: PASS.

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_core.sv` (REFINE, rf_* ports, faults 9–13), `rtl/bs_ctrl.sv` (refine_en + checks), `rtl/bs_gumbel.sv` (rk_o), `rtl/bs_soc.sv` (CSRs 0x18–0x24); build scripts of Runs 22 / 23 / 24 / 29 / 30 (+ bs_refine.sv)
- sim: `sim/2026-12-22_run32_refine_core/` (README.md, gen_vectors.py, analyse.py, charts.py, analysis.json, tables.md, sv_results.txt, cycles.csv, gen_real.log, R32_2..R32_3 PNGs, `vectors/` (syn_rf_k64, syn_rf_g16, syn_rf_k256, syn_rf_g128, syn_summary.json, real_summary.json), `sv/` (tb_head2.sv, build.sh, run_sv.sh), `synth/` (synth.sh, bs_core_run31.sv, bs_ctrl_run31.sv, *_stat.txt, synth_summary.txt))
- CI: `scripts/ci_sv.sh` (+3 positive, +3 negative)
- tools: `tools/runs/r32_fig1.py`, `tools/report/figs_run32.json`
- diagrams: `diagrams/daily/R32_1_TwoPass_Head_One_Descriptor_F6.{drawio,png}`
- reports: `research/reports/2026-12-22_Run32_AM_report.md`, `reports/BitSieve_Run32_2026-12-22_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-22_Run32_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 31 · 2026-12-21 · AM · LM-head pass 2 in RTL (block 11, `rtl/bs_refine.sv`)

**Model** (simulated: Icarus Verilog 12, `tb_refine` = new `rtl/bs_refine.sv` (+ `bs_gnu_ks` for the round keys) on the 4 HP ports of the Run-12 randomised AXI BFM (nominal seeds 1–3, harsh seed 7 = ARREADY 40 % / RVALID 50 % / latency 100–400, ideal = 100 % / fixed 40), row list paced like the tracker (+RLP / +RLG), random result ready; inputs synthetic (4 096 random rows, ties, x = 0, max |y2|, fp16-subnormal S_i, Gumbel) and real (Qwen3-0.6B tied head, Run-16 per-row-S INT8 copy, FP-model final hidden states, prompts 'en' p37/19/4 and 'code' p35/18, S2.0 screen + golden tracker order, greedy K 512, Gumbel K 128 at T 0.7 / 1.0 / 1.5, seed 1918111009080100, TOK = position); measured: fp16 S_i statistics on real weights; estimated: Yosys 0.33 (share pass skipped), not Vivado)
- Decision (unattended): the Run-29/30 next item (VU pass 2 in RTL) as the main item, built as block 11 beside the engine (the VU has no RTL; pass 2 needs only the idle HP ports); row-copy layout split so every row is one aligned 256-B read per port + one 16-B scale beat. bs_core integration is next. The 18 Dec PM – 20 Dec PM runs did not happen (no log entries), so this is Run 31 and the Week-3 digest moves to Sat 26 Dec PM (combined Week 3–4).

**Key numbers**
- Regression [sim]: **100 / 100 positive runs PASS** (33 synthetic = 11 cases × 3 seeds, 22 stress, 16 perf incl. OUT 4, 28 real = 14 cases × nominal / harsh), every {row, z} word and the pick bit-exact; planted faults F1–F9 **9 / 9 caught** (F5 only with ties, F6 only in Gumbel, F9 only with subnormal S); RRESP error flagged 2 / 2. CI +3 positive / +3 negative.
- Time [sim]: **16.36 cycles per row** with ideal ports (port bound 16.25), 20.7 nominal; **K 512 10 588 cycles = 42.4 µs per token** (harsh 17 615 = 70.5 µs), **K 128 2 745 = 11.0 µs** (A3 estimate ≈ 13 µs); 1.3 % of the head (pass 1 3.17 ms), 0.26 % of a 62 tok/s token; ≤ 4 outstanding reads → 2.2× slower. Row-list periods 1–20 cycles: 10 588–10 675 cycles (flat), 25: 12 964 → pass 2 can consume the tracker's extracts (10 cycles per row at K 512) and hide the 5.3 k-cycle sorted output (≈ 21 µs per token [est]).
- Real head [sim + golden]: picks ' to' (311) at 'en' p37 in greedy and Gumbel T 0.7 / 1.0 / 1.5 (z 20.124514, then ' from' 19.42, ' by' 18.25); pick = full INT8 head pick (same noise) in 14 / 14 cases [meas, golden]; |y2| ≤ 2^26 on real data (synthetic max 33 b).
- fp16 S_i [meas, real weights]: **70.9 % of the head's per-row S_i are fp16 subnormals**, layers 0 / 13 / 27: 37.5–86.8 %; S·2¹⁰ storage would change weight-error energy by −0.020 … +0.033 %. The first RTL mis-converted subnormal fp16 (every real z exactly 2× off); fixed, F9 added.
- Yosys [est]: ≈ 7.8 k LUT, 7.7 k FF, 71 DSP48E2 (64 for the INT8 MACs), 1 RAMB36, 40 RAM32M16; **41 LUT levels** (single-cycle behavioural fp32 in stage B).

**Findings**
1. The whole two-pass LM head now exists in RTL (pass 1 Runs 27–30, pass 2 Run 31) and is bit-exact on real Qwen3-0.6B data; pass 2 is port-bound at 1 040 B per row and costs 1.3 % of the head at K 512.
2. Most per-row FP16 super-scales of Qwen3-0.6B are fp16 subnormals: harmless for quality, but every fp16 → fp32 conversion in the VU / pass 2 must keep subnormals (an FTZ input mode would zero ≈ 70 % of rows).
3. Pass 2 tolerates any row-list period ≤ 20 cycles, so streaming the tracker's extracts into it removes the only exposed tracker cost.

**Design changes** (A3 edited: version line, §5 Run-31 layout bullet, §6.6 pass-2 RTL bullet, §7.5 final-scale conversion rule, §10 Run-31 kit, §11 item 4, §12; project and repo `docs/`)
- §5: row-major copy = Q region (row r at q_base + 1 024 r) + scale region (row r at sc_base + 16 r: s8 × 8, S_i fp16), 1 040 B per row (A3.1 1 034-B record not fetchable with aligned reads). §6.6: pass 2 = block 11 beside the engine; read schedule Q chunk c → port c, scale beat → port k mod 4. §7.5: fp16 → fp32 of S_i exact including subnormals. No change to blocks 1–10 / bs_core.

**New in this run:** OCP MX spec v1.1.0 (E8M0 scales), Fasoli et al. (2601.19026, scale dynamic range in MX formats), FIGFLEX (2610.30480), NanoSpec (2605.26444).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** bs_refine in bs_core (pass-2 descriptor / CSR fields, HP-port mux, row list straight from bs_topk, firmware pass 1 + pass 2 → token on the real head); pipelined fp32 operators; Week 3–4 digest Sat 26 Dec PM.

**Repo:** pushed, commit 730d2e9 (https://github.com/khalod55tat-dev/my-fyp/commit/730d2e96ff2145d75d9111251075d0c81c00ef2e) and a LOG-mirror follow-up. No catch-up needed (Run 30 was complete at 8cee65d).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_refine.sv` (new), `rtl/README.md`; model: `model/golden/bitsieve_a3.py` (refine_records / refine_reads / refine_ref)
- sim: `sim/2026-12-21_run31_vu_pass2/` (README.md, gen_vectors.py, s_subnormal.py, analyse.py, charts.py, analysis.json, tables.md, s_subnormal.json, sv_results.txt, cycles.csv, gen_real.log, R31_2..R31_3 PNGs, `vectors/` (11 syn cases, syn_summary.json, real_summary.json), `sv/` (tb_refine.sv, build.sh, run_sv.sh), `synth/` (synth.sh, *_stat.txt, *_depth.txt, synth_summary.txt))
- CI: `scripts/ci_sv.sh` (+3 positive, +3 negative)
- tools: `tools/runs/r31_fig1.py`, `tools/report/figs_run31.json`
- diagrams: `diagrams/daily/R31_1_LMHead_Pass2_Refine_F6.{drawio,png}`
- reports: `research/reports/2026-12-21_Run31_AM_report.md`, `reports/BitSieve_Run31_2026-12-21_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-21_Run31_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 30 · 2026-12-18 · AM · Gumbel CSRs in the bs_soc CPU map + firmware LM-head runs (greedy / Gumbel / rejected)

**Model** (simulated: Icarus Verilog 12, `tb_soc_head` = `rtl/bs_soc.sv` (PicoRV32 + bs_pcpi + new CSR block + bs_core with blocks 9–10) with only the 4 HP ports modelled (Run-12 randomised AXI BFM, nominal seeds 1–3, harsh seed 7; real seed 7 tb defaults); C firmware `fw/main_head.c` (riscv64-unknown-elf-gcc 13.2, rv32i); inputs synthetic (the Run-29 synthetic heads regenerated, asserted = Run-29 topk.hex; 3 heads in one DDR image) and real (Qwen3-0.6B tied head, Run-16 uniform-S planes, FP-model hidden state, prompt 'en' position 37, S2.0; Run-29 cases regenerated); estimated: Yosys 0.33 bs_soc glue with bs_core / picorv32 / bs_pcpi black boxes, not Vivado)
- Decision (unattended): the Run-29 next item (Gumbel CSRs in the CPU map + firmware head run) as the main item; VU pass 2 next.

**Key numbers**
- Synthetic program [sim] (6 records: Gumbel descriptor before any GSEED → rejected; S2.0 K 64 greedy; new GSEED + TOK t, S2.0 Gumbel K 16; TOK t + 1 only; N3.0 Gumbel K 32 n_pad 1000; greedy again with the CSRs set): **PASS** at seeds 1 / 2 / 3 (79 249–79 272 cycles) and harsh BFM (95 786); every result word = golden (set, order, once); TOK-only change gives a different golden top-16 (1 row shared), bit-exact; greedy with CSRs set = record 1.
- Real head from firmware [sim, real]: greedy S2.0 K 512 **793 482 cycles**, Gumbel T = 1 K 128 **788 812 cycles** from bs.run to the bs.wait return (**3.17 / 3.16 ms per token** at 250 MHz; Run-29 bs_core tb 793 437 / 789 029); 2 517 504 beats / 157 344 reads (= golden); inserts 1 595 / 527 (= Runs 27–29); top row 311 in both modes; pre-seed Gumbel descriptor rejected (err + irq, 0 beats, JOBS 0).
- Control on the PicoRV32 [sim]: 33-cycle loop baseline, TOK / GSCALE / GSH +60, new seed + rk_ok poll +80 (rk_ok set at the first poll), bs.cfg + bs.run 14–21 cycles → 47–198 cycles per head record (≤ 0.03 % of a real head).
- Faults [sim]: FAULT_CSR 1 (HI write without key-schedule start), 2 (TOK ignored), 3 (GSEED halves swapped), 4 (GSH → GSCALE) and FAULT_PCPI 1–3: **7 / 7 FAIL**. CI 65 positive / 56 negative, 0 unexpected.
- Yosys [est]: bs_soc glue 968 → 1 171 LUT, 39 → 175 FF (**+203 LUT / +136 FF**), 32 RAMB36 unchanged.

**Findings**
1. The LM-head pass 1 is now firmware-controlled end to end: CSRs, PCPI start, tracker registers; nothing in the head path is tied off.
2. TOK alone re-draws the noise; a re-seed is needed only per seed, and the 21-cycle key schedule finishes before the first poll.
3. Firmware control is negligible next to a real head (≤ 198 cycles vs ≈ 790 k).

**Design changes** (A3 edited: version line, §3 address map row 0x1100_0000, §7.1 Run-30 CSR paragraph, §7.4 step 7, §10 Run-30 kit, §11 item 4, §12; project and repo `docs/`)
- 0x1100_0000 for the PicoRV32: 0x00 GSEED_LO, 0x04 GSEED_HI (key-schedule start one cycle after the write), 0x08 TOK, 0x0C GSCALE, 0x10 GSH, 0x14 GSTAT {busy, err, seeded, rk_ok} (RO); writes wait while busy. bs_core unchanged. PS AXI-Lite view not built yet.

**New in this run:** PeakRDL-regblock (SystemRDL → SV CSR block with AXI4-Lite), SLED (2506.09397, edge speculative decoding), Verilator 5 timing support; BASIL still not found (not cited).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** VU pass 2 in RTL (K rows via STREAM / `bs_refine_agu`, INT8 MACs, final scale, greedy / Gumbel pick); Week-3 digest Sat 19 Dec PM.

**Repo:** pushed, commit 48a9020 (https://github.com/khalod55tat-dev/my-fyp/commit/48a9020ba3ee0ac8f249308fa2795bc53ca3e29f) and a LOG-mirror follow-up. No catch-up needed (Run 29 was complete at 78abec6).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_soc.sv` (CSR block, FAULT_CSR), `rtl/README.md`
- sim: `sim/2026-12-18_run30_soc_head/` (README.md, gen_head_soc.py, analyse.py, charts.py, analysis.json, tables.md, sv_results.txt, `mb/` (mailbox logs), R30_2..R30_3 PNGs, `fw/` (main_head.c, build.sh), `sv/` (tb_soc_head.sv, build.sh, run_sv.sh), `vectors/` (syn_soc incl. ddr.hex + fw.hex, real_soc without the image), `synth/` (synth.sh, bs_soc_run29.sv, *_stat.txt))
- CI: `scripts/ci_sv.sh` (+1 positive, +2 negative)
- tools: `tools/runs/r30_fig1.py`, `tools/report/figs_run30.json`
- diagrams: `diagrams/daily/R30_1_SoC_Gumbel_CSRs_Firmware_Head_F6.{drawio,png}`
- reports: `research/reports/2026-12-18_Run30_AM_report.md`, `reports/BitSieve_Run30_2026-12-18_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-18_Run30_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 29 · 2026-12-17 · PM · LM-head pass 1 in bs_core (top-K tracker + Gumbel noise unit integrated)

**Model** (simulated: Icarus Verilog 12, `tb_head` = new head testbench of `rtl/bs_core.sv` (blocks 1–7 + 9 + 10) with the Run-12 randomised AXI BFM (ARREADY 70 %, RVALID 80 %, latency 40–160; harsh 100–400 with port-B ready 40 %); inputs real (Qwen3-0.6B tied head, Run-16 uniform-S planes packed as full 149-tile DDR images, FP-model final hidden state of the Run-27 prompts 'en' p37 / 'code' p35, S2.0 screen; Gumbel T = 1, seed 1918111009080100, TOK = position) and synthetic (4 head descriptors with large garbage rows in the padding); estimated: Yosys 0.33, not Vivado)
- Decision (unattended): the Run-28 next item (bs_gumbel → bs_topk in bs_core) as the main item; the full 149-tile head simulated (≈ 20 CPU-minutes per run) rather than a cut-down head. The N3.0 K = 128 real case was first run with a too-small testbench memory (157 MB image > 2^23 words), killed after 59 CPU-minutes and restarted with MAXW = 2^24; not counted.

**Key numbers**
- Real full head [sim]: S2.0 K = 512 'en' / 'code' and S2.0 + Gumbel K = 128 'en' **bit-exact** (every result word = golden top-K, set and order); 2 517 504 beats and 157 344 reads (= golden); done at 793 437 / 793 551 / 789 029 cycles = **3.17 / 3.17 / 3.16 ms per token at 250 MHz** (Run-17 model: 2.63 nominal / 3.56 pessimistic); port utilisation 0.79; noise unit +30 cycles; sorted output 5.3 k cycles (K 512) / 1.1 k (K 128) after the last y; inserts 1 595 / 1 503 / 527 (= Run 27/28); reduce held 9.9 k / 10.1 k / 2.5 k cycles, never the last tile.
- Synthetic [sim]: 16 / 16 PASS (2 seeds, harsh BFM + port-B 40 %, port-B 70 % + PREWAIT); invalid head descriptors B1–B9 9 / 9 rejected (err, irq, no read / write, JOBS 0); faults F4 (no noise), F5 (n_pad ignored), F6 (RUN ends before the tracker), F8 (result address + 1) caught; F7 (START does not wait for rk_ok) not observable (first y reaches the noise unit thousands of cycles after the 21-cycle key schedule). CI 64 positive / 54 negative checks, 0 unexpected (incl. tb_soc with the changed bs_soc).
- Yosys [est]: bs_ctrl 1 149 LUT / 906 FF with the head fields (Run 28 in the same recipe 1 251 / 899), 20 levels (64-b counters).

**Findings**
1. The LM-head pass 1 runs as one descriptor in RTL from x in the scratchpad to the top-K rows, bit-exact on the real Qwen3-0.6B head; the tracker and noise unit cost 30 cycles + the sorted output on top of the engine.
2. RTL pass-1 time under the randomised BFM (3.17 ms) lies between the Run-17 cycle model's nominal and pessimistic bounds.
3. The START wait for rk_ok is a safety interlock only; no reachable timing makes it matter.

**Design changes** (A3 edited: version line, §6.6 new "In bs_core (Run 29)" bullet, §6.7 RUN condition, §7.1 w6 row + head-field checks, §7.3 registers 12–15, §10 Run-29 kit, §11 item 4, §12; project and repo `docs/`)
- §7.1: **w6[31:16] = n_pad** for topk_en descriptors (n_rows = 1024·n_tiles − n_pad; Qwen3 head 640), chain pointer = w6[15:0]; new checks (blk_en, topk + STREAM, log2K ∉ 1..9, n_pad > 1023, n_tiles > 256, K > n_rows, TOPK = 0, gumbel without topk / GSEED). §6.6: y stream → bs_gumbel → bs_topk, result words through a new `sk_*` port at y_dst + i; Gumbel CSRs as bs_core ports; §7.3 registers 12 TOPK_CAND, 13 TOPK_INS, 14 TOPK_STALL, 15 TOPK_CYC. No change to blocks 1–6, 9, 10.

**New in this run:** TeLLMe (2504.16266, KV260 ternary, LM head on the attention hardware), HADES (2412.19925, speculative accept/resample in Verilog), compiler-assisted speculative sampling on an edge SoC (2602.08060); BASIL still unverified.

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** Gumbel CSRs in the bs_soc CPU map + firmware head run (greedy and Gumbel), then VU pass 2 RTL; finish the N3.0 head run; Week-3 digest Sat 19 Dec PM.

**Repo:** pushed, commit 6f1464c (https://github.com/khalod55tat-dev/my-fyp/commit/6f1464cd2fe2451d84d168043bd41d2687ed9015) and a LOG-mirror follow-up. No catch-up needed (Run 28 was complete at b186fe8).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_core.sv`, `rtl/bs_ctrl.sv`, `rtl/bs_soc.sv`, `rtl/README.md`; build scripts of Runs 22 / 23 / 24 (+ bs_gumbel, bs_topk)
- sim: `sim/2026-12-17_run29_head_core/` (README.md, gen_vectors.py, analyse.py, charts.py, analysis.json, tables.md, cycles.csv, sv_results.txt, worked_example.json, ci_summary.txt, gen_real.log, R29_2..R29_3 PNGs, `vectors/` (syn_s2_k64, syn_s2_g16, syn_n3_k128, syn_n3_g32, syn_summary.json, real_summary.json), `sv/` (tb_head.sv, build.sh, run_sv.sh), `synth/` (synth.sh, *_stat.txt, *_depth.txt, synth_summary.txt))
- CI: `scripts/ci_sv.sh` (+4 positive, +4 negative)
- tools: `tools/runs/r29_fig1.py`, `tools/report/figs_run29.json`
- diagrams: `diagrams/daily/R29_1_Head_Pass1_in_bs_core_F6.{drawio,png}`
- reports: `research/reports/2026-12-17_Run29_PM_report.md`, `reports/BitSieve_Run29_2026-12-17_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-17_Run29_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 28 · 2026-12-17 · AM · RTL block 10: Gumbel noise unit (`rtl/bs_gumbel.sv`)

**Model** (simulated: Icarus Verilog 12; `tb_gnu_lane` = one RTL lane + key schedule against the Run-14 golden vectors (every field), `tb_gumbel_rtl` = reduce stream in RTL order → new `rtl/bs_gumbel.sv` → Run-27 `rtl/bs_topk.sv` (tile period 4 418 or back-to-back, random valid gaps, random result ready, garbage padding rows); inputs real (Qwen3-0.6B tied head, Run-16 uniform-S planes, FP-model hidden states, S2.0 screen with the golden front-end, Run-27 prompts 'en' / 'code', 5 positions; Gumbel keys from the golden `gumbel_unit_seg`, seed 1918111009080100, TOK = position, T 0.7 / 1.0 / 1.5; Run-14 gnu_real rows) and synthetic; estimated: Yosys 0.33, not Vivado)
- Decision (unattended): the noise-unit half of the Run-27 next item as the main item (self-contained, golden vectors ready); the bs_core integration (topk_en / gumbel_en path) is next.

**Key numbers**
- Regression [sim]: lane 9 / 9 PASS (1 024 Speck vectors incl. the published one; gnu_real 16 384 + gnu_edge 4 096 rows, all fields v / index / g / n / key, 30 % stall + 20 % bubbles, 3 seeds); chain **30 / 30 PASS, 1 726 048 keys checked** (5 synthetic + 15 stressed + 10 real); planted faults 1–7 all caught; CI +6 positive / +7 negative.
- Real screens [sim]: T = 1 inserts 429–592 per token = Run 27 (bs_topk alone, golden keys) exactly; bypass K = 512 1 595 = Run 27; every token done **+30 cycles** (0.12 µs); max |n| 1.6–5.2 M LSB (< 2^23), no real key saturated; tracker stalls 1.8–2.5 k cycles (unchanged).
- Noise values [sim]: 759 680 real rows (T = 1) follow the Gumbel law, max g 15.07 (flat u16 LUT max 11.78).
- Yosys [est]: unit ≈ 5.8 k LUT, 4.1 k FF, 170 SRL, 4 DSP48E2, 4 RAMB36, 16 LUT levels (39-b saturating add, CARRY8 in Vivado); one lane 1.43 k LUT; key schedule 1.1 k → 89 LUT (index decoder → shift register).

**Findings**
1. The A3 §6.6 noise unit can be built as specified: 4 × 30-stage lanes give bit-exact keys at the reduce rate and do not change the tracker's work.
2. Speck dominates the area (≈ 1.1 k LUT per lane, as Maene & Verbauwhede's unrolled Speck32/64); ≈ 5 % of the XCK26 for a mode the greedy demo does not need.
3. The A3 rounding (p + 2^(GSH−1)) ⋙ GSH is computed as ((p ⋙ (GSH−1)) + 1) ⋙ 1 (same bits, one adder less per stage).

**Design changes** (A3 edited: version line, §6.6 new "RTL (Run 28)" bullet, §7.1 Gumbel CSRs, §10 Run-28 kit, §11 item 4, §12; project and repo `docs/`)
- §6.6: noise unit = 30-stage lane (s0 block, s1–s22 Speck, s23 lead-1, s24 index, s25 ROM, s26 DSP, s27 shift, s28 round, s29 sat36 with top-bit overflow), 4 lanes, one stall enable; one ROM per lane (4 RAMB36). §7.1: GSEED write starts a 21-cycle round-key FSM (rk_ok); bs.run waits for it. No change to blocks 1–9.

**New in this run:** Maene & Verbauwhede (NIST LWC 2015, unrolled Speck32/64 1 513 LUT), Lee et al. (IEEE TC 2006, LZD range reduction for −ln u), DART (2601.20706, sampling hardware), Patel & Singh (2608.28048, memory-wall survey).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** bs_gumbel → bs_topk in bs_core (topk_en / log2K / gumbel_en, Gumbel CSRs, y → noise → tracker → scratchpad) with a synthetic multi-tile head through tb_core; Week-3 digest Sat 19 Dec PM.

**Repo:** pushed, commit 545e9c3 (https://github.com/khalod55tat-dev/my-fyp/commit/545e9c329d0a34724e782bd698fcc864a5bbe4a4) and a LOG-mirror follow-up. No catch-up needed (Run 27 was complete at d8ef713).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_gumbel.sv`, `rtl/bs_gumbel_rom.hex` (new), `rtl/README.md`
- sim: `sim/2026-12-17_run28_gumbel_rtl/` (README.md, gen_vectors.py, analyse.py, charts.py, worked_example.py, analysis.json, tables.md, noise_hist.json, worked_example.json, sv_results.txt, run_*.log, gen_real.log, R28_2..R28_3 PNGs, `vectors/` (syn_g_rand, syn_g_sat, syn_g_gsh0, syn_g_bypass, r14_gnu_real, syn_summary.json, real_summary.json), `sv/` (tb_gnu_lane.sv, tb_gumbel_rtl.sv, build.sh, run_sv.sh, run_real_half.sh), `synth/` (synth.sh, *_stat.txt, *_depth.txt, synth_summary.txt))
- CI: `scripts/ci_sv.sh` (+6 positive, +7 negative)
- tools: `tools/runs/r28_fig1.py`, `tools/report/figs_run28.json`
- diagrams: `diagrams/daily/R28_1_Gumbel_Noise_Unit_RTL_F6.{drawio,png}`
- reports: `research/reports/2026-12-17_Run28_AM_report.md`, `reports/BitSieve_Run28_2026-12-17_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-17_Run28_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 27 · 2026-12-16 · PM · RTL block 9: LM-head top-K tracker (`rtl/bs_topk.sv`)

**Model** (simulated: Icarus Verilog 12, `tb_topk_rtl` = new `rtl/bs_topk.sv` driven by a behavioural reduce stream in the RTL reduce order (tile period 4 418 / 6 443 cycles or back-to-back, random valid gaps, random result ready, garbage padding rows); inputs real (Qwen3-0.6B tied head, Run-16 uniform-S planes; FP-model hidden states on two own prompts 'en' / 'code', 5 positions; S2.0 / N3.0 screens with the golden front-end; Gumbel keys from the golden segmented-ROM unit, T = 1) and synthetic; golden = `topk_reference` (set + order) and `topk_tracker` (counters); estimated: Yosys 0.33, not Vivado)
- Decision (unattended): the Run-26 next item (top-K tracker RTL, A3 §6.6) as the main item; the Gumbel noise unit and the bs_core topk_en integration are next.

**Key numbers**
- Regression [sim]: **58 / 58 PASS** bit-exact, set and descending order (11 synthetic + Run-12/14 vectors, 27 stress (gaps 30 %, ready 40 %, o_base 100, 3 seeds), 15 real + 5 real back-to-back); planted faults 1–7 all caught (17 / 28 case runs FAIL); CI +3 positive / +7 negative.
- Real screens [sim]: inserts per token S2.0 K 512 1 286–1 662, Gumbel K 128 429–592, N3.0 K 128 431–556 (= exact replay in reduce order; golden row order < 1 % off); reduce stalls 7.9–10.2 k / 1.8–2.5 k cycles per token, **last tile never delayed**; 90 % of inserts in the first 7–19 of 149 tiles.
- Cost per token [sim]: fill 519 cycles (K 512, 1 row/cycle), heapify ≈ 1.1 k (≈ 300 at K 128), insert 7.98 cycles at K 128 / **9.98 at K 512**, sorted output **5.3 k cycles exposed at K 512** (≈ 21 µs, ≈ 0.13 % of a 62 tok/s token [est]), 1.1 k at K 128.
- Yosys [est]: first RTL ≈ 4.9 k LUT, 64 RAM64M8, 18 levels → final ≈ 2.6 k LUT, 1.2 k FF, **2 RAMB36E2**, 13 levels (address register without reset; three parallel compares in the sift step).

**Findings**
1. The A3 tracker can be built as specified with one simple dual-port RAM; on real head screens it never delays the engine.
2. Run 12's "≤ 8-cycle insert" holds only up to K = 128; at K = 512 an insert is 10 cycles, still hidden.
3. The sorted output (needed for the golden order / HEAD_CRC) is the only exposed cost (21 µs per token at K = 512).

**Design changes** (A3 edited: version line, §6.6 new "RTL (Run 27)" bullet, §10 Run-27 kit, §11 item 4, §12; project and repo `docs/`)
- §6.6: fill 1 row per cycle (was 4); insert = log2K + 1 cycles (was ≤ 8); heap = root register + sibling-pair RAM; output = K extract-min steps in the golden descending order, 64-b words {row, ok}. No interface change to blocks 1–8.

**New in this run:** TRINE (2603.22867, FPGA bitonic + merge top-k), VitaLLM (2605.00320, comparison-free histogram top-K), pipelined heaps (Bhagwan & Lin INFOCOM 2000; Ioannou & Katevenis ToN 2007); Qrita / SonicSampler re-used; BASIL still unverified.

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** bs_topk in bs_core (topk_en path) + Gumbel noise-unit RTL; bs_topk 13 → ≤ 10 levels; Week-3 digest Sat 19 Dec PM.

**Repo:** pushed, commit afe9211b87494a96da08f039fbfa0c8366914a15 (https://github.com/khalod55tat-dev/my-fyp/commit/afe9211b87494a96da08f039fbfa0c8366914a15) and a LOG-mirror follow-up. No catch-up needed (Run 26 was complete at 02616dd).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_topk.sv` (new)
- sim: `sim/2026-12-16_run27_topk_rtl/` (README.md, gen_vectors.py, analyse.py, charts.py, analysis.json, tables.md, cycles.csv, sv_results.txt, sv_results_v1.txt, run_*.log, gen_*.log, R27_2..R27_3 PNGs, `vectors/` (8 syn cases, syn_summary.json, real_summary.json), `sv/` (tb_topk_rtl.sv, build.sh, run_sv.sh), `synth/` (synth.sh, *_stat.txt, *_depth.txt, synth_summary.txt))
- CI: `scripts/ci_sv.sh` (+3 positive, +7 negative)
- tools: `tools/runs/r27_fig1.py`, `tools/report/figs_run27.json`
- diagrams: `diagrams/daily/R27_1_TopK_Tracker_RTL_F6.{drawio,png}`
- reports: `research/reports/2026-12-16_Run27_PM_report.md`, `reports/BitSieve_Run27_2026-12-16_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-16_Run27_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 26 · 2026-12-16 · AM · End-of-matrix imbalance: largest-unit-first dispatch in RTL (ORD 1) + Stream-K tail estimate

**Model** (simulated: Icarus Verilog 12, Run-22 `tb_engine` (+ ORDP) = RTL engine with the Run-12 randomised AXI BFM, nominal, seed 7, per-cycle port attribution; inputs real (Qwen3-0.6B weights × Run-19 real_mini activations, layers 0/13/27 × qkv / o / gate;up / down × N3.0 / N3.5 / S2.5 = 36 runs, each with ORD 0 and ORD 1) and synthetic (Run-8, relocated, STREAM); behavioural unit-level policy model fitted to the RTL; formal bounded (SymbiYosys + ABC bmc3); estimated: Yosys 0.33, not Vivado)
- Decision (unattended): the Run-22/25 next item (end-of-matrix imbalance) as the main item; option (b) largest-unit-first in RTL, option (a) Stream-K only in a model. D4 left out of the real set to save Icarus time.

**Key numbers**
- ORD 1 vs ORD 0 [sim, 36 real runs]: cycles −2.36 % mean (o −6.58 %, range −1.90 … −9.65 %; down −0.99 %; gate;up −1.11 %; qkv −0.74 %; 9 runs +0.05 … +0.63 %); end-of-matrix imbalance 4.35 → 2.05 % of slice-cycles (o 9.77 → 3.39 %); port utilisation 0.875 → 0.896. All 72 runs PASS bit-exact; base 14 / 14 PASS; faults 1–11 all detected.
- Per token [est from sim, 28 layers, engine only]: −0.20 ms at N3.0 (−1.7 % of layer time), −0.15 ms N3.5, −0.26 ms S2.5; indicatively 62.2 → ≈ 63.0 tok/s at ctx 512.
- Unit model [sim]: r = 0.95 beats/cycle, L = 140 cycles fitted to ORD 0 (MAE 0.11 %), predicts ORD 1 with MAE 0.14 % (max 0.34 %); Stream-K tail split on top of ORD 1: o −7.8 % vs −6.0 %, down −3.1 % vs −0.8 %; perfect balance o −10.5 %.
- Yosys [est]: bs_dispatch 505 → 860 LUT, 634 → 1 094 FF, 9 LUT levels.
- Formal [bounded]: FAULT 11 found in 6 s (10 cycles); D1, D2' (each unit once per tile, any order), L1 (largest-first after plan completion), D3–D5 hold to depth 46; the Run-25 46-cycle response bound fails at cycle 47 (scanner adds ≤ nu + 2 cycles per grant; expected).

**Findings**
1. Half of the end-of-matrix idle time is an ordering problem: dispatching each tile's units largest-first once the plan is complete removes it at no datapath cost.
2. The gain sits in the single-tile matrices (o, down); Run 8's "+0.3 %" was a token-weighted unit-level figure dominated by multi-tile qkv / gate;up.
3. A Stream-K split would add ≤ 2 points on o / down; not worth a reduce change now.

**Design changes** (A3 edited: version line, §6.3 new "Dispatch order (Run 26)" bullet, §10 Run-26 kit, §12; project and repo `docs/`)
- §6.3: dispatch order = largest unit first once the plan is complete (`bs_dispatch` ORD 1; default 1 in `bs_core`, 0 in the lower blocks for the in-order unit tests). No interface or datapath change.
- Not adopted: Stream-K split of the matrix tail (BACKLOG).

**New in this run:** Graham's LPT bound, MAD-HiSpMV (TRETS 2025, hybrid row distribution), LazyWeights (2611.17108), Chimera (2611.21677); Stream-K (2301.03598) re-used; BASIL (2612.19859) found but not verified (fetch rate limit).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** top-K tracker RTL (A3 §6.6), then the noise unit; Week-3 digest Sat 19 Dec PM.

**Repo:** pushed, commit d2e4199 (https://github.com/khalod55tat-dev/my-fyp/commit/d2e41991b6a046ea566742afbc8f480c2b24517a) and a LOG-mirror follow-up. No catch-up needed (Run 25 was complete at c14411f).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_dispatch.sv` (ORD, FAULT 11), `rtl/bs_replay.sv`, `rtl/bs_engine.sv`, `rtl/bs_core.sv` (ORD parameter; default 1 in bs_core)
- sim: `sim/2026-12-16_run26_matrix_tail/` (README.md, tailmodel.py, analyse.py, charts.py, tailmodel.json, analysis.json, tables.md, cycles.csv, attrib.csv, sv_results.txt, run_*.log, R26_2..R26_3 PNGs, `sv/` (tb_engine.sv, build.sh, run_sv.sh), `formal/` (fv_dispatch_ord.sv, .sby, fvrun.sh, results.txt), `synth/` (synth.sh, *_stat.txt, *_depth.txt, synth_summary.txt))
- CI: `scripts/ci_sv.sh` (+2 positive, +1 negative)
- tools: `tools/runs/r26_fig1.py`, `tools/report/figs_run26.json`
- diagrams: `diagrams/daily/R26_1_Matrix_Tail_Dispatch_F1.{drawio,png}`
- reports: `research/reports/2026-12-16_Run26_AM_report.md`, `reports/BitSieve_Run26_2026-12-16_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-16_Run26_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 25 · 2026-12-15 · PM · A-QED-style bounded formal checks of the replay control (planner, dispatcher, AGU)

**Model** (formal, bounded: SymbiYosys (yosys-0.33 tag) + Yosys 0.33 + ABC bmc3, symbolic inputs and timing (fairness: a stall lasts ≤ 1–2 cycles), not real-weight data; DUT = current `rtl/bs_planner.sv`, `bs_dispatch.sv`, `bs_agu.sv` unchanged, and the Run-22 versions (commit 04316ab) in `rtl_pre/`; planner at G = 8 / 16 instead of 128)
- Decision (unattended): the Run-23/24 next item (A-QED response-bound check) as the main item; Stream-K imbalance moves to Run 26. Ubuntu Boolector (2013) cannot read smtbmc SMT2 and z3 4.8 was too slow, so ABC engines with `aigsmt none`; counterexamples replayed with `yosys-witness` + `yosys sim`.

**Key numbers**
- Current RTL, no violation [formal, bounded]: planner SAC + coverage + RB always-ready G = 8 / 2 groups depth 44 (31 s), G = 16 depth 56 (31 s); handshake + per-word SAC with back-pressure depth 32 (416 s); two-copy FC depth 18 (timeout 600 s); dispatcher D1–D5 + RB depth 48 (40 s); AGU A1–A5 depth 23 (timeout, bases < 2^31 and < 2^20).
- Run-22 RTL [formal]: planner done + busy low while the last word is refused, 14-cycle trace in 4 s; dispatcher empty plan never finishes (RB), 48 cycles in 37 s. Planted faults 7 / 7 caught in 3–6 s (traces 7–15 cycles), each by the intended assertion.
- ABC pdr (unbounded) on the planner: frame 13 after ≈ 2 min, did not converge.

**Findings**
1. Bounded formal checks find, in seconds, the two Run-22 bugs that 117 random runs never reached; the same harnesses pass on the current RTL.
2. The interface contract planner → dispatcher → AGU (well-formed, maximal runs, every column once; each unit once and complete; every entry read once, ≤ 16 beats, no 4 KB crossing) is now written down as formal assumptions / guarantees (A-QED2 decomposition).
3. BMC depth limits: full-matrix coverage only at reduced G; unbounded proofs need invariants.

**Design changes** (A3 edited: version line, §10 Run-25 kit, §12; project and repo `docs/`): none to RTL or datapath.

**New in this run:** A-QED2 (arXiv 2108.06081), G-QED (DAC 2023), AutoSVA (DAC 2021); SymbiYosys / ABC.

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** end-of-matrix imbalance (Stream-K split, `tb_engine +ATT`), then the top-K tracker RTL; G-QED for bs_ctrl in BACKLOG; Week-3 digest Sat 19 Dec PM.

**Repo:** pushed, commit ded8c77 (https://github.com/khalod55tat-dev/my-fyp/commit/ded8c77c7793652f63eb9df3b8841b79e5e72eb2) and a LOG-mirror follow-up. No catch-up needed (Run 24 was complete at 2871330).

**Files** (repo khalod55tat-dev/my-fyp)
- sim: `sim/2026-12-15_run25_formal_aqed/` (README.md, analyse.py, charts.py, vcd_rows.py, analysis.json, tables.md, R25_2_formal_results.png, cex_planner_pre.{vcd,json}, cex_dispatch_pre.vcd, `rtl_pre/` (Run-22 bs_planner / bs_dispatch / bs_agu / bs_ctrl), `formal/` (fv_planner.sv, fv_dispatch.sv, fv_agu.sv, *.sby, fvrun.sh, replay.sh, run_all.sh, run_extra.sh, results.txt))
- tools: `tools/runs/r25_fig1.py`, `tools/report/figs_run25.json`
- diagrams: `diagrams/daily/R25_1_AQED_Formal_Loop_F4.{drawio,png}`
- reports: `research/reports/2026-12-15_Run25_PM_report.md`, `reports/BitSieve_Run25_2026-12-15_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-15_Run25_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 24 · 2026-12-15 · AM · RTL block 8 (bs_pcpi) + PicoRV32 firmware running real layers through bs_core

**Model** (simulated: Icarus Verilog 12, `tb_soc` = new `rtl/bs_soc.sv` (PicoRV32 RV32I + PCPI from YosysHQ, 64 KB firmware BRAM, 4-bank 64 KB scratchpad, mailbox, Run-23 bs_core) with only the 4 HP ports modelled (Run-12 randomised AXI BFM, nominal, seed 7); firmware C (`fw/`, riscv64-unknown-elf-gcc 13.2 -march=rv32i); inputs real (Qwen3-0.6B weights × real activations, Run-19 real_mini, prompt 'en', last position, layers 0 / 13 / 27 at N3.0, 4 matrices packed in one DRAM image) and synthetic (CI layer); estimated: Yosys 0.33 synth_xilinx xcup, not Vivado)
- Decision (unattended): the Run-22/23 next item (PCPI decoder + firmware test) as the main item; the PL control top `bs_soc` written with it; the PS side left for the bring-up item.

**Key numbers**
- Firmware runs [sim]: layers 0 / 13 / 27 PASS: 8 descriptors and 7 mailbox records each (qkv, o, gate;up, down; chain qkv → o → down; invalid descriptor d_in = 0 → status 0x7, nothing read, JOBS 0; o again after the error), every y row once and exact, firmware check words = golden, counters = golden beats / reads. PCPI faults 1–3 (wait does not wait, cfg address +1 word, job id not counted) FAIL; synthetic CI layer PASS (1.07 M cycles).
- Control cost per matrix [sim]: bs.cfg + bs.run 18 cycles, bs.wait return 2 cycles after idle, 8 × bs.stat 83 → 103 cycles = 0.38 % of a layer's engine time (layer busy 107 053 / 107 638 / 109 567 cycles for L13 / L0 / L27); ≈ 46 µs per token for 113 runs [est from sim].
- Chain vs separate runs [sim]: qkv → o → down 65 382 vs 65 385 cycles (L13), −0.15 % / −0.21 % (L0 / L27), within BFM noise: chained descriptors do not overlap.
- Firmware x copy ≈ 30 cycles per word: down 22 771 cycles vs 21 689 engine cycles [sim] → x must be written by the VU (A3 §7.4).
- HP utilisation from bs.stat [sim]: qkv 0.90, gate;up 0.90–0.91, down 0.79–0.87, o 0.77–0.80.
- Yosys [est]: bs_pcpi ≈ 100 LUT / 86 FF; PicoRV32 (RV32I, PCPI, counters) ≈ 1 099 LUT / 612 FF + 6 RAM32M16.

**Findings**
1. The control path is complete in RTL, from C firmware to y in the scratchpad; RISC-V control costs 0.38 % of the engine time (C5 now has a measured number).
2. Hardware descriptor chaining gives no engine-time gain; its only value is fewer CPU instructions.
3. The PicoRV32 cannot be in the x data path (its copy loop is as slow as the engine).

**Design changes** (A3 edited: version line, §3 scratchpad row, §7.2 encodings + measured cost, §10 Run-24 kit, §11 item 2, §12; project and repo `docs/`)
- §7.2: bs.cfg rs1 = CPU address of the descriptor ([15:2] word address, ignored while busy); bs.run rd = job id (−1 when busy, no queue); bs.wait rd = {JOBS[15:0], irq, err, done}; bs.stat rs1[3:0] counter, rs1[4] high half; unknown funct3 / funct7 trap.
- §3: scratchpad 4 × 2 048 × 64 b (word q in bank q[5:4]); y_dst 64-b word offset, x_src / descriptor 32-b word offsets; CPU waits while the engine owns the scratchpad. Blocks 1–7 unchanged.

**New in this run:** RISCBench (2603.06580), FPGA-accelerated RISC-V ISA extensions (2511.06955), MARVEL (2508.01800), KU Leuven PCPI course page, YosysHQ PicoRV32.

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** A-QED-style SymbiYosys response-bound proof (planner + dispatcher, replay), then end-of-matrix imbalance (Stream-K split), then the top-K tracker RTL; Week-3 digest Sat 19 Dec PM.

**Repo:** pushed, commit b00c291 (https://github.com/khalod55tat-dev/my-fyp/commit/b00c2918d138a770336c1563585baf748f0b87ef) and a LOG-mirror follow-up. No catch-up needed (Run 23 was complete at 7954695).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_pcpi.sv`, `rtl/bs_soc.sv` (new), `rtl/third_party/picorv32.v` + `README.md`, `rtl/README.md`
- sim: `sim/2026-12-15_run24_pcpi_firmware/` (README.md, gen_layer.py, analyse.py, charts.py, analysis.json, tables.md, sv_results.txt, `mb/` (mailbox logs), R24_2..R24_3 PNGs, `fw/` (start.S, link.ld, bs.h, main.c, build.sh), `sv/` (tb_soc.sv, build.sh, run_sv.sh), `vectors/syn_layer/`, `synth/` (synth.sh, *_stat.txt, logs))
- CI: `scripts/ci_sv.sh` (+1 positive, +3 negative)
- tools: `tools/runs/r24_fig1.py`, `tools/report/figs_run24.json`
- diagrams: `diagrams/daily/R24_1_PCPI_Firmware_SoC_F6.{drawio,png}`
- reports: `research/reports/2026-12-15_Run24_AM_report.md`, `reports/BitSieve_Run24_2026-12-15_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-15_Run24_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 23 · 2026-12-14 · PM · Astra port: six RTL corner-case fixes (Plan RAM 4 128, empty plan, planner finishing, y_ready, block-RAM Plan RAM port, descriptor / RRESP checks), each with a failing test first

**Model** (simulated: Icarus Verilog 12, `tb_core23` = Run-22 tb_core + random scratchpad ready / BFM RRESP = SLVERR / invalid descriptors, `tb_planner_hold` = planner alone with the last word refused; DUT = Run-22 RTL snapshot (04316ab) first, then the fixed RTL; inputs synthetic (golden-model corner cases: max plan d_in 4 096 = 4 128 entries in 1 and 2 tiles, empty plans; Run-8 synthetic) and real (Qwen3-0.6B weights × real activations, the Run-20 48 + 3 set); estimated: Yosys 0.33 synth_xilinx xcup, not Vivado)
- Decision (unattended): the INPUTS one-time job (Astra port) as the main item; PCPI decoder moves to Run 24. Fixes as separate commits for Khalid's 19–20 Dec merge.

**Key numbers**
- Failing test first [sim]: 14 / 15 new tests FAIL on the Run-22 RTL (max plan 2 tiles: 3 136 beats short + wrong y; empty plans: hang; planner hold: done / busy dropped with the last word pending on 7 / 7 cases; y_ready 70 %: rows lost; 8 bad descriptors: 6 ran, 2 hung; RRESP: ignored); the 1-tile max plan passes by luck. After the port: all PASS (20 runs incl. harsh BFM + y_ready on the 2-tile max plan, 3 RRESP positions, planner hold 7 cases × HOLD 0/1/100).
- Regression [sim]: base 25 / 25 PASS (7 Run-8 + 4 relocated, 2-descriptor chains, scratchpad ready 100 % / 70 %; 3 STREAM); real 55 / 55 PASS; cycles identical to Run 22 in all 51 comparable runs (seed 7, nominal BFM); scratchpad ready 70 % on 4 layer-13 N3.0 matrices +0.42 % cycles on average (max +0.62 %), every row once and exact.
- Yosys [est]: bs_replay 7 048 → 4 033 LUT, LUTRAM prims 420 → 160 (Plan RAM 260 RAM64M8 → 9 RAMB18); bs_reduce 571 → 586 LUT (y queue in 14 RAM32M16, FF 251 → 89); bs_planner 1 749 → 1 767; bs_ctrl 1 066 → 1 251 (checks); LUT levels unchanged (12 / 15 / 16 / 20 in this recipe).

**Findings**
1. Random-stimulus regressions (117 runs in Runs 20–22) never reached these corners: two were hangs, one (Plan RAM wrap) only shows when a tile re-reads the plan.
2. All six fixes cost ≈ nothing in cycles on real data and save LUTs (block-RAM Plan RAM).
3. M0 with N_hi = 0 is already our golden convention, so Astra's descriptor rule matches it.

**Design changes** (A3 edited: version line, §6.2, §6.3, §6.6, §6.7, §7.1, §10, §11 item 2, §12; project and repo `docs/`)
- Plan RAM 4 128 × 32 (13-b addresses; full → err) with one enabled block-RAM read port; planner `empty` / `finishing`; dispatcher `plan_empty`; reduce y_ready with a 4-entry queue; bs_ctrl sticky err, descriptor checks, RRESP bus errors, irq on error; new ports bs_core `sb_ready`, `rresp`.
- Not ported: REUSE_X, ZERO_ELIDE, `bs_refine_agu` (BACKLOG). Thesis framing (near-memory vs FPGA DDR-traffic accelerator) left to Khalid / Dr Arnidza.

**New in this run:** A-QED (DAC 2020), A-QED2 (FMCAD 2021); Astra's prior-work rows checked: Mutlu PIM primer (2012.03112), FlightLLM (2401.03868), PowerInfer (2312.12456), AMD UG1085.

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** block 8 `bs_pcpi` + PicoRV32 firmware running one real layer's descriptor chain through `bs_core`; then end-of-matrix imbalance (Stream-K-style split); a SymbiYosys response-bound proof (A-QED idea).

**Repo:** pushed directly: Astra-port commits 01fc043 (tests), e85dd11 (fixes 1+2), 8fa7eb7 (3), a69336b (4), 7da1190 (5), 07561ef (6), then the run commit 58ada4c (https://github.com/khalod55tat-dev/my-fyp/commit/58ada4c038109ea8055d7da02b94981663833825) and a LOG-mirror follow-up. No catch-up needed (Run 22 was complete at 08fff5b; 04316ab added Khalid's paper guide). Note: the container restarted twice during the regression (jobs rerun; results unaffected).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_replay.sv`, `rtl/bs_dispatch.sv`, `rtl/bs_agu.sv`, `rtl/bs_planner.sv`, `rtl/bs_reduce.sv`, `rtl/bs_engine.sv`, `rtl/bs_core.sv`, `rtl/bs_ctrl.sv`
- sim: `sim/2026-12-14_run23_astra_port/` (README.md, gen_vectors.py, vectors/ (empty_m0, empty_m1_2t), vectors_summary.json, analyse.py, charts.py, analysis.json, tables.md, pre_results.txt, hold_pre.txt, post_results.txt, post_cycles.csv, R23_2..R23_3 PNGs, `sv/` (tb_core23.sv, tb_planner_hold.sv, build23.sh, run_pre.sh, run_post.sh), `synth/` (synth.sh, *_stat.txt, *_depth.txt, logs)); BFM `sim/2026-12-08_run12_verif_kit/sv/axi_rd_bfm.svh` (rresp); tie-offs in the Run-20/21/22 testbenches
- CI: `scripts/ci_sv.sh` (+14 Run-23 checks), `.github/workflows/sv-regression.yml` (numpy)
- tools: `tools/runs/r23_fig1.py`, `tools/report/figs_run23.json`
- diagrams: `diagrams/daily/R23_1_Astra_Port_Fixes_F6.{drawio,png}`
- reports: `research/reports/2026-12-14_Run23_PM_report.md`, `reports/BitSieve_Run23_2026-12-14_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-14_Run23_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 22 · 2026-12-14 · AM · RTL block 7 (control FSM, descriptor fetch, counters) + bs_core descriptor → y top; AGU prefetch measured and rejected

**Model** (simulated: Icarus Verilog 12; `tb_engine` = Run-21 engine RTL (blocks 3–6) + PF parameter + per-slice, per-cycle attribution of every port cycle; `tb_core` = new `rtl/bs_core.sv` (blocks 1–7: control + front-end + planner + engine) with only the scratchpad and the 4 HP ports (Run-12 randomised AXI BFM) modelled; inputs synthetic (Run-8, relocated) and real (Qwen3-0.6B weights × real activations: 3 Run-8 real cases, 48 + 3 Run-20 real runs), STREAM = Run-12 cases; estimated: Yosys 0.33 synth_xilinx (xcup), not Vivado)
- RTL: `rtl/bs_agu.sv` parameter PF (0 = Run 20, default; 1 = next-entry prefetch register; 2 = + preloaded address); new `rtl/bs_ctrl.sv` (FSM IDLE/DESC/START/RUN/FLUSH/DONE, descriptor fetch + w6 chaining, 64-b counters 0–8 + 11 JOBS) and top `rtl/bs_core.sv`; `bs_frontend.sv` passes x with each tier word (`t_x`); `bs_lanes.sv` x / tier RAM in 4 banks with a 4-column write port and a registered read per bank; `bs_replay` / `bs_engine` export `s_idle`.
- Decision (unattended): the Run-21 next item (AGU prefetch, then block 7 and a front-end → y top) taken as the main item, all three done.

**Key numbers**
- Regressions [sim]: tb_engine 128 / 128 PASS (perf 63 = 3 real cases × nominal / harsh / ideal × PF 0/1/2, base 14, real 51: 316 355 reads, 5.06 M beats), faults 10 / 10 detected; **tb_core 65 / 65 PASS** (7 Run-8 + 4 relocated as 2-descriptor chains, 3 STREAM, 51 real), counters = plan in every run, control faults 3 / 3 detected. CI: 34 positive + 32 negative checks, 0 unexpected.
- Prefetch [sim]: PF 1 / PF 2 vs PF 0 −0.64 … +0.34 % cycles (ideal profile: identical); real set PF 1 / PF 0 cycles 1.0003 (0.9970–1.0034), port utilisation 0.8865 → 0.8862. **Not adopted** (PF = 0).
- Port-cycle attribution, 48 real matrices, nominal [sim]: beats 90.1 %, data in flight 5.2 %, end-of-matrix imbalance 2.4 % (o 7.1 %), drain + reduce tail 1.8 % (o 3.2 %), plan not written 0.4 %, entry pipeline 0.02 %, ping-pong window 0.00 %, lane stall 0.04 %.
- bs_core on 51 real matrices [sim]: first Plan RAM entry at d/4 + 58 + 11 cycles after bs.run; +511 cycles (+2.3 %, 198–920) over the engine-only tb; CYC_FRONT 0.7 % (gate;up) – 3.6 % (down) of a matrix; SLICE_IDLE 3.7 % (gate;up) – 14.4 % (o) of slice-cycles; port utilisation 0.867.
- Yosys [est]: AGU PF 0 / 1 / 2 421 / 437 / 547 LUT; bs_ctrl 1 066 LUT / 898 FF (20 levels = 64-b counter add); front-end 2 668 LUT; lane block 11 286 logic LUT (Run 21: 10 902), 12 RAMB18 (x RAM 4 banks; the first banked version went to LUTRAM, +1 k LUT, fixed with a registered read per bank).

**Findings**
1. The engine runs a complete matrix from a descriptor in RTL, with descriptor chaining and counters that reproduce the plan; the front-end costs 11 more cycles than Run 19 measured (descriptor fetch + start).
2. The AGU entry change is not a bottleneck: 16 outstanding reads hide it. The Run-20 "1–2 points" come from end-of-matrix imbalance and memory latency.
3. The next engine-speed lever is the end of the matrix (imbalance + tail ≈ 4.3 % of real slice-cycles, ≈ 10 % on o).

**Design changes** (A3 edited: version line, §6.1 note, §6.3 prefetch note, §6.5 x RAM note, §6.7 RTL notes, §7.3 counter rules, §10 Run-22 kit, §11 item 2, §12; project and repo `docs/`)
- §6.7 control FSM as RTL (one start pulse, overlap through valid/ready, w6 chaining, scratchpad ports A/B); §7.3 counters as implemented + new 11 JOBS; §6.1/§6.5 x with each tier word, x / tier RAM 4 banks with a 4-column write (+1 RAMB18 per slice).
- Rejected: AGU next-entry prefetch (PF 1 / 2; kept as a parameter, default 0).

**New in this run:** PCCX (KV260 open-source decode accelerator, GitHub), Stream-K (PPoPP 2023, 2301.03598), FlexLLM (2601.15710); checked SISA (2603.29913).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** block 8 `bs_pcpi` + PicoRV32 firmware running one real layer's descriptor chain through `bs_core`; then end-of-matrix imbalance (Stream-K-style split); lane LUT reduction once Vivado numbers arrive.

**Repo:** pushed, commit 76012ee (https://github.com/khalod55tat-dev/my-fyp/commit/76012ee4fb423f66ea7c382eff124050e52d6911) and a LOG-mirror follow-up (70091a3). No catch-up needed (Run 21 was complete at 98eb840). Note: the 13 Dec PM run left no log entry, so this is Run 22.

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_ctrl.sv`, `rtl/bs_core.sv` (new), `rtl/bs_agu.sv` (PF), `rtl/bs_frontend.sv` (t_x), `rtl/bs_lanes.sv` (x RAM banks, x_we4), `rtl/bs_replay.sv`, `rtl/bs_engine.sv` (PF, x_we4, s_idle), `rtl/README.md`
- sim: `sim/2026-12-14_run22_agu_prefetch/` (README.md, analyse.py, charts.py, analysis.json, tables.md, sv_results.txt, cycles.csv, attrib.csv, core_results.txt, core_cycles.csv, run_*.log, R22_2..R22_3 PNGs, `sv/` (tb_engine.sv, tb_core.sv, build.sh, build_core.sh, run_sv.sh, run_core.sh), `synth/` (synth.sh, *_stat.txt, *_depth.txt, synth.log, summary.json)); Run-21 `sv/tb_engine.sv` ties the new x_we4 port
- CI: `scripts/ci_sv.sh` (tb_core + PF 1 build added)
- tools: `tools/runs/r22_fig1.py`, `tools/report/figs_run22.json`
- diagrams: `diagrams/daily/R22_1_Ctrl_Core_Top_F6.{drawio,png}`
- reports: `research/reports/2026-12-14_Run22_AM_report.md`, `reports/BitSieve_Run22_2026-12-14_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-14_Run22_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 21 · 2026-12-13 · AM · RTL blocks 5–6: lanes, drain, reduce (engine RTL from the Plan RAM to y_tile)

**Model** (simulated: Icarus Verilog 12, RTL DUT `rtl/bs_engine.sv` = Run-20 replay + 4 × lanes/drain + reduce on 4 ports of the Run-12 randomised AXI read-slave BFM; planner modelled by writing the golden plan at a random 50 % rate, front-end modelled by writing x / tiers; `tiles_done` from the RTL reduce; inputs synthetic (Run-8 synthetic, relocated) and real (Qwen3-0.6B weights × real activations: 3 Run-8 real cases, 48 + 3 Run-20 real runs); STREAM = Run-12 cases; estimated: Yosys 0.33 synth_xilinx (xcup) + abc -lut 6 / ltp depth, not Vivado)
- New RTL `rtl/bs_lanes.sv` (x / tier RAM, operand bus, 64 lanes, accumulator LUTRAM + fresh flags, sign latch, s8 buffer, 4-DSP drain, partial y 2 × 4 × 256 × 36 b with yval flag), `rtl/bs_reduce.sv` (drain-done counts, 4-way tree, y_tile, rr_clr, tiles_done), top `rtl/bs_engine.sv`; `bs_dispatch` / `bs_replay` export `n_units`, `plan_done`. Testbench `sv/tb_engine.sv` (reads, unit claims, window vs RTL tiles_done, every y_tile row once = golden y.hex); 4 planted faults added (7–10). Lane versions v1 → v4 synthesised; regressions on v1 (52 runs) and v2 (20) before v4.
- Decision (unattended): RTL blocks 5–6 as the main item (Run-20 next item).

**Key numbers**
- Regression [sim]: 117 / 117 runs PASS (Run-8 ×3 seeds + perf profiles 45, relocated 12, STREAM 9, real 48 + 3), 466 789 reads and 7.46 M beats; 10 / 10 planted faults FAIL. CI: 30 positive + 29 negative checks.
- Port utilisation [sim, real, nominal]: mean 0.887 vs 0.854 in Run 20 (behavioural consumer at 95 % ready), cycles ×0.963; perf cases nominal 0.83–0.89, harsh 0.53–0.57, ideal 0.87–0.94 (Run 20 0.88–0.95: it omitted drain time), O = 4 0.41–0.44.
- Tail last beat → last y_tile row: 519 cycles in every matrix (drain 259 + reduce 260), 2.2 % of a real matrix (Run-9 model assumed 512). STALL_SCALE only on layer-27 down: ≤ 957 slice-cycles, ≤ 1.3 %.
- Yosys [est]: lane block v1 11 587 LUT + 2 912 LUTRAM; v4 (final) 10 902 + 1 888, 597 FF, 11 RAMB18, 4 DSP48, 14 levels (adders); no-adder experiment 8 907; reduce 568 LUT / 251 FF. Engine blocks 1–6 ≈ 52.5 k LUT (44.8 % of the XCK26), lanes 83 %.

**Findings**
1. The A3.1 lanes / scale stage / reduce can be built as specified and are bit-exact on real data with the RTL replay side; the engine datapath is complete in RTL.
2. Two 20-b accumulator banks are unnecessary: accumulating a = 16·acc0 + acc1 in one 24-b word is bit-exact and saves 35 % of the accumulator LUTRAM.
3. The lanes dominate the logic estimate (≈ 10.9 k LUT per slice in Yosys); this must be checked in Vivado before the VU is added.

**Design changes** (A3 edited: version line, §6.5 per-lane line + RTL notes, §6.6 RTL notes, §10 Run-21 kit, §11 item 2, §12; project and repo `docs/`)
- §6.5: one 24-b accumulator per row (a = 16·acc0 + acc1) instead of 2 × 20-b banks; negation as carry-in; fresh flags instead of a clearing pass; x / tier RAM in the lane block.
- §6.6: s8 buffer 4 banks (16:1 select per DSP), partial y 2 parities × 4 banks in RAMB18 with a yval flag, reduce from drain-done counts; measured tail 519 cycles.
- Rejected: separate negate stage, two accumulator banks, clearing pass. Deferred: chase reduce (needs a second partial-y read port).

**New in this run:** MxGLUT (2607.01607), SwiftKV (2601.10953), EVA (2605.24144); checked LUT-LLM, TeLLMe v2.

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** AGU next-entry prefetch, then the control FSM / descriptor fetch (block 7) and one front-end → y_tile top; lane LUT reduction once Vivado numbers arrive.

**Repo:** pushed, commit 3ca0e60 (https://github.com/khalod55tat-dev/my-fyp/commit/3ca0e6046caa321a1d7baf8d30f43d75e64a4cf3) and a LOG-mirror follow-up (8682e64). No catch-up needed (Run 20 was complete at 9653181).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_lanes.sv`, `rtl/bs_reduce.sv`, `rtl/bs_engine.sv` (new), `rtl/bs_dispatch.sv`, `rtl/bs_replay.sv` (n_units / plan_done outputs), `rtl/README.md`
- sim: `sim/2026-12-13_run21_rtl_lanes/` (README.md, analyse.py, charts.py, analysis.json, tables.md, sv_results.txt, cycles.csv, run_sv.log, R21_2..R21_3 PNGs, `sv/` (tb_engine.sv, build.sh, run_sv.sh), `synth/` (synth.sh, *_stat.txt, *_depth.txt, v1–v4 with sources), `v1/`, `v2/` earlier regressions)
- CI: `scripts/ci_sv.sh` (tb_engine added)
- tools: `tools/runs/r21_fig1.py`, `tools/report/figs_run21.json`
- diagrams: `diagrams/daily/R21_1_RTL_Lanes_Drain_Reduce_F6.{drawio,png}`
- reports: `research/reports/2026-12-13_Run21_AM_report.md`, `reports/BitSieve_Run21_2026-12-13_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-13_Run21_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 20 · 2026-12-12 · PM · RTL blocks 3–4: dispatcher, replay AGU + 4 KB splitter, stream router, STREAM merge (+ Week-2 digest)

**Model** (simulated: Icarus Verilog 12, RTL DUT on 4 ports of the Run-12 randomised AXI read-slave BFM, planner modelled by writing the golden plan at a random 50 % rate, behavioural lanes / scale / reduce from `bs_ref_pkg`; inputs synthetic (Run-8 synthetic, the same cases with every region moved off its 4 KB / 256 B alignment) and real (Qwen3-0.6B weights × Run-19 real_mini activations: layers 0/13/27 × 4 groups × N3.0/N3.5/S2.5/D4 = 48 matrix runs, + the 3 real Run-8 cases relocated); STREAM = Run-12 cases; estimated: Yosys 0.33 synth_xilinx (xcup) per block + abc -lut 6 / ltp depth, not Vivado)
- New RTL `rtl/bs_dispatch.sv`, `rtl/bs_agu.sv`, `rtl/bs_router.sv`, `rtl/bs_stream_merge.sv`, top `rtl/bs_replay.sv` (A3 §6.3, §6.4); `gen_vectors.py` (golden reads with unit ids from `agu16`, asserts run_matrix = reference_int); `sv/tb_replay.sv` (reads, unit contiguity / claims, overlap, beat labels, ping-pong window, y; STREAM VU words; 6 planted faults); `synth/synth.sh`; `analyse.py`, `charts.py`.
- Decision (unattended): RTL blocks 3–4 as the main item (Run-19 next item); Saturday PM, so the Week-2 digest too.

**Key numbers**
- Regression [sim]: 117 / 117 runs PASS (Run-8 ×3 seeds + perf profiles 45, relocated 12, STREAM 9, real 48 + 3), 466 789 reads and 7.46 M beats checked; 6 / 6 planted faults FAIL. CI: 26 positive + 25 negative checks.
- Port utilisation [sim, real, nominal]: mean 0.855; qkv / gate;up 0.86–0.90, down 0.83–0.89, o 0.77–0.79. RTL vs Run-12 forced assignment (3 real cases): ideal 0.88–0.96 vs 0.90–0.97; nominal 0.80–0.86 vs 0.81–0.87; **harsh 0.43–0.46 vs 0.38–0.41**; O = 4 0.42–0.45 = Run 12.
- Overlap: first read 12–97 cycles after the matrix start (real); 78 / 84 runs read before the plan was complete. Plan RAM port conflicts ≤ 0.09 % of cycles; worst slice 1.14× mean beats. STREAM VU words / cycle: 256 KB 0.96, 16 KB 0.61, 9 KB 0.48.
- Yosys [est]: AGU 395 LUT / 282 FF (13 levels = 32-b adds), router 271 / 790 (8), dispatcher 480 / 600 (9), STREAM merge 788 / 103 + 160 RAM32M16 (7; v1 with flops 6 592 / 16 487); total 4 slices ≈ 3 932 LUT / 4 991 FF (3.4 % of the XCK26) + 4 RAMB36.

**Findings**
1. The A3.1 replay side can be built as specified and is bit-exact on real data, including regions that are not 4 KB aligned (reads start mid-chunk and are cut at 4 KB).
2. The testbench found a double-grant bug in the dispatcher (a unit of tile 1 never read); fixed with a mask.
3. Run-time dispatch beats a fixed assignment under harsh back-pressure (+5 points) and loses 1–2 points under gentle back-pressure (likely per-entry fetch latency; backlog). 16 outstanding reads remain necessary.

**Design changes** (A3 edited: version line, §6.3 RTL notes, §6.4 RTL notes, §10 Run-20 kit, §11 item 2, §12; project and repo `docs/`)
- §6.3: Plan RAM with one read port shared by 4 AGUs (round robin); unit table snooped from the Plan RAM writes; **new input `tiles_done`** (ping-pong window τ ≤ tiles_done + 1); double-grant mask; AGU FETCH → LOAD → PREP → ISSUE (address every 2nd cycle).
- §6.4: 38-b read tag, keep decision moved to the lanes; STREAM staging in LUTRAM.
- Rejected: STREAM staging in flops; len + 4 KB cut + address add in one cycle; combinational stream end test.

**New in this run:** SpQt (2511.04477), FAST-Prefill (2602.20515), AMD PG313 single vs multiple AXI IDs; checked Fast Forward (2602.00397).

**Week-2 digest:** `reports/BitSieve_Week2_Digest.pdf` (Runs 7–20, 24 figures, decisions, 5 questions for Dr Arnidza, papers).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** RTL blocks 5–6 (lanes + scale + reduce) in the same testbench, so `tiles_done` comes from RTL; then the AGU next-entry prefetch.

**Repo:** pushed, commit ca0b9a1 (https://github.com/khalod55tat-dev/my-fyp/commit/ca0b9a1be9c2e25873d1848d6f57fafb193293aa) and a LOG-mirror follow-up. No catch-up needed (Run 19 was complete at 86f7475).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_dispatch.sv`, `rtl/bs_agu.sv`, `rtl/bs_router.sv`, `rtl/bs_stream_merge.sv`, `rtl/bs_replay.sv` (new), `rtl/README.md`
- sim: `sim/2026-12-12_run20_rtl_replay/` (gen_vectors.py, analyse.py, charts.py, README.md, vectors_summary.json, analysis.json, tables.md, sv_results.txt, cycles.csv, run_sv*.log, R20_2..R20_3 PNGs, `vectors/` (run8, shift + FORMAT_RUN20.md), `sv/` (tb_replay.sv, run_sv.sh), `synth/` (synth.sh, *_stat.txt, *_depth.txt, v1/))
- CI: `scripts/ci_sv.sh` (tb_replay added)
- tools: `tools/runs/r20_fig1.py`, `tools/report/figs_run20.json`
- diagrams: `diagrams/daily/R20_1_RTL_Replay_AGU_Router_F6.{drawio,png}`
- reports: `research/reports/2026-12-12_Run20_PM_report.md`, `reports/BitSieve_Run20_2026-12-12_PM.pdf`, `research/reports/BitSieve_Week2_Digest.md` (+ figs json), `reports/BitSieve_Week2_Digest.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`
- project: `claude/fyp2/daily/2026-12-12_Run20_PM_report.md`, `claude/fyp2/daily/BitSieve_Week2_Digest.md`, A3, BACKLOG, LOG, INPUTS

## Run 19 · 2026-12-12 · AM · RTL started: front-end + planner, bit-exact against the golden model

**Model** (simulated: Icarus Verilog 12, RTL, ideal 1-cycle scratchpad, random Plan-RAM back-pressure 0 / 30 %; inputs synthetic (Run-8 front-end suite × 5 mode/θ settings) and real (Qwen3-0.6B FP activations, 2 prompts × last 2 positions × 112 linear groups, INT8 per token, N3.0 / N3.5 / S2.5 / D4); measured: golden plans of the real cases; estimated: Yosys 0.33 synth_xilinx (xcup) counts + abc -lut 6 / ltp depth, not Vivado)
- New RTL `rtl/bs_frontend.sv` (A3 §6.1) and `rtl/bs_planner.sv` (A3 §6.2); `gen_vectors.py` (asserts golden = Run-8 fe_tiers.hex and plan.hex); `sv/tb_fe_plan.sv` (tier words, histograms, scan, every Plan RAM entry; cycle CSV; 6 planted faults); `synth/synth.sh`; `analyse.py`, `charts.py`, `fill_report.py`.
- Decision (unattended): RTL blocks 1–2 taken as the main item instead of the next BACKLOG item, because the planned RTL start is 12 Dec, Run 18 named them as next, and all pre-RTL items are done.

**Key numbers**
- Regression [sim]: 2 019 / 2 019 cases PASS (suite 220, Run-8 7, real 1 792 = 3.2 M columns, 531 012 plan entries) at 0 % and 30 % back-pressure; 6 / 6 planted faults FAIL. CI: 20 positive + 19 negative checks.
- Cycles [sim]: scan valid d/4 + 19, first Plan RAM entry d/4 + 58 (every case); front-end done d/2 + 31 … 157; planner tail 5 … 65. Exposed front-end per token 0.227 ms = **1.96 % of the N3.0 engine time** (N3.5 1.71 %, D4 1.55 %; Run-9 model 2.3 %).
- Entries per scale group [meas, real]: mean 27–28, p99 38–44, max 51 (N3.5) → ≤ 55 search cycles vs ≥ 64 for 4 slices (0 % of groups slower); 49–58 % of groups > 28 entries (planner back-pressures pass 2, harmless). Analytic worst 129 entries → 133 cycles.
- Yosys [est]: v1 front-end 2 966 LUT / 15 LUT levels, planner 4 189 LUT / 57 levels; final front-end **2 635 LUT / 1 186 FF / 10 levels**, planner **1 749 LUT / 901 FF / 11 levels** (3.7 % of the XCK26 LUTs together).

**Findings**
1. The A3.1 front-end and planner can be built as specified: the RTL reproduces the golden model bit for bit on real data and the replay can start d/4 + 58 cycles after the token's x is ready, as the overlap claim assumed (1.96 % exposed).
2. The straightforward RTL is too deep for 250 MHz (57 LUT levels in the planner's chained priority search). Three local changes fix it without changing any cycle count or interface.
3. The planner keeps ahead of 4 slices on real data, but not on an adversarial worst-case group (backlog).

**Design changes** (A3 edited: version line, §6.1 RTL notes, §6.2 RTL notes, §10 Run-19 kit, §11 item 2, §12; project and repo `docs/`)
- §6.1: bin register after the log-bin encoders, prefix-count admit in pass 2, r = N − cum in its own cycle (scan 15 + 1 cycles).
- §6.2: collector → run-start/run-end search with cleared bits → event register → pending entry; one entry per cycle, entries + 3–4 cycles per group.
- Rejected: linear priority run search (57 LUT levels), serial admit chain (15). No interface change.

**New in this run:** SPDP (PVLDB 19(11) 2026, 2607.21985), Salca (2604.24820, histogram top-K in hardware), Kogge & Stone 1973 (parallel prefix), Yosys (Austrochip 2013); checked 2603.05931 (not relevant).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** RTL blocks 3–4 (replay AGU + 4 KB splitter + stream router) in the tb_engine_axi slot; Week-2 digest Sat 12 Dec PM.

**Repo:** pushed, commit 818a33e (https://github.com/khalod55tat-dev/my-fyp/commit/818a33e358e8ccc59024ce0ed55d91554d26759d) and a LOG-mirror follow-up. No catch-up needed (Run 18 was complete at 3de0de4). Note: the container restarted once during the real sweep; the BP0 sweep was rerun in two halves (tb +FIRST/+LAST).

**Files** (repo khalod55tat-dev/my-fyp)
- rtl: `rtl/bs_frontend.sv`, `rtl/bs_planner.sv` (new), `rtl/README.md`
- sim: `sim/2026-12-12_run19_rtl_frontend/` (capture.py, gen_vectors.py, analyse.py, charts.py, fill_report.py, README.md, capture_info.json, vectors_summary.json, analysis.json, tables.md, entries_hist.json, sv_results.txt, cycles_*.csv, R19_2..R19_4 PNGs, `vectors/` (ci, suite, run8, real_mini + FORMAT_RUN19.md), `sv/` (tb_fe_plan.sv, run_sv.sh), `synth/` (synth.sh, *_stat.txt, *_depth.txt, history.json))
- CI: `scripts/ci_sv.sh` (tb_fe_plan added)
- tools: `tools/runs/r19_fig1.py`, `tools/report/figs_run19.json`
- diagrams: `diagrams/daily/R19_1_RTL_Frontend_Planner_F6.{drawio,png}`
- reports: `research/reports/2026-12-12_Run19_AM_report.md`, `reports/BitSieve_Run19_2026-12-12_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-12_Run19_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 18 · 2026-12-11 · PM · Gumbel mode on the S2.0 screen (K = 128) + CRC trace log for the board demo

**Model** (measured: real Qwen3-0.6B weights, every block at spec (Run-17 capture: N3.0 layers + §7.5 VU + K smoothing), golden segmented-ROM Gumbel noise, INT8 pass-2 logits, 1 980 positions × 24 draws × T 0.7 / 1.0 / 1.5; golden decode path for the trace; simulated: golden timed tracker, Run-17 head_time.json / Run-11 full-token model)
- E1 `gumbel_s2.py`: rank of the full-vocabulary Gumbel winner in the perturbed screen order (N3.0, S2.5, S2.0) → P(differ) for every K; literal golden path (Speck, gumbel_unit_seg, topk_reference, vu_gumbel_pick) asserted 36 times. E2 `tracker_gumbel.py`. E3 `trace_hash.py` (CRC-32 per layer output + HEAD + token, prompts A/B × 16 tokens, 4 planted faults) + `mask_check.py`.

**Key numbers**
- Winner rank max [meas]: N3.0 13 / 11 / 8 (T 0.7 / 1.0 / 1.5); S2.5 22 / 31 / 17; **S2.0 46 / 40 / 44**. Misses at K = 32: N3.0 0, S2.5 0, **S2.0 2 of 47 520 per T**; K ≥ 64: 0 everywhere (< 2.1e-5 pooled, 95 %). Reference winner = INT8 argmax in 63 / 47 / 23 % of draws.
- TV bound at K = 128: ≈ 2e-5 (truncation) + 5.3e-5 (seg6 ROM, Run 14) vs 0.028 for the INT8 head.
- Tracker, Gumbel keys, S2.0 [sim]: K = 128 ≤ 632 inserts, ≤ 3.2 k stall cycles (inside one 4 418-cycle tile); K = 32 ≤ 165 / 837; K = 512 ≤ 1 965 / 11.1 k.
- Gumbel-mode token [sim]: N3.0 + K 32 57.9 → **S2.0 + K 128 62.3 tok/s** at ctx 512 (43.8 → 46.2 at 2048).
- Trace [meas, golden]: A " located in the city of Paris. …", B Fibonacci body (= Run 16). Faults: F1 (+1 LSB, layer 13 down) and F4 (VU residual-add lane −1 ulp, layer 5) → first differing word L13 / L5 at step 0, all 16 tokens unchanged; F2 (rmsnorm lane, layer 5) and F3 (gate;up row, layer 20) absorbed by q8 → bit-identical outputs.

**Findings**
1. Gumbel noise pushes the full-vocabulary winner deeper into the S2.0 order than the greedy argmax (46 vs 20), so K = 32 is not enough on S2.0, but K = 128 is (2.8× margin).
2. With both modes on S2.0 the KV260 head never reads its R0/R1 planes (−79 MB of DDR4).
3. A 30-word CRC log per token locates the first wrong layer for faults that leave every generated token unchanged.

**Design changes** (A3 edited: version line, §4 M1 row, §5 KV260 head image, §6.6 screen-budget + Gumbel bullets, §7.3 TRACE_CRC / HEAD_CRC + trace log, §7.4 step 7, §11 item 4, §12; project and repo `docs/`)
- Gumbel mode: S2.0 screen, K = 128 (was N3.0, K = 32). Head R0/R1 planes out of the KV260 image (A7-Lite keeps them). Monitor registers 9 TRACE_CRC, 10 HEAD_CRC + per-token trace log. Datapath unchanged.
- Rejected: Gumbel on S2.0 with K = 32.

**New in this run:** Mussmann, Levy & Ermon (UAI 2017, 1707.03372), DiFR (2511.20621), EigenAI (2602.00182), Cankaya (ICML 2026 TAIG workshop).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** RTL starts ~12 Dec (front-end + one replay slice against the Run-8/12 vectors); Week-2 digest Sat 12 Dec PM.

**Repo:** pushed, commit a3e47f4 (https://github.com/khalod55tat-dev/my-fyp/commit/a3e47f4f17904fb52a485184de4a722421a90849) and a LOG-mirror follow-up. No catch-up needed (Run 17 was complete at 07db7e8).

**Files** (repo khalod55tat-dev/my-fyp)
- sim: `sim/2026-12-11_run18_gumbel_s2/` (gumbel_s2.py, tracker_gumbel.py, trace_hash.py, mask_check.py, charts.py, README.md, gumbel_s2.json, tracker_gumbel.json, trace_hash.json, mask_check.json, trace_A.hex, trace_B.hex, tables.md, logs, R18_2..R18_4 PNGs)
- tools: `tools/runs/r18_fig1.py`, `tools/report/figs_run18.json`
- diagrams: `diagrams/daily/R18_1_Gumbel_S2_Trace_F5.{drawio,png}`
- reports: `research/reports/2026-12-11_Run18_PM_report.md`, `reports/BitSieve_Run18_2026-12-11_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-11_Run18_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 17 · 2026-12-11 · AM · LM-head screen budget (S2.0 + K = 512) + first-token error

**Model** (measured: real Qwen3-0.6B weights, every block at spec as Run 16 (N3.0 layers + §7.5 VU + K smoothing α = 1), teacher forcing, Run-15/16 text (3 × 512 WikiText-2 + 512 numpy tokens, positions 16–510, 1 980 positions); head screens on the Run-16 uniform-S planes with the golden scan, golden top-K, INT8 pass 2 + greedy; simulated: Run-9 cycle model for pass 1 on 8 real spec head inputs, Run-11 full-token model (all fixes, KV via 4 HP ports), timed tracker)
- `capture.py` (spec head inputs once), E1 `screens.py` (N3.0, S3.0, S2.5, S2.0, S1.5, S1.0, I4 × K 32–1 024), E2 `head_time.py`, E3 `boost.py` / `boost2.py` (position 0 only: N4.0 / N5.0 / INT8 / FP weights, INT8 vs 16-bit x; 6 texts, positions 0–63, FP head).
- Reproduces Run 16 (N3.0 + K = 128 KL 0.2252 / 0.1987; prompt A position 0 0.874) and Run 11 (57.9 tok/s).

**Key numbers**
- Rank of the full-INT8-head argmax in the screen order [meas]: max I4 5, N3.0 8, S3.0 7, S2.5 10, **S2.0 20**, S1.5 131, S1.0 588 (p99 2–59). Greedy = full INT8 head at 100 % for every screen ≥ S2.0 and every K ≥ 32; S1.5 99.75 % (K 32), S1.0 97.4 % (K 32) / 99.95 % (K 512).
- KL wiki / code [meas]: N3.0+128 0.2252 / 0.1987; N3.0+512 0.2233 / 0.1968; S2.5+512 0.2271 / 0.1995; **S2.0+512 0.2309 / 0.2025**; S2.0+128 0.2406 / 0.2131; S1.0+512 0.2751 / 0.2314; full INT8 head 0.2215 / 0.1955; FP head 0.2164 / 0.1940. Screen only: N3.0 0.250, S2.0 0.375, S1.0 1.228 (wiki).
- Pass 1 [sim, nominal / pessimistic]: N3.0 59.8 MB 3.83 / 4.73 ms; S2.5 50.0 MB 3.23 / 4.12; **S2.0 40.3 MB 2.63 / 3.56**; S1.0 20.8 MB 1.39 / 2.07; I4 79.3 MB 4.96. Full token ctx 512 / 2048: N3.0+128 57.9 / 43.8; **S2.0+512 62.2 / 46.1**; S1.0+512 67.4 / 48.9; one-pass INT8 head 43.0; dense INT4 + INT8 head 38.1 → **1.63×** (Run 11: 1.52×).
- Tracker [sim]: K = 512 ≤ 1 887 replacements, ≤ 11.4 k stall cycles (≤ 46 µs); K = 128 ≤ 3.4 k; K = 1 024 ≤ 19.7 k.
- First token, KL pos 0 / 1–3 / 4–63 (mean of 6 texts) [meas]: spec 1.448 / 0.222 / 0.178; pos 0 at N4.0 1.050; N5.0 1.098; INT8 weights 1.094; FP weights + INT8 x 0.919; INT8 weights + 16-bit x 0.824; N3.0 + 16-bit x 1.603 (unexplained); FP weights + FP x 0.000. Later positions unchanged by any variant.

**Findings**
1. The head screen only has to rank, and an S2.0 screen ranks well enough: the greedy token never changes, KL rises 2.5 % / 1.9 % at K = 512, the full token gains 7 %.
2. Below S2.0 the screen starts to miss the INT8 argmax at small K and the merged KL climbs fast (+7–22 % at K = 512).
3. Run 16 attributed the position-0 error to the weights; it is shared by the weights and the INT8 activation (activation spikes), and a per-token budget boost does not fix it. Not adopted.

**Design changes** (A3 edited: version line, §6.6 new "screen budget" bullet, §7.4 step 7, §9 Run-17 table + corrected first-position note, §11 item 4, §12; project and repo `docs/`)
- LM-head pass 1 = M0 S2.0 (P0/P1 only, uniform super-scale), normal-mode K = 512 (log2K = 9, heap = one BRAM36). N3.0 / K = 128 remains a descriptor option; Gumbel mode keeps the N3.0 screen until re-checked. Datapath unchanged.
- Rejected: S1.0 / S1.5 screens; position-0 budget boost.

**New in this run:** CSV-Decode (2511.21702), FlashHead (2603.14591), SpecVocab (2602.13836), activation spikes QFeM/QFeP (2405.14428), KVSink (2508.04257).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** Gumbel mode with the S2.0 screen (exact TV), then the output hash for the board demo, until RTL starts. Week-2 digest Sat 12 Dec PM.

**Repo:** pushed, commit 1d9a8eb (https://github.com/khalod55tat-dev/my-fyp/commit/1d9a8ebf76a34a60724e2575cd9d15b2b1eb51d4) and a LOG-mirror follow-up. No catch-up needed (Run 16 was complete at ad64a61).

**Files** (repo khalod55tat-dev/my-fyp)
- sim: `sim/2026-12-11_run17_head_screen/` (capture.py, screens.py, head_time.py, boost.py, boost2.py, charts.py, README.md, capture_info.json, screens.json, head_time.json, boost.json, boost2.json, tables.md, logs, R17_2..R17_4 PNGs)
- tools: `tools/runs/r17_fig1.py`, `tools/report/figs_run17.json`
- diagrams: `diagrams/daily/R17_1_Head_Screen_Zoom_F2.{drawio,png}`
- reports: `research/reports/2026-12-11_Run17_AM_report.md`, `reports/BitSieve_Run17_2026-12-11_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `research/INPUTS.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-11_Run17_AM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 16 · 2026-12-10 · PM · Whole-token golden case (28 layers + two-pass LM head + greedy), bit-exact

**Model** (measured: real Qwen3-0.6B weights; exact integer engine (N3.0, Run-8 hardware weight format) + §7.5 VU + K smoothing α = 1 + two-pass head (uniform-S N3.0 screen, top-128 tracker, INT8 pass 2) + greedy; FP model as reference; simulated: Icarus Verilog 12, independent SV fp32 reference)
- New `headspec.py` (A3 head bit-exact: screen, tracker, pass 2, greedy ties → lower row, merged logits for KL).
- E1 `whole_token.py`: prompts A "The capital of France is", B "def fibonacci(n):", 16 greedy tokens each through the decode path (KV caches, one position at a time); E2 prompt A step 0 with the golden beat-level engine in all 112 matrices + vectors for every layer and the head; E3 `e2e_quality.py` (Run-15 text, 1 980 positions, 5 heads on the same spec layers); E4 `early_pos.py` (KL by position 0–63); E5 `sink_prefix.py` (fix candidate).
- SV: `tb_vu.sv` now `-Ptb_vu.P=<pos>` + `+HEAD=` mode (final norm, q8, pass-2 dot, final scale, greedy); Run-12 `tb_topk` on the real screen.

**Key numbers**
- C2 [meas]: beat-level replay = int64 GEMV in 112/112 matrices; 10.54 M beats = 168.6 MB of planes per token, the same for every layer. C1: decode path = teacher-forced pass bit for bit at 32/32 steps. C3: tracker = reference at all steps, 310–585 replacements, 2.1–3.4 k stall cycles [sim].
- Generation [meas]: B = FP for all 16 tokens; A " located in the city of Paris. …" vs FP " Paris. …"; HW token = FP argmax on the same prefix 31/32 (the flip: FP rank 2, HW top-2 gap 0.04). FP argmax in the top-128 at 32/32.
- SV [sim]: 28/28 layers PASS (59 458 values each), 28 layer links PASS, tb_topk PASS (151 936 rows, 428 replacements), head PASS (22 786 values); 3 planted faults FAIL (head s8 group address, K smoothing off, sum order). CI 18 positive + 13 negative.
- All at spec [meas] (KL wiki / code; top-1): FP head 0.216 / 0.194 (74.3 / 83.6 %); full INT8 head 0.222 / 0.196; **two-pass K = 128 0.225 / 0.199 (72.9 / 84.2 %)**; K = 32 0.228 / 0.202; screen only 0.250 / 0.218. Two-pass greedy = full-INT8-head greedy at 1 980/1 980 positions; FP argmax in the top-128 at 100 %. Flips at median FP margin 0.57–0.86 (all positions 0.81–2.18).
- First positions [meas] (KL pos 0 / 1–3 / 4–15 / 16–62): N3.0 spec 1.36 / 0.24 / 0.12 / 0.23; dense INT4 2.12 / 0.41 / 0.39 / 0.44; N4.0 0.94 / 0.14 / 0.10 / 0.14; FP weights + VU 0.0000 / 0.0005 / 0.0005 / 0.0010.
- Sink prefix [meas]: vs FP without prefix pos 0 1.45 → 3.97 (EOT) / 5.06 (newline); vs FP with the same prefix 0.17 (newline); FP(prefix) vs FP 2.9–5.3 → rejected.

**Findings**
1. The whole A3 decode path is specified bit-exactly from token id to token id; the SV reference reproduces it, so the RTL has a complete top-level target.
2. The two-pass head costs +4 % / +2 % KL over an FP head and never changes the greedy token versus a full INT8 head.
3. Position 0 is 5–7× worse than later positions under every weight format (the VU is exact there), likely the first token's massive activations; positions ≥ 4 are fine, so scoring from 16 hid nothing that matters for generation. A sink prefix does not help when the target is the original model.

**Design changes** (A3 edited: version line, §6.6 pass-2 + greedy bit rules, §7.4 step 7, §9 new Run-16 quality table + first-position note, §10 Run-16 kit, §11 item 2, §12; project and repo `docs/`). Datapath unchanged. Rejected: fixed sink prefix with offline KV.

**New in this run:** tritify exact-integer inference (2611.13730), Integer Alibi (2608.13756), apex-inference-chip (GitHub), Massive activations (2402.17762), PrefixQuant (2410.05265), CushionCache (2406.12016).

**Solid redraw:** none left (S1–S10 done by Run 15); not refreshed this run.

**Next main item:** LM-head follow-up (d) (lower screen budget, measured with `e2e_quality.py`), then the top BACKLOG items (first-token weight error, output hash for the board demo) until RTL starts. Week-2 digest Sat 12 Dec PM.

**Repo:** pushed, commits dbc9ba8 (https://github.com/khalod55tat-dev/my-fyp/commit/dbc9ba860d38a85498a4cb5fcf02d729e64a6a9d) and a LOG-mirror follow-up. No catch-up needed (Run 15 was complete at e6b444b).

**Files** (repo khalod55tat-dev/my-fyp)
- sim: `sim/2026-12-10_run16_whole_token/` (headspec.py, whole_token.py, e2e_quality.py, early_pos.py, sink_prefix.py, charts.py, README.md, FORMAT_RUN16.md, whole_token.json, e2e_results.json, early_pos.json, sink_prefix.json, logs, R16_2..R16_5 PNGs, `vectors/` (tokA_L0/L13/L27_p4, tokA_head, MANIFEST_sha256.json), `sv/` (run_sv.sh, sv_results.txt, sv_results_full28.txt))
- SV: `sim/2026-12-10_run15_vu_formats/sv/tb_vu.sv` (parameter P, +HEAD mode, FAULT 6); CI: `scripts/ci_sv.sh`
- tools: `tools/runs/r16_fig1.py`, `tools/report/figs_run16.json`
- diagrams: `diagrams/daily/R16_1_Whole_Token_F3.{drawio,png}`
- reports: `research/reports/2026-12-10_Run16_PM_report.md`, `reports/BitSieve_Run16_2026-12-10_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `research/LOG.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-10_Run16_PM_report.md`, A3, BACKLOG, LOG, INPUTS

## Run 15 · 2026-12-10 · AM · VU number formats bit-exact + token-level vector case (and K smoothing for the INT8 K cache)

**Model** (measured quality: real Qwen3-0.6B weights, teacher forcing, KL to the FP model over WikiText-2 tokens 3072–4607 (3 × 512) + numpy code tokens 0–511, N3.0 engine in the Run-8 hardware weight format (fp32-emulated integer GEMV); measured SFU accuracy vs float64; token case with the exact beat-level golden engine; simulated: Icarus Verilog 12 independent fp32 reference)
- New golden VU `model/golden/vu_a3.py`: fp32 RNE/FTZ ops (no FMA), lane-ordered vsum (16 lanes + halving tree), SFUs rcp / rsqrt / exp2 (ROM 256 words + one correction), q8 / q8_kv, final_scale, rmsnorm, rope (DDR cos/sin row), silu_mul, attention in 256-position blocks (INT8 QK, UINT8 P·s_v per block, online m/l/α).
- E1 `sfu_check.py`; E2 `study.py` (14 variants: ideal VU, draft spec, FP-weight isolation, ROM / block / P / bf16 / fp16 ablations, K smoothing α 0.5 / 1.0); E2b `kcal.py` (per-channel max|k| on WikiText-2 tokens 1024–3071); E3 `token_case.py` (layers 0, 13, 27 at position 299, context 300 = 2 blocks) + vectors + `sv/tb_vu.sv`.

**Key numbers**
- SFU max rel. error [meas]: rcp 3.9e-6, rsqrt 5.8e-6, exp2 3.8e-6, SiLU 8.1e-6; exp2 ROM 64 without linear term 1.1e-2 (rejected).
- KL wiki / code [meas]: N3.0 + ideal VU (FP K/V, Runs 6–14) 0.203 / 0.194; **N3.0 + draft (INT8 K/V, one scale per pos & head) 0.256 / 0.283 (+26 % / +45 %)**; **N3.0 + §7.5 with K smoothing α = 1: 0.216 / 0.194**. FP weights + draft 0.083 / 0.055; + fp q 0.080; + fp q/K/V 0.0000; **+ K smoothing 0.0015 / 0.0013** (α 0.5: 0.0020). bf16 elements +8 %; fp16 elements overflow (NaN). Ablations (exp2 ROM 64, blocks of 32, fp32 P·V) within the ±8 % N3.0 run-to-run spread.
- K channels [meas]: max/median of max|k_d| per head: median 9.6, p90 28, max 100; layer 0 |k| up to 508.
- Token case: decode step = teacher-forced pass bit for bit (qkv, attention, h_mid, gate;up, h_out, new K row) in all 3 layers; engine beat-level replay (376 320 beats per layer) = int64 GEMV; VU op error vs float64: elementwise ≤ 3e-6, attention with same INT8 inputs 0.3–1.0 %, q8 1.8–5.1 %.
- Icarus [sim]: tb_vu 3 PASS (59 490 values per case) and all 6 planted faults FAIL (fmul truncation, vsum order, RoPE sign, exp2 linear term, P truncation, smoothing missing). CI profile now 14 positive + 12 negative checks (38 s).

**Findings**
1. The VU can be specified bit-exactly with fp32 lanes and three 3-KB ROMs; SFU error is 3 orders below the INT8 quantisers.
2. An INT8 K cache with one scale per (position, head), assumed since Run 11, is the only significant VU error on Qwen3 (outlier key channels): +26 % / +45 % end-to-end KL. All earlier KL numbers assumed an FP KV cache.
3. Per-channel K smoothing folded into q (k·(1/c), q·c, c calibrated) removes it (55× lower VU-only KL) without changing the MAC array or the KV layout.

**Design changes** (A3 edited: version line, §2, §3.1, §5 KV note, §7.4 step 3, new §7.5, §8 step 7, §10, §11 items 2 and 5, §12; project and repo `docs/`)
- New §7.5 VU number formats (rounding order of every op, SFUs, attention block algorithm); s_x fp32.
- **K smoothing**: tables c, 1/c per (layer, kv head, channel), 8 KB per layer (224 KB total), from the toolflow (`kcal.py`).
- Rejected: fp16 / bf16 element formats, exp2 ROM 64 without the linear term, fp32 P·V, the unsmoothed INT8 K cache.

**New in this run:** Milakov & Gimelshein online softmax (1805.02867), Softermax (2103.09301), KIVI (2402.02750), SmoothQuant (2211.10438), Kang & Wang (Micromachines 17:84, 2026), MIVE (2606.17781), HCCS (2604.02292).

**Solid redraw:** S10 bytes → chart done (`diagrams/solid_v2/S10v2_Bytes_Time_KV260_chart.png`, KV260 bytes + Run-11 time per token). **S1–S10 are all redrawn.**

**Next main item:** whole-token vector case (28 layers + head, exact integer engine + §7.5 VU) as the first RTL top-level target, then LM-head follow-up (d). Week-2 digest Sat 12 Dec PM.

**Repo:** pushed, commit 945443b (https://github.com/khalod55tat-dev/my-fyp/commit/945443bfb02da48abaf975a11374d2438fcda200). No catch-up needed (Run 14 was complete at 887a199).

**Files** (repo khalod55tat-dev/my-fyp)
- model: `model/golden/vu_a3.py` (new)
- sim: `sim/2026-12-10_run15_vu_formats/` (hwlin.py, sfu_check.py, kcal.py, study.py, token_case.py, charts.py, README.md, sfu_check.json, kcal.json, study_results.json, study_summary.json, token_case.json, logs, R15_2..R15_4 PNGs, `vectors/` (sfu + token_L0/L13/L27_p299 + FORMAT_RUN15.md), `sv/` (tb_vu.sv, run_sv.sh, sv_results.txt))
- CI: `scripts/ci_sv.sh` (tb_vu added)
- tools: `tools/runs/r15_fig1.py`, `tools/solid_v2/s10_bytes_chart.py`, `tools/report/figs_run15.json`
- diagrams: `diagrams/daily/R15_1_VU_Bit_Exact_F6.{drawio,png}`, `diagrams/solid_v2/S10v2_Bytes_Time_KV260_chart.png`
- reports: `research/reports/2026-12-10_Run15_AM_report.md`, `reports/BitSieve_Run15_2026-12-10_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-10_Run15_AM_report.md`, A3, BACKLOG

## Run 14 · 2026-12-09 · PM · Gumbel noise unit + block-refine AGU made bit-exact (vectors, testbenches, CI)

**Model** (measured sampler quality: real Qwen3-0.6B tied head, real h at 256 positions (every 3rd of the Run-13 set, FP layers), screen y_int and refined INT8 logits exactly as A3 after Run 13; exact TV computed over the full vocabulary (logits on the 2^-11 ROM grid, one FFT convolution) at 16 positions; simulated: Icarus Verilog 12 testbenches with independent SV references; estimated: resources)
- Golden (model/golden/bitsieve_a3.py, Run-14 section): Speck32/64 counter-mode PRNG (block {TOK[13:0], row[17:0]}, key GSEED), flat and **segmented** Gumbel ROMs, gn_scale_csr / gn_noise / gn_key (sat36), vu_gumbel_pick (fp32, ties → lower row); block refine blk_list / blk_descriptor / blk_agu / blk_refine.
- E2: coupled Monte-Carlo (6 144 draws per T), exact TV over the top-64 rows, **exact TV over all 151 936 rows** for ROM designs u12, u16, seg6, seg8, seg10 at T = 1.0 / 0.7. E3: PRNG statistics (2^22 counters) + 2 048-draw end-to-end sampling test.
- Vectors: gnu_speck, gnu_rom, gnu_real, gnu_edge, topk_gumbel_real, blk_syn, blk_real; tb_gumbel.sv, tb_blkagu.sv (+ Run-12 tb_topk). CI: scripts/ci_sv.sh + .github/workflows/sv-regression.yml.

**Key numbers**
- Exact TV to softmax(z/T), full vocabulary [meas]: flat u12 0.059 mean / 0.246 worst (T = 1), 0.011 / 0.076 (T = 0.7); **flat u16 (A3 after Run 13) 0.017 / 0.053 (T = 1)**, 0.0027 / 0.018 (T = 0.7); **segmented b = 6 5.3e-5 / 1.6e-4** (T = 1), 1.0e-4 / 3.0e-4 (T = 0.7); b = 8 1.0e-5 / 3.0e-5; b = 10 4.6e-6. Reference: INT8 head vs FP head 0.028 (Run 13). Top-64 rows only, u16 looks fine (2.2e-5): the error is in the tail rows.
- Coupled MC (upper bound on TV), T = 1: u8 0.14, u12 0.061, u16 0.017, u20 0.0039, seg6 0.0018, seg8 0.0005; screen + tracker + VU vs the same noise on the full INT8 head: **0 / 12 288 differ** (K = 32 and 128).
- PRNG [meas]: χ² z 0.83 (PCG64 0.94), bit means 0.4995–0.5004, lag-1 |ρ| ≤ 1.3e-4; end-to-end χ² at 4 positions equal to exact numpy draws.
- CSRs on real data: GSCALE 1.3–2.6e5, GSH 9–12, |n| ≤ 3.4e6 (no saturation); ROM g ∈ [−1.71, 21.78] (17 b).
- Block refine [meas]: 8 + 4 096 reads (66 048 B) per block; real token K = 32: 23 blocks, 94 392 reads, 1.52 MB.
- Testbenches [sim]: 6 PASS (1 024 Speck vectors incl. the published one, 16 384 real rows, 4 096 edge rows, whole real screen through the tracker, 4 104 + 94 392 read addresses and 512 rows of y) and **9 / 9 planted faults FAIL**. CI profile 13 positive + 10 negative checks, ≈ 20 s; **GitHub Actions run on d327360: success**.

**Findings**
1. Run 13's Gumbel mode was not exact as specified: a flat 16-bit ROM has coarse top levels, and with 151 936 competing rows the sampler error (TV 0.017 mean, 0.053 worst at T = 1) is comparable to the INT8 head's own error. Run 13's 4 096 / 4 096 check used the same quantised noise on both sides, so it could not see it.
2. A segmented ROM indexed by the leading ones of a 32-b uniform (+6 bits) fixes it at 1/32 of the ROM size (TV ≤ 3e-4).
3. The screen + tracker never change the Gumbel token; the block-refine AGU and lanes are bit-exact on real weights.

**Design changes** (A3 edited: version line, §6.6, §7.1, §10, §11, §12; project and repo `docs/`)
- §6.6 Gumbel noise unit bit-exact: Speck32/64 counter mode; **segmented Gumbel ROM** (s = leading ones of v, m = next 6 bits; 2 048 × 17 b, Q5.11); n = (g·GSCALE + 2^(GSH−1)) ≫ GSH (1 DSP); key = sat36(y_int + n); VU pick fp32(z·1/T) + g·2^−11, ties → lower row.
- §6.6 block-refine read list + list format (w6 → {n_blocks, block ids}). §7.1 CSRs GSEED, TOK, GSCALE, GSH, INVT. §10 Run-14 kit + CI.
- Rejected: flat Gumbel ROMs (u12, u16); Verilator for CI (Icarus runs every testbench).

**New in this run:** Speck (ePrint 2013/404), Random123 (SC 2011), Squares (2004.06278), ThundeRiNG (2105.09578), Gumbo (NeurIPS 2026); checked LUT-LLM (2511.06174).

**Solid redraw:** S9 toolflow → F4 done (`diagrams/solid_v2/S9v2_Toolflow_F4.drawio`; optional next: S10 bytes → chart).

**Next main item:** bit-exact VU op formats (RMSNorm, RoPE, online-softmax blocks, SiLU·mul) + a token-level vector case (one layer through the VU); then LM-head follow-up (d). Week-2 digest Sat 12 Dec PM.

**Repo:** pushed, commits f42309a (https://github.com/khalod55tat-dev/my-fyp/commit/f42309aa5c0bf5c4703af55ca4f8de3ca692ef50) d327360 (GitHub Actions workflow, https://github.com/khalod55tat-dev/my-fyp/commit/d327360b7f90bb22fe8c79d5f03e6ef853158a90) and 887a199 (report follow-up, https://github.com/khalod55tat-dev/my-fyp/commit/887a199b6c3263dd52786be8fa68b705ba6ea6ad). No catch-up needed (Run 13 was complete at 5917e94).

**Files** (repo khalod55tat-dev/my-fyp)
- model: `model/golden/bitsieve_a3.py` (Speck, Gumbel ROMs, noise unit, VU pick, block refine)
- sim: `sim/2026-12-09_run14_gumbel_blkagu/` (prep_logits.py, gnu_quality.py, tv_exact.py, tv_full.py, prng_check.py, gen_vectors.py, charts.py, README.md, FORMAT_RUN14.md, tables.md, tv_full_T1.0.json, tv_full_T0.7.json, tv_exact.json, gnu_quality.json, prng_check.json, vectors_summary.json, logs, R14_3..R14_5 PNGs, `vectors/` (7 cases + FORMAT_RUN14.md), `sv/` (tb_gumbel.sv, tb_blkagu.sv, run_sv.sh, sv_results.txt))
- CI: `scripts/ci_sv.sh`, `.github/workflows/sv-regression.yml`
- tools: `tools/runs/r14_fig1.py`, `tools/runs/r14_fig2.py`, `tools/solid_v2/s9_toolflow_f4.py`, `tools/report/figs_run14.json`
- diagrams: `diagrams/daily/R14_1_Gumbel_Noise_Unit_F6.{drawio,png}`, `diagrams/daily/R14_2_Block_Refine_Zoom_F2.{drawio,png}`, `diagrams/solid_v2/S9v2_Toolflow_F4.{drawio,png}`
- reports: `research/reports/2026-12-09_Run14_PM_report.md`, `reports/BitSieve_Run14_2026-12-09_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-09_Run14_PM_report.md`, A3, BACKLOG

## Run 13 · 2026-12-09 · AM · Sampling after the two-pass LM head (Gumbel tracker mode) + A7-Lite head without the row copy (block refine)

**Model** (measured sampling quality: real Qwen3-0.6B tied head + real h at 768 positions (Run-12 text: wiki windows 24–31 + code windows 4–7, every 2nd position), FP layers and N3.0 layers, head exactly as A3 after Run 12 (N3.0 screen, uniform-S planes, y_int tracker, INT8 pass 2); simulated: golden tracker timing, Run-9 cycle model for head pass 1 on both boards; estimated: block-refine read time on DDR3 ×16)
- E1: exact total-variation distance (TV) to the FP-head sampler for 7 samplers (greedy; Qwen3 defaults T0.6 k20 p0.95 and T0.7 k20 p0.8; T0.7 p0.9; T1 p0.95; T1 min-p 0.1; T1 full) × variants (full INT8 head, merged SW-only, **truncated = what the hardware has**, A7 block refine, screen only), K = 32 / 128 / 512.
- E2: Gumbel-max sampling with common random numbers (24 576 draws per T); `gumbel_check.py`: Gumbel noise in y_int integers + golden `topk_tracker`, 4 096 draws.
- A7-Lite: distinct 64-row blocks / tiles hit by the real top-K rows → pass-2 bytes and time.

**Key numbers**
- TV to FP-head sampler [meas, FP layers]: greedy / Qwen3 defaults / min-p 0.1: truncated top-K = full INT8 head (0.031–0.034) for every K. T1 full: INT8 0.028, **truncated K = 128 0.106** (K = 32 0.166, K = 512 0.066), merged (SW) 0.034. N3.0 layers: same pattern (T1 full 0.119 vs 0.027).
- FP mass outside the top-K at T = 1 [meas]: K = 128 mean 9.8 %, median 4.5 %, p99 53 % (K = 32 16.2 %, K = 512 5.3 %); at T = 0.6: 0.46 %. FP top-p 0.95 nucleus inside the top-128 at only 49 % of positions (median nucleus 100 tokens).
- Gumbel mode [meas]: P(token ≠ FP-head sample) at T = 1: INT8 0.0351, truncated 128 0.113, **Gumbel 128 0.0351, Gumbel 32 0.0351**; in hardware integers 4 096 / 4 096 draws identical to the full-INT8-head sample; |noise| ≤ 2^23 LSB. Tracker load [sim]: Gumbel K = 128 ≤ 656 inserts, ≤ 3.1 k stall cycles (hidden); K = 32 ≤ 180 inserts.
- Block refine [meas counts / sim / est]: K = 128 → 89.6 blocks (5.9 MB) per token, K = 32 → 24.7 (1.6 MB); A7-Lite pass 2 ≈ 5.0 ms (pess 11.3) after a 38.8 ms screen (INT8 head 102.2 ms); Qwen3 A7-Lite 4.7 → **6.5 tok/s** (INT4 head 6.2). KV260: block refine 59.2 vs row copy 64.8 tok/s.

**Findings**
1. With topk_en the tail logits do not exist; sampling over the K refined logits is exact for greedy, top-k ≤ K and min-p (Qwen3's own defaults), but not for temperature-only / top-p 0.95 at T = 1.
2. Gumbel noise added to y_int before the tracker makes full-vocabulary sampling exact (= INT8 head) at no tracker cost; K = 32 suffices.
3. The two-pass head works without a row copy by re-reading 64-row beat blocks of the column planes (native 16-B reads on DDR3 ×16); worth it on the A7-Lite, not on the KV260.

**Design changes** (A3 edited: version line, inputs line, §5, §6.6, §7 title, §7.1, §7.4, §11, §12; project and repo `docs/`)
- §6.6 sampling rule (VU samples the K refined logits only); **Gumbel mode** (n_i = round(g_i·T/c) added to y_int before the tracker; 16-bit counter PRNG + LUT, 4 units; VU argmax(z/T + g); K = 32 default; no top-p in this mode).
- §6.6/§5 **block refine** for the A7-Lite (no row copy). §7.1 w0 gumbel_en[30], blk_en[31] (w6 = block list). §7.4 step 7.
- Rejected: block refine on the KV260; storing tail logits / a tail-mass estimator.

**New in this run:** FlashSampling (2603.15854), Kool et al. Gumbel-top-k (ICML 2019, 1903.06059), The Truncation Blind Spot (2603.18482).

**Solid redraw:** S8 programming model → F6 done (`diagrams/solid_v2/S8v2_ProgModel_KV260_F6.drawio`). **The S1–S8 redraw order is complete** (optional next: S9 toolflow → F4).

**Next main item:** Verilator / GitHub-Actions CI job (testbench left-overs), golden + vectors for the Gumbel noise unit and the block-refine AGU, then bit-exact VU op formats for a token-level vector case. Week-2 digest on Sat 12 Dec PM.

**Repo:** pushed, commits 4fcd450 (https://github.com/khalod55tat-dev/my-fyp/commit/4fcd45093caf5321f85ab2d8f51da0865523205e) and 5917e94 (A3 §6.6 follow-up, https://github.com/khalod55tat-dev/my-fyp/commit/5917e94f158bf3c2a44b011b249349b840d28483). No catch-up needed (Run 12 was complete at 434991e).

**Files** (repo khalod55tat-dev/my-fyp)
- sim: `sim/2026-12-09_run13_head_sampling/` (capture.py, sampling.py, gumbel_check.py, a7_head.py, analyse.py, README.md, results.json, tables.md, gumbel_check.json, a7_results.json, logs, R13_2..R13_4 PNGs)
- tools: `tools/runs/r13_fig1.py`, `tools/solid_v2/s8_progmodel_f6.py`, `tools/report/figs_run13.json`
- diagrams: `diagrams/daily/R13_1_Head_Sampling_F5.{drawio,png}`, `diagrams/solid_v2/S8v2_ProgModel_KV260_F6.{drawio,png}`
- reports: `research/reports/2026-12-09_Run13_AM_report.md`, `reports/BitSieve_Run13_2026-12-09_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-09_Run13_AM_report.md`, A3, BACKLOG

## Run 12 · 2026-12-08 · PM · Pre-RTL verification kit (STREAM + top-K tracker golden models and vectors, randomised AXI back-pressure)

**Model** (measured head quality: real Qwen3-0.6B tied head + real FP final-norm h at 768 positions (wiki windows 24–31 + code windows 4–7, every 2nd position), N3.0 screen with the golden front-end, hardware scale format; simulated tracker timing: behavioural golden model on 16 real screens; simulated testbenches: Icarus 12 against a randomised stress BFM, not the KV260 PS)
- Golden model `model/golden/bitsieve_a3.py` + `agu16()` (16-beat reads), STREAM (`stream_descriptor`, `stream_reads`, `stream_fifo`), top-K tracker (`topk_key`, `topk_reference`, timed `topk_tracker`).
- Head ranking variants: E exact S_i·y_int, F fp32 key, N y_int only (A3 as written), U uniform super-scale head; INT8 refine of K rows.
- Vectors: axi16 for the 7 Run-8 cases; stream_syn / stream_realK (real layer-13 K cache) / stream_long; topk_real(_rowS), topk_ties(_rowS).
- SV: reusable AXI read-slave BFM (random ARREADY / latency / RVALID / RREADY, protocol checks, fault injection), tb_engine_axi (clocked 4-slice read path, STALL_SCALE), tb_stream_axi, tb_topk; regression ≈ 40 min.

**Key numbers**
- Head KL at K = 128 (wiki / code) [meas]: E 0.00729 (0.00868 / 0.00450); F identical; **N 0.00880 (+21 %), FP argmax missed 0.8 % (2.7 % at K = 32), set overlap 68 %**; **U 0.00731 (+0.3 %), 0 % missed**; screen only 0.0277; full INT8 head 0.0045 (64 pos). Row S spread p99/p1 1.9×; uniform S weight error 6.47e-5 → 6.55e-5 (+1.2 %), no s8 clamps.
- Tracker [sim]: 517 mean / 612 max replacements per token after the fill (A3 random-order estimate ≈ 900); inserts stop after ≈ 20 of 149 tiles; FIFO 4–32 with 8-cycle inserts → ≤ 3 176 stall cycles per token, hidden in one 6 443-cycle tile; 16-cycle inserts → 6 426 (too close). K = 32: 150 / 190.
- Testbenches [sim]: **138 PASS bit-exact** (56 engine runs over nominal / harsh / ideal / O = 4, 78 STREAM, 4 tracker); **7/7 planted faults FAIL**. Engine port utilisation, real cases: ideal 90–96 %, nominal 81–87 %, O = 4 41–45 %, harsh 38–41 %. STREAM 256 KB: staging 1 / 2 / 4 slots → 0.88 / 0.91 / 0.91 words per cycle (nominal), 0.98 at fixed latency; 16 KB streams ≈ 0.6 (start-up latency).
- Real K cache INT8 (per pos, head) + FP16 scale: scores within 1.9 % of FP (max rel., one head) [meas].

**Findings**
1. A3 §6.6 was wrong: the reduce output y_int is not the logit (per-row S_i), so the tracker ranked the wrong rows. One super-scale for the head's screen planes makes y_int exact at +0.3 % KL; no S_i stream, no FP multiplier.
2. The tracker is lightly loaded on real data (vocab order puts high logits early); FIFO 8 + ≤ 8-cycle inserts suffice.
3. The read path is correct under heavy random back-pressure; 16 outstanding reads matter (O = 4 halves utilisation), consistent with Run 9.
4. STREAM needs 2 × 256 B staging per slice; one descriptor per layer's K/V (all kv heads), not per head.

**Design changes** (A3 edited: version line, §3 scratchpad line, §4, §6.4, §6.6, §7.1, §8, §10, §11, §12; project and repo `docs/`)
- §4/§8 LM-head rule: uniform super-scale for the screen planes (row-major pass-2 copy keeps per-row S_i).
- §6.6 tracker: key {y_int + 2^35, ~row} (ties → lower row), fill + heapify, 4-wide pre-filter, insert FIFO 8, heap insert ≤ 8 cycles; fp32 key as fallback.
- §6.4/§7.1 STREAM: w1 n_reads, w2 start (256-B aligned), w5 consumer id; read k → slice k mod 4; 2 × 256 B staging; in-order cut-through drain; one descriptor per layer's K or V.
- Rejected: ranking y_int with per-row S_i; 16-cycle heap inserts; 1 staging slot.

**New in this run:** Qrita (2602.01518), SonicSampler (2607.20475), GarageWorks (2610.15925).

**Solid redraw:** S6 replay → F4 done (`diagrams/solid_v2/S6v2_Replay_KV260_F4.drawio`). **Next: S8 programming model → F6.**

**Next main item:** two-pass head follow-ups (a) sampling over the top-128, (c) A7-Lite head; Verilator/Actions CI job; then bit-exact VU op formats for a token-level vector case.

**Repo:** pushed, commits 08f9f8f (https://github.com/khalod55tat-dev/my-fyp/commit/08f9f8fbee0e1e51f7548940ac172b79c397b401) and 434991e (A3 §3 follow-up, https://github.com/khalod55tat-dev/my-fyp/commit/434991e2a8b3). No catch-up needed (Run 11 was complete at b9a3c28).

**Files** (repo khalod55tat-dev/my-fyp)
- model: `model/golden/bitsieve_a3.py` (agu16, STREAM, top-K tracker)
- sim: `sim/2026-12-08_run12_verif_kit/` (capture.py, head_tracker.py, tracker_timing.py, gen_vectors.py, charts.py, README.md, head_results.json, tracker_timing.json, vectors_summary.json, sv_summary.json, capture_info.json, logs, R12_2..R12_4 PNGs, `vectors/` (11 cases + FORMAT_RUN12.md), `sv/` (axi_rd_bfm.svh, bs_ref_pkg.sv, tb_engine_axi.sv, tb_stream_axi.sv, tb_topk.sv, run_sv.sh, sv_results.txt))
- tools: `tools/runs/r12_fig1.py`, `tools/solid_v2/s6_replay_f4.py`, `tools/report/figs_run12.json`
- diagrams: `diagrams/daily/R12_1_Verification_Harness_F6.{drawio,png}`, `diagrams/solid_v2/S6v2_Replay_KV260_F4.{drawio,png}`
- reports: `research/reports/2026-12-08_Run12_PM_report.md`, `reports/BitSieve_Run12_2026-12-08_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-08_Run12_PM_report.md`, A3, BACKLOG

## Run 11 · 2026-12-08 · AM · VU and inter-matrix time (full decode-token model)

**Model** (simulated; engine = Run-9 cycle model on real Qwen3-0.6B plans of 8 decode tokens, nominal DRAM; VU / attention / firmware = new op-level model `model/cycle/bitsieve_vu.py` with [spec]/[est] parameters; LM-head pass 1 from Run 10; time only, no new quality numbers)
- Per-matrix engine times re-simulated (reproduce Run 9 exactly: D4 14.59, N3.0 11.59, N3.5 13.29, S2.5 9.85 ms) in 3 engine variants: A3.1, descriptor prefetch, + VU-filled histogram. New cycle-model options `desc_prefetch`, `hist_fused`; per-tile reduce end times returned.
- VU steps per layer from A3 §7.4 (RMSNorm, quantise, final scale, q/k head norms, RoPE, KV append, attention = K stream + QK + exp / V stream + AV / normalise, residual, SiLU·mul), PicoRV32 cost per command, KV stream bandwidth from ports × outstanding reads × latency.
- E1 configurations (A3.1 vs fixed), E2 fix ladder, E3 context 128–4096 × KV path, E4 VU sizing E × M, E5 KV INT8/INT4 (time only), E6 scratchpad, E7 A7-Lite. ≈ 1 min compute.

**Key numbers** [sim, context 512 unless stated]
- Full token tok/s (engine only → A3.1 VU → Run-11 VU): dense INT4 + INT8 head 40.9 → 30.9 → 38.1; dense INT4 + INT4 head 51.1 → 36.4 → 46.8; N3.0 + INT8 head 46.6 → 34.1 → 43.0; **N3.0 + two-pass head 64.8 → 42.8 → 57.9**; S2.5 + two-pass 73.1 → 46.2 → 64.4.
- Thesis point vs dense INT4 + INT8 head **1.52×** (engine only 1.58×); vs dense INT4 + INT4 head 1.24×.
- A3.1 reads KV through HPC0 (1 port, 4 GB/s): attention 7.5 ms/token (33 % of the token). Via the engine's 4 HP ports: 1.9 ms.
- Ladder at N3.0 + 2P: 42.8 → desc prefetch 42.8 → VU-filled histogram 43.2 → tile-streamed VU 43.5 → command queue 43.7 → **KV via 4 HP ports 57.9**.
- N3.0 token (17.3 ms): engine 11.35, head 3.84, attention 1.90, VU element-wise 0.17, firmware ≈ 0.
- Context sweep (N3.0 + 2P / dense + INT8, 4 HP): 128: 63.0 / 40.2 (1.57×); 1024: 52.3 / 35.5 (1.47×); 2048: 43.8 / 31.4 (1.40×); 4096: 33.0 / 25.4 (1.30×). With HPC0: 1.12× at 4096.
- VU sizing: M = 128 matches the 4 ports exactly with INT8 KV (GQA 2: 64 B/cycle × 2 MAC/B); M = 256 +0 %; M = 64 −9 % (ctx 512) / −24 % (ctx 2048). E = 4 −2.4 %, E = 64 +0.7 %. INT4 KV: +0.2 % at M = 128; +5.7 % (512) / +32 % (4096) only with M = 256 [time only].
- Scratchpad [est]: scores buffered 30 KB at ctx 512, 47 KB at 1024, 142 KB at 4096; online softmax (256-pos blocks) 29 KB at any context.
- A7-Lite (Qwen3 for comparison, 16-MAC VU at 100 MHz): attention MAC-bound, 36.9 ms at ctx 512; N3.0 + INT8 head 4.0 tok/s (4.4 at ctx 128).

**Findings**
1. With the VU included, BitSieve's per-token speed-up at the thesis point is 1.52× (ctx 512), not the engine-only 1.58×; it falls with context because KV bytes are not reduced.
2. A3.1's VU KV path (HPC0) is a real bottleneck; the engine's 4 HP ports must carry the KV stream (independently supported by PD-Swap on a KV260).
3. 128 MAC/cycle is exactly right for INT8 KV on 4 HP ports; the element-wise VU work is small (≈ 12 µs per layer).
4. Next C1 extension for long contexts: SparQ-style |q|-channel selection on the K cache (backlog).

**Design changes** (A3 edited: version line, §3, §3.1, §5, §6.1, §6.4, §7.1, §7.4, §9, §11, §12; project and repo `docs/`)
- KV stream mode: descriptor mode 2 = STREAM (the code M2 freed); the slices read a contiguous region and the routers send beats to a 64-B/cycle VU FIFO. Used for K/V streams and LM-head pass-2 rows. HPC0 keeps KV append writes and small reads.
- VU: E = 16, M = 128 confirmed; VU command queue; tile-streamed post-processing; online softmax in 256-position blocks; scratchpad 32 → 64 KB.
- §6.1 option hist_fused (VU quantise pass fills the histogram).
- Rejected: M = 256 with INT8 KV, E > 16.

**New in this run:** SparQ Attention (2312.04985), Quest (2406.10774), PD-Swap (KV260, 2512.11550), FOSCAR (2611.09722).

**Solid redraw:** S4 tiering → F5 + F3-style histogram done (`diagrams/solid_v2/S4v2_Tiering_KV260_F5.drawio`). **Next: S6 replay → F4.**

**Next main item:** testbench upgrades (randomised AXI back-pressure, token-level vector case, STREAM descriptor vectors), then the two-pass head follow-ups.

**Repo:** pushed, commits 5b885d6 (https://github.com/khalod55tat-dev/my-fyp/commit/5b885d60ecb4d970039517e84054f78f70f2c2bc) and b9a3c28 (A3 follow-up, https://github.com/khalod55tat-dev/my-fyp/commit/b9a3c28). No catch-up needed (Run 10 was complete at bb0b7bb).

**Files** (repo khalod55tat-dev/my-fyp)
- model: `model/cycle/bitsieve_vu.py` (new), `model/cycle/bitsieve_cycle.py` (options desc_prefetch / hist_fused, red_end)
- sim: `sim/2026-12-08_run11_vu_token/` (engine.py, study.py, charts.py, tables.py, README.md, engine_{D4,N3.0,N3.5,S2.5}.json, results.json, tables.md, hist_example.json, study.log, R11_2..R11_6 PNGs)
- tools: `tools/runs/r11_fig1.py`, `tools/solid_v2/s4_tiering_f5.py`, `tools/report/figs_run11.json`
- diagrams: `diagrams/daily/R11_1_Decode_Step_VU_KV_F6.{drawio,png}`, `diagrams/solid_v2/S4v2_Tiering_KV260_F5.{drawio,png}`
- reports: `research/reports/2026-12-08_Run11_AM_report.md`, `reports/BitSieve_Run11_2026-12-08_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-08_Run11_AM_report.md`, A3, BACKLOG

## Run 10 · 2026-12-07 · PM · LM-head study (two-pass LM head)

**Model** (measured quality: real Qwen3-0.6B weights + real final hidden states, Run-7 datapath; simulated time: Run-9 cycle model, nominal / pessimistic DRAM, real per-token head plans; pass 2 estimated)
- Text: the Run-7 WikiText-2 copy + 32 new eval windows (24–55): 40 wiki windows + 12 code windows, every second position → 2 912 scored positions. Calibration windows 8–23 only for the static hot-column lists.
- h captured with FP layers, uniform N3.0 layers and dense INT4 (D4) layers; ≈ 45 min on 2 CPUs.
- Head variants on the tied 151 936 × 1024 head: FP, A8, I8n (A3.1 nested INT8 head), I4, static keep-lists Hot16/64/128, per-token Dyn6.25/12.5/25, the layer menu (N3.0–N5.0, S2.0–S3.5), and **two-pass heads** 2P:<screen>+K (screens I4, S3.0, S2.5, S2.0, N3.0; K = 8–512).

**Key numbers**
- Head input: max/rms median 14.6, kurtosis 63, top-16 channels 53 % of Σh²; INT8 x alone KL 0.004 (A8) [meas].
- Head only (FP layers, KL wiki / code; head ms nominal [sim]): I8n 0.0043 / 0.0026, 9.85 ms; I4 0.047 / 0.030, 4.96 ms; N3.0 0.035 / 0.022, 3.83 ms; Dyn6.25 0.0158 vs static Hot64 0.0177 at equal bytes; **2P:N3.0+128 0.0087 / 0.0048 at 3.84 ms**; 2P:N3.0+512 0.0065 / 0.0036.
- Screen recall: the FP argmax is in the pass-1 top-32 for all 2 912 positions and every screen; top-1 = the INT8 head's for K ≥ 32 [meas].
- End to end (KL wiki / code; tok/s nominal [sim]): dense INT4 + INT8 head 0.486 / 0.296, 40.9; dense INT4 + INT4 head 0.517 / 0.321, 51.1; dense INT4 + two-pass 0.496 / 0.301, 51.1; N3.0 + INT8 head 0.236 / 0.147, 46.6; N3.0 + INT4 head 0.272 / 0.174, 60.4; **N3.0 + 2P:N3.0+128 0.241 / 0.149, 64.8 (pessimistic 53.5)**; N3.0 + 2P:S2.0+512 0.249 / 0.152, 70.1.
- Pass 2 [est]: ≈ 13 µs per token at K = 128 (K × 1 034 B reads + K × 8 VU cycles).

**Findings**
1. The LM head only has to rank: a cheap screen + INT8 recomputation of the top-128 rows gives INT8-head quality (+2 % KL) at 39 % of its time → 1.39× per token at N3.0.
2. BitSieve's per-token tiering also pays on the head: an N3.0 screen beats an INT4 screen at fewer bytes (0.0087 vs 0.0114 at K = 128).
3. A per-token 8-b column choice beats a static outlier keep-list at equal bytes (supports C1).
4. Thesis point now: N3.0 + two-pass head 64.8 tok/s vs dense INT4 40.9 (INT8 head) / 51.1 (INT4 head), at half the KL [sim + meas, engine only].

**Design changes** (A3 edited: version line, §4, §5, §6.6, §7.1, §7.4, §9, §11, §12; project and repo `docs/`)
- Two-pass LM head: pass 1 = M1 N3.0 screen on the engine with a **top-K tracker** on the reduce output (K = 128 default; BRAM min-heap + 4-wide threshold pre-filter); pass 2 = VU recomputes the K rows at INT8 from a **row-major INT8 head copy** (1 034 B per row, ≈ 157 MB, KV260 only).
- Descriptor w0: topk_en[25], log2K[29:26]. Firmware step 7 updated.
- Rejected: static outlier keep-lists; the INT4 head alone (+15 % end-to-end KL).

**New in this run:** Loretz & Hochreiter (ICML 2026, vector-index LM head, 2608.27460), SVD-Softmax (NeurIPS 2017), L2S (ICLR 2019, 1810.12406), FR-Spec (2502.14856), SlimSpec (2605.10453), TensorRT-Edge-LLM vocabulary reduction.

**Solid redraw:** S2 storyboard → F1 done (`diagrams/solid_v2/S2v2_Storyboard_KV260_F1.drawio`). **Next: S4 tiering → F5 + F3-style histogram.**

**Next main item:** the four pre-RTL items are done; next is the top BACKLOG item (VU / inter-matrix time in the cycle model), then the two-pass head follow-ups.

**Repo:** pushed, commits a4d75b2 (https://github.com/khalod55tat-dev/my-fyp/commit/a4d75b2da5007ae1901f6c37f189569660652e8b) and bb0b7bb (A3 wording follow-up, https://github.com/khalod55tat-dev/my-fyp/commit/bb0b7bb5facfb4e572718a83102e9449970a6b81). No catch-up needed (Run 9 was complete at ebe6db0).

**Files** (repo khalod55tat-dev/my-fyp)
- sim: `sim/2026-12-07_run10_lm_head/` (prep_data.py, capture.py, headlib.py, head.py, head_cycle.py, charts.py, tables.py, README.md, results.json, cycle_results.json, tables.md, data_info.json, capture.log, head.log, head_cycle.log, R10_2..R10_5 PNGs, R10_bytes.png)
- tools: `tools/runs/r10_fig1.py`, `tools/solid_v2/s2_storyboard_f1.py`, `tools/report/figs_run10.json`
- diagrams: `diagrams/daily/R10_1_Two_Pass_LM_Head_F5.{drawio,png}`, `diagrams/solid_v2/S2v2_Storyboard_KV260_F1.{drawio,png}`
- reports: `research/reports/2026-12-07_Run10_PM_report.md`, `reports/BitSieve_Run10_2026-12-07_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-07_Run10_PM_report.md`, A3, BACKLOG

## Run 9 · 2026-12-07 · AM · Cycle-level model of the KV260 engine

**Model** (simulated, cycle-level; real Qwen3-0.6B plans from the A3.1 golden model for 8 decode tokens of 2 prompts; engine only, VU excluded)
- New `model/cycle/bitsieve_cycle.py`: discrete events, one per 256-B read, at 250 MHz. It models HP ports (≤ 1 AR/cycle, O outstanding), a shared FCFS DDR4 (η·19.2 GB/s + a per-run-start penalty), lanes at 1 beat/cycle, a 256-cycle drain with ping-pong banks, dynamic dispatch without a tile barrier, the overlapped front-end and the matrix-end reduce.
- DRAM bounds:
  - optimistic: η 0.914, no penalty;
  - nominal: η 0.845 (Li et al.) + 3.77 ns per run start, calibrated to Run 3's N3.0 (it reproduces Run 3's S2.0 0.95 without refit);
  - pessimistic: 28 ns per run start, 600 ns latency.
- E1 points (D4, N3.0, N3.5, P3.5 per-layer, S2.5) × bounds + LM head; E2 O × L sweep; E3 ablations; E4 per group; E5 A7-Lite. ≈ 2.5 min on 1 CPU.

**Key numbers** [sim, nominal]
- Layers: dense INT4 14.59 ms, N3.0 11.59 ms (1.26×; bytes 1.33×), N3.5 13.29, P3.5 13.28, S2.5 9.85.
- LM head: INT8 9.85 ms (**46 % of an N3.0 token**), INT4 4.96 ms.
- tok/s, + INT8 head: D4 40.9, **N3.0 46.6 (1.14×; pessimistic 1.03×)**, N3.5 43.2, S2.5 50.8. + INT4 head: 51.1 → 60.4. Earlier estimate: 42.1 → 48.7.
- Outstanding reads (N3.0, efficiency vs 16 GB/s): O = 4 → 0.66 at 300 ns; O = 8 → 0.91 up to 300 ns, 0.83 at 500 ns; O = 16 → 0.90 up to 800 ns.
- Losses at N3.0: front-end 2.3 %, matrix tails 2.0 % (o, down ≈ 4 % each), DRAM run-start cost; scale stalls ≈ 300 cycles per token; partial-y reuse conflicts 0. Port utilisation 0.94 (dense 0.99).
- Ablations: claim-on-done +0.9 %; reduce 1 row/cycle +3.0 %; pass 2 at 1 col/cycle +0.6 %; half-group units o/down −0.3 % (+0.7 % bytes); 8-DSP drain −0.5 %; slices 3 / 2 / 8 → +29 % / +88 % / −0.8 %.
- A7-Lite (Qwen3 for comparison only): dense 4.0, N3.0 4.7, S2.5 5.1 tok/s.

**Findings**
1. 4 HP ports (16 GB/s) ≈ the DRAM's sustained bandwidth (16.2 GB/s): the KV260 is balanced, so DRAM inefficiency from sparse reads costs time, and more slices do not help.
2. The INT8 LM head is the bottleneck after BitSieve (46 % of the token) → LM-head study next.
3. 16 outstanding 256-B reads per HP port are required (the HP issuing maximum).

**Design changes** (A3 edited: version line, §3, §5 header, §6.1, §6.3, §6.6, §9, §11, §12; project and repo `docs/`)
- §6.3: 16-beat (256 B) reads, 16 outstanding per HP port, look-ahead unit claim.
- §6.1: pass 2 at 4 columns/cycle. §6.6: reduce at 4 rows/cycle; two partial-y buffers confirmed.
- §3: HP1/HP2 share a DDRC port (measure at bring-up; QoS registers if needed).
- §9: simulated table replaces the estimate. §11 item 3 done.
- Rejected: half-group units, 8-DSP drain, more than 4 slices.

**New in this run:** Serrano-Cases et al. (ECRTS 2021, HP1/HP2 share a DDRC port; QoS), Restuccia et al. (IEEE TC 2023, ZynqMP PS/DRAM latency), AMD HP traffic-shaping wiki (issuing capability ≤ 16, bursts sliced at 16 beats), Marjanović blog (≈ 280 ns HP read), LLaMCAT (checked, not adopted).

**Solid redraw:** S5 layout → F2 done (`diagrams/solid_v2/S5v2_DRAM_Layout_KV260_F2.drawio`). **Next: S2 storyboard → F1.**

**Repo:** pushed, commit ebe6db0 (https://github.com/khalod55tat-dev/my-fyp/commit/ebe6db059b1812e301224e9a29ce1870eb9751b8). No catch-up needed (Run 8 was complete at 12d6f2b).

**Files** (repo khalod55tat-dev/my-fyp)
- model: `model/cycle/bitsieve_cycle.py`
- sim: `sim/2026-12-07_run9_cycle_model/` (capture.py, common.py, calib.py, study.py, charts.py, tables.py, README.md, calib.json, results.json, tables.md, capture_info.json, study.log, R9_2..R9_5 PNGs)
- tools: `tools/runs/r9_fig1.py`, `tools/solid_v2/s5_layout_f2.py`, `tools/report/figs_run9.json`
- diagrams: `diagrams/daily/R9_1_KV260_Cycle_Model_F6.{drawio,png}`, `diagrams/solid_v2/S5v2_DRAM_Layout_KV260_F2.{drawio,png}`
- reports: `research/reports/2026-12-07_Run9_AM_report.md`, `reports/BitSieve_Run9_2026-12-07_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-07_Run9_AM_report.md`, A3, BACKLOG

## Run 8 · 2026-12-06 · PM · Golden test-vector generator for every RTL block (A3.1 golden model)

**Model** (measured, real Qwen3-0.6B weights + real activations of 2 decode tokens of one 59-token prompt; hardware scale format; RTN)
- New A3.1 golden model `model/golden/bitsieve_a3.py` (packer, front-end, planner, dispatch, AGU, router, lane, drain, reduce). The A2-era `bitsieve_model.py` no longer matched the spec.
- Full-model replay: 112 matrices × {N3.0, N3.5, S2.5, D4} × 2 tokens = 896 runs, 91 M beats, beat by beat. ≈ 9 min on 2 CPUs.
- Vectors ($readmemh): exhaustive lane table (8 192 rows), 44-case front-end suite, 4 synthetic + 3 real full-chain cases. Checked by an independent SystemVerilog reference in Icarus Verilog 12.

**Key numbers**
- 896/896 bit-exact vs int64 GEMV; tier map = `budget_masks_hw()` in every run; beat count = plan in every run [meas]. Icarus: 0 mismatches in every case; flipped-bit control → FAIL.
- Widths: acc real 15 b / worst 18 b (20 b ok); y real 27 b / worst **35 b** (A3.1 had 32 b) [meas / analytic].
- Slice efficiency (4 slices, unit-level [sim]): per-tile barrier 90.8 % → matrix barrier **97.1 %** at N3.0 (qkv 87 → 98 %, gu 91 → 99 %, o stays 91 %); LPT +0.3 %.
- AXI: mean 1.2–1.6 KB per read sparse vs 3.9 KB dense; ≈ 125 k reads/token at N3.0 vs 57 k dense; max plan entries 779 (Plan RAM 4096) [meas].
- Scale format (s8 × FP16 super-scale): ≤ 1 % extra weight-error energy (INT4 0.01507 vs 0.01499) [meas]. 8-bit frac fields: up to 5 columns off, cannot express N = d_in.

**Design changes** (A3 edited: version line, §2, §4, §6.1–6.3, §6.6, §7.1, §10, §11, §12; project and repo `docs/`)
- Partial y / reduce 32 → 36 b. No per-tile slice barrier (two partial-y buffers per slice, ping-pong by tile parity).
- Descriptor w7 = {tag[31:29], N_any[28:16], N_hi[12:0]} (exact budgets); w0 frac informative only.
- Bit layouts fixed: Plan RAM entry, code bit order, scan output {b_full, r}, scale-format rule; Θ only on N0 runs. M2 dropped from RTL v1.

**New in this run:** Hummingbird (KV260 94 % DDR bandwidth, 2507.03308), CGRA4ML (randomised AXI back-pressure TBs, 2408.15561), AMD HP-port traffic shaping wiki.

**Solid redraw:** S7 lane → F6 + worked example done (`diagrams/solid_v2/S7v2_Lane_Scale_F6.drawio`). **Next: S5 layout → F2.**

**Repo:** pushed, commit 12d6f2b (https://github.com/khalod55tat-dev/my-fyp/commit/12d6f2b54e72031e235b9f58633a7275b50c24c7). No catch-up needed (repo complete at d101df7).

**Files** (repo khalod55tat-dev/my-fyp)
- model: `model/golden/bitsieve_a3.py`
- sim: `sim/2026-12-06_run8_golden_vectors/` (capture.py, wload.py, replay.py, analyse.py, balance.py, gen_vectors.py, charts.py, README.md, replay_results.json, analysis.json, balance.json, tables.md, vectors_summary.json, capture_info.json, R8_2..R8_4 PNGs, `vectors/` (9 cases + FORMAT.md), `sv/` (bs_ref_pkg.sv, tb_lane.sv, tb_frontend.sv, tb_engine.sv, run_sv.sh, sv_results.txt))
- tools: `tools/runs/r8_fig1.py`, `tools/solid_v2/s7_lane_f6.py`, `tools/report/figs_run8.json`
- diagrams: `diagrams/daily/R8_1_Golden_Vector_Loop_F4.{drawio,png}`, `diagrams/solid_v2/S7v2_Lane_Scale_F6.{drawio,png}`
- reports: `research/reports/2026-12-06_Run8_PM_report.md`, `reports/BitSieve_Run8_2026-12-06_PM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`, `README.md`, `sim/README.md`
- project: `claude/fyp2/daily/2026-12-06_Run8_PM_report.md`, A3, BACKLOG

## Run 7 · 2026-12-06 · AM · Qwen3-0.6B validation, part 2 (per-layer allocation, low-bit floor, GPTQ planes)

**Model** (measured, real Qwen3-0.6B weights, simulated datapath; same rules as Run 6: INT8 per-token activations, G = 128, RTN INT4 sign-magnitude + residual nibble, hardware scan, LM head FP)
- New text windows (Run 6's recipe was not saved): WikiText-2 test (first 131 KB) eval windows 0–7 (H0 fit / H1 held-out), **calibration windows 8–23 (2 048 tokens, disjoint)**, 4 code windows. FP PPL wiki 42.1, code 12.7. All baselines re-measured.
- Per-matrix output-error proxy (112 matrices × 9 options) + GPTQ Hessians from the calibration windows; 28 measured block probes (4 layers × group at S2.0, H0); KL model pred = c[block, group] × proxy; exact 2-D knapsack over 112 matrices. About 45 forward passes, ≈ 55 min.

**Key numbers** (measured; KL held-out H1 / code)
- Dense INT4 0.469 / 0.357. N3.0 0.255 / 0.239. N3.5 0.180 / 0.134. S2.5 0.682 / 0.585.
- Per-layer plans: 2.5 b 0.544 / 0.410 (−20 % / −30 % vs S2.5; −16 % / −28 % vs per-type). 3.0 b without floor 0.332 / 0.215 (+30 % / −10 % vs N3.0). 3.5 b without floor 0.201 / 0.160 (+12 % / +20 %).
- **Low-bit floor (no M0 below 3 b/w at B ≥ 3):** 3.0 b → the allocator returns uniform N3.0; 3.5 b → 0.168 / 0.125 (−6 % / −6 % vs N3.5; H0 unchanged, so small).
- Cap 5 b/w: per-layer 0.472 / 0.334 vs per-type 0.452 / 0.347 → keep per-type.
- Additive model: uniform points ×0.87–1.08; plans with heavy skipping ×1.12–1.22 under-predicted.
- GPTQ (2 048 wiki tokens): dense INT4 0.291 / 0.656 (−38 % / +84 % vs RTN); t changed for 22–31 % of weights, r clips for the same share; N3.0 GPTQ 0.405 / 0.433 (+59 % / +81 %). RTN N3.0 vs GPTQ INT4: −12 % / −64 %.

**Findings**
1. At 3.0 b/w uniform nested N3.0 is the right plan; per-layer pays at ≤ 2.5 b/w and modestly at 3.5 b/w.
2. Skipping 50 % of any matrix at B ≥ 3 is a cliff the additive model misses → floor (cf. arXiv 2609.34866).
3. Local output error is nearly flat over layers; measured sensitivity is at L0–3 (all groups) and the last block's gate;up.
4. GPTQ t is incompatible with the residual nibble; GPTQ also overfits small in-domain calibration.

**Design changes** (A3 edited: version line, §1, §4, §6 title, §8, §9, §11, §12; project and repo `docs/`)
- §8 allocator: probe-calibrated model + low-bit floor + keep-uniform-unless-held-out-win rule. Plans: 3.0 b → uniform N3.0; 3.5 b → per-layer; ≤ 2.5 b → per-layer; cap 5 → per-type.
- §8 quantiser: RTN t for M1; GPTQ only for M0/M3 with a domain-covering calibration set. Residual-aware GPTQ → backlog.
- §1: StrataFlux (2611.08363) added to the prior art. Datapath unchanged.

**New in this run:** layer role vs sensitivity (2609.34866), StrataFlux (2611.08363), BS-Spec (2610.22877), MXSens (2607.17733), LieQ (2508.03332), MoBiQuant (NeurIPS 2026).

**Solid redraw:** S3 engine → F6 done (`diagrams/solid_v2/S3v2_Engine_KV260_F6.drawio`). **Next: S7 lane → F6 + worked example.**

**Repo push refused again** (repo not in the scheduled task's authorised set). Commit 9c6788c sent to Khalid as `BitSieve_Run7_commit.bundle` (base cf03e29; also restores `model/qwen3np.py`). Run 6's sim folder and S1 v2 are still only in the Run-6 bundle.

**Files** (repo khalod55tat-dev/my-fyp, in the bundle)
- sim: `sim/2026-12-06_run7_qwen3_perlayer/` (prep_data.py, calib.py, run7lib.py, study.py, fix.py, charts.py, tables.py, results_run7.json, proxy.json, gptq_stats.json, tables.md, R7_*.png, README.md, logs)
- model: `model/qwen3np.py` (restored); tools: `tools/runs/r7_fig1.py`, `tools/solid_v2/s3_engine_f6.py`, `tools/report/{mkreport.py, html2pdf.js, figs_run7.json}`
- diagrams: `diagrams/daily/R7_1_Qwen3_Layer_Plan_F3.{drawio,png}`, `diagrams/solid_v2/S3v2_Engine_KV260_F6.{drawio,png}`
- reports: `research/reports/2026-12-06_Run7_AM_report.md`, `reports/BitSieve_Run7_2026-12-06_AM.pdf`; docs: `docs/A3_BitSieve_Architecture_Spec.md`; `research/BACKLOG.md`
- project: `claude/fyp2/daily/2026-12-06_Run7_AM_report.md`, `claude/fyp2/model/r7_{run7lib,study,calib,fix}.py`, `claude/fyp2/model/r7_tables.md`

## Run 6 · 2026-12-05 · PM · Qwen3-0.6B validation, part 1 (+ Week-1 digest)

**Model** (measured, real Qwen3-0.6B weights, simulated datapath; same rules as GPT-2: INT8 per-token activations, G = 128, RTN INT4 sign-magnitude + residual nibble, hardware log-bin scan, LM head FP)
- New numpy Qwen3 model `model/qwen3np.py` (repo). Tied head checked (lm_head = embedding). Greedy "The capital of France is" → "Paris". FP PPL 32.5 (wiki, 128-token context), 7.0 (code).
- Text: 8 × 128-token windows of WikiText-2 raw test (first 131 KB only, public GitHub copy), H0 = 0–3 fit, H1 = 4–7 held-out; 4 windows of numpy source = domain-shift set.
- 36 runs: 12 uniform, 20 isolated (group × format), 4 per-type knapsack plans (fit H0).

**Key numbers** (measured; KL wiki / PPL wiki unless marked)
- Dense INT4 0.437 / 48.5. A8 only (FP weights) 0.028 / 34.0.
- {4,skip}: 2.0 b 1.570 / 143; 2.5 b 0.624; 3.0 b 0.493; 3.5 b 0.441 (≈ INT4).
- **Nested: 3.0 b 0.216 / 38.4; 3.5 b 0.138; 4.0 b 0.098.** (GPT-2: INT4 0.115, N3.0 0.132.)
- {4,2,skip} 3.0 b 0.756 (loses). Selectors at 2 b: HW scan 1.570, exact top-k 1.589, WINA 1.628.
- Isolated (one group type at a time), KL at {4,skip} 3 b / INT4: qkv 0.157 / 0.139; o 0.043 / 0.041; gate;up 0.170 / 0.140; down 0.108 / 0.109.
- Per-type plans (KL H1 held-out / code): B 2.5: 0.571 / 0.444 (−9 % / −6 % vs S2.5); B 3.0 = uniform N3.0; B 3.0 cap 5: 0.427 / 0.306 (−15 % / −18 % vs S3.0; INT4 H1 = 0.453) at 4.8 b/w stored. B 3.5 (reduced menu) +15 % vs N3.5. Additive model within 9 %.

**Findings**
1. On Qwen3 the nested mode halves dense-INT4 KL at 25 % fewer bytes; {4,skip} alone buys only 12.5 %.
2. **Contradiction with A3 §9:** B = 2 b/w is not quality-feasible on Qwen3 with RTN (PPL 143). The operating point is ≈ 3 b/w nested (KV260) or 3.0 b/w capped plan (A7-Lite).
3. gate;up is the most sensitive group; down skips 25 % of its input for free (SwiGLU sparsity). The HW scan equals exact top-k; WINA does not help on SwiGLU.
4. The allocator generalises: plan rankings hold on held-out wiki and on code.
5. Qwen3 is ~4× more RTN-sensitive than GPT-2 (consistent with arXiv 2505.02214) → GPTQ-rounded planes are a priority idea.

**Design changes** (A3 edited: version line, §4, §8, §9, §11, §12; project and repo)
- M1 nested is the default mode for B ≥ 3; M0 only where the allocator picks it.
- Pluggable quantiser in the toolflow (GPTQ-style rounding to test; no hardware change).
- §9: B = 2 rows relabelled as a bandwidth ceiling; thesis operating point ≈ 3 b/w nested.
- Datapath unchanged.

**New in this run:** Qwen3 quantisation study (2505.02214), On-Device Qwen2.5 on KV260 (2504.17376), Prox (2607.27591), "Perplexity understates" (2609.23125).

**Solid redraw:** S1 → F6 done (`diagrams/solid_v2/S1v2_SoC_KV260_F6.drawio`). **Next: S3 engine → F6.**

**Repo backfill done** (Day 2 – Run 5 scripts → `model/runs/`, `tools/runs/`; week diagrams → `diagrams/daily/` with PNGs).

**Files** (repo khalod55tat-dev/my-fyp)
- sim: `sim/2026-12-05_run6_qwen3_validation/` (prep_data.py, sanity.py, qwen3_study.py, charts.py, tables.py, results_run6.json, R6_*.png, README.md)
- model: `model/qwen3np.py`; tools: `tools/runs/r6_fig1.py`, `tools/solid_v2/s1_soc_f6.py`, `tools/report/{mkreport.py, html2pdf.js}`
- diagrams: `diagrams/daily/R6_1_Qwen3_Layer_Stack_F3.{drawio,png}`, `diagrams/solid_v2/S1v2_SoC_KV260_F6.{drawio,png}`
- reports: `research/reports/2026-12-05_Run6_PM_report.md`, `reports/BitSieve_Run6_2026-12-05_PM.pdf`, `research/reports/BitSieve_Week1_Digest.md`, `reports/BitSieve_Week1_Digest.pdf`
- project: `claude/fyp2/daily/2026-12-05_Run6_PM_report.md`
- Note: the study was killed twice by the sandbox's 6 GB memory limit (fixed with batch 2 and in-place KL); results are resumable and unaffected.
- Note (added Run 7): this run's push was refused, so these repo paths exist only in `BitSieve_Run6_commit.bundle` (and the "repo backfill" with them). Run 7 restored `model/qwen3np.py`.

## Run 5 · 2026-12-05 · AM · Held-out check + footprint-capped allocation (GPT-2)

**Model** (measured KL, real GPT-2 124M weights, simulated datapath; the Run-4 set-up reproduces: INT4 0.1149, {4,skip} 2 b 1.2757, qkv {4,skip} 1.5 b 0.2231)
- 2-fold split of the 24 × 128 FP-sampled sequences (H0 = 0–11, H1 = 12–23). Every run is scored per half.
- Phase A: 52 runs (Run-4 menu + N3.0). Phase B: 48 probes. Phase J: about 50 joint runs.
- New 2-D exact multiple-choice knapsack: fetched bits ≤ B and stored bits ≤ cap (nested = 8 b/w stored, {4,skip}/INT4 = 4).

**Key numbers** (measured, held-out = fitted on one half, scored on the other, mean of both folds)
- Per-layer × type plan vs best uniform, held-out (in-sample):
  - 2.0 b: −26.6 % (−26.6 %).
  - 2.5 b: −23.3 % (−23.9 %).
  - 3.0 b: −15.4 % (−15.4 %).
  - 3.5 b: −9.2 % (−9.3 %).
- Plan agreement H0 vs H1: 100 % of 48 matrices at 2.0 and 3.0 b, 92 % at 2.5 b, 94 % at 3.5 b. Spearman ρ: probes 0.994, menu 0.998.
- Storage cap at B = 3.0 (held-out KL): cap 4 → 0.165; cap 4.5 → 0.141; cap 5 → 0.129; cap 5.5 → 0.120; cap 6 → 0.121; uncapped (6.9 b/w) → 0.111.
  - References: dense INT4 0.115; uniform {4,skip} 3.0 b 0.186.
- Cap 5 at B = 3.25 → 0.103. Cap 4 at B = 3.25 / 3.5 / 3.75 → 0.136 / 0.123 / 0.118.
- Dense-INT4 quality point:
  - ≈ 3.1 b under a 5 b/w cap (≈ 22 % fewer bytes; interpolated);
  - ≈ 3.8–4.0 b at the INT4 footprint (≤ 5 %);
  - ≤ 3.0 b uncapped.
- ESTIMATE, Qwen3-0.6B DRAM with the A3 §5 base of 439 MB: cap 5 ≈ 494 MB (fits, tight); cap 4.5 ≈ 467 MB; uncapped ≈ 600 MB (does not fit).

**Findings**
1. The allocator does not overfit the calibration sequences. Caveat: both halves are GPT-2-sampled text, so this is not a domain-shift test.
2. The 512 MB footprint is the binding limit on the A7-Lite. Skip-only cannot beat dense INT4 at the INT4 footprint; the nested mode (C2) is essential.
3. Under a cap, N1 goes to qkv first.
4. GRINQH (full read, NeurIPS 2026 poster confirmed): static per-layer thresholds, so bytes per token vary (2.01–2.22 b for a 2 b target). b_max storage for every matrix. The precision mix is "not optimized".

**Design changes** (A3 edited: §2, §5, §8, §9, §11, §12)
- Allocator = 2-D knapsack (fetch + storage cap) + held-out validation.
- A7-Lite cap = 5 b/w (4.5 if the image does not fit); no cap on the KV260.
- No datapath change.
- Next footprint step: column-granular N1.

**New in this run:** GRINQH (full read), GAMMA, SignRoundV2, AutoEMatic, MCBP, BPDQ (links in the report).

**Files**
- model: `claude/fyp2/model/{r5_holdout.py, r5_analysis.py, r5_charts.py, r5_extra.py}`
- tools: `claude/fyp2/tools/{r5_fig1.py, r5_fig2.py}`
- diagrams: `claude/fyp2/diagrams/zafri_style/{R5_1_Storyboard_GRINQH_vs_BitSieve, R5_2_Footprint_Capped_Plans}.drawio` (charts R5.3–R5.6 are in the PDF)
- daily: `claude/fyp2/daily/2026-12-05_Run5_AM_report.md`
- PDF sent to Khalid: `BitSieve_Run5_2026-12-05_AM.pdf`
- Note: this extra run fired at 12:43 MYT (AM slot by the 14:00 rule). The Week-1 digest is left for Run 6 (PM).

## Run 4 · 2026-12-05 · AM · Per-matrix byte budgets (layer × type allocation) on GPT-2

**Model** (measured KL, real GPT-2 124M weights, simulated datapath; the same set-up as Day 1/2, which reproduces: INT4 0.1149, {4,skip} B = 2 1.2757, nested B = 3 r = .05 0.1316)
- Phase A: 48 isolated runs (one matrix type at one of 12 options, the rest FP).
- Phase B: 48 single-matrix probes ({4,skip} 2 b).
- Phase C/D: an exact multiple-choice knapsack on an additive KL model, per type (4 budgets) and per layer × type (48), validated by 26 joint runs at B ∈ {2, 2.5, 3, 3.5, 4}.

**Key numbers** (measured, in-sample)
- Best uniform → best per-matrix plan at equal bytes:
  - B = 2.0: 1.2757 → 0.9362 (−27 %; top-1 42.3 → 48.0 %).
  - B = 2.5: 0.4177 → 0.3071 (−26 %).
  - B = 3.0: 0.1316 → 0.1115 (−15 %).
  - B = 3.5: 0.0624 → 0.0578 (−7 %).
  - B = 4.0: 0.0367 → 0.0367 (the allocator picks uniform nested).
- Per-layer plan at 3.0 b reaches KL 0.112 ≈ dense INT4 at 4.0 b (0.115): **25 % fewer bytes at equal quality** (measured; replaces Day 2's interpolated 3.1 b).
- Isolated, at 3.0 b: nested beats {4,skip} 2× for qkv and o, and 1.4× for fc; for down, {4,skip} wins (0.052 vs 0.055).
  - Down at {4,skip} 2 b: 0.437, the most sensitive type. o is the least sensitive at every B.
  - L0 and L11 are the most sensitive layers.
- Additive model under-predicts at low B: 0.60 vs 0.94 measured at 2 b. Within 5–15 % at B ≥ 3.
- Footprint of the 3.0 b plan: 74 % of weights nested (6.9 b/w stored); the 2.5 b plan: 4.3 b/w.

**Findings**
1. Non-uniform budgets pay off most when bytes are tight; per type captures most of the gain at ≤ 2.5 b, and per layer adds more at 3.0 b.
2. Attention matrices want precision (nested); MLP-down wants coverage ({4,skip}).
3. GRINQH (NeurIPS 2026, arXiv 2606.23419) is the closest prior art to C1: per-channel, per-token precision by |x| with selective nested plane fetch on a GPU (1.28× at ≈ 2 b vs 4-bit MARLIN).

**Design changes** (A2 §7 change note added)
- Per-matrix descriptor fields {tier-set mode, N_hi/d, N_any/d}, written by an offline allocator (probe → DP → validate). Granularity = input group (siblings share a plan). Datapath unchanged.
- The tier-set mode is per matrix; N1 regions exist only for nested matrices.
- C1 claims narrowed: budget-exact per-token tiering in near-memory hardware + residual nesting + per-matrix budgets + byte-proportional DRAM speed-up. GRINQH is a required baseline.

**New in this run:** GRINQH, TopK-Guided, WiSparse, ScaleBITS, IMPQ, TeLLMe v2 (links in the report).

**Files**
- model: `claude/fyp2/model/{r4_mixed.py, r4_alloc.py, r4_ext.py, r4_charts.py}`
- tools: `claude/fyp2/tools/{r4_figs.py, r4_bits.py}`
- diagrams: `claude/fyp2/diagrams/zafri_style/{R4_1_Layer_Stack_Sensitivity, R4_2_Budget_Allocator_Loop}.drawio` (charts R4.3–R4.6 are in the PDF)
- daily: `claude/fyp2/daily/2026-12-05_Run4_AM_report.md`
- PDF sent to Khalid: `BitSieve_Run4_2026-12-05_AM.pdf`

## Run 3 · 2026-12-04 · PM · DRAM validation of real burst plans with Ramulator 2.1

**Model** (simulated, real-weight GPT-2 tier maps)
- Ramulator 2.1 built from GitHub. `LoadStoreTrace` request generator (keeps the queue full), FR-FCFS, open row.
- Real per-token |x| from GPT-2 124M → Ckt-1 budget scan → A2 bit-plane layout (T = 4C, [S0_j S1_j]) → coalescer (gap ≤ Θ, 4 KB AXI split) → 16-B (DDR3 ×16) or 64-B (DDR4 ×64) requests.
- Sample: 2 tokens × layers {0, 5, 11} × 4 matrix types (¼ of the weights). LM head excluded.
- 259 configurations: DDR3-1600 ×16 (main), DDR3-800 ×16, DDR4-2400 ×64; C ∈ {64, 256, 1024}; Θ 0–4; address maps RoBaRaCoCh and MOP4CLXOR.

**Key numbers** (simulated unless marked)
- DDR3-1600 ×16, RoBaRaCoCh: every mode and chunk size at 96.2–96.3 % of peak; time/dense = bytes/dense to 3 decimals. {4,skip} B = 2 → 2.00×, B = 1 → 4.00×.
- DDR3-1600, MOP4CLXOR: dense 93.2 %; B = 2 1.99×; B = 1 3.96× (C = 64: 3.88×).
- DDR4-2400 ×64, MOP4CLXOR: dense 91.4 %; B = 3 1.31×; B = 2 1.90×; B = 1 3.57× (C = 64: 3.36×); nested-sep B = 3 1.29×, nested-intl 1.23×.
- DDR4 ×64, RoBaRaCoCh: dense only 74.2 % → inflated 4.77× at B = 1 (unfair baseline).
- Θ sweep (DDR3, C = 256, time/dense): {4,skip} B = 2: Θ0 0.500, Θ1 0.500, Θ2 0.621, Θ4 0.738. Nested-intl B = 3: Θ2 1.242.
- AXI transactions at B = 3 nested: sep 14 763 vs intl 36 204.
- ESTIMATE (issue-limited, t_issue = 21 ns from Galimberti et al.): DDR4 ×64, B = 2, C = 64 B: Θ0 1.39×, Θ2 1.55×. C = 256 B, Θ0: 1.90× up to 40 ns.

**Findings**
1. On DDR3 ×16 (A7-Lite), skipping columns costs no DRAM efficiency: BitSieve's speed-up equals its byte reduction.
2. On DDR4 ×64 (KV260), sparsity costs 2–10 % of bandwidth (worse at C = 64 and B = 1). The address map matters more than chunk size.
3. In the DRAM model Θ > 0 only adds bytes. Θ = 1 is a no-op for {4,skip} (gaps are whole columns). Merging pays only if per-transaction issue cost dominates (small chunks on a wide bus).
4. Separate N1 storage beats interleaved: fewer transactions, better DDR4 efficiency, and no blow-up with Θ.
5. Prior art: SpAx (2026) is the closest to C1 (3-tier read/approx/skip by |x|). BitNest (2026) already uses our nested residual INT8 format with separate planes.

**Design changes** (A2 §7 change note added)
- Θ default = 0 for C ≥ 256 B. The boot calibration rule becomes: Θ > 0 only if N_txn·t_issue > T_DRAM. PROMO_EN is an accuracy knob paid in bytes. Θ is counted in columns.
- C = 256 B (T = 1024) confirmed for both boards.
- N1 is stored in a separate per-tile region (sep). Interleaved is rejected.
- MIG/DDR4 uses a bank-group-interleaving map. Fairness rule: the dense baseline uses its best map.
- C1 novelty is reworded: the per-column, per-token, budget-exact choice in near-memory hardware, not the nested format (cite BitNest) and not 3-tier selection per se (cite SpAx).

**New in this run:** SpAx, BitNest, CXL-NDP, Galimberti FPGA DDR4 benchmark, Li et al. KV260 decoder, "Cleaning up the Mess" (Ramulator accuracy), Ramulator 2.1 (links in the report).

**Files**
- model: `claude/fyp2/model/{r3_tiermaps.py, r3_dram.py, r3_sweep.py, r3_sweep2.py, r3_analysis.py}`
- tools: `claude/fyp2/tools/r3_fig1.py`
- diagram: `claude/fyp2/diagrams/zafri_style/R3_1_DRAM_Hierarchy_Zoom.drawio` (charts R3.2 and R3.3 are in the PDF)
- daily: `claude/fyp2/daily/2026-12-04_Run3_PM_report.md`
- PDF sent to Khalid: `BitSieve_Run3_2026-12-04_PM.pdf`
- Note: there were no runs between 30 Nov and 4 Dec (no log entries), so this is Run 3.

## Day 2 · 2026-11-30 · Tier-set study at equal bytes (GPT-2) + nested residual INT8

**Model** (simulated, real GPT-2 124M weights)
- Same set-up as Day 1 (24 × 128 FP-sampled tokens, INT8 activations, LM head FP). Dense INT4 and the Day-1 B = 2.0 points reproduced exactly.
- 46 configurations: four weight formats × tier sets × split r × three selectors, plus a per-matrix-type mode.

**Key numbers** (simulated, real GPT-2 weights; KL to FP / top-1)
- Dense INT4 (4.0 b): 0.115 / 78.5 %. Dense INT8: 0.0055 / 95.1 %.
- **Nested {8,4,skip}:**
  - B = 4.0, r = 0.15: 0.037 / 87.5 %.
  - B = 3.5, r = 0.1: 0.062 / 83.4 %.
  - B = 3.0, r = 0.05: 0.132 / 77.6 %.
  - B = 2.0, r = 0.05: 1.352.
  - B = 6.0, r = 0.5: 0.009.
- **{4,skip}:** B = 3.5: 0.124. B = 3.0: 0.186. B = 2.0: 1.275.
- **{4,2,skip}, r = 0.5:** B = 3.0: 0.458. B = 2.0: 1.908 (loses at every B).
- **Naive MSB nibble,** B = 3.0, r = 0.25: 1.207 (vs nested 0.323 at the same point).
- **WINA selector,** B = 2.0: 1.979 (vs 1.275 for the |x| log-bin). The power-of-two hardware version: 1.712.
- **Per type,** B = 2.0 on one type only: down 0.645, fc 0.301, qkv 0.180, o 0.131.

**Findings**
1. Skipping ~10–15 % of columns to pay for 8-bit on the top ~5–13 % is the best trade for B ≥ 3. At 4.0 b it gives KL 3.1× lower than dense INT4.
2. The nested format matches dense-INT4 KL at ≈ 3.1 b/col. This is a log-interpolated estimate: ~20 % fewer bytes.
3. Below ~2.5 b, coverage matters more than precision, so {4,skip} wins.
4. Any MSB-slice format with a midpoint (or floor) rebuild is biased. The residual (round-then-residual) nesting avoids this.
5. WINA column-norm weighting does not transfer to GPT-2.

**Design changes** (proposed; confirm on SwiGLU)
- **New CSR tier-set mode: nested {8-b, 4-b, skip}.** N0 = INT4 plane pair, N1 = residual plane pair.
  - Default r ≈ 0.1 for B ∈ [3, 4]; {4,skip} for B < 3.
- **{4,2,skip} demoted to optional.** The C1 claim is reworded to "skip / base / refine".
- **Lane:** the operand table gains {−x, −2x}. N1 gets its own accumulator and is added ≫ 4 at the end of the tile.
- **Footprint:** 2×. Qwen3-0.6B does not fit the A7-Lite in this mode, so a KV260 is needed, or the footprint-limited variant (new backlog item).

**New today:** MatQuant, Any-Precision LLM, WINA (tested), TEAL, R-Sparse, Compression-Aware MC, FlexQuant, SkipOPU (links in the report).

**Files**
- model: `claude/fyp2/model/{tierset_study.py, tierset_extra.py, d2_charts.py}`
- tools: `claude/fyp2/tools/zstyle.py` (adds diamond, bits, circ, chip, and "\n" → line break), `claude/fyp2/tools/{d2_fig1.py, d2_fig2.py}`
- diagrams: `claude/fyp2/diagrams/zafri_style/{D2_1_TierSets_Composite, D2_2_Nested_Tier_Decision}.drawio`
- daily: `claude/fyp2/daily/2026-11-30_Day2_report.md`
- PDF sent to Khalid: `BitSieve_Day2_2026-11-30.pdf`

# BitSieve daily research log
Newest first. Each entry gives the date, the topic, the key numbers (labelled), any design changes, and the files written.

## Day 1 · 2026-11-29 · Real-weight accuracy validation (GPT-2 124M) + Zafri thesis study + Zafri-style diagrams

**Model** (simulated, real weights)
- GPT-2 124M from the ONNX model zoo (GitHub LFS), numpy forward pass; matches ONNX Runtime to max |Δlogit| 1.3e-4.
- Hardware-exact budget-exact tiering on all 48 linear layers; INT8 per-token activations; LM head kept in FP.
- Evaluation: 24 × 128 FP-sampled tokens.

**Key numbers** (simulated, real GPT-2 weights)
- Dense INT4: KL 0.12, top-1 78.5 %.
- 3.0 b/col: 4-bit + skip (r = 1): KL 0.19, top-1 73.4 %. 3 tiers (r = 0.5): KL 0.46, top-1 63.6 %.
- 2.0 b/col: r = 1: KL 1.28, top-1 42.0 %. r = 0.5: KL 1.91, top-1 32.1 %. Uniform 2-bit: KL 6.08, top-1 4.3 %.
- 2.0 b/col, r = 0.5, other selectors: exact top-k KL 1.84, top-1 32.8 %; random KL 4.80, top-1 4.5 %; original offset-binary midpoint tier KL 5.08, top-1 0.8 %.

**Findings**
1. The original offset-binary + midpoint 2-bit tier is biased: zero weights are rebuilt as +2 levels, and the error adds up coherently in outlier rows. GPT-2 broke (h.0 mlp.c_proj error 5.2 × the output norm).
2. The sign-magnitude fix keeps zero as zero. Even so, at equal bytes "4-bit or skip" beats the 3-tier mix on GPT-2.
3. The hardware log-bin encoder comes close to an exact sort.
4. GPT-2 tolerates about 25 % column skipping. TEAL reports 40–50 % on Llama/Mistral 7B–70B, so a modern model test is needed.
5. GPT-2's LM head breaks under INT4 weights (KL 5.6) and under INT8 activations (KL 1.6) because of outliers.

**Design changes** (proposed; confirm on a modern model)
- Weights become 4-bit sign-magnitude: S0 = {sign, m2}, S1 = {m1, m0}.
- A 4-entry operand table per chunk replaces the fold unit:
  - S0 with S1 following: {0, +4x, 0, −4x}.
  - S1: ±{0, x, 2x, 3x}, with the sign latched per row.
  - S0 alone: {0, ±5.5x}.
- The tier set becomes a CSR option ({4,skip} / {4,2,skip} / later {8,4,skip}). The C1 "3-tier" claim is on hold.
- The LM head stays at ≥ 8-bit for now.

**Process**
- Studied Zafri's thesis: method, tools (Ramulator 2.0, DC 32 nm, Vivado) and figure style.
- Created the daily scheduled task "BitSieve daily research" (20:38 MYT).

**Files**
- model: `claude/fyp2/model/gpt2np.py`, `claude/fyp2/model/bitsieve_accuracy.py`
- tools: `claude/fyp2/tools/zstyle.py`, `claude/fyp2/tools/{dio,ckt}.py`, `claude/fyp2/tools/render_dv.js`
- daily: `claude/fyp2/daily/{STYLE_GUIDE_ZAFRI.md, BACKLOG.md, daily_setup.sh, 2026-11-29_Day1_report.md}`
- diagrams: `claude/fyp2/diagrams/zafri_style/Z1–Z3`
- PDF sent to Khalid: `BitSieve_Day1_2026-11-29.pdf`
