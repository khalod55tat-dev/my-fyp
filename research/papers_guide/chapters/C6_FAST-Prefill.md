# FAST-Prefill: FPGA Accelerated Sparse Attention for Long Context LLM Prefill
**Authors / venue / year:** Rakshith Jayanth, Viktor Prasanna (University of Southern California, Ming Hsieh Dept. of ECE). arXiv preprint 2602.20515 (cs.AR), February 2026. No venue is named. · **Link:** https://arxiv.org/html/2602.20515 · **Read from:** full text (HTML; the Figure 8 ablation numbers are only in an image and were not available)

## The problem
**Prefill** is the first phase of LLM inference: the whole prompt is processed at once to build the KV cache, and its latency is the **time to first token (TTFT)**. Self-attention cost grows with the *square* of context length, so for long prompts (tens of thousands of tokens) attention dominates prefill.

**Dynamic sparse attention** cuts this cost by computing attention only for the (query block, key block) pairs that matter, chosen on the fly. The paper uses the Flex-Prefill method for this. But on GPUs the selection step itself is a problem: building the sparse index creates large intermediate tensors, and the chosen KV blocks are scattered, so memory access is irregular and hard to prefetch. The paper says this makes sparse prefill memory-bound on GPUs, and GPUs also burn a lot of energy. The paper names three FPGA challenges: (1) big intermediate tensors during index generation, (2) sparsity-dependent KV access that defeats simple prefetching, and (3) too few DSP blocks for high-throughput matrix multiply.

## Background you need
- **Block-sparse attention.** Tokens are grouped into blocks (128 tokens here). For each query block, only some key blocks are used.
- **Flex-Prefill.** Each attention head is classed as *query-aware* or *vertical-slash* by comparing a Jensen–Shannon divergence to a threshold τ (0.1 here). Vertical-slash heads attend to a few fixed columns ("vertical") and diagonals ("slash"); query-aware heads need a per-query estimate. A coverage parameter γ sets how much attention mass to keep.
- **Top-k selection.** Keep the k highest-scoring items.
- **DSP vs LUT on an FPGA.** DSP slices are hard multipliers (fast, but few: 9,024 on the U280). LUTs are general logic (over a million on the U280). A multiplier can be built from LUTs, but it is costlier per multiply.
- **Bit-plane multiplication.** Split an integer into bits; multiply-by-one-bit is just AND; then shift and add.
- **URAM / BRAM.** UltraRAM (288 Kb blocks) and Block RAM (36 Kb blocks) on Xilinx FPGAs.

## Key idea in one paragraph
Build an FPGA prefill engine around sparse attention, with four parts: (1) a **streaming sparse index generator** that accumulates block scores as key blocks stream past, so the big score matrix is never stored; (2) a **sparse attention unit** that walks KV blocks in order and sends partial results to the right outputs; (3) a **liveness-driven KV cache** that knows exactly how many more times each block will be used and evicts it when that count hits zero; and (4) a **hybrid matrix unit** that adds LUT-based bit-plane multiply arrays next to the DSP arrays, so the FPGA's mostly-idle LUTs also do matrix work.

## How it works — architecture and microarchitecture

### 1. Global control
A global finite-state machine (FSM) sequences: chunk ingestion (128-token chunks), Q/K/V generation, index generation (SIGU), sparse attention (SAU), then the feed-forward network (FFN). A special-function unit (SFU) does softmax, normalisation and SiLU. Barrier buffers hold data where a global view is needed.

### 2. Sparse Index Generation Unit (SIGU)
1. Key blocks stream in and are held in a **Key Block Buffer in URAM**; score buffers sit in BRAM.
2. Instead of building the full B×S score tensor, block-level scores are **accumulated incrementally**. The paper reports this cuts intermediate storage from about 4 GB to about 4 KB.
3. **Vertical and slash accumulators** run in parallel with a **streaming top-k selector**.
4. The query-aware path uses a **LUT-based exponential approximation** instead of full floating-point softmax. *Why:* only ranking matters for selection, so an approximate exp is enough and much cheaper.

### 3. Sparse Attention Unit (SAU)
1. KV blocks are processed in **ascending block index** order (block-major schedule), so each KV block is fetched once and used by all query blocks that need it.
2. Each job carries a tag naming its destination (head, query block).
3. Partial outputs are merged by **keyed accumulation into banked memory**, which acts as a lightweight reorder buffer. *Why:* processing in KV order scrambles output order, so results must be routed by tag.

### 4. Liveness-driven KV cache
- A **block-use counter** stores the exact number of remaining uses of each KV block (known from the sparse index). When it reaches zero, the block is evicted.
- Two tiers, **Hot and Cold**, with tags in BRAM and data in URAM. The hot threshold T_hot is 50% of query blocks.
- The ablation uses a **16 MB** cache. *Why:* normal caches guess what to keep (e.g. least-recently-used); here the future is known exactly, so eviction is perfect.

### 5. Hybrid Matrix Processing Unit (MPU)
- **Six 32×32 DSP systolic arrays** plus **six 32×32 LUT-based bit-plane arrays**. INT8 multiply, INT32 accumulate.
- **Bit-plane maths:** an INT8 operand is split into bit planes; each partial product is an AND then a shift.
- **Nibble partitioning:** each 8-bit operand is split into high and low 4-bit halves, so an 8×8 product becomes four INT4×INT4 products: a·b = (aH·16 + aL)(bH·16 + bL) = aH·bH·256 + (aH·bL + aL·bH)·16 + aL·bL. Each INT4×INT4 product is built from small LUTs.
- Accumulation uses LUT adders on the FPGA's fast **carry chains**.
- *Why:* the paper reports that without the hybrid MPU about 85% of LUT resources would sit idle. LUT arrays add matrix throughput without more DSPs.
- The paper does not say which operand is bit-decomposed or how work is split between the two array types.

### 6. Platform
Xilinx Alveo U280, Vitis HLS and Vivado 2023.2, 175 MHz. Memory: 8 GB HBM (460 GB/s) and 32 GB DDR (38 GB/s). Resource use: LUT 838k (64.3%), FF 1,232k (47.3%), BRAM 2,250 (55.8%), URAM 912 (95%), DSP 6,459 (71.6%).

## Worked example
*Illustrative (my numbers), nibble-partitioned INT8 multiply as in the hybrid MPU.*
a = 100 = 0110 0100 → aH = 6, aL = 4. b = 57 = 0011 1001 → bH = 3, bL = 9.
1. Four INT4×INT4 products from small LUT multipliers: aH·bH = 18, aH·bL = 54, aL·bH = 12, aL·bL = 36.
2. Shift and add: 18·256 = 4608; (54 + 12)·16 = 1056; 36.
3. Sum = 4608 + 1056 + 36 = 5700 = 100 × 57. Correct.
4. In an output-stationary 32×32 array, this product is added into an INT32 accumulator; DSP arrays and LUT arrays each produce such products in parallel on different tiles.

## Results the paper reports
- **Models:** Llama-3.2-1B-Instruct, Qwen2.5-1B-Instruct, Llama-3.2-3B-Instruct; batch 1; contexts 4K to 128K.
- **Versus GPU (NVIDIA RTX A5000 running Flex-Prefill):** abstract reports an average TTFT speed-up of up to 2.5× and up to 4.5× energy efficiency (tokens per joule). The paper gives the TTFT range differently in different sections (1.2–2.5×, 1.5–2.5×), and the conclusion says "up to 2×" and "4×".
- **Cache ablation:** 2.5× TTFT improvement over a no-cache design, with a 65% hit rate.
- **Hybrid MPU ablation:** 1.8× over a DSP-only MPU (the rest of the sentence was cut in the text I read).
- **Accuracy (RULER average):** Llama-3.2-1B: BF16 61.68, INT8 33.44, FAST-Prefill 33.07. Llama-3.2-3B: BF16 77.74, INT8 63.45, FAST-Prefill 61.28.

## Limitations and open questions
- Accuracy matches the INT8 baseline but is far below BF16, especially for the 1B model (61.68 → 33.07). The paper frames this as "similar to INT8".
- URAM is at 95%, so the design is near the U280's limit.
- Only 1B and 3B models; prefill only (no decode).
- Headline speed-up numbers are inconsistent across sections.
- The paper lists N:M and block pruning as future work.

## What it means for BitSieve
- **Most direct FPGA precedent for "use LUT fabric, not just DSPs, for matrix work."** FAST-Prefill adds LUT bit-plane arrays beside DSP arrays; BitSieve goes further and makes the lanes entirely LUT-based, with DSPs only for scaling. Cite FAST-Prefill as evidence that DSP-only designs leave LUTs idle (the paper reports about 85%).
- **Different decomposition.** FAST-Prefill splits 8-bit operands into 4-bit nibbles and multiplies nibbles in LUTs. BitSieve splits *weights* into 2-bit chunks and avoids multiplying altogether by selecting from {0, x, 2x, 3x}. BitSieve's lane is cheaper per operation; FAST-Prefill's handles INT8×INT8.
- **Prefill vs decode.** FAST-Prefill is prefill-only (compute-bound); BitSieve targets batch-1 decode (memory-bound). Say this explicitly in the related-work table.
- **Idea to borrow:** exact-liveness eviction is elegant but only useful with sparse attention; not needed for BitSieve's dense online-softmax VU.
- **Related-work row:** yes.

## Diagram
```mermaid
flowchart LR
  HBM["HBM 460 GB/s<br/>weights, KV blocks"]
  FSM["Global FSM<br/>128-token chunks"]
  subgraph SIG["SIGU"]
    KB["Key block buffer<br/>URAM"]
    ACCS["Vertical and slash accumulators<br/>LUT exp approx"]
    TOPK["Streaming top-k"]
  end
  CACHE["Liveness KV cache<br/>hot and cold tiers"]
  SAU["Sparse attention unit<br/>block-major, keyed accumulate"]
  subgraph MPU["Hybrid MPU"]
    DSPA["6 DSP arrays<br/>32 x 32 INT8"]
    LUTA["6 LUT bit-plane arrays<br/>32 x 32, nibble products"]
  end
  SFU["SFU<br/>softmax, norm, SiLU"]
  HBM --> KB
  KB --> ACCS
  ACCS --> TOPK
  TOPK -->|"sparse index"| CACHE
  HBM --> CACHE
  CACHE --> SAU
  FSM -.-> MPU
  HBM --> DSPA
  HBM --> LUTA
  MPU -->|"Q K V and FFN"| SAU
  SAU --> SFU
```
