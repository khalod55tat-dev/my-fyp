# BitSieve Run 51 · 1 January 2027 · PM
**Reading the prompt: bits go to the early layers, late layers only store K and V (A5)**

Labels: [meas] software on real Qwen3-0.6B weights, [sim] simulation or cycle model, [est] estimate. Nothing in this report has run in Vivado or on a board. "Word" means token.

## Summary
- **Reading a prompt: 261 → 309 words per second** on one memory channel (+19 %), 1 084 → 1 307 with 8 units (+21 %) [sim]. A 512-word prompt takes 1.66 instead of 1.96 s. The speed while writing the answer does not change.
- **Quality is not worse on average.** KL per answer word with the whole engine quantised: 0.085 before, 0.079 now, 0.090 for today's engine [meas].
- **The simple plan failed.** Fewer bits in every layer hurts at once: at 3.0 instead of 3.4 bits the error that the prompt causes grows by 60 %.
- **What works:** 4.6 bits in layer 0, falling to 2.2 in layer 27; and from layer 21 on a prompt word only stores its K and V. The engine RTL needs no change: 22 test runs bit-exact.
- **Found on the way:** the first word of an answer is the weakest one, in every version. Its pass now gets 4.6 instead of 2.6 bits.

## 1. The idea
A prompt word produces no output. Only the K and V values it leaves in the cache are used later, by the words of the answer. So some of the weight reads may be wasted. This was item A5-16; I expected about +10 % speed and would have dropped it if the KL of the answer rose by more than 3 %.

The papers disagree. [PMPD](https://arxiv.org/abs/2410.13461) and [NestMSQ](https://arxiv.org/abs/2611.39201) say the prompt needs *more* precision than the answer. [SwiftKV](https://arxiv.org/abs/2410.03960), [RidgeFill](https://arxiv.org/abs/2611.09709) and [SEED](https://arxiv.org/abs/2611.06084) say the *late layers* hardly matter for prompt words. Both turn out to be right here.

## 2. How it was tested
- The prompt goes through the quantised engine, four words per pass. The answer runs in full precision, so the KL shows only the damage done by the prompt. KL is the distance to the full-precision model; lower is better.
- Texts: the 8 real prompts with their 16 answers, and 8 text windows; 4 622 scored words. Five more windows were kept aside as fresh texts.
- At the end the answer was quantised as well (guess passes of Run 50).

## 3. Results

### Where the bits go [meas, sim]
| Prompt setting | average bits | error caused by the prompt | prompt speed, one channel |
|---|---|---|---|
| Same bits in every layer | 3.4 | 0.0305 | 261 |
| | 3.0 | 0.0488 | 286 |
| | 2.6 | 0.0736 | 317 |
| More bits early: 3.4 → 1.8 | 2.6 | 0.0470 | 317 |
| More bits late: 1.8 → 3.4 | 2.6 | 0.1473 | 317 |
| More bits early: 4.6 → 1.4 | 3.0 | 0.0288 | 292 |
| Today's engine, one word per pass | 3.0 | 0.0304 | 75 |

With the same number of bytes, early bits are worth three times as much as late bits. An error made in an early layer spreads through all later K and V; an error in a late layer touches few.

### Late layers only store K and V [meas, sim]
For a prompt word, the layers from S on skip attention, the q rows and the whole feed-forward part. Their K and V need an input, which a small linear map guesses from the state that enters layer S. The map is fitted once on calibration text (the method of RidgeFill) and stored like a weight matrix, 1 MB per layer.

| Setting | error, 16 texts | ratio to 3.4 bits everywhere (90 % range) | speed |
|---|---|---|---|
| 3.4 bits, from layer 21, input copied without a map | 0.0403 | 1.32 (1.17 to 1.48) | 332 |
| 3.4 bits, from layer 21, with map | 0.0346 | 1.14 (1.03 to 1.25) | 327 |
| 3.4 bits, from layer 18, with map | 0.0689 | 2.26 (1.97 to 2.54) | 365 |
| 4.6 → 1.4 bits, from layer 21 | 0.0325 | 1.07 (0.95 to 1.19) | 331 |
| **4.6 → 2.2 bits, from layer 21 (adopted)** | **0.0269** | **0.88 (0.80 to 0.97)** | **309** |

### The check that changed the choice
My first choice was 4.8 → 1.6 bits (+21 %). On the five fresh texts it was 14 % *worse* than before, and the plain slope 4.6 → 1.4 was 26 % worse. Part of that gain had been fitted to my selection texts. The gentler slope 4.6 → 2.2 held: 0.97 (0.86 to 1.11). It was picked on those five texts, so I then checked it on the first 16, where it is 12 % better.

| Whole engine quantised, 16 real answers, 3 598 words [meas] | KL per word | top word changed |
|---|---|---|
| Today's engine reads the prompt | 0.0897 | 257 |
| 3.4 bits in every layer | 0.0854 | 278 |
| **New prompt pass** | **0.0794** | **254** |

The ratio to 3.4 bits is 0.93 (0.85 to 1.01), better in 6 of 8 prompts. The data supports "not worse"; "better" is not shown.

### The first word of the answer [meas]
In that test the first word got worse, 0.53 → 1.20, although the average improved. With 8 prompts this could be chance, so I added 16 new chat prompts:

| First word, 24 prompts | 2.6 bits | 4.6 bits |
|---|---|---|
| 3.4 bits in every prompt layer | 0.511 | 0.315 |
| New prompt pass | 0.666 | 0.409 |

- On the 16 new prompts alone there is no loss (0.40 against 0.46 at 2.6 bits; 0.24 both at 4.6). Over all 24 the ratio is 1.3 with a wide range (0.9 to 1.8), so **a small loss on the first word is possible**.
- The bigger effect is the budget of this one pass. It now gets 4.6 bits and the first word is better than before (0.41 against 0.51). Cost: 6.6 ms per prompt [sim].
- Running the last 16 prompt words through every layer did not help.

## 4. RTL
No change was needed, and that was tested on the K = 4 engine [sim]: 22 of 22 runs bit-exact, with friendly and hostile memory, two jobs in a row.

- **K and V only:** the same weight image, 2 tiles instead of 4, other start addresses. 15 497 instead of 29 806 cycles at 3.4 bits, layer 27.
- **Budgets from 2.0 to 4.8 bits,** and one real map matrix. The budget is already a register.
- The speed model agrees with these runs within 3 %.

## 5. Dropped
- Fewer bits in every layer (the original A5-16).
- Skipping from layer 18 on; copying the state without a map.
- Slopes that end below 2 bits, and running the last 16 prompt words in full.

## 6. Limits
- One small model and prompts of 30 to 690 words. RidgeFill reports larger losses in some long-text tasks (10 to 13 points in a word-counting task) and keeps the last 2 000 to 4 000 words exact. **Long prompts and fact lookup are not tested here.**
- The 16 answers are 14 different ones; two sampled answers equal their greedy versions.
- Giving early layers more bits, and filling late layers, would also help a dense INT4 design. This gain is not only due to the column choice.
- LM head, norms and attention in floating point, as in Run 50. The vector unit that adds the map's offset does not exist in RTL.

## 7. Papers
| Paper | Why it matters here |
|---|---|
| [RidgeFill](https://arxiv.org/abs/2611.09709) (Nov 2026) | The source of the map. Runs on GPUs without touching precision, 1.2 to 1.6 times faster to the first word. We add the falling budget and run the map on the same engine. |
| [SwiftKV](https://arxiv.org/abs/2410.03960) (EMNLP 2025) | First to store late K and V from one earlier layer. Needs extra training; ours does not. |
| [SEED](https://arxiv.org/abs/2611.06084) (Nov 2026) | "Writes are easier than reads": storing a memory needs less depth than predicting a word. Trained copies of the late layers. |
| [PMPD](https://arxiv.org/abs/2410.13461) | Counter-evidence: 3-bit prompt with 2-bit answer beats the reverse (28.1 against 22.2 Rouge-L). Matches our result for uniform bits. |
| [NestMSQ](https://arxiv.org/abs/2611.39201) (Nov 2026) | Prompt errors cannot be repaired later. Names precision per layer as an open extension. |

I read these through a summary tool, and only the first part of RidgeFill and SEED. I found no paper that lowers the weight precision with depth for prompt words, but this was not a full novelty search. One likely relevant paper could not be opened today: [early-exit prefill, 2612.50393](https://arxiv.org/abs/2612.50393).

## 8. Needed from Khalid
Nothing new. The open question stays: is the shared-fetch engine the thesis engine (INPUTS, request 0)?

## 9. Next step
**First DEF-1**, from your defence plan, which arrived during this run: software quality of the board formats (INT4, 2.7 and 3.3 bits) on at least 4 096 held-out words.

Then A5-18: the same question for the words of the *answer*. Do early layers also deserve more bits there? That would speed up writing, not only reading. After that long prompts (A5-19).

<!-- FIGURES -->
