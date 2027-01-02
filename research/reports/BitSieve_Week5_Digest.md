# BitSieve · Week 5 digest (27 December 2026 – 2 January 2027)

Khalid Ahmed Elzubair Ahmed · FYP2, UTM · supervisor Dr Arnidza Ramli · prepared by the research runs (Run 53, Saturday PM). Covers Runs 42 to 53, the chat session of 29 December and Khalid's board results.

Labels: **[board]** measured on the KV260, **[meas]** software on real Qwen3-0.6B weights, **[sim]** simulation (RTL or speed model), **[est]** Yosys estimate. "Word" means token. KL is the distance to the full-precision model; lower is better.

## 1. The week in five lines
- **First board results (Khalid).** His R4C core runs one real matrix in 26.41 µs at 150 MHz, 59.97 µs for the whole request: 5.4 times faster than four ARM threads, all outputs exact [board].
- **New direction on 29 December: one weight read serves several words** (A5, shared fetch). The engine exists as RTL and is bit-exact in simulation. Reading a prompt goes from 75 to 309 words per second on one memory channel, one user with guessed words from 62 to 128 [sim]. These settings have a higher KL than a tuned INT4.
- **The INT4 we compared with was too weak (Run 52).** With tuned weight codes INT4 improves from KL 0.372 to 0.101 [meas]. The fair claim for one word per read is 1.19 times faster at equal quality, not 1.30.
- **With several words per read the column choice is worth less (Run 53).** Against a tuned INT4 that shares its reads too: 14 % more speed for one user with guessed words, 3 % for a prompt, 1 % for four users, and 2 to 6 % less speed with 8 units [meas, sim].
- **Until 29 December the week was RTL clean-up** (Runs 42 to 46): the speed model agrees with the RTL within 0.5 %, and a unit can return finished fp16 outputs.

## 2. Findings by run
| Run | Topic | Key result |
|---|---|---|
| 42 (27 Dec AM) | Engine model against the RTL | Largest difference 0.5 % on 15 runs; 16 open reads per port are enough [sim] |
| 43 (27 Dec PM) | Tile height in the board layer | 69 of 69 jobs bit-exact through the board shell [sim] |
| 44 (28 Dec AM) | Why cycle counts depended on earlier jobs | One pointer survived from job to job; now cleared, cycle budgets are exact [sim] |
| 45 (28 Dec PM) | Formal check: nothing survives a start | One more leftover register found and fixed [formal] |
| 46 (29 Dec AM) | fp16 output writer | 40 of 40 runs bit-exact, 11 extra cycles per matrix [sim] |
| chat (29 Dec) | **A5: one read for K words** | Four words share a read at 3.5 bits per weight; 71 runs bit-exact [meas, sim] |
| 47 (29 Dec PM) | Column order; read-aware codes | Order dropped (at most 0.5 % speed). Codes adopted: KL 13 % lower [meas] |
| 48 (30 Dec AM) | Output layer by word clusters | 111 → 120 words/s for one user [sim], but it missed rare words |
| 49 (31 Dec AM) | Hints from the text | Top word changes at 0.03 to 0.05 % of positions instead of 0.1 to 0.2 % [meas] |
| 50 (1 Jan AM) | Budget for passes with guesses | 120 → 128 words/s for one user; most of it a corrected budget [sim] |
| 51 (1 Jan PM) | Bits over depth for the prompt | 261 → 309 words/s, answer quality kept [sim, meas] |
| 52 (2 Jan AM) | Quality of the board formats, fair INT4 | Plain INT4 is weak; fair gain 1.19 times at equal quality [meas, sim] |
| 53 (2 Jan PM) | Steered or fixed reads for several words | Equal quality needs 3.0 / 3.4 / 3.7 bits for 1 / 2 / 4 words; better ladder steps (KL -9 %) and a dense 4-bit mode added to the RTL [meas, sim] |

## 3. Decisions of the week
1. Architecture before RTL detail (Khalid, 29 December).
2. Several words share one weight read; the column choice is made once for all of them.
3. Weight codes are tuned for the way they are read, and the calibration text must include the first words of each text.
4. The first word of a text is stored in full precision (about 115 KB).
5. While reading a prompt, early layers get more bits than late ones.
6. **INT4 is always tuned before it is used as the baseline** (Run 52).
7. The shared-read engine keeps two modes: column choice for one user on one channel, dense 4 bits with 8 units (Run 53).

Dropped, with numbers in the reports: rotating the input stream, subtracting the mean input, drafts with fewer bits, ordering columns by use, two or three guesses for the same word, fewer prompt bits in every layer.

## 4. Open questions for Dr Arnidza
1. **The main claim.** At equal quality the column choice gives 18 % with one word per read and 14 % for one user with guessed words, both on one channel. Sharing one read among words gives much more, but works with INT4 too. Should the thesis claim the choice, the sharing, or both?
2. **Which engine is the thesis engine:** the one-word engine (A3, on the board in a smaller form) or the shared-read engine (A5, simulation only)?
3. **What "near-memory" means here.** Proposal: one unit per memory rank or DIMM, with the KV260 as a prototype of one unit.
4. **Baselines.** Is a tuned INT4 with groups of 128 (GPTQ style) enough, or should AWQ and GRINQH be added?
5. **Model size.** All quality numbers are for a model with 0.6 billion weights. Is one larger model needed for the thesis?

## 5. Paper list
**Closest to the column choice**

- [GRINQH](https://arxiv.org/abs/2606.23419): bits per column from the input size, on GPUs; the closest prior work and the baseline to expect.
- [SpAx](https://arxiv.org/abs/2610.02598): three read levels by input size, one word at a time.
- [SpQt](https://arxiv.org/abs/2511.04477): skipping columns of 4-bit models on phones and laptops; leaves batches open because the union of columns grows.
- [Activation and KV sparsity](https://arxiv.org/abs/2609.33889): measures that union: 52 % of the weights for one sequence, 92 % for four.
- [Polar Sparsity](https://arxiv.org/abs/2505.14884): the same problem, solved with head sparsity.

**Weight codes**

- [GPTQ](https://arxiv.org/abs/2210.17323): the tuning method used for all formats here.
- [MatGPTQ](https://arxiv.org/abs/2602.03537), [NestMSQ](https://arxiv.org/abs/2611.39201), [Any-Rate](https://arxiv.org/abs/2611.34402): one stored code for several precisions.
- [Channel-wise mixed precision](https://arxiv.org/abs/2410.13056): fixed bits per input column, chosen offline.
- [IntactKV](https://arxiv.org/abs/2403.01241): first words in full precision.
- [Qwen3 quantisation](https://arxiv.org/abs/2505.02214), [Qift](https://arxiv.org/abs/2606.02823), [Kameleo](https://arxiv.org/abs/2611.25971), [PermuQuant](https://arxiv.org/abs/2605.09503).
- [Mixture-of-Quants](https://arxiv.org/abs/2612.23031): 4 bits by default, 8 bits again only for uncertain words.
- [SharQ](https://arxiv.org/abs/2606.26587): sparse plus dense part, both at 4 bits, on GPUs.
- [DepthQuant](https://arxiv.org/abs/2612.36908): bits per layer from the error at the output.

**Several words per pass, prompts, output layer**

- [Prompt lookup](https://github.com/apoorvumang/prompt-lookup-decoding), [LP-Spec](https://arxiv.org/abs/2508.07227), [sparse verification](https://arxiv.org/abs/2512.21911), [CORE-DRAFT](https://arxiv.org/abs/2612.06332), [Duet](https://arxiv.org/abs/2612.35933).
- [RidgeFill](https://arxiv.org/abs/2611.09709), [SwiftKV](https://arxiv.org/abs/2410.03960), [SEED](https://arxiv.org/abs/2611.06084), [PMPD](https://arxiv.org/abs/2410.13461): cheaper prompt passes.
- [FlashHead](https://arxiv.org/abs/2603.14591), [vector index head](https://arxiv.org/abs/2608.27460), [NanoSpec](https://arxiv.org/abs/2605.26444), [DynaSpec](https://arxiv.org/abs/2510.13847): smaller output layers.

**Hardware and near-memory**

- [DuoPD](https://arxiv.org/abs/2610.26131), [KARAT](https://arxiv.org/abs/2608.03555), [AMMA](https://arxiv.org/abs/2604.26103): near-memory units for language models.
- [Platinum](https://arxiv.org/abs/2511.21910): table of signed sums of several inputs; the 3-bit read tried and dropped in Run 53 was its smallest case.
- [Massive activations, second study](https://arxiv.org/abs/2503.22329): why fp16 outputs need a limit.
- [AutoCC](https://morenes.github.io/files/micro23_marcelo.pdf), [UPEC](https://arxiv.org/abs/1812.04975), [fence.t](https://arxiv.org/abs/2202.12029): formal checks that nothing survives between jobs.

## 6. Figures of the week

<!-- FIGURES -->
