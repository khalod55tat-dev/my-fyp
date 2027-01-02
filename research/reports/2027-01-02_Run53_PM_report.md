# BitSieve Run 53 · 2 January 2027 · PM
**Is the column choice worth it when several words share one weight read? (A5-20)**

Labels: [meas] software on real Qwen3-0.6B weights, [sim] RTL simulation or speed model, [est] Yosys estimate. Nothing here is a board run. "Word" means token. KL is the distance to the full-precision model; lower is better. "Dense" means that every column is read at 4 bits.

## Summary
- **Against a 4-bit read that is tuned the same way and also shares its reads, the column choice is still worth 14 % speed for one user with guessed words, at equal quality** (120 against 106 words/s on one memory channel) [meas, sim]. With one word per pass it is 18 %, with two words 7 %.
- **For reading a prompt (+3 %) and for four users (+1 %) it is worth almost nothing** [meas, sim].
- **With 8 units the dense read is 2 to 6 % faster in every use** [sim]. The old "8 units" gains of the column choice were measured against an INT4 that was not tuned.
- **Two things were adopted:** a better precision ladder for shared reads (9 % less KL at the same bits [meas]) and a dense 4-bit mode in the engine (50 LUT of new logic [est]). Both are in the RTL, bit-exact.
- **Dropped:** a dense 3-bit format, and its mix with the column choice. Single matrices had promised a gain; the whole model did not confirm it.

## 1. The question
Run 52 showed that the INT4 we had compared with was weak. Tuned weight codes cut its KL from 0.372 to 0.101. For one word per read the column choice still wins. With four words per read it was open, because four words together need almost every column.

I expected about 10 % fewer bytes with two words and close to none with four. The rule set in the last run: below 5 %, use the column choice only for one and two words per read, and say so in A5.

## 2. How it was tested
- **Same tuning for every format:** scales with the least expected error, then rounding in which later columns correct earlier ones ([GPTQ](https://arxiv.org/abs/2210.17323)). Same 52 calibration texts, first words included. The first word of each text is exact in every format.
- **The dense opponent is the best 4-bit code found.** It has 16 levels without a zero. Its KL is 5 % lower than that of the usual INT4 with 15 levels (0.092 against 0.097).
- **Text:** the 24 fresh windows of Run 52, 11 880 predictions. Ranges are 90 %, from resampling whole windows.
- **Real use:** the 16 real answers with the real passes of guessed words, wrong guesses included (3 598 words).
- **Speed:** the engine and token models of the earlier runs, context 512, all 112 layer matrices.

## 3. Results

### Quality of the whole model [meas]
| Read | bits per weight | KL (90 % range) | against dense 4 bits |
|---|---|---|---|
| Dense, tuned INT4 (15 levels) | 4.0 | 0.097 (0.090 to 0.106) | 1.06 |
| **Dense, 16 levels** | **4.0** | **0.092 (0.084 to 0.102)** | **1** |
| Choice, 4 words | 4.0 | 0.066 (0.062 to 0.071) | 0.72 |
| **Choice, 4 words** | **3.7** | **0.092 (0.086 to 0.098)** | **1.00 (0.95 to 1.06)** |
| Choice, 4 words | 3.4 | 0.139 (0.130 to 0.149) | 1.51 |
| Choice, 4 words | 3.0 | 0.238 (0.223 to 0.255) | 2.58 |
| Choice, 4 different texts | 3.4 | 0.153 (0.144 to 0.163) | 1.66 |
| Choice, 2 words | 3.4 | 0.097 (0.090 to 0.105) | 1.06 (1.01 to 1.11) |
| Dense, 8 levels | 3.0 | 0.309 (0.288 to 0.331) | 3.35 |

So at equal quality the column choice needs **3.0 bits with one word, 3.4 with two and 3.7 with four**.

### Speed at the quality of dense 4 bits [meas, sim]
| Use | bits with the choice | one channel: choice / dense | gain | 8 units: choice / dense | gain |
|---|---|---|---|---|---|
| One word per pass | 3.0 | 68 / 58 words/s | **+18 %** | 364 / 374 | -3 % |
| **One user, guessed words** | 2.9 to 3.3 | **120 / 106** | **+14 %** | 547 / 558 | -2 % |
| Two words | 3.4 | 123 / 114 | +7 % | 616 / 655 | -6 % |
| Reading a prompt, 4 words | 3.7 | 246 / 238 | +3 % | 1 061 / 1 129 | -6 % |
| Four users, total | 3.8 [est] | 160 / 158 | +1 % | 794 / 836 | -5 % |

- In the real answers the choice has a KL of 0.060 per word and the dense read 0.062: ratio 0.97 (0.90 to 1.06). This test still used the old ladder steps.
- One word per pass uses the KL values of Run 52, scaled to the new dense code.
- These are not the fastest settings. With the budgets of Runs 50 and 51 one user gets 128 words/s and a prompt 309, but at a KL that is clearly above a tuned INT4 (one user: 0.090 against 0.062; not compared for the prompt).

### Why 8 units are different [sim]
With 8 units each memory has one eighth of the rows, so a single column plane is only 32 bytes, half of the smallest burst. Scattered columns waste part of each read. The choice also waits for all inputs before the first read. At 3.7 bits it reads 5 % fewer bytes than the dense read, but takes 12 % longer in the engine (2.11 against 1.89 ms per pass).

## 4. What was adopted
1. **Ladder steps for shared reads.** With two to four words, a column gets its second plane one bin earlier (steps 0, 2, 6, 10 instead of 0, 3, 6, 10). KL at 3.7 bits falls from 0.101 to 0.092: ratio 0.91 (0.88 to 0.94), lower in 20 of 24 windows [meas]. In the RTL this is one input, `st2`.
2. **Dense 4-bit mode.** A small counter (`bsf_fixplan`) makes the read list, and the score, scan and planner stay idle. The first read starts 41 cycles after the start of a job instead of 370 to 920 (six real matrices). Ports, lanes and sums are shared with the column choice. So the same engine can now run a fair INT4 as its own baseline.

**RTL check [sim]:** 129 of 129 runs bit-exact (20 synthetic cases and 18 from real matrices, friendly and slow memory), 14 of 14 planted faults caught, LM-head bench 48 of 48, lint 0. Six real matrices with today's tuned codes: 36 of 36 runs exact. A dense q, k, v matrix takes 34 091 cycles, the same with the choice at 3.7 bits 32 393.

**Size [est]:** the dense mode adds 50 LUT and 20 flip-flops. The front-end for four words takes 1500 LUT with the new steps (1 478 before), 8 logic levels (8 before). The lanes are unchanged.

## 5. What was dropped
- **Dense 3 bits, and "3 bits for q, k, v, gate and up, choice for the rest".** In single matrices dense 3 bits had about 30 % less error than the choice at 3.0 bits for q, k, v, gate and up. In the whole model its KL is 30 % higher (0.309 against 0.238). The mix was equal on the windows (ratio 0.98), but on the real answers its KL was 0.173 against 0.090.
- **My mistake here:** I built the RTL for 3 bits after the single-matrix result, before the whole-model result was there. It was bit-exact and is now removed again. The patch is kept in `sim/2027-01-02_run53_shared_int4/dropped_pair_plane/`.
- **4 bits dense for q, k, v, gate and up, choice for the rest:** no better than the choice alone at equal bits.
- **INT4 with optional finer planes** (a column has no 2-bit read, only 0, 4, 6 or 8): 1.2 to 2 times more error in single matrices at 3.0 to 3.7 bits.
- **Fixed bits per column, chosen offline:** about the error of the choice with four words, and no better than dense at 4 bits (single matrices only, mostly layer 2).

Single matrices misled us twice now (also Run 47). A likely reason is that a dense code makes the same kind of error for every word, while the choice spends its bits where a word is unusual. This was not tested.

## 6. Effect on the design and on the claim
- **Keep both modes.** One channel: use the choice for one user, and either mode for prompts and several users. Eight units: use the dense mode, until the choice handles short rows better.
- **The gain of sharing a read does not depend on the column choice.** A tuned INT4 that shares its reads gets most of it. Four words per read take a prompt from 61 to 238 words/s with dense 4 bits alone [sim].
- **A safe claim for the thesis:** "For one user on one memory channel, choosing precision per column gives 14 to 18 % more speed than a tuned INT4 on the same engine, at equal quality." The other numbers belong next to it. For Khalid and Dr Arnidza to decide.
- A5 has a dated note and new tables. The older speed tables stay, with the comparison to plain INT4 marked.

## 7. Limits
- One model with 0.6 billion weights. Windows of 512 words; the 16 answers come from 8 prompts.
- The choice and the dense read need different weight files for best quality. Running both costs 12 instead of 8 bits of storage per weight.
- The budget for four users is moved along the measured curve, not measured at that point.
- The prompt here runs at one budget in all layers. The sloped budget of Run 51 was not repeated with the new codes; dense 4 bits cannot do it.
- The speed model is 0 to 6 % away from the RTL on the matrices checked today.
- Heavy compute took about 2.5 hours instead of 75 minutes.

## 8. Papers
| Paper | Why it matters here |
|---|---|
| [Activation and KV-cache sparsity](https://arxiv.org/abs/2609.33889) (2026) | Measures our problem on GPUs: the columns needed by a batch cover 52 % of the weights for one sequence, 75 % for two, 92 % for four. Same trend as our 18, 7 and 1 to 3 %. |
| [Mixture-of-Quants](https://arxiv.org/abs/2612.23031) (Dec 2026) | Decodes at 4 bits and repeats only uncertain words at 8 bits. Chooses by word, not by column. Its baseline is plain rounding, the weakness we had. A possible idea for passes with guesses. |
| [Channel-wise mixed precision](https://arxiv.org/abs/2410.13056) | Fixed bits per input column from calibration. Prior art for the offline variant tested here. |
| [SpQt](https://arxiv.org/abs/2511.04477) | Skips half of the columns of 4-bit models, 1.45 to 2.15 times faster, but perplexity rises by 5 to 14 %. Leaves batches and guessed words open for the reason measured here. |
| [SharQ](https://arxiv.org/abs/2606.26587) | Sparse plus dense part at 4 bits on GPUs; the gain is in quality, not in fewer weight bytes. |
| [MatGPTQ](https://arxiv.org/abs/2602.03537) | One stored code within about 0.6 points of separate GPTQ models at 3 to 8 bits. Suggests that one file could serve both modes. |
| [DepthQuant](https://arxiv.org/abs/2612.36908) (Dec 2026) | Sets bits per layer from the error at the output, not inside the layer. Supports judging by the whole model. |

I read these through a summary tool, and only part of the longer ones. [In-cache decompression of weights, 2612.43237](https://arxiv.org/abs/2612.43237) could not be opened (limit of the fetch service).

## 9. Needed from Khalid
- **For the defence:** nothing changes for the one-word results of Run 52. If the shared read (A5) is shown, please do not present its gains over INT4 without saying whether INT4 shares its reads too.
- **With Dr Arnidza:** should the main claim be the column choice (one user, 14 to 18 %), the shared read (any format), or both?

## 10. Next step
**A5-10 and A5-4 together: make the column choice pay with 8 units.** Join neighbouring columns so that reads are not shorter than a burst, and start reading before the scan is done. The bound is about 12 % of the engine time. If it stays below the dense read, the 8-unit design should use dense reads.

<!-- FIGURES -->
