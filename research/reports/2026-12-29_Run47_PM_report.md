# BitSieve Run 47 — 29 Dec 2026 (PM): column order dropped, read-aware weight codes adopted

*Labels: [meas] software on real Qwen3-0.6B weights and held-out text; [sim] speed model or RTL simulation. Nothing has run in Vivado or on a board.*

## Summary
- **Speed: +2 % at equal quality, with no hardware change.** The four-token read needs 3.4 instead of 3.5 bits per weight. One DDR4 channel: prompt 255 → 260, four users 163 → 165, one user 109 → 111 tok/s [sim]. Small, but free.
- **Or quality: 13 % lower KL at the same 3.5 bits** (0.180 → 0.156, better in 12 of 13 text windows) [meas]. KL measures how far the output probabilities are from the full-precision model; lower is better.
- **How:** the stored weight codes are now rounded for the way the engine will really read them.
- **Dropped: sorting the columns by how often they are read (A5-1).** It gives 0.1 to 0.5 %, because which columns matter changes from read to read.
- **RTL:** the new codes run bit-exact through the unchanged shared-fetch engine, 6 real matrices, with friendly and hostile memory [sim].

## 1. Hot-column order: dropped
**Expected:** 3 to 6 % more speed on one channel, 5 to 10 % with 8 units, from longer bursts. **Rule set before the test:** drop it below 2 %.

The order came from calibration text; the speed was tested on other text.

| Gain in tok/s [sim] | 1 channel, K = 1 | 1 channel, K = 4 | 8 units, K = 1 | 8 units, K = 4 |
|---|---|---|---|---|
| Sorted by how often a column is read | 0.2 % | 0.1 % | 0.5 % | 0.4 % |
| Its own order for every matrix (needs extra hardware) | 0.3 % | 0.3 % | 0.5 % | 0.7 % |
| Upper bound: sorted anew for every read | 5.7 % | 2.5 % | 15.1 % | 5.3 % |

- **Why it fails:** the calibration average explains only 22 to 37 % of the variation in planes per column [meas]. The rest depends on the token. The sorted order removes only 2 to 5 % of the burst starts.
- **Quality does not improve either:** KL on wiki / code / notes is 0.191 / 0.186 / 0.180 sorted, 0.178 / 0.188 / 0.155 unsorted [meas].
- Grouping columns with similar weight size (the idea of PermuQuant) lowers the error of the `down` matrices by 13 %, but the KL gets worse (0.194 / 0.211 / 0.177) and the engine 2.5 % slower. Also dropped.

## 2. Read-aware codes: adopted
**The idea.** Each stored weight is read with 2, 4, 6 or 8 bits, depending on the tokens. The old codes were rounded as if all 8 bits were always read.

1. Run calibration text (26 000 tokens, wiki and code) and note, for every column, how much of its input energy arrives at each precision. This is its *read mix*.
2. **Scales:** for every row and 128-column group, choose the step size with the least expected error under that mix. A few large weights are clipped so that the others get finer steps (mean step 0.86 to 0.92 of the old one).
3. **Codes:** round the columns one after the other. Later columns shift slightly to cancel the average error of the earlier ones. This is the known GPTQ method; what we add is the average over the read mix.

**Expected:** at least 5 % lower KL. **Drop rule:** less than that, or any text type more than 5 % worse at equal bits.

| 13 held-out windows of 512 tokens, K = 4 [meas] | bits | mean KL | against A5 | windows better |
|---|---|---|---|---|
| A5 codes | 3.5 | 0.180 | | |
| Read-aware scales only | 3.5 | 0.161 | −10 % | 11 |
| **Read-aware scales and codes** | 3.5 | **0.156** | **−13 %** (± 3) | 12 |
| Read-aware scales and codes | 3.4 | 0.172 | −4 % (± 3) | 8 |

"Against A5" is the geometric mean of the window ratios; ± is one standard error.

- **Other cases** (3 to 5 windows): one token 2.7 → 2.6 bits at the same KL (−1 %); two tokens 3.2 → 3.1 bits (−10 %); four different users 3.6 → 3.5 bits (0.184 / 0.163 / 0.163 → 0.166 / 0.152 / 0.155).
- **One stored image serves all of them.** The calibration used K = 4 only.
- **The read mix is essential.** In 12 test matrices, passing on the read-mix error lowers the output error by 13 % against scales alone. The plain average over 2, 4, 6 and 8 bits, as in MatGPTQ, raises it by 66 % [meas, `ablate.json`].

### Speed at equal quality [sim, context 512]
| | A5 codes | read-aware codes |
|---|---|---|
| 1 channel, one token per read | 67.2 | 68.8 |
| 1 channel, prompt / four users / one user with text lookup | 255 / 163 / 109 | **260 / 165 / 111** |
| 8 units, prompt / four users / one user with text lookup | 1 071 / 797 / 520 | **1 083 / 804 / 527** |

Of the 18.3 ms per four-token pass on one channel, 12.8 ms are weight reads, 2.9 ms the LM head and 1.9 ms attention. In the RTL the 3.4-bit reads take 0.2 to 5.2 % fewer cycles, depending on the matrix.

### What to be careful about
- **The project-notes text gains least.** At 3.4 bits it is 6 % worse than A5 at 3.5; wiki is 6 % and code 10 % better. Notes were not in the calibration text, so this may be overfitting. More varied calibration text is the next test.
- **Scales alone give most of the gain.** The code step adds 3 % (better in 9 of 13 windows), which is not certain yet.
- **The error of single matrices promised more** (−22 %) than the KL delivered. Decisions must rest on the KL.
- **INT4 needs the same care.** The fair rival is INT4 with its own tuned rounding. Our ±1 code read at a flat 4 bits is not one: it gives KL 0.67 on wiki against 0.50 for plain INT4. This comparison is open.

## 3. Design changes
- A5 §3, §4, §5 and §7: new codes, budgets 2.6 / 3.1 / 3.4 bits for K = 1 / 2 / 4 and 3.5 for four users; column order moved to the dropped list.
- No RTL change. The budget is a number given to the engine at start.

## 4. Papers
| Paper | Why it matters here |
|---|---|
| [MatGPTQ](https://arxiv.org/abs/2602.03537) (Kleinegger, Crnčević, Alistarh) | Closest to our codes: one 8-bit model cut to fewer bits. It passes on the plain average of the errors; our ablation shows why a column-wise engine needs the read mix. |
| [NestMSQ](https://arxiv.org/abs/2611.39201) (Kurz et al.) | INT4 inside INT8 for prompt and decode, four modes with equal weight. Must be cited next to our nested planes. Read in part. |
| [GPTQ](https://arxiv.org/abs/2210.17323) (Frantar et al.) | The rounding method we build on. |
| [Ripple](https://arxiv.org/abs/2410.19274) (Wang et al.) | Orders neurons in phone flash by joint use: 2.2x on OPT, only 10 to 14 % on Llama2-7B and Mistral-7B. Fits our result: denser use, less to gain. |
| [VLM in a Flash](https://arxiv.org/abs/2511.18692) (Yang et al.) | Hot-cold order alone gives "only modest gains"; choosing neighbouring chunks at run time gives more. Source of new idea A5-10. |
| [PermuQuant](https://arxiv.org/abs/2605.09503) (Cheng et al.) | Groups channels of similar size. Tested above; does not help our KL. |
| [Any-Rate](https://arxiv.org/abs/2611.34402) (Lee et al.) | Coded bit planes that cost half a bit per weight. Source of new idea A5-11. Read in part. |
| [MoBiQuant](https://arxiv.org/abs/2602.20191) (Wang et al.) | Bits chosen per token by a small network; its quantiser does not use read frequency. |

Found by title but not read (the site limited downloads): [WIDE](https://arxiv.org/abs/2612.43237), [Mixture-of-Quants](https://arxiv.org/abs/2612.23031). They are in BACKLOG. We found no paper that weights the rounding by how often each column is read at each precision; a wider search is needed before claiming that.

## 5. Needed from Khalid
Nothing new. The open question stays: is the shared-fetch engine the thesis engine (INPUTS, request 0)?

## 6. Next step
A5-2: the whole token on the shared-fetch engine, meaning descriptor, controller and LM head for K tokens; token model first.

<!-- FIGURES -->
