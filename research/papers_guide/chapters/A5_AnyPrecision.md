# Any-Precision LLM: Low-Cost Deployment of Multiple, Different-Sized LLMs

**Authors / venue / year:** Yeonhong Park, Jake Hyun, SangLyul Cho, Bonggeun Sim, Jae W. Lee (Seoul National University) · ICML 2024 (PMLR vol. 235), arXiv 2402.10517 · **Link:** https://arxiv.org/html/2402.10517v4 · **Read from:** full text (the fetched copy cut off at the very end of the appendix, after Table 11)

## The problem

People often want several versions of the same LLM at different sizes: a small fast one for quick answers, a large accurate one for hard questions, or a small "draft" model for speculative decoding. Keeping several separately quantized copies (say 3-bit, 4-bit and 8-bit) multiplies the memory needed. Training each size separately is also expensive.

An earlier idea, "any-precision" DNNs (Yu et al., 2021), lets one model run at many bit-widths by taking the top bits, but it needs quantization-aware training from scratch, which is impractical for LLMs. A second problem is the GPU kernels. Normal kernels store each weight's bits packed together, so a "3-bit" view of a 4-bit array still reads all 4 bits from memory. Lower precision gives no bandwidth saving. Since batch-1 decoding is memory-bound, that defeats the point.

## Background you need

- **Non-uniform quantization (SqueezeLLM).** Instead of evenly spaced levels, each output channel has its own small table of 2^k "centroids" (values). Each weight stores a k-bit *index* into that table. Clustering (k-means) picks the centroids. The **sensitivity** of each weight (an approximation of the second derivative of the loss) weights the clustering, so important weights get better-fitting centroids.
- **Bit-packing vs bit-planes.** *Bit-packing* stores each weight's n bits next to each other. *Bit-planes* store bit 7 of all weights in one array, bit 6 of all weights in another, and so on. With bit-planes, a k-bit read touches only k arrays.
- **Bit-transpose.** Turning 8 weights × 8 bit-planes into 8 weights each with its bits together. It is like transposing an 8×8 bit matrix.
- **Coalesced loads.** On a GPU, the 32 threads of a *warp* should read neighbouring addresses so the hardware can combine them into one wide memory transaction.
- **Shared memory.** Fast on-chip scratchpad that threads in one GPU block share.

## Key idea in one paragraph

Quantize once to a small "seed" model (3-bit), then **grow** it one bit at a time up to a "parent" (8-bit), so that every k-bit model is exactly the top k bits of the parent's index. This is called **incremental upscaling**. Each bit-width keeps its own small centroid table. Store the parent's indices as **bit-planes**, so a k-bit inference reads only the top k planes. Then write a GPU kernel that reads planes, bit-transposes them into indices, looks up centroids, and does the multiply-accumulate. One stored model then serves 3, 4, …, 8 bits, and each precision costs bandwidth in proportion to its bit-width.

## How it works — architecture and microarchitecture

### Part 1: incremental upscaling (offline, CPU)

1. **Seed.** Quantize the FP16 model to n1 = 3 bits with SqueezeLLM. Each output channel gets 8 centroids; each weight a 3-bit index.
2. **Split each cluster in two.** For every centroid, take the weights assigned to it and run weighted k-means with k = 2 on just those weights (weighted by sensitivity). Each cluster becomes two sub-clusters. Each weight's new index is its old index with one bit appended: 0 for one child, 1 for the other.
3. **Repeat** to get 4-bit, 5-bit, …, 8-bit models. The paper's Fig. 3 shows four 2-bit clusters becoming eight 3-bit sub-clusters.
4. **Result.** The 8-bit indices are stored once. The k-bit model is the top k bits of each index plus that k-bit level's centroid table (2^k entries per output channel).

Why non-uniform: the paper reports that doing the same with uniform methods (AWQ, GPTQ) fails badly (Table 2, e.g. AWQ+upscaling at 4-bit gives "INF" perplexity and 22.50 at 5-bit). The appendix blames GPTQ's weight drift and clamping, and AWQ's preprocessing being tied to the seed only. With clustering, splitting a cluster never moves weights outside their parent cluster, so the nesting stays consistent.

### Part 2: memory layout (bit-planes)

1. Store bit-planes for bits 0–7 of the 8-bit indices.
2. A k-bit model reads only the k most significant planes. Fig. 5 shows a 4-bit model loading planes 4–7 plus the 4-bit centroid table.
3. **Weight bitplane layout optimization (WLO).** During preprocessing, permute the bytes inside each plane so each warp's loads coalesce. The paper's example: thread 0 handles weights 0–7, 256–263, 512–519 and 768–775. Why: if consecutive threads read consecutive addresses, one memory transaction serves the whole warp.

### Part 3: the GPU GEMV kernel, per thread (paper's Fig. 6)

1. **Load.** Each thread loads 32 FP16 input activations and k 32-bit bit-vectors (one per plane; four for a 4-bit model).
2. **Bit-transpose.** Rearrange so each weight's k bits are together. The **improved bit-transpose (IBT)** treats 32-bit words as SIMD (single-instruction, multiple-data) sub-vectors. The paper reports 40 bitwise ops vs 76 for applying an 8×8 transpose twice.
3. **Extract indices.** Shift and mask to get each weight's k-bit centroid index.
4. **Look up.** Read the centroid from the table in shared memory. Table rows are scattered across thread blocks' shared memory because all threads in a block access them.
5. **Multiply-accumulate** with the matching input activation.
6. Repeat over the thread's assigned channels; reduce partial sums.

**Table lookup merging (TLM, 3-bit only).** Merge two 3-bit indices into one 6-bit index into a 64-entry table of pre-combined values. The paper reports per-vector ops falling from 24 to 16.

### Part 4: prefill

The kernel does not use tensor cores. When the number of tokens M exceeds about 16, the engine dequantizes with a separate kernel and calls cuBLAS. The paper reports this adds roughly 100 µs, roughly constant in M.

### Hardware vs software

All of it is software: offline CPU quantization plus GPU CUDA kernels, integrated with TensorRT-LLM for end-to-end runs. The bit-width is chosen per *model* (per request), not per column.

## Worked example

*Illustrative numbers, mine.* One output channel, 8 weights, 8-bit parent.

Weight 0 has 8-bit index 1011 0010.
- 3-bit model: read planes 7, 6, 5 → index 101 = 5 → value = table3[5].
- 4-bit model: read planes 7–4 → index 1011 = 11 → value = table4[11].
- 8-bit model: read all planes → index 178 → table8[178].

Memory read for 8 weights at 4 bits: four planes × 1 byte (8 weights, 1 bit each) = 4 bytes, plus the 16-entry FP16 table (32 bytes, shared over the whole channel). At 3 bits: 3 bytes. With bit-packing, the 3-bit view would still read 4 bytes (or 8 bytes for the 8-bit parent).

## Results the paper reports

Setup: RTX 4090, RTX 4070 Laptop, Jetson AGX Orin 64 GB; models Llama-2-7B, Mistral-7B, OPT-6.7B/2.7B/1.3B.

- Quality (Table 3, WikiText-2, Llama-2-7B, SqueezeLLM vs SqueezeLLM+upscaling): the paper reports 3-bit 6.13 (seed), 4-bit 5.61 vs 5.62, 5-bit 5.50 vs 5.50, 8-bit 5.47 vs 5.47, FP16 5.47. It reports increases under 0.1 except OPT-6.7B and OPT-1.3B 4-bit on PTB.
- Zero-shot average (Table 4, five tasks): the paper reports Llama-2-7B 4-bit 68.3 (SqLLM) vs 68.2 (upscaled), FP16 69.0; Mistral-7B 73.2 vs 73.3; OPT-6.7B 59.9 vs 60.3.
- Quantization time (Table 5, i9-13900K): the paper reports Llama-2-7B 36.2 s seed + 15.6 s upscaling = 51.8 s.
- Memory (Table 1, Llama-2-7B): the paper reports {3,6}-bit 5.6 vs 8.3 GB (1.49×); {4,8} 7.7 vs 10.8 GB (1.40×); {3,4,6,8} 7.9 vs 19.1 GB (2.41×); {3,4,5,6,7,8} 8.4 vs 29.9 GB (3.56×).
- Kernel speedup over cuBLAS FP16 (Table 6, 1×4096 by 4096×4096 GEMV): the paper reports on RTX 4090 ×3.99 (3-bit), ×3.03 (4-bit), ×1.56 (8-bit); RTX 4070 Laptop ×4.97, ×3.73, ×1.76; Jetson AGX Orin ×3.84, ×3.02, ×1.78.
- Versus other 4-bit kernels (Table 10, RTX 4090, 4096×4096; units not stated in the text): the paper reports 12.73 for its kernel vs AWQ 13.89, ExLlamaV2 14.89, LUT-GEMM 14.78, TensorRT-LLM 12.58. At 3-bit, 9.67 vs 12.15 (ExLlamaV2) and 12.52 (LUT-GEMM).
- Small batches (Table 11, RTX 4090, 4-bit): the paper reports 12.73 (batch 1), 13.93 (batch 2), 17.53 (batch 8).
- Ablations of WLO, IBT and TLM and end-to-end TensorRT-LLM throughput are given only in figures, so no values are quoted here.

## Limitations and open questions

- **Precision is per model, not per weight or per token.** It cannot give more bits to important columns on the fly. (GRINQH, A1, later uses it exactly for that.)
- **Needs a non-uniform quantizer.** Uniform methods could not be upscaled without large loss, and the kernel needs a centroid lookup table.
- **Bit-transpose costs ALU work** on every load. Ablations show it matters most at low bit-widths.
- **No tensor cores**, so prefill falls back to dequantize + cuBLAS.
- The parent's full 8-bit storage is always paid.
- Kernel comparisons are not apples-to-apples, the authors note, because baselines lack any-precision support.

## What it means for BitSieve

- **The foundational citation for "store bit-planes so lower precision reads fewer bytes" in LLMs.** BitSieve's P0/P1/R0/R1 plane layout descends from this idea, and GRINQH (A1) uses this quantizer as its bmax = 8 option.
- **Differences:** Any-Precision picks one bit-width for the whole model per request. BitSieve picks per column per token. Any-Precision uses 1-bit planes and a centroid LUT. BitSieve uses wider planes (4-bit pairs) and a uniform integer format suited to multiplier-free lanes.
- **Lesson on layout:** WLO shows that a bit-plane layout must be permuted so the hardware's natural access unit (a warp's coalesced load on a GPU; an AXI burst on BitSieve's FPGA) reads one contiguous run. BitSieve's burst-friendly layout is the FPGA counterpart and can cite WLO as the GPU analogue.
- **Lesson on plane width:** 1-bit planes force an expensive bit-transpose. BitSieve's choice of 2-bit or 4-bit planes avoids most of that, and the paper's IBT op counts (40 vs 76) are evidence for why wider planes help in hardware.
- **Compare against:** the 3–4× GEMV speedup over FP16 is a reference point for "bandwidth scales with bits".

## Diagram

```mermaid
flowchart TB
  subgraph OFF["Offline, CPU"]
    S3["Seed: SqueezeLLM 3-bit<br/>per-channel centroids"]
    UP["Incremental upscaling<br/>split each cluster, +1 bit"]
    P8["8-bit parent indices<br/>+ table per bit-width"]
  end
  subgraph MEM["GPU DRAM"]
    BP["Bit-planes 7 down to 0<br/>WLO byte permutation"]
    LUT["Centroid tables<br/>2^k per output channel"]
  end
  subgraph KER["GEMV kernel, per thread"]
    LD["Load 32 activations<br/>+ top k plane words"]
    TR["Bit-transpose, IBT"]
    IX["Shift and mask<br/>k-bit index"]
    LK["Centroid lookup<br/>shared memory"]
    MAC["Multiply-accumulate"]
  end
  S3 --> UP --> P8
  P8 --> BP
  P8 --> LUT
  BP -->|"only top k planes"| LD
  LD --> TR --> IX --> LK --> MAC
  LUT --> LK
```
