# BitSieve Run 52 · 2 January 2027 · AM
**Quality of the board formats for the defence, and a fair INT4 to compare with (DEF-1)**

Labels: [meas] software on real Qwen3-0.6B weights, [sim] simulation of the board core's RTL, [board] Khalid's run of 1 January. Nothing in this report is a new board run. "Word" means token. KL is the distance to the full-precision model; lower is better.

## Summary
- **The number for the defence:** on 11 880 held-out predictions, 2.7 bits has less than half the KL of the plain INT4 used in the board test (0.169 against 0.372) and a whole layer runs 1.30x faster on the board core [meas, sim].
- **But plain INT4 is a weak opponent.** With tuned weight codes and an exact first word its KL falls from 0.372 to 0.101. **Against that INT4, the claim "2.7 bits is faster and better" is false.**
- **What holds with the same tuning on both sides:** 3.0 bits is **1.19x faster at equal quality**; 3.3 bits is 1.10x faster with 31 % less KL; 2.7 bits is 1.30x faster with 30 % more KL.
- **The tuned codes cost no speed:** same file size, same cycles and bytes in all 180 cases, results bit-exact [sim].
- **Consequence for A5:** the gain of the column choice with four words per read must be measured again against the tuned INT4. That is the next item.

## 1. The question
Khalid's defence plan asks for the software quality of the board formats on at least 4 096 held-out predictions; 702 existed. I expected 2.7 bits to have less than half of INT4's KL. I would have dropped the claim if the range had included "equal", or if a tuned INT4 had matched it. The second happened.

## 2. How it was tested
- **Formats exactly as on the board core** (R4C, one word at a time): 9-bit inputs, INT4 with zero inputs skipped, and the column choice at 2.7 and 3.3 bits. The fast model gives the same choices and the same results as the RTL's reference in 15 of 15 checks.
- All 112 layer matrices use the format. The LM head, norms and softmax stay in floating point.
- **Text:** 24 fresh windows of 512 words: 8 Wikipedia, 8 source code, 8 technical notes. No format, budget or code was chosen on them. Ranges are 90 % and come from resampling whole windows.
- **Speed:** the board RTL on all four matrix types in 5 layers with 3 real words each, 900 runs bit-exact, 30 cycles of memory latency.

## 3. Results

### The formats of the board test [meas, sim]
| Format | KL (90 % range) | same top word as full precision | perplexity (full precision 12.34) | speed of a layer |
|---|---|---|---|---|
| INT4 | 0.372 (0.353 to 0.394) | 74.3 % | 16.66 | 1.00 |
| **2.7 bits** | **0.169 (0.159 to 0.180)** | 82.5 % | 13.66 | **1.30x** |
| 3.3 bits | 0.087 (0.081 to 0.094) | 87.5 % | 13.05 | 1.10x |
| only the inputs at 9 bits | 0.007 | 95.7 % | 12.37 | |

KL of 2.7 bits is 0.45 of INT4 (0.44 to 0.47) and lower in all 24 windows. The 1.41x of the board is for one matrix with mostly zero inputs; 1.30x is the mean over whole layers.

### The same formats with tuned codes [meas, sim]
"Tuned" means: better scales, and rounding in which later columns correct the error of earlier ones ([GPTQ](https://arxiv.org/abs/2210.17323)). Both formats got the same method and the same calibration text. "First word exact" means that K and V of the first word are stored once in full precision.

| Format, tuned, first word exact | KL (90 % range) | against tuned INT4 | perplexity | speed |
|---|---|---|---|---|
| INT4 | 0.101 (0.093 to 0.109) | 1 | 13.16 | 1.00 |
| 2.7 bits | 0.131 (0.123 to 0.140) | 1.30 (1.24 to 1.36) | 13.32 | 1.30x |
| **3.0 bits** | **0.095 (0.089 to 0.102)** | **0.94 (0.89 to 1.00)** | 13.05 | **1.19x** |
| 3.3 bits | 0.070 (0.064 to 0.076) | 0.69 (0.66 to 0.72) | 12.83 | 1.10x |

- 3.0 bits is not a setting of the current bitstream. Its speed comes from a copy of the RTL with another budget constant (300 runs bit-exact).
- The **plain** 3.3-bit codes already beat the tuned INT4: ratio 0.87 (0.83 to 0.91).

### The first word decides
My first tuned INT4 looked useless: three times less error per matrix, but the same KL (0.410 against 0.419 on five older windows). The reason was the calibration. Like Run 47, it left out the first four words of each text. The first word has a few huge inputs, and every later word attends to it. There the tuned INT4 made an output error of 0.137 in the qkv matrices, against 0.004 for later words [meas].

- With the first word in the calibration, tuned INT4 falls to 0.123; with its K and V exact as well, to 0.101.
- The column choice does not have this weakness: it reads the huge inputs at 8 bits by itself. Plain 2.7 bits hardly changes when the first word is made exact (0.185 to 0.183, older windows). That is a real advantage, but one a competitor can also get with about 115 KB of stored K and V.
- **Run 47 is affected:** its statement that a dense 4-bit read does not profit from tuning used the same calibration and should not be quoted.

### Where 2.7 bits loses [meas]
Half of its remaining error comes from the columns read at 2 bits (0.0036 of 0.0070), 16 % from skipped columns. A better 2-bit value is the place to gain. An upper estimate with ideal 2-bit values removes only 8 % of that part, so the values alone are not enough.

## 4. Dropped
- **Skipping the smallest 10 % of the inputs of a tuned INT4** (possible without new hardware). KL stays the same (0.100), but only 2 % fewer bits are read, because many of these inputs are already zero.
- The first tuned INT4, without the first words in the calibration.

## 5. What to say at the defence
1. "On the same hardware, 2.7 bits is 1.41x faster than INT4 on the measured matrix [board] and 1.30x over whole layers [sim]."
2. "Against the plain INT4 of this test, it also has less than half the KL [meas]."
3. "Against a tuned INT4, the fair claim is 1.19x at equal quality, or 1.10x at clearly better quality [meas, sim]."

If an examiner asks about GPTQ or AWQ, point 3 is the answer. Two costs belong with it: the steered format stores 8 bits per weight instead of 4, and these numbers are for one small model.

## 6. Effect on the design (A5)
Four words per read needs 3.4 to 3.5 bits, and its KL was 0.16 to 0.17 on the older windows (Run 47). The tuned INT4 reaches 0.124 there and needs 4 bits for any number of words. So with four words the column choice may save few bytes at equal quality, or none. **The gain from sharing one read stays, but most of it would also be available to an INT4 engine.** These two numbers come from different runs; a direct comparison is the next step. A5 has a dated note. No RTL change.

## 7. Limits
- One model with 0.6 billion weights, windows of 512 words, text given and not generated.
- The codes were made here from the public weights, not from Khalid's image files. His plain codes use the same rules.
- Tuning used 52 windows. A stronger tuning could still improve INT4 or the steered format.
- Speed covers the matrix engine only, without host time, and 3 words per matrix.

## 8. Papers
| Paper | Why it matters here |
|---|---|
| [GRINQH](https://arxiv.org/abs/2606.23419) (NeurIPS 2026) | Closest prior work, on GPUs. On Qwen3-8B, 3.07 bits beats 4-bit GPTQ (73.3 against 72.2 points), but loses at 3.0 bits when at most 4 bits are allowed. Same picture as ours: about 3 bits equals a good INT4. It also shows which baselines are expected. |
| [Qwen3 quantisation study](https://arxiv.org/abs/2505.02214) | Qwen3-0.6B at 4 bits: perplexity 37.5 with plain rounding, 33.0 with GPTQ and one scale per row, 25.3 with GPTQ and groups of 128 (full precision 20.9). Plain rounding is known to be weak. |
| [IntactKV](https://arxiv.org/abs/2403.01241) | Stores the K and V of the first words in full precision; the fix used here. Its own gains are larger at 3 bits than at 4. |
| [MatGPTQ](https://arxiv.org/abs/2602.03537) | A nested format can be tuned to within about 0.6 points of separate GPTQ models. Suggests that our nested code can still improve. |
| [Qift](https://arxiv.org/abs/2606.02823) | The best 2-bit grids without a zero have an inner to outer ratio of 0.25 to 0.33. Ours has 0.33. |
| [Kameleo](https://arxiv.org/abs/2611.25971) (Nov 2026) | Chooses the input precision at run time, per matrix multiplication, and shows that offline calibration often fails on other texts (18 of 42 transfers). |

I read these through a summary tool, and only part of the longer ones. [Codebooks for edge weights, 2612.48589](https://arxiv.org/abs/2612.48589) could not be opened today (fetch limit).

## 9. Needed from Khalid
- For the slides, please use the three sentences of section 5, not "faster and better than INT4" alone.
- Optional: a 3.0-bit setting in the next bitstream. It is one budget constant per matrix width in `bs_select.sv`. The current bitstream can stay as it is.

## 10. Next step
**A5-20:** four words per read, steered against a tuned INT4, side by side on the same texts, both with an exact first word. If steering does not pay there, the shared engine should use it only for one and two words per read, or the nested code has to get better at 2 bits.

<!-- FIGURES -->
