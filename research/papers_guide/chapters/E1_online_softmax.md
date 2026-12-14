# Online normalizer calculation for softmax
**Authors / venue / year:** Maxim Milakov and Natalia Gimelshein (NVIDIA) · arXiv preprint 1805.02867 · 2018 · **Link:** https://ar5iv.arxiv.org/html/1805.02867 · **Read from:** full text (the HTML render; one number at the very end of the results section was garbled in the render and is flagged below)

## The problem
Softmax turns a vector of scores into probabilities. It shows up in the output layer of language models and inside attention. On a GPU, softmax does very little arithmetic for each byte it moves, so it is *memory-bound*: its speed is set by how many times each element is read from or written to memory, not by the maths.

The version used by the main frameworks (the paper lists TensorFlow 1.7, PyTorch 0.4.0, MXNet 1.1.0, CNTK 2.5.1 and Chainer 5.0.0a1) is "safe softmax". It reads the input three times: once to find the maximum, once to sum the exponentials, and once to write the outputs. The paper asks two questions:
1. Can the maximum and the sum be computed in **one** pass, so there are fewer memory accesses?
2. In beam search, softmax is followed by a top-K (keep the K most likely tokens). Can softmax and top-K be **fused** into one pass, so the full probability vector is never written to memory?

## Background you need
- **Softmax.** For scores x_1 … x_V, y_i = e^{x_i} / sum_j e^{x_j}. The denominator d = sum_j e^{x_j} is called the *normalizer*.
- **Overflow.** e^x grows very fast. In 32-bit floating point (fp32), e^{89} already overflows to infinity. Language-model logits can be large, so the naive formula can produce inf/inf = NaN. Very negative scores underflow to 0.
- **Safe softmax.** Softmax does not change if you subtract the same constant from every score. Subtracting the maximum m = max_j x_j makes every exponent ≤ 0, so every e^{x_i − m} lies in (0, 1]. No overflow. The cost is an extra pass to find m first.
- **Memory accesses per element.** Count loads and stores of each vector element. For a memory-bound kernel, run time is roughly proportional to this count.
- **Top-K.** Keep the K largest values and their indices. A running top-K is a small sorted list of K entries. Each new element is compared with the smallest entry and, if bigger, inserted.
- **Associative operator.** An operator ⊕ is associative if (a ⊕ b) ⊕ c = a ⊕ (b ⊕ c). If a reduction uses an associative operator, you can split the data into chunks, reduce each chunk in parallel, and combine the partial results in a tree. This is what parallel hardware needs.

## Key idea in one paragraph
Keep two running numbers while you stream through the scores once: the running maximum m and the running normalizer d, where d is always "the sum of exponentials so far, measured relative to the current maximum". When a new score is not larger than m, just add e^{x − m} to d. When a new score *is* larger, the old sum was measured against the wrong (too small) maximum, so you rescale it by e^{m_old − m_new} (a number ≤ 1) before adding the new term. At the end, (m, d) are exactly the values safe softmax would have found in two passes. Because the pair-merge rule is associative, chunks can be processed in parallel and merged. Because only (m, d) and a small top-K list are needed, softmax and top-K can share a single read of the input.

## How it works — architecture and microarchitecture

### 1. The three baseline algorithms (as the paper sets them out)
1. **Naive softmax.** Pass 1: d = sum_j e^{x_j}. Pass 2: y_i = e^{x_i} / d. The paper counts **3 memory accesses per element** (2 loads, 1 store). It can overflow.
2. **Safe softmax.** Pass 1: m = max_k x_k. Pass 2: d = sum_j e^{x_j − m}. Pass 3: y_i = e^{x_i − m} / d. The paper counts **4 accesses per element** (3 loads, 1 store).
3. **Online softmax (the paper's method).** Pass 1 computes m and d together. Pass 2 writes the outputs. **3 accesses per element**, and it is as safe as safe softmax.

### 2. The online update rule
Start with m_0 = −infinity and d_0 = 0. For each new score x_j:

    m_j = max(m_{j-1}, x_j)
    d_j = d_{j-1} * e^(m_{j-1} - m_j)  +  e^(x_j - m_j)

Why it is correct (the paper proves it by induction on j): the invariant is

    m_j = max_{k<=j} x_k
    d_j = sum_{i<=j} e^(x_i - m_j)

If the invariant holds for j−1, then multiplying d_{j−1} by e^{m_{j−1} − m_j} changes every term e^{x_i − m_{j−1}} into e^{x_i − m_j}. Adding e^{x_j − m_j} adds the new element. So the invariant holds for j.

Numerical safety: every exponent is ≤ 0, so every exponential is in (0, 1]. The paper shows 1 ≤ d_j ≤ j. So d cannot overflow unless the vector is absurdly long. The paper reports the fp32 limit as about 1.7·10^37 elements.

### 3. Parallel version (the merge operator)
A long vector is split over many threads. Each thread produces a partial pair (m, d) for its chunk. Two pairs are merged with:

    (m_a, d_a) ⊕ (m_b, d_b) = ( M ,  d_a * e^(m_a - M) + d_b * e^(m_b - M) ),   where M = max(m_a, m_b)

The paper states this operator is associative and commutative (it omits the proof). So the partial pairs can be reduced in a tree, exactly like a parallel sum. In the GPU implementation one thread block handles one vector, and the block-level reduction uses NVIDIA's CUB library (v1.8.0) with this custom operator.

### 4. Second pass
Once (m_V, d_V) is known for the whole vector, a second pass reads each x_i again and writes y_i = e^{x_i − m_V} / d_V. That is 1 load + 1 store. With 1 load in the first pass, the total is 3 accesses.

### 5. Fused online softmax + top-K
In beam search, only K of the V probabilities are ever used. So the paper fuses:
1. In the *single* pass over x, update (m, d) as above **and** a running top-K list of values u_1 … u_K with indices p_1 … p_K.
2. After the pass, convert only the K survivors: v_i = e^{u_i − m_V} / d_V for i = 1 … K.
3. The full vector y is never written.

This needs **1 memory access per element** (one load). The paper compares access counts for running the steps as separate kernels: safe softmax then top-K = 5 accesses per element; online softmax then top-K = 4; fused = 1.

### 6. Hardware view
In a GPU kernel, (m, d) and the top-K list live in registers. Each element costs one exponential, one max, one multiply-add, plus a comparison against the top-K list. The extra work of online softmax is one extra exponential, e^{m_{j−1} − m_j}, and one multiply. In practice it is only needed when the maximum changes, or once per chunk if you process blocks. That small extra compute is cheap because the kernel is waiting on memory anyway.

## Worked example
*Illustrative numbers (mine), using the paper's update rule.* Scores x = [1, 3, 2, 5], processed in two blocks of 2 (like BitSieve's 256-position blocks, but tiny).

**Block 1: [1, 3]**
- x=1: m = 1, d = 0·e^{−inf} + e^{0} = 1.
- x=3: new max. m = 3. d = 1·e^{1−3} + e^{0} = 0.1353 + 1 = 1.1353.
- Block 1 result: (m_a, d_a) = (3, 1.1353).

**Block 2: [2, 5]** (computed on its own)
- x=2: m = 2, d = 1.
- x=5: m = 5, d = 1·e^{2−5} + 1 = 0.0498 + 1 = 1.0498.
- Block 2 result: (m_b, d_b) = (5, 1.0498).

**Merge:** M = 5. d = 1.1353·e^{3−5} + 1.0498·e^{0} = 0.1537 + 1.0498 = 1.2034.

**Check against safe softmax:** e^{1−5} + e^{3−5} + e^{2−5} + e^{0} = 0.0183 + 0.1353 + 0.0498 + 1 = 1.2034. Same.

**Outputs:** y = [0.0152, 0.1125, 0.0414, 0.8310]. Fused top-2 would keep (5, index 3) and (3, index 1) and only output 0.8310 and 0.1125.

## Results the paper reports
Setup: CUDA C, CUB v1.8.0, NVIDIA Tesla V100 PCIe 16 GB, CUDA 9.1, fp32. Batch sizes 4000 ("large") and 10 ("small"). One thread block per vector. K = 5 unless stated.
- **Softmax alone, large batch:** the paper reports similar performance up to V = 1000, and online softmax about **1.3×** faster than safe softmax at V = 4000. It notes this is close to the 1.33× reduction in memory accesses (4 → 3).
- **Softmax alone, small batch:** naive and online beat safe by about **1.15×** after V = 1000.
- **Softmax + top-K, large batch:** fused online vs. safe-unfused starts at **1.5×** and rises to about **5×** at V = 25000. The paper splits this as about 2.5× from fusion and 2× from online softmax.
- **Softmax + top-K, small batch:** **1.5×–2.5×**; the paper says the GPU is under-used here.
- **Effect of K** (small batch): **3.5×** at K = 10, **2×** at K = 15, **1.4×** at K = 30, falling further for larger K because top-K itself dominates.
- Discussion: "up to 1.3x" for softmax and "up to 5x" for fused softmax + top-K. One sentence near the end of the results reports a further speedup figure that renders ambiguously in the HTML (it appears as "22x" but may be "2x"); I do not rely on it.

## Limitations and open questions
- Results are GPU-only (one V100). The authors did not test CPUs; they only suggest similar gains are likely.
- Both softmax and fused softmax + top-K are still memory-bound. The authors suggest fusing with the preceding layer (the matrix multiply that makes the logits) for more gain. FlashAttention and FlashSampling later did exactly this kind of fusion.
- The benefit of fused top-K shrinks as K grows, because maintaining the top-K list becomes the bottleneck.
- The paper does not discuss fixed-point or low-precision arithmetic, or how to compute e^x cheaply. That is what Softermax (E2) adds.

## What it means for BitSieve
- **Vector unit (VU) attention.** BitSieve's VU runs attention with online softmax in 256-position blocks. That is exactly Section 3 above at block granularity: each block gives a (m_block, d_block) pair (plus, in attention, a partial weighted sum of V vectors), and the running state is rescaled by e^{m_old − m_new} when a block raises the max. The paper's induction proof is the correctness argument Khalid can cite. In attention the output accumulator o is rescaled by the same factor as d.
- **Rescale cost.** The rescale factor needs one extra exp per block (not per element) if you take the block max first, then exponentiate the block against it. With BitSieve's exp2 ROM unit, the factor is 2^{(m_old − m_new)·log2 e}. If the scores are pre-scaled by log2 e, the factor is a plain 2^{Δ}.
- **LM head two-pass + top-K tracker.** BitSieve's two-pass LM head with a hardware top-K tracker is the paper's "online softmax + top-K" idea in hardware: one streaming pass keeps (m, d) and the top-K, and only K values need normalising afterwards. The paper's access counts (5 → 1 per element) are a clean way to argue why the tracker saves DDR traffic, since the logit vector is never written out.
- **The merge operator** also covers BitSieve's 4 slices: if each slice handles part of the vocabulary, each produces its own (m, d, top-K) and a small merge stage combines them with ⊕.

## Diagram
```mermaid
flowchart LR
  X1["scores block 1<br/>x1..x256"] --> P1["block max m1<br/>and sum d1"]
  X2["scores block 2<br/>x257..x512"] --> P2["block max m2<br/>and sum d2"]
  P1 --> MRG["merge<br/>M = max m1 m2"]
  P2 --> MRG
  MRG -->|"rescale by e^(m - M)"| ST["running state<br/>m, d, top-K list"]
  X1 --> TK["top-K tracker<br/>values and indices"]
  X2 --> TK
  TK --> ST
  ST -->|"pass 2 or K survivors"| OUT["y = e^(x - m) / d"]
```
