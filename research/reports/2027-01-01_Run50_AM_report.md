# BitSieve Run 50 · 1 January 2027 · AM
**Guessed words count less in the shared read (A5)**

Labels: [meas] software on real Qwen3-0.6B weights, [sim] simulation or cycle model, [est] Yosys estimate. Nothing in this report has run in Vivado or on a board.

## Summary
- **One user with text lookup: 120 → 128 tok/s** on one memory channel (+6 %), 555 → 566 with 8 units [sim], at the quality of today's engine (KL per word 0.077 against 0.078) [meas].
- **Most of the gain is a corrected budget.** Passes with guesses read 3.4 bits per weight. That was tuned on ordinary text, where all four words count. In real use, wrong guesses are thrown away, and about 3.1 bits are enough. This gives +4.5 %.
- **The new hardware part gives the other 1.7 %.** A guess that is probably wrong counts half when the columns are chosen. Same quality at 3.0 bits; 226 LUT more, no extra cycles.
- Two more ideas were dropped: a better formula for the score, and a different budget for each kind of guess.
- RTL: 97 runs bit-exact, 13 planted faults caught, lint 0 warnings.

## 1. Why this, and not A5-2b
The top backlog item was the rest of the LM head for four words. After Run 49 the head is only about 8 % of a pass, so finishing it brings little speed. The weight reads of the layers are most of the time. I looked there first. A5-2b stays open.

**The idea.** With text lookup, one pass computes four words: the last real word and three guesses for what follows. The guesses come from an earlier place in the text where the last words were the same (the "match"). All four share one weight read. Until now each had the same say in which columns are read precisely.

| Length of the match | passes | guess 1 used | guess 2 | guess 3 |
|---|---|---|---|---|
| 1 word | 646 | 29 % | 19 % | 14 % |
| 2 words | 165 | 56 % | 36 % | 32 % |
| 3 to 4 words | 72 | 75 % | 69 % | 49 % |
| 5 to 8 words | 163 | 80 % | 61 % | 57 % |
| 9 or more | 245 | 91 % | 84 % | 80 % |

[meas, 16 real answers; another 602 passes have no guess at all.] Half of the guess passes have a one-word match, and there the guesses are mostly wasted.

Rule set before the test: drop the idea below +3 % at equal quality. The whole change passes (+6 %). The shift alone would not (+1.7 %). I kept it because it costs almost nothing.

## 2. How it was tested
- New exact replay (`flow50.py`): the 16 real answers are cut into the passes that text lookup gives. Every pass goes through the quantised model, **wrong guesses included**. Only the words that are really used are scored: 3 582 words.
- KL is the distance of the word probabilities to the full-precision model; lower is better.
- Settings were first tried on the 8 greedy answers. The 8 sampled answers then served as the check.

## 3. Results

### Quality [meas]
| Setting | bits per weight | KL per word | top word changed |
|---|---|---|---|
| Today's engine, one word per pass | 3.0 | 0.0785 | 236 |
| A5, one word per pass | 2.6 | 0.0756 | 242 |
| Guess passes as in Run 49 | 3.4 | 0.0646 | 211 |
| Guess passes, plain sum | 3.0 | 0.0824 | 246 |
| **Guess passes, unlikely guesses count half** | **3.0** | **0.0769** | **236** |
| the same with a lower budget and the max term of section 5 | 2.8 | 0.0908 | 265 |

- At 3.0 bits the shift lowers the KL by 6.7 % ± 3.4 %. It is better in 97 % of the random resamples.
- Against today's engine the ratio is 0.98 ± 0.06, so "equal" is what the data supports, not "better".
- **The price:** the guess passes of Run 49 were better than they had to be. That margin (KL 0.065) is what is now spent on speed. To keep it, leave the budget at 3.4.
- The KL depends strongly on the kind of word: about 0.14 where nothing in the text matched, 0.02 to 0.03 after a match of nine or more words. Copying is easy.

### Speed, context 512 [sim]
| | Run 49, 3.4 b | plain sum, 3.11 b | **guesses half, 3.0 b** |
|---|---|---|---|
| One channel, average of 16 answers | 120 | 126 | **128** |
| free explanation ... rewriting a text | 78 ... 169 | 80 ... 179 | 81 ... 183 |
| MB of layer weights per word | 94 | 89 | 86 |
| 8 units | 555 | 563 | 566 |

3.11 bits is where the plain sum reaches the same KL (interpolated between 3.0 and 3.4). The head is the one of Run 49, with its "equal KL" correction. Reading the prompt (260 tok/s) and four parallel users (165) do not change, because there every word counts.

## 4. RTL
- `bsf_frontend` has a new input `x_sh`: two bits per word, the right shift of |x| in the score. It changes only the choice of columns; the lanes still compute with the full x. The controller sets it from the length of the match: shift 1 for the guesses after a match of one or two words, otherwise 0.
- **Tests** [sim]: 97 runs bit-exact: the 71 older ones and 26 new ones with shifts, 12 of them on real matrices at 3.0 bits. 13 planted faults caught, one of them new (the shift of the last word is ignored).
- **Size** [est]: column choice for four words 1 252 → 1 478 LUT, logic depth unchanged (8 levels), no extra cycle.

## 5. Tried and dropped
- **Largest value plus half of the rest** instead of the plain sum. It cut the output error of single matrices by 2 %, and it was already built in RTL (+441 LUT). In the full model it gave nothing: KL ratio 0.985 ± 0.039 alone, 1.00 on top of the shift. Removed again.
- **A budget per match length** (2.4 bits for long matches, 3.2 for short ones): the same KL as one budget for all, and more changed words (138 against 125 on the sampled half). A bit saved costs about the same quality in every kind of pass.
- **Ignoring the guesses completely** in the choice: the output error is 2.6 to 4.8 times larger on used words.
- **Scaling every word to the same size first**: no change.

## 6. Limits
- One small model, 16 answers, 3 582 words. 1 % of the words hold 22 % of the KL, so differences below about 5 % cannot be seen.
- The shift rule was fixed on single matrices of the greedy half. The choice "shift without the max term" used both halves.
- The answers were written by the full-precision model; the LM head, the norms and attention were in floating point.
- The 8-unit speed uses passes with at least two matching words; their quality was not measured separately.

## 7. Papers
| Paper | Why it matters here |
|---|---|
| [Sparse verification](https://arxiv.org/abs/2512.21911) | Closest: skips attention blocks, neurons and experts while checking guesses. It picks the attention blocks with the first, certain word only. Our test shows that this extreme is wrong for weight columns: used guesses suffer. |
| [CORE-DRAFT](https://arxiv.org/abs/2612.06332) | Estimates how likely each guess is to survive and uses it to choose how many guesses to check. The precision stays fixed. We use the same kind of signal for the precision. |
| [QSpec](https://arxiv.org/abs/2410.11305), [BitNest](https://arxiv.org/abs/2610.02800), [BS-Spec](https://arxiv.org/abs/2610.22877) | Low precision for guessing, high for checking, from one set of weights. The same precision for every word of the check. |
| [Greedy decoding across precisions](https://arxiv.org/abs/2609.26621) | Words flip where the two best candidates are almost equal. Explains why a few words hold most of our KL. |

I read these through a summary tool, not line by line. None of them lets the chance of a guess steer a shared weight read. That is not a full novelty search.

## 8. Needed from Khalid
Nothing new. The open question stays: is the shared-fetch engine the thesis engine (INPUTS, request 0)?

## 9. Next step
A5-16: when the prompt is read, no word is produced, so its passes may also need fewer bits. The new replay can answer this quickly, because it measures the answer that follows. Then A5-2b.

<!-- FIGURES -->
