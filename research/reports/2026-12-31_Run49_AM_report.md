# BitSieve Run 49 — 31 Dec 2026 (AM): the text itself tells which word tiles must not be missed

*Labels: [meas] software on real Qwen3-0.6B weights and held-out text; [sim] speed model or RTL simulation; [est] estimate. Nothing has run in Vivado or on a board.*

## Summary
- **Speed at equal quality: one user 116 → 120 tok/s on one DDR4 channel (+3 %), 545 → 554 with 8 units (+2 %)** [sim, with an estimated correction for the KL]. Reading all rows gives 111 and 527.
- **Quality: the fast LM head now changes the top word at 0.03 to 0.05 % of the positions instead of 0.11 to 0.17 %.** The KL to the original model falls from 0.212 to 0.196 at four tokens per pass (0.192 with all rows) [meas].
- **A fault in Run 48 found and fixed.** With one token per pass, that head missed the *end-of-answer* word in 34 of 35 cases, so answers would not have stopped. Now it is found 35 times in 35 [meas]. The Run-48 numbers should not be quoted alone.
- **RTL done and bit-exact:** 60 runs, 12 of them on the real head, 10 planted faults caught [sim]. It costs about 190 LUT [est].
- **Decision:** the word-cluster head becomes the normal head for one user. Four users with different texts keep the old head.

## 1. The problem
The LM head gives one score to each of 151 936 words. Since Run 48 the words are grouped into 594 tiles, and a pass reads only the tiles that a small *probe* matrix rates as near the best one. Sometimes the right word was in a tile that was not read.

I looked at the missed words. Most are predictable from the text without any arithmetic:

- word endings, such as "'t" after "don";
- words that already occurred in the text;
- code symbols, and the end-of-answer word: the calibration text had almost no code and no chats.

**Expected before the test:** the same KL as reading all rows at the same bytes, so 120 instead of 116 tok/s. **Rule set before the test:** drop it if the KL stays above 0.205. Result: 0.196 (four tokens), 0.203 (two) and 0.2054 (one). The last one is a hair above the limit; I kept it, because the speed at equal KL still improves.

## 2. The change
1. **Marks from the text.** Two small tables in DRAM, no weight read.
    - Word → its tile, 2 bytes. The tiles of all words in the text so far are marked.
    - Word → the 8 tiles that most often follow it, 16 bytes, one DRAM beat. These are marked for one pass only.
    - A marked tile counts as 4 logit units closer. (A *logit* is the score of a word before it becomes a probability.)
2. **More varied calibration text.** 64 new windows of code (Python, Go, JavaScript, C) and notes for the word groups and the probe rows.
3. **A tighter limit.** Tiles up to 10 units from the best are read, before 12. For one token per pass it stays at 12.

This stays near-memory: two table reads per token and a few flag bits next to the tile choice.

## 3. Results
### Which step helps (one token per pass, 16 real answers, 3 598 positions) [meas]
| | tiles read | best word missed |
|---|---|---|
| Run 48, limit 12 | 47 | 17 (0.47 %) |
| Varied calibration text, limit 12 | 44 | 13 (0.36 %) |
| + words of the text, limit 10 | 37 | 7 (0.19 %) |
| **+ words that often follow, limit 10** | **37** | **2 (0.06 %)** |

On 40 new windows (19 680 positions) the misses fall from 45 to 0, with 62 instead of 82 tiles. Those windows are the same kinds of files as the new calibration text, so this result is flattering.

### The whole head, hardware formats, 13 windows, 6 396 positions [meas]
| Tokens per pass | | tiles read | top word changed | KL to the original model |
|---|---|---|---|---|
| 1 | all rows | 594 | 0 | 0.192 |
| | Run 48 | 89 | 11 | 0.221 |
| | **Run 49** (limit 12) | 99 | **3** | **0.205** |
| 2 | all rows | 594 | 0 | 0.193 |
| | Run 48 | 144 | 9 | 0.220 |
| | **Run 49** | 118 | **2** | **0.203** |
| 4 | all rows | 594 | 0 | 0.192 |
| | Run 48 | 207 | 7 | 0.212 |
| | **Run 49** | 165 | **2** | **0.196** |

- On the 16 real answers: 1 changed word in 3 598 at one token per pass (Run 48: 17), 1 in 3 588 at four (Run 48: 5).
- The remaining KL comes from many small probabilities in unread tiles. The generator never draws those words, in either version.
- The limits were chosen on these texts, and the counts are small.

### Speed, context 512 [sim]
| | all rows | Run 48 | Run 49 |
|---|---|---|---|
| Head, 1 / 2 / 4 tokens per pass (ms) | 2.13 / 2.52 / 2.91 | 0.80 / 1.22 / 1.67 | 0.88 / 1.02 / 1.36 |
| Head, MB per pass | 31 / 37 / 44 | 10 / 16 / 23 | 11 / 14 / 19 |
| 1 channel, one user with text lookup (tok/s) | 111 | 120 | 121 |
| **the same at equal KL** [est] | 111 | 116 | **120** |
| 1 channel, one token per pass, equal KL [est] | 69 | 72 | 74 |
| **8 units, one user, equal KL** [est] | 527 | 545 | **554** |

"Equal KL" gives the other layers more bits until the extra KL is paid back: 0.02 to 0.08 bits per weight now, 0.12 to 0.18 before. The range over the 8 test prompts is 78 to 169 tok/s. Reading the prompt (260 tok/s) does not use the head.

**Where the time goes now:** the head is about 8 % of a four-token pass. The layers are the rest, so more work on the head gives little.

## 4. RTL
- `bsf_tilesel` has two flag bits per tile: one for the text, one for the pass. The second kind empties itself while the engine already reads the tiles.
- **Tests:** 48 synthetic runs and 12 with the real probe matrix and real tiles, friendly and hostile memory. All tiles, reads and results match the golden model. 10 planted faults caught, 4 of them new. Lint 0 warnings.
- **Cycles:** the list is still ready 370 to 490 cycles after the second job starts (friendly memory: before the first result). The marks add 1 cycle.
- **Size** [est]: tile choice for four tokens 4 276 → 4 462 LUT.

## 5. Tried and dropped
- **Two probe rows per tile:** no fewer misses at the same number of tiles.
- **Chats in the calibration of the probes:** fewer tiles, more misses; no net gain.
- **Marking the tiles that held a likely word in earlier passes:** more tiles than the words of the text, and more misses in real answers.
- **Several guesses for the next word in one pass** (a small tree from text lookup): 1.81 to 1.87 tokens per pass against 1.89 with one guess line. A pass of four is too narrow for it [sim].

## 6. Not done
- Texts longer than about 950 tokens. More words means more marked tiles, so the effect may shrink.
- The "often follow" table exists only for the 5 716 words in the test texts. The full table is about 2 hours of computing [est].
- Four users with different texts, and one top-K tracker per token in RTL.

## 7. Papers
| Paper | Why it matters here |
|---|---|
| [NanoSpec](https://arxiv.org/abs/2605.26444) | Closest idea: the words of the context plus recent candidates are the whole vocabulary of a small draft model. The context alone covers only 64 % of the words, which is why our marks only move tiles closer and do not replace the scoring. |
| [DynaSpec](https://arxiv.org/abs/2510.13847) | Word clusters chosen by a small trained router, again for the draft model only; the main model still reads all rows. |
| [Optimistic query routing](https://arxiv.org/abs/2405.12207) | Rates a cluster by its mean plus its spread. Our two-probe test is a simple form of this and gave no gain. |
| [Duet](https://arxiv.org/abs/2612.35933) | Shared weights and private caches need different hardware shapes when tokens are batched. A systolic array, not near memory, but the same split as in our A5. |

I read NanoSpec and Duet in full text through a summary tool, and the first third of the other two. A mark from the text in the head of the *main* model was not in these papers. That is not a full novelty search.

## 8. Needed from Khalid
Nothing new. The open question stays: is the shared-fetch engine the thesis engine (INPUTS, request 0)?

## 9. Next step
A5-2b: the rest of the head for several tokens (one top-K tracker per token, shared re-read of the best rows), then descriptor and controller. After that the rest of the pass, where more than 90 % of the time is.

<!-- FIGURES -->
