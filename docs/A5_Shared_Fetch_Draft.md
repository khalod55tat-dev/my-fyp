# BitSieve A5 draft: one weight read, K tokens

**Status:** draft 0, 29 Dec 2026 (LM head updated 31 Dec, Run 49; guess passes and prompt passes 1 Jan 2027, Runs 50 and 51; **INT4 baseline corrected 2 Jan, Runs 52 and 53, see §3 and §4**), chat session with Khalid ("focus on architectural improvement … higher speed without going out of the scope of nmp"). The engine exists as RTL (`rtl/sf/`), tested against a golden model; it is not in the board layer yet. A3 stays the specification of the older one-token engine, A4 the organisation with several units. Labels: [meas] software on real weights, [sim] simulation or cycle model, [est] Yosys. Explained step by step, with a worked example: [A5_Shared_Fetch_Explained.pdf](A5_Shared_Fetch_Explained.pdf).

![Shared-fetch engine](../diagrams/daily/A5_1_Shared_Fetch_Engine_F6.png)

## 1. Why
- Reading weights takes about 87 % of a token on one DDR4 channel and 78 % with 8 units [sim]. Arithmetic beside the memory is cheap, the read is not.
- One token's bytes are close to their floor. With everything we tried (§5), equal quality needs 2.6 to 2.7 bits per weight instead of 3.0, not less.
- So the next factor has to come from using each read more than once.

## 2. The idea
A pass carries K tokens. They share **one column choice and one byte budget**, so every selected weight plane is read once and feeds K sets of lanes.

A plain "skip or read" rule fails here, because the union of the columns that K tokens need approaches all columns. The precision ladder avoids that: a column that matters to only one token gets a few bits instead of all or nothing.

1. **Score.** a_j = Σ over the K tokens of |x_jk| (9-bit x), sorted into half-octave bins. Since Run 50 each token has a shift: a guess that is probably wrong counts half (§3).
2. **One cut.** (Since Run 53, for passes of 2 to 4 tokens, 4 bits start at bin c+2 instead of c+3: KL 9 % lower at 3.7 b/w.) With cut c, a column in bin c … c+2 is read at 2 bits, c+3 … c+5 at 4, c+6 … c+9 at 6, from c+10 at 8, below c not at all. The steps follow from the error of each precision: every step up in |x| pays for two more bits. c is the lowest value that keeps the matrix within its budget; the planes left over go to the columns just below a step.
3. **Weight code.** 8-bit offset binary, each bit a digit of ±1. The leading 2, 4 or 6 bits already decode to the middle of their interval, so a 2-bit read is useful. (The old 2-bit tier decoded to {0, ±5.5} and lost every comparison.)
4. **Layout.** Inside a tile the planes lie region by region (P0 of all columns, then P1, R0, R1), so neighbouring columns form one burst.

Where K tokens come from: prompt tokens; parallel users or answers; for one user, next tokens guessed by looking up the last words in the text so far (prompt lookup, no draft model) and checked in the same pass.

## 3. Quality [meas, Qwen3-0.6B, held-out text, KL to full precision]
| | bits per weight | wiki | code | notes |
|---|---|---|---|---|
| Today, one token | 3.0 | 0.206 | 0.201 | 0.176 |
| Shared, K = 1 | 2.7 | 0.191 | 0.199 | 0.148 |
| K = 2 | 3.2 | 0.190 | 0.215 | 0.156 |
| **K = 4** | **3.5** | **0.178** | **0.185** | **0.159** |
| K = 8 | 3.7 | 0.180 | 0.210 | 0.146 |
| Today's rule with K = 4 | 3.5 | 0.360 | 0.314 | 0.267 |
| Dense INT4 (any K) | 4.0 | 0.498 | 0.356 | 0.361 |

**Read-aware codes (Run 47, 29 Dec PM).** The table uses codes rounded as if all 8 bits were read. New offline step: measure for every column how much input energy arrives at each precision, then choose the scales and round the codes for that mix (GPTQ with the read mix as weights). Same planes, same scale format, no RTL change. Over 13 held-out windows at K = 4 and 3.5 b/w the KL falls by 13 % (0.180 → 0.156). At equal KL the budgets become **2.6 / 3.1 / 3.4 b/w for K = 1 / 2 / 4 and 3.5 for four users**. Weakest on project notes (+6 % KL at 3.4 b/w), a text kind missing from the calibration. `sim/2026-12-29_run47_column_order/`

**The INT4 row above is a weak baseline (Run 52, 2 Jan 2027).** It uses plain rounding. INT4 with tuned codes, and the first word of the text exact, has KL 0.124 on five of the older windows (plain 0.419); K = 4 had 0.159 at 3.5 b/w and 0.174 at 3.4 there (Run 47, a separate run). For one token per pass, both sides tuned, on 24 fresh windows: 2.7 b/w 0.131, **3.0 b/w 0.095**, 3.3 b/w 0.070, INT4 0.101. So steering saves about a quarter of the bits at K = 1. The gain from sharing a read does not depend on this: an INT4 engine could share its reads too. Calibration must include the first words of each text: Run 47 left them out. `sim/2027-01-02_run52_board_quality/`

**Side by side at K = 2 and 4 (Run 53, 2 Jan 2027).** All formats tuned the same way, first word exact, 24 fresh windows. The dense opponent has 16 levels without a zero, 5 % less KL than INT4 with 15 levels.

| [meas] KL | 3.0 b/w | 3.4 | 3.7 | 4.0 |
|---|---|---|---|---|
| Steered, K = 4 | 0.238 | 0.139 | **0.092** | 0.066 |
| Steered, K = 4, four different texts | | 0.153 | | |
| Steered, K = 2 | 0.159 | 0.097 | | |
| Dense (any K) | 0.309 | | | **0.092** |

Equal quality with dense 4 bits: **3.0 b/w at K = 1, 3.4 at K = 2, 3.7 at K = 4**, about 3.8 for four texts [est]. On the 16 real answers with guesses, every budget of Run 50 plus 0.3 b/w equals dense 4 bits (KL 0.060 and 0.062). `sim/2027-01-02_run53_shared_int4/`

**Four different texts in one pass** (parallel users) share less. On a slightly different set of windows (today 0.213 / 0.192 / 0.177), K = 4 at 3.5 b/w gives 0.204 / 0.233 / 0.180 and at 3.7 b/w 0.153 / 0.165 / 0.152. So parallel users get 3.6 b/w below.

Rows from K = 1 on use the hardware number formats (9-bit x, 8-bit scale per row and group). LM head screen at equal KL to the FP head: 1.5 b/w for K = 1 and 2.1 for K = 4 (today 2.0), then the best 512 rows per token at 8 bits. Three 512-token wiki windows, one code, one of technical notes: small samples, one small model.

**Passes with guesses (Run 50, 1 Jan 2027).** The budgets above count every token of a pass. With text lookup, wrong guesses are thrown away: after a one-word match the three guesses are used in 29, 19 and 14 % of the passes. Exact replay of 16 real answers (3 582 tokens, wrong guesses included, KL only on used tokens):

| [meas] | b/w | KL per token |
|---|---|---|
| Today's engine, one token per pass | 3.0 | 0.0785 |
| A5, one token per pass | 2.6 | 0.0756 |
| Guess passes, equal say (Run 49) | 3.4 | 0.0646 |
| Guess passes, equal say | 3.0 | 0.0824 |
| **Guesses after a 1- or 2-word match count half** | **3.0** | **0.0769** |

So guess passes use **3.0 b/w** (2.7 / 2.9 for passes of 2 / 3 tokens, scaled, not measured alone) and one shift per token. Prompt reading and parallel users keep their budgets, because there every token counts. `sim/2027-01-01_run50_guess_weights/`

**Prompt passes (Run 51, 1 Jan 2027).** A prompt word gives no output; only its K and V are used later. Fewer bits in every layer fails: the error that the prompt causes in the answer grows by 60 % at 3.0 b/w. The place of the bits decides: at 2.6 b/w on average, 3.4 → 1.8 from first to last layer gives 0.047, the reverse 0.147. Adopted:
- budget falling in a straight line from **4.6 b/w in layer 0 to 2.2 in layer 27**;
- **from layer 21 on only the K and V rows are read.** Their input in layers 22 to 27 comes from the state entering layer 21 through a linear map (fitted once on calibration text, stored as a weight matrix, 3.4 b/w, about 1 MB per layer);
- the first 4 prompt words run every layer at 3.4 b/w or more;
- the last prompt word, which gives the first word of the answer, runs alone at **4.6** instead of 2.6 b/w (KL of that word 0.51 → 0.41 on 24 chat prompts).

| [meas] KL | 3.4 b/w in every layer | new prompt pass |
|---|---|---|
| prompt error only, 16 texts | 0.0305 | 0.0269 |
| prompt error only, 5 fresh texts | 0.0348 | 0.0338 |
| whole engine, 16 real answers | 0.0854 | 0.0794 |

Prompts of 30 to 690 words; long prompts and fact lookup are not tested. `sim/2027-01-01_run51_prompt_budget/`

**LM head by word clusters (Runs 48 and 49), for one user.** The 151 936 word rows are stored in 594 tiles of 256 rows; words with similar logits share a tile. One probe row per tile (8 bits, 0.6 MB in total) is fitted on calibration text to predict the tile's best word. A pass multiplies the probe matrix first, chooses the tiles near the best tile of any of its tokens, reads only those at 3 b/w, and then the best 512 rows per token at 8 bits.

**Hints from the text (Run 49, 31 Dec).** Two small tables in DRAM, no weight read: word → its tile (2 bytes) and word → the 8 tiles that most often follow it (16 bytes, one beat). The tiles of all words of the text stay marked; the following tiles of the pass's words are marked for one pass. A marked tile counts as 4 logit units closer. Distance limit 12 units for K = 1 and 10 for K = 2 and 4; at most 128 / 192 / 256 tiles. Clusters and probes now come from wiki, code and notes text.

| [meas] 13 windows, 6 396 positions | tiles K = 1 / 2 / 4 | top word changed | KL (all rows: 0.192 / 0.193 / 0.192) |
|---|---|---|---|
| Run 48 | 89 / 144 / 207 | 0.17 / 0.14 / 0.11 % | 0.221 / 0.220 / 0.212 |
| **Run 49** | **99 / 118 / 165** | **0.05 / 0.03 / 0.03 %** | **0.205 / 0.203 / 0.196** |

- **The Run-48 head alone is not usable:** at one token per pass it missed the end-of-answer word in 34 of 35 cases, so answers would not stop. With the marks: 0 of 35 (the chat prompt contains the word, so its tile is always marked).
- On 16 real answers the top word changes 1 time in 3 598 at K = 1 (Run 48: 17) and 1 in 3 588 at K = 4 (5).
- Bytes per pass 31 → 11 MB (K = 1), 44 → 19 MB (K = 4) [sim].
- Open: texts longer than about 950 tokens (more marks), four different users, the full follow table (made only for the 5 716 words of the tests). Not for Gumbel sampling over the full vocabulary: the shared screen of all rows stays for that and for different users. `sim/2026-12-31_run49_head_misses/`

## 4. Speed [sim, Qwen3-0.6B, context 512, real activations]
| | today | K = 4 | K = 8 |
|---|---|---|---|
| **One channel (KV260 class)** | | | |
| Reading the prompt | 75 tok/s | 255 | 474 |
| K users at once, total | 62 | 163 (3.6 b/w) | 241 (3.7 b/w; quality with 8 texts not measured) |
| One user, guessed tokens, 16 outputs | 62 | 109 (70 … 153) | 121 (69 … 219) |
| **8 units (A4)** | | | |
| Reading the prompt | 419 | 1 071 | 1 563 |
| One user, guessed tokens | 362 | 520 | 535 |

- **With the read-aware codes (Run 47):** K = 4 on one channel 260 (prompt), 165 (four users), 111 (one user); 8 units 1 083 and 527.
- **With the word-cluster head (Run 49):** one user 111 → 121 on one channel and 527 → 559 with 8 units; one token per pass 69 → 75. If the layers also pay back the extra KL (0.02 b/w more at K = 4, 0.08 at K = 1 [est]): **120 and 554** (Run 48: 116 and 545).
- **With the budget for guess passes (Run 50):** one user **128** on one channel and **566** with 8 units. About 4.5 of the 6.2 % come from the corrected budget, 1.7 % from the shift.
- **With the new prompt passes (Run 51):** reading the prompt **309** on one channel and **1 307** with 8 units (261 and 1 084 before).
- "Today, reading the prompt" is the same engine without the LM head, one token per pass.
- One user: 8 everyday prompts, greedy and sampled; a guess needs one matching token on one channel, two with 8 units. Free writing gains 1.1x, rewriting a given text 2.5x. The guesses were replayed on full-precision outputs.
- Assumed: K times the attention MACs on one KV stream (users: K separate KV streams), vector lanes unchanged. With 8 units the vector unit at the host becomes the limit (1.2 of 4.2 ms at K = 4).
- The model is 0 to 6 % slower than the RTL on large matrices, 12 to 28 % on matrices with scattered columns (`model_vs_rtl.txt`), so it errs on the careful side.
- **Against a tuned dense 4-bit read that shares its reads too, at equal quality (Run 53) [meas KL, sim speed]:**

| tok/s, steered / dense | one channel | 8 units |
|---|---|---|
| One token per pass | 68 / 58, **+18 %** | 364 / 374, -3 % |
| One user, guessed tokens | 120 / 106, **+14 %** | 547 / 558, -2 % |
| Two tokens | 123 / 114, +7 % | 616 / 655, -6 % |
| Reading the prompt | 246 / 238, +3 % | 1 061 / 1 129, -6 % |
| Four users | 160 / 158, +1 % | 794 / 836, -5 % |

The faster settings above (128, 309, 165 tok/s) have a higher KL than a tuned INT4. With 8 units a column plane is only 32 bytes, half a burst, and the choice waits for all of x.

## 5. What was tried and dropped [meas]
- **Rotating the residual stream** to its principal axes (LaRoSA, RoShift). 90 % of a qkv output's energy moves from 753 columns to 183, but INT4 gets worse in that basis and the net gain on top of the ladder is 6 to 15 % error on qkv, about nothing on gate/up. Not worth one 1 024 x 1 024 transform per layer. It does pay in the LM head: 1.0 instead of 1.5 b/w for one transform per token (open item: the top token after the refine agreed in 96 % of 240 positions, against 99 % without rotation).
- **Subtracting the mean activation.** 35 to 70 % of the input energy of qkv and gate/up is one constant vector, yet removing it does not change the KL once the ladder is used.
- **Drafting with a lower budget of the same planes.** KL doubles for every half bit removed, so cheap drafts would be poor and good drafts not cheap. Judged from the KL alone; the acceptance was not measured.

- **Ordering the columns by how often they are read (Run 47).** 0.1 to 0.5 % more speed. The calibration average explains only 22 to 37 % of the planes a column gets; the rest changes with the tokens. Even a perfect order for each read would give 2.5 % on one channel and 5.3 % with 8 units at K = 4 [sim].

- **Dense 3 bits for shared reads (Run 53),** alone or for qkv and gate/up with steering for o and down. 30 % less error than steering in single qkv and gate/up matrices, but 30 % more KL in the whole model, and the mix had twice the KL on real answers. The RTL (a plane that pairs two columns) was bit-exact and is removed; patch in the study folder. Also dropped: INT4 with optional finer planes.
- **Word clusters by direction with the tile mean as probe (Run 48),** the choice of FlashHead: with 64 of 594 tiles the right word is missing at 8 % of the positions; clusters by logit distance 1.0 %, with fitted probes 0.23 %. Probes trained with a softmax loss gave nothing more.
- **More for the head (Run 49):** two probe rows per tile, chats in the probe fit, and marking the tiles that held a likely word in earlier passes: no fewer misses at equal tiles than the marks of §3.
- **Several guesses for the next word in one pass (Run 49):** text lookup with 2 or 3 different continuations gives 1.81 to 1.87 tokens per pass against 1.89 with one, because the pass is only 4 wide [sim].

- **Cheaper prompt passes that failed (Run 51):** fewer bits in every layer; K and V only from layer 18 on (error 2.3 times larger); copying the state without a map (1.3 times); slopes that end below 2 b/w (fine on the selection texts, 14 to 34 % worse on fresh ones); the last 16 prompt words in full (no gain).
- **Other score rules (Run 50):** the largest |x| plus half of the rest (2 % less error in single matrices, no KL gain); budgets per match length (same KL as one budget); choosing the columns with the certain token only (error of used guesses 2.6 to 4.8 times larger).

## 6. RTL (`rtl/sf/`, K and x width are parameters)
| Block | Does | LUT [est] |
|---|---|---|
| `bsf_frontend` | joint score, histogram, scan, planes per column; x arrives once, as the vector unit writes it | 1 478 (K = 4, with the shift per token of Run 50), today 2 623 |
| `bsf_planner` | one run list per plane | 1 361, today 1 798 |
| `bs_replay` with `SF = 1` | existing dispatcher, address units, routers; one plane per run | 3 964, today 3 405 |
| `bsf_lanes` (4 x) | K x 64 lanes, one adder per lane | 2 924 (K = 1), 5 514 (K = 2), 10 695 (K = 4), today 6 882 |
| `bs_reduce` (K x) | unchanged | 595 each |
| `bsf_fixplan` (Run 53) | input `dense`: every column at 4 bits, a counter makes the read list, front-end and planner idle, first read after 128 columns of x | 50 |
| `bsf_tilesel`, `bsf_head` (Runs 48, 49) | word-cluster LM head: probe matrix, marks from the text, one cut over the tile distances, tile list for the dispatcher | 4 462 and 16 DSP (K = 4), dispatcher +158 and 1 DSP |

- Tests: 97 runs bit-exact (13 synthetic cases, 18 cases from real Qwen3-0.6B matrices, friendly and hostile memory, two jobs in a row), 13 planted faults all caught, lint 0.
- Prompt passes (Run 51): no RTL change. K and V rows are the same image with other base addresses and 2 tiles; 22 runs with budgets from 2.0 to 4.8 b/w and a fill map bit-exact.
- Word-cluster head (Run 49): 60 runs bit-exact, 12 of them with the whole real probe matrix and the real head tiles; 10 planted faults caught. The tile list is ready 410 to 470 cycles after the second job starts, before the front-end is done.
- Optimised after it worked: the zero of a fresh sum became a register reset, so select, invert and add share one LUT per bit; the drain borrows the main read port 15 cycles per unit instead of a second copy of the memory. K = 1 lanes: 6 412 → 2 924 LUT, 232 → 150 LUTRAM cells. The lane sizes assume the hand mapping in `synth/muxadd_xcup.v` (proven equal); as Yosys maps the adder by itself they are 3 570 / 6 807 / 13 278 LUT for K = 1 / 2 / 4.
- 24-bit sums cannot overflow with 9-bit x, which also fits two lanes in one DSP48E2 (`LDSP = 1`: 8 902 LUT and 128 DSP per slice at K = 4).
- **Fit on the KV260 [est]:** the engine at K = 2 is no larger than today's (30 000 to 35 000 against 36 000 LUT); at K = 4 about 52 000 to 62 000 LUT plus 17 000 as LUTRAM, which leaves little room for a vector unit in the 117 000 LUT. Vivado decides.
- Limits: d_in ≤ 3 072, output sums of 36 bits (enough for budgets up to 5.8 b/w at d_in 4 096).

## 7. Open, in this order
0. ~~Steering against a tuned INT4 at K = 2 and 4~~ Done in Run 53. Next: make steering pay with 8 units (join neighbouring columns into full bursts, read before the scan ends); otherwise use dense reads there.
1. ~~Order the columns by how often they are read.~~ Dropped in Run 47, see §5.
2. ~~LM head tile choice~~ (Run 48). Open: K top-K trackers and the re-read of rows for K tokens, descriptor and controller, then the board layer. Misses of the word clusters: solved in Run 49 for texts up to about 950 tokens.
3. LM head in its own rotated basis.
4. Hide the front-end: start reading the columns that are certain while the scan still runs (one cut makes this simple). Worth most with 8 units.
5. Larger model: budgets and acceptance on Qwen3-4B or 8B, with Qwen3-0.6B as the draft model on the same engine.

## 8. Related work
- Union problem named but left open: [SpQt](https://arxiv.org/abs/2511.04477) (batches and speculative decoding as future work), [Polar Sparsity](https://arxiv.org/abs/2505.14884) (union of active neurons grows with the batch; uses head sparsity instead), [Vortex](https://arxiv.org/abs/2609.12208) (cross-token interference), [PowerInfer-2](https://arxiv.org/abs/2406.06282).
- Tiers by activation size, one token at a time: [SpAx](https://arxiv.org/abs/2610.02598).
- Speculative decoding at the memory, dense weights: [LP-Spec](https://arxiv.org/abs/2508.07227); others in [FOREST](https://arxiv.org/abs/2611.27701) §8. Sparse verification on GPUs: [2512.21911](https://arxiv.org/abs/2512.21911).
- Nested weight codes with error compensation: [MatGPTQ](https://arxiv.org/abs/2602.03537) and [NestMSQ](https://arxiv.org/abs/2611.39201) treat all precisions alike; §3 weights them by the measured reads.
- Checking guesses with less work: [sparse verification](https://arxiv.org/abs/2512.21911) picks attention blocks with the certain token only; [CORE-DRAFT](https://arxiv.org/abs/2612.06332) chooses the number of guesses from their chance, at fixed precision. Here the chance of a guess sets its weight in the shared column choice.
- Prompt passes: [SwiftKV](https://arxiv.org/abs/2410.03960), [RidgeFill](https://arxiv.org/abs/2611.09709) (source of the map) and [SEED](https://arxiv.org/abs/2611.06084) skip late layers, at fixed precision. [PMPD](https://arxiv.org/abs/2410.13461) and [NestMSQ](https://arxiv.org/abs/2611.39201) give the prompt more bits than the answer, the same in every layer.
- LM head by clusters: [FlashHead](https://arxiv.org/abs/2603.14591) (equal-sized clusters, multi-probe, on GPUs), [vector index](https://arxiv.org/abs/2608.27460) (graph search on CPUs), [CSV-Decode](https://arxiv.org/abs/2511.21702) (bounds per cluster). Learned cluster routing for retrieval: [2404.11731](https://arxiv.org/abs/2404.11731).
- Word lists from the text: [NanoSpec](https://arxiv.org/abs/2605.26444) (words of the context and recent candidates as the whole vocabulary of a small draft model) and [DynaSpec](https://arxiv.org/abs/2510.13847) (clusters chosen by a router, also for the draft head only). Here the text only moves tiles closer, in the head of the main model. [Optimist](https://arxiv.org/abs/2405.12207): spread of a cluster in its score.
- One read for a batch, private caches: [Duet](https://arxiv.org/abs/2612.35933) names the same split on a systolic array.
- Union of the columns of a batch, measured on GPUs: [2609.33889](https://arxiv.org/abs/2609.33889) (52 % of the weights for one sequence, 92 % for four). Precision by token instead of by column: [Mixture-of-Quants](https://arxiv.org/abs/2612.23031). Fixed bits per column: [CMPQ](https://arxiv.org/abs/2410.13056).
- Rotation: [LaRoSA](https://arxiv.org/abs/2507.01299), [RoShift](https://arxiv.org/abs/2611.20549), [SliceGPT](https://arxiv.org/abs/2401.15024). Prompt lookup: [Saxena](https://github.com/apoorvumang/prompt-lookup-decoding).
- What seems new here: one exact byte budget and one precision ladder shared by K tokens, chosen in hardware beside the memory. The searches of 29 Dec found no such design; a wider search is still needed before claiming it.

Evidence: `sim/2026-12-29_arch1_energy_basis/` (study), `sim/2026-12-29_arch1_rtl/` (RTL), golden model `model/golden/bitsieve_sf.py`.
