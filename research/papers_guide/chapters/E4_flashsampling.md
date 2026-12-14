# FlashSampling: Fast and Memory-Efficient Exact Sampling
**Authors / venue / year:** Tomas Ruiz (LMU Munich), Zhen Qin, Yifan Zhang, Xuyang Shen, Yiran Zhong, Mengdi Wang (Princeton) · arXiv 2603.15854v1 (cs.LG; no conference named on the page) · 2026 (submitted 16 March 2026) · **Link:** https://arxiv.org/html/2603.15854v1 · **Read from:** full text (main body, experiments and appendices; the exact Triton tile sizes were not in the parts I could extract)

## The problem
At every decoding step, an LLM multiplies its final hidden vector h (length D) by the LM-head weight matrix W (V × D, where V is the vocabulary size, about 150,000 for Qwen3) to get V logits. Then it samples one token. The standard GPU pipeline is:
1. a matrix-multiply kernel writes all B × V logits (B = batch size) to HBM (GPU main memory);
2. one or more further kernels read them back to apply temperature, compute softmax (max, sum, divide), maybe sort for top-k/top-p, compute a prefix sum (cumulative distribution), and draw a random number;
3. the sampled token index is written out.

All of this extra memory traffic and kernel-launch overhead is pure cost. The paper cites sampling as over 10% of per-token time on one GPU and 20–38% in tensor-parallel (multi-GPU) settings. The question: can we sample *exactly* from softmax(logits / τ) without ever writing the logits to memory?

## Background you need
- **Categorical sampling the usual way.** Compute p = softmax(y), build the cumulative sum c_i = p_1 + … + p_i, draw u ~ Uniform(0,1), and return the first i with c_i ≥ u. This needs the whole vector, a normaliser, and a prefix sum.
- **Gumbel distribution.** If u ~ Uniform(0,1), then g = −log(−log u) has the standard Gumbel(0,1) distribution.
- **Gumbel-max trick** (the paper's Theorem 2.1). Add an independent Gumbel(0,1) sample g_i to each logit y_i and take argmax_i (y_i + g_i). The winning index is an *exact* sample from softmax(y). No exponentials of the logits, no normaliser, no prefix sum. Only an argmax, and argmax is easy to split into pieces.
- **Temperature.** Sampling at temperature τ means using y_i / τ instead of y_i.
- **Tiling.** A GPU matrix multiply splits the output into tiles. Each tile is computed by one thread block, with the partial results in registers/shared memory (very fast) until the tile is finished.
- **Counter-based random number generator (RNG).** A generator whose output is a pure function of (key, counter), e.g. Philox (see file E7). Any thread can make "the random number for position (b, i)" without shared state, so the noise is reproducible no matter how the work is tiled.
- **logsumexp.** L = log sum_i e^{y_i}, the log of a softmax normaliser.

## Key idea in one paragraph
Because Gumbel-max reduces sampling to "add noise, take argmax", and argmax of a whole vector equals the argmax of the per-tile argmaxes, the sampling can be folded into the epilogue of the LM-head matrix multiply. Each tile computes its block of logits in registers, applies temperature (and any mask/bias), adds Gumbel noise generated on the fly from a counter-based RNG keyed by the logit's global position, and writes out only one (max value, index) pair per row. A tiny second kernel takes the argmax over those few candidates. The full B × V logit matrix never touches HBM, and the result is exactly a sample from the softmax — not an approximation. The paper also gives exact rules for merging samples from groups (using each group's logsumexp), which supports online (streaming) and multi-GPU versions.

## How it works — architecture and microarchitecture

### 1. Inputs
H (B × D hidden states), W (V × D LM-head weights), temperature τ > 0, optional mask or bias, and an RNG key.

### 2. Stage 1: fused matmul + sample (one thread block per [batch tile × vocabulary tile])
1. **Partial GEMM.** For the block's rows b and vocabulary columns i, accumulate y_bi = sum_d H_bd · W_id over D in chunks, in FP32 (even if H and W are FP16/BF16).
2. **Deterministic transform.** ỹ_bi = y_bi / τ, plus bias, with masked tokens set to −infinity.
3. **Noise.** For each (b, i), draw u from a counter-based RNG (the paper names Philox) keyed by the logical position (b, i), mapped to the *open* interval (0, 1). The appendix gives a safe mapping u = (r + 1) / (2^32 + 1) for a 32-bit random integer r, so u is never 0 or 1 (which would give infinite noise). Then g = −log(−log u). The appendix describes an exact-math mode (standard log) and a fast-math mode (approximate logs, with empirical validation of negligible bias).
4. **Perturb.** s_bi = ỹ_bi + g_bi.
5. **Tile-local argmax.** For each row b, find the largest s_bi in the tile.
6. **Write only the winner.** Store (max value, *global* vocabulary index) for each row — one pair per row per vocabulary tile.

### 3. Stage 2: reduction
For each row b, take the argmax over the stored tile maxima. The index of the winner is the sampled token. This is a tiny kernel: B × (number of vocabulary tiles) values.

### 4. Why it is exact
- **Fused tiled version (pathwise exact):** the max of a set equals the max of the maxes of its parts. So the token chosen is *identical* to what an unfused Gumbel-max would choose with the same noise.
- **Grouped / online / distributed versions (exact in distribution):** for a group G_k of tokens, define its log-mass L_k = logsumexp_{i in G_k} y_i. Lemma 4.1: the group maximum M_k = max_{i in G_k} (y_i + g_i) is Gumbel(L_k, 1), independent across disjoint groups, and the within-group argmax follows softmax restricted to that group. So choosing a group with probability ∝ e^{L_k} and then the group's own sample is exact.
- **Online merge (Lemma 4.5):** given samples Z_A, Z_B from disjoint groups A, B with log-masses L_A, L_B, pick Z_B with probability e^{L_B} / (e^{L_A} + e^{L_B}) = 1 / (1 + e^{L_A − L_B}), otherwise Z_A. The merged running log-mass is logsumexp(L_A, L_B). By induction, streaming the vocabulary group by group gives an exact sample with O(group size) working memory (Algorithm B.3).

### 5. Tensor-parallel (multi-GPU) version
When W is split by vocabulary across GPUs, each rank returns a local sample and its shard log-mass L_k. A final categorical draw over the L_k picks the rank (Algorithm B.4). The paper says this needs O(1) scalars per rank of communication, independent of V.

### 6. Memory traffic
- Avoided: writing and re-reading the logits, which the paper puts at 4BV bytes (FP32). At B = 1 with V = 151,936, the paper reports this as 607,744 bytes (about 0.608 MB).
- Added: one candidate pair per row per vocabulary tile. The paper reports the extra traffic as a fraction of the LM-head weight reads (2VD bytes): 0.049% at B = 1, 3.125% at B = 64, 6.25% at B = 128.
- So at small batch, the LM head is almost pure weight streaming, and sampling becomes nearly free.

### 7. Top-k and top-p
The paper says top-k can be supported via "Gumbel-top-k" with a second reduction stage, and top-p applied after top-k on the reduced candidate set, but it leaves the implementation to future work. Nucleus (top-p) sampling alone does not decompose into tile-local work.

## Worked example
*Illustrative numbers (mine).* Vocabulary of 6 tokens split into 2 tiles of 3. Logits (τ = 1): tile A = [2.0, 1.0, 0.5], tile B = [1.5, 3.0, 0.0].

Uniform draws u (from the RNG, keyed by index): [0.30, 0.90, 0.60 | 0.95, 0.20, 0.50].
Gumbel noise g = −ln(−ln u): [−0.186, 2.250, 0.672 | 2.970, −0.476, 0.367].

Perturbed scores s = y + g:
- Tile A: [1.814, 3.250, 1.172] → tile max 3.250 at global index 1.
- Tile B: [4.470, 2.524, 0.367] → tile max 4.470 at global index 3.

Stage 2: max(3.250, 4.470) → **token 3**. Only 2 pairs were written, not 6 logits.
Note that token 4 had the largest logit (3.0) but token 3 won this time; over many draws, token 4 would win with probability e^3 / (e^2 + e^1 + e^0.5 + e^1.5 + e^3 + e^0) = 20.09 / 37.32 ≈ 0.54, exactly the softmax.

Online-merge check: L_A = ln(e^2 + e^1 + e^0.5) = 2.464, L_B = ln(e^1.5 + e^3 + e^0) = 3.241. Group B is chosen with probability 1 / (1 + e^{2.464 − 3.241}) = 0.685 — which equals the softmax mass of tokens 3–5.

## Results the paper reports
Setup: H100, H200, B200, B300 GPUs; D = 4,096, V = 151,936; B from 1 to 256; Triton 3.6, PyTorch 2.10.0, CUDA 13.0, FlashInfer 0.6.3; median of 100 iterations after 25 warm-ups. Baselines: Multinomial (cuBLAS matmul + torch.compile sampling), FI1 (FlashInfer top-k/top-p), FI2 (FlashInfer Gumbel-max).
- **Kernel speedup vs. Multinomial at B = 1:** 1.25 / 1.28 / 1.46 / 1.46 (H100 / H200 / B200 / B300). Peak at B = 128: 1.64 / 1.37 / 1.89 / 1.98. The text reports a peak of 1.84× over Multinomial in the decode regime (B ≤ 64).
- **vs. FI1 at B = 64:** 1.46 / 1.47 / 1.67 / 2.52; peak 2.52× for B ≤ 64.
- **vs. FI2 at B = 1:** 1.18 / 1.20 / 1.32 / 1.31. FlashSampling is *slower* than FI2 at large batch (e.g. 0.81 on H100 at B = 256).
- **Sampling share of kernel time:** FlashSampling 2.3% (B = 1 and 16), 6.0% (B = 64), 6.2% (B = 256); Multinomial 6.3%, 12.9%, 28.7%, 26.9%.
- **Appendix (D = 8192, V = 128k) vs. multinomial at B = 1:** 1.22 / 1.22 / 1.43 / 1.39; at B = 256 on H100, 0.88 (slower).
- **End-to-end vLLM on one B200, time per output token reduction:** Qwen3-1.7B 10.8% (B = 1) up to 18.7% (B = 64) — "up to 19%"; Qwen3-8B 2.8–6.9%; Qwen3-32B about 1–2% (−1.8% at B = 2); gpt-oss-120b 0.3–2.4%. Bigger models gain less because the LM head is a smaller share of total time.
- **Correctness:** chi-squared test on 5,000 samples shows no significant difference from the PyTorch reference; GSM8K with Qwen3-1.7B: 89.4% vs. 89.6% baseline, p = 0.776.

## Limitations and open questions
- Top-k / top-p are described but not implemented.
- The Triton matmul is less efficient than cuBLAS at large batch, so gains shrink and can reverse at B ≥ 128.
- Greedy decoding (argmax with no noise) does not need it at all.
- Returning the full log-normaliser (for log-probs) needs extra epilogue work and is not part of the core design.
- Gains depend on the LM head being a big share of step time (small models, small batch).

## What it means for BitSieve
- **Gumbel sampling mode.** BitSieve's LM head has a Gumbel sampling mode with noise from a Speck32/64 counter-mode PRNG plus a ROM. That is FlashSampling's design on an FPGA: noise keyed by the token index (counter = vocabulary index, plus a step number), added to each logit as it leaves the matrix-vector unit, and a running argmax. Khalid can cite Theorem 2.1 (Gumbel-max is exact) and the paper's "pathwise exact under tiling" argument to show BitSieve's per-slice / per-tile argmax merge is still exact.
- **The ROM.** The paper computes −log(−log u) with logs (exact or fast-math). BitSieve replaces this with a ROM indexed by some bits of the PRNG output. That quantises the noise, so it is *approximately* Gumbel. The paper's u = (r + 1)/(2^32 + 1) mapping is the reminder to never let a ROM entry correspond to u = 0 or 1 (infinite noise). Khalid should justify the ROM resolution, for example by a chi-squared test like the paper's 5,000-sample test.
- **Two-pass LM head.** FlashSampling needs only one pass for sampling; BitSieve's second pass (for top-K / probabilities) is only needed when top-k/top-p or log-probs are wanted. The paper's own note that top-k needs a second reduction matches this.
- **4 slices.** If slices own disjoint vocabulary ranges, each slice's (max, index) is one candidate and the final argmax is pathwise exact. If BitSieve instead merges *samples* (not perturbed maxes) from groups, it needs the log-mass merge rule of Lemma 4.5.
- **Counter keying.** Keying noise by global vocabulary index (not by slice or cycle) makes the result independent of how work units are scheduled — important because BitSieve's slices take work dynamically.

## Diagram
```mermaid
flowchart LR
  H["hidden vector h<br/>length D"] --> MM["tile GEMM<br/>FP32 accumulate"]
  W["LM-head weights<br/>vocab tile"] --> MM
  MM --> TR["temperature<br/>bias and mask"]
  RNG["counter RNG<br/>key, index b i"] --> GN["Gumbel noise<br/>g = -log -log u"]
  TR --> ADD["s = y / tau + g"]
  GN --> ADD
  ADD --> AM["tile-local argmax"]
  AM -->|"max, global index"| CAND["small candidate buffer<br/>one pair per tile"]
  CAND --> RED["stage 2 argmax"]
  RED --> TOK["sampled token"]
```
