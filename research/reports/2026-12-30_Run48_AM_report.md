# BitSieve Run 48 — 30 Dec 2026 (AM): the LM head reads only the word tiles that can win

*Labels: [meas] software on real Qwen3-0.6B weights and held-out text; [sim] speed model or RTL simulation; [est] estimate. Nothing has run in Vivado or on a board.*

## Summary
- **Speed: one user 111 → 120 tok/s on one DDR4 channel (+8 %), 527 → 556 with 8 units (+5 %)** [sim]. The LM head, the last matrix that scores all 151 936 words, reads 10 to 23 MB per pass instead of 31 to 44 MB.
- **Quality: almost the same words, but not fully equal.** The top word changes at 0.09 to 0.19 % of the positions. The KL over the whole vocabulary rises from 0.199 to 0.217 (4 tokens per pass) and 0.231 (1 token) [meas]. If the other layers pay that back with more bits, the gain is 116 tok/s (+5 %) [est].
- **RTL done and bit-exact:** 44 runs, 12 of them on the real head, 6 planted faults caught [sim].
- **Decision:** kept as a draft option for one user, not the default yet. The next run tries to remove the remaining misses.
- **No gain for four users with different texts** (+2 %): they need too many tiles. They keep the old head.

## 1. The idea
The LM head turns the last hidden state into one score per word. At four tokens per pass it takes 2.9 of 18.3 ms. Until now a cheap pass read all rows and an exact pass re-read the best 512.

1. **Offline:** sort the words into 594 tiles of 256 rows, so that words with similar scores share a tile. For each tile, fit one *probe* row that predicts the score of the tile's best word.
2. **Job 1:** multiply the 594 probe rows with the inputs of all tokens in the pass (0.6 MB).
3. **Choice:** measure how far each tile is from the best tile of any token, and set one cut. At most 128 / 192 / 256 tiles pass for 1 / 2 / 4 tokens.
4. **Job 2:** read only these tiles at 3 bits per weight, then the best 512 words per token at 8 bits, as before.

This stays near-memory: the same lanes do both jobs, and with 8 units each unit can choose among its own tiles without talking to the host (0.06 % changed words) [meas].

**Expected before the test:** 5 to 15 % for one user. **Rule set before the test:** drop it below 5 % on one channel at equal quality, or if more than 1 % of the words change. By words the gain is 7.9 % and it passes. By KL it is 4.6 % and just misses, hence "draft option".

## 2. Results
### Finding the right tile (one token, 2 145 held-out positions) [meas]
| Best word missing after reading … of 594 tiles | 32 | 64 | 128 |
|---|---|---|---|
| Words grouped by direction, tile mean as probe (as in FlashHead) | 14.2 % | 8.1 % | 4.1 % |
| Words grouped by expected score difference, tile mean | 3.9 % | 1.0 % | 0.2 % |
| **Same groups, fitted probe rows** | **0.8 %** | **0.2 %** | **0 %** |

FlashHead uses about 8 000 much smaller groups, so this compares the recipe at our tile size, not the published system.

### The whole head (3 224 positions, inputs from the quantised engine) [meas]
| | tiles read | top word changed | KL to full precision | sampler distance |
|---|---|---|---|---|
| All rows, 1 or 4 tokens | 594 | 0 | 0.199 | 0.019 |
| Clusters, 1 token | 90 | 0.19 % (6) | 0.231 | 0.021 |
| Clusters, 2 tokens | 146 | 0.16 % (5) | 0.223 | 0.020 |
| Clusters, 4 tokens | 210 | 0.09 % (3) | 0.217 | 0.020 |
| All rows, four different texts | 594 | 0 | 0.200 | 0.018 |
| Clusters, four different texts | 309 | 0.14 % (2 of 1 476) | 0.223 | 0.019 |

- "Changed" means against the full 8-bit head. Tiles are means. The counts are small, so the percentages are rough.
- *Sampler distance*: half the summed difference between the word probabilities used for sampling and the exact ones (temperature 0.7, top-k 20, top-p 0.8, the model card's setting).
- **Where the KL comes from:** mostly from the code and notes windows. When the right word is in an unread tile, that one position costs a lot. The calibration text is mainly wiki text.
- The KL needs a guess for words that were not read. The generator never draws those words, in the old head or the new one.

### Speed, context 512 [sim]
| | all rows | clusters | clusters, equal KL [est] |
|---|---|---|---|
| 1 channel: head time, 1 / 2 / 4 tokens (ms) | 2.13 / 2.52 / 2.91 | **0.81 / 1.23 / 1.69** | same |
| 1 channel: one user with text lookup (tok/s) | 111 | **120** | 116 |
| 1 channel: one token per pass | 69 | **76** | 72 |
| 1 channel: four users | 165 | 168 | 164 |
| 8 units: one user with text lookup | 527 | **556** | 543 |

- Over the 8 test prompts, one user gets 78 to 167 tok/s (before: 72 to 155). Reading the prompt does not use the head and stays at 260.
- "Equal KL" adds 0.12 to 0.2 bits per weight to the layers, from the slope measured in Run 47 at four tokens.

## 3. RTL
- **New blocks:** `bsf_tilesel` (distances, histogram, one cut, list) and `bsf_head` (runs the engine twice). The dispatcher can now read tiles from a list and waits for entries that are not there yet.
- **Tests:** 8 synthetic cases and 6 real ones, with friendly and hostile memory. The real cases use all 594 probe rows and the real head tiles. The existing engine tests still pass (47 runs, 12 faults); lint shows 0 warnings.
- **Cycles:** a real pass with four tokens takes 351 000 to 368 000 cycles (1.4 to 1.5 ms at 250 MHz). The speed model is 17 to 24 % slower, because it also counts the DDR4 limit, so it errs on the careful side.
- **Optimised after it worked:**

| | first version | final |
|---|---|---|
| Tile choice | exact best 256, with the existing top-K tracker | one cut on a histogram |
| Cycles until the list is complete | 4 400 | **410 to 470**, hidden behind the front-end |
| Size of the histogram version, 4 tokens [est] | 12 201 LUT, 15 321 FF | **4 276 LUT**, 3 009 FF, 16 DSP (bins moved to block RAM) |

## 4. Tried and dropped
- **Probes trained like a classifier** (softmax loss on the tile probabilities): at the same number of tiles no better than the simple least-squares fit.
- **Tiles of 128 rows:** at the same number of rows they miss the right word less often (0.05 against 0.23 % for one token and 16 384 rows) [meas]. But the memory bursts get short: 25 % more cycles for the same rows at four tokens [sim]. Not worth it now. Tiles of 64 rows were no better.

## 5. Design changes
- A5 §3, §4, §5, §6 and §7: word-cluster head as a draft option for one user. The shared read of all rows stays for different texts and for sampling over the full vocabulary (Gumbel mode).
- Still missing for a complete head: one top-K tracker per token and the 8-bit re-read for K tokens. Their time is in the speed model, not in this RTL.

## 6. Papers
| Paper | Why it matters here |
|---|---|
| [FlashHead](https://arxiv.org/abs/2603.14591) | Closest work: equal-sized word clusters and several probes, on GPUs. 1.75x for Llama-3.2-1B with INT4 layers. Must be cited. It names speculative decoding as future work. |
| [Vector index head](https://arxiv.org/abs/2608.27460) | Graph search over the words on CPUs, also tested on Qwen3-0.6B. Its random accesses suit a CPU, not long DRAM bursts. |
| [CSV-Decode](https://arxiv.org/abs/2511.21702) | A bound per cluster can prove that no word was missed, with a full read as fallback. Its speed-up figures differ between sections. |
| [Learned cluster routing](https://arxiv.org/abs/2404.11731) | Search engines learn one vector per cluster instead of using its mean. Our fitted probes are the same idea with a least-squares fit, so the probe itself is not new. |
| [HiDRA](https://iclr.cc/virtual/2026/10020261) | Tree of yes/no decisions, 8x on CPU, but 4.2 % of the top words change. Read as abstract only. |
| [Weights That Stay](https://arxiv.org/abs/2611.00506) | Counter-view: keeps a small draft head on the GPU chip instead of reading less. Our on-chip memory is too small for that. |

What seems to be ours: K tokens share one tile list and one byte budget, and the choice is made beside the memory with the same lanes. I have not searched widely enough to claim it.

## 7. Needed from Khalid
Nothing new. The open question stays: is the shared-fetch engine the thesis engine (INPUTS, request 0)?

## 8. Next step
A5-13: remove the misses. Always read the tiles of the guessed words and of words already in the text (a small table, no weight read), and calibrate with more code and notes.

<!-- FIGURES -->
