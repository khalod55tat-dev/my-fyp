# Stream-K: Work-centric Parallel Decomposition for Dense Matrix-Matrix Multiplication on the GPU
**Authors / venue / year:** Muhammad Osama, Duane Merrill, Cris Cecka, Michael Garland, John D. Owens (NVIDIA and UC Davis) · PPoPP 2023 (ACM SIGPLAN Symposium on Principles and Practice of Parallel Programming; DOI 10.1145/3572848.3577479) · 2023 · **Link:** https://ar5iv.labs.arxiv.org/html/2301.03598 · **Read from:** full text

## The problem
A GPU computes a matrix multiply C = A·B (m × k times k × n) by cutting C into output *tiles* (for example 128 × 128). The standard "data-parallel" scheme gives one tile to each CTA (cooperative thread array, i.e. a thread block). The GPU has p streaming multiprocessors (SMs), so tiles run in "waves" of p at a time.

If the number of tiles t is not a multiple of p, the last wave is only partly full and some SMs sit idle. The paper calls this **quantization inefficiency**. Its example: a 384 × 384 × 128 multiply on a hypothetical 4-SM GPU, with 128 × 128 tiles, has 9 tiles. That is two full waves (8 tiles) plus a third wave with 1 tile, so three waves' time for 9/12 of the work — utilisation is capped at **75%**. The paper reports that halving the tile raises the ceiling to 90% (for instance, 18 half-size tiles on 4 SMs take 5 waves, and 18/20 = 90%), but smaller tiles reuse less data and can hurt cache efficiency. And the problem gets worse as GPUs get wider (more SMs) and tiles get bigger.

The usual fix, **fixed-split / split-K**, cuts the k dimension of every tile into s pieces handled by different CTAs, then adds the partial results ("fixup"). The paper argues its gains are rarely perfect and its communication overhead grows with problem size and s. Libraries like cuBLAS therefore ship many kernels with different tile shapes and pick one with heuristics.

## Background you need
- **Tile and MAC loop.** To compute one output tile, a CTA loops over k in steps of BLK_K. Each step loads a BLK_M × BLK_K slice of A and a BLK_K × BLK_N slice of B and does BLK_M × BLK_N × BLK_K multiply-accumulates (MACs). One step = one **MAC-loop iteration**. A tile is ⌈k / BLK_K⌉ iterations.
- **Waves.** If each SM runs one CTA at a time, t tiles take ⌈t / p⌉ waves. Efficiency = t / (p · ⌈t / p⌉).
- **Partial sums and fixup.** If two CTAs each compute half of a tile's k range, each holds a partial C tile. One must write it to global memory ("workspace"), and the other must read and add it. They must synchronise so the reader waits until the writer is done (a flag in memory).
- **Persistent kernel.** Launch exactly as many CTAs as SMs (or a small multiple), and let each CTA loop over its assigned work, instead of launching one CTA per tile.

## Key idea in one paragraph
Stop dividing the *output* among the processors; divide the *work*. Count the total number of MAC-loop iterations in the whole multiply (tiles × iterations per tile), lay them out in one long line (tile by tile, k innermost), and give each of g persistent CTAs an equal contiguous stretch of that line (equal to within one iteration). A CTA's stretch may start in the middle of one tile and end in the middle of another. Where a tile is split between CTAs, the CTAs exchange partial sums through a small global workspace with flags. Because every CTA has the same amount of work, there is no idle tail, whatever the problem shape, and one tile configuration works well everywhere. The workspace and synchronisation cost depends on g (the number of CTAs), not on the problem size.

## How it works — architecture and microarchitecture

### 1. Linearise the iteration space
1. Tiles: t = ⌈m / BLK_M⌉ × ⌈n / BLK_N⌉.
2. Iterations per tile: I_t = ⌈k / BLK_K⌉.
3. Total iterations: T = t × I_t, ordered m → n → k (k innermost, so one tile's iterations are consecutive).

### 2. Assign equal stretches
4. Launch a fixed grid of g CTAs (ideally one per SM).
5. CTA c gets iterations [c·T/g, (c+1)·T/g), rounded so every CTA gets ⌊T/g⌋ or ⌈T/g⌉.

### 3. Run the MAC loop (per CTA)
6. Walk through its stretch. For each tile it touches, run the MAC loop only over the k-iterations it owns, accumulating into registers.
7. At the end of each tile segment:
   - If the CTA covered the *whole* tile, write C directly.
   - If it covered part of a tile but **not** that tile's k = 0 iteration: write its partial tile to the workspace (StorePartials) and set a flag (Signal).
   - If it owns the tile's k = 0 iteration: wait for the flags of the other contributors (Wait), read and add their partials, then write the final C tile.

### 4. Special cases
- If g equals the number of tiles, Stream-K reduces to data-parallel.
- If g is an even multiple of the tile count, it reduces to fixed-split.

### 5. Hybrid schedules (what the evaluated kernel uses)
Basic Stream-K can cause "tile-processing skew": CTAs start at different k offsets, so they do not share A/B data in cache as neatly. The paper therefore mixes:
- **Data-parallel + one-tile Stream-K:** run w = ⌊t / p⌋ full waves data-parallel; balance only the leftover tiles with Stream-K. Weak at hiding sync when 3+ CTAs share a tile.
- **Two-tile Stream-K + data-parallel (used in the evaluation):** run one fewer full data-parallel wave; give each Stream-K CTA between one and two tiles' worth of iterations. Each accumulating CTA receives partials from at most one other CTA, and there is more time to hide the wait.

### 6. Choosing g: the analytical model (Appendix A.1)
The paper models one CTA's time as

    time_CTA(g) = a + b·[FixupPeers(g) > 1] + c·ItersPerCta(g) + d·(FixupPeers(g) − 1)

    ItersPerCta(g) = ⌈ (⌈m/BLK_M⌉ · ⌈n/BLK_N⌉ · ⌈k/BLK_K⌉) / g ⌉
    FixupPeers(g)  = ⌈ ⌈k/BLK_K⌉ / ItersPerCta(g) ⌉

where a = fixed per-CTA cost (launch, first cache misses, final write), b = cost of writing partials, c = cost per MAC iteration, d = cost per peer of reading and adding partials. The constants are measured once per GPU, data type and tile size by microbenchmarks. g is chosen to minimise time. The paper's A100 examples (108 SMs, 128 × 128 × 32 tiles): 256 × 3584 × 8192 → g = 108; 1024 × 1024 × 1024 → g = 64; 128 × 128 × 16384 → g = 8.

### 7. Tile sizes
The paper picks the smallest CTA tile that reaches 99% of peak on very large multiplies: 64 × 16 for FP64 and 128 × 32 for FP16→FP32 on A100. One tile configuration per precision is used for all shapes.

## Worked example
*From the paper:* 9 tiles of 128 × 128 on 4 SMs. The paper reports that with Stream-K each of the g = 4 CTAs does a 128 × 128 × 288 volume (72 MAC iterations), giving 100% quantization efficiency; a 32-way fixed split would also reach 100% but with 8× more fixup overhead.

*Illustrative (mine, smaller numbers):* 9 tiles, each 4 MAC iterations → T = 36 iterations, g = 4 → 9 iterations per CTA. Number iterations 0–35; tile j owns iterations 4j to 4j+3.

| CTA | Iterations | Work |
|---|---|---|
| 0 | 0–8 | tile 0 (all), tile 1 (all), tile 2 k-step 0 |
| 1 | 9–17 | tile 2 k-steps 1–3, tile 3 (all), tile 4 k-steps 0–1 |
| 2 | 18–26 | tile 4 k-steps 2–3, tile 5 (all), tile 6 k-steps 0–2 |
| 3 | 27–35 | tile 6 k-step 3, tile 7 (all), tile 8 (all) |

Fixups: tile 2 is owned by CTA 0 (has k = 0) and waits for CTA 1's partial; tile 4 owned by CTA 1, partial from CTA 2; tile 6 owned by CTA 2, partial from CTA 3. Every CTA does 9 iterations → no idle SM (versus 75% for data-parallel). Cost: 3 partial tiles written and read.

## Results the paper reports
Setup: NVIDIA A100 (108 SMs), locked at 400 W and 1005 MHz SM clock ("∼71% of their dynamic peak"); peak 13.9 TFLOP/s FP64 and 222.3 TFLOP/s FP16→FP32 under these settings. 32,824 GEMM shapes with m, n, k log-sampled from 128 to 8192. Baselines: CUTLASS data-parallel, cuBLAS (CUDA 11.6), and a CUTLASS "oracle" that picks the best data-parallel tile size per problem.
- **FP64:** vs. CUTLASS 128×128×32 average 1.23× (max 5.63×, min 0.77×); vs. cuBLAS average 1.06× (max 2.55×, min 0.68×); vs. cuBLAS on compute-bound shapes average 1.03× (min 0.99×); vs. oracle average 1.05×.
- **FP16→FP32:** vs. CUTLASS average 1.63× (max 14.7×, min 0.80×); vs. cuBLAS average 1.13× (max 6.74×, min 0.64×); compute-bound average 1.15× (min 0.98×); vs. oracle average 1.12× (max 4.63×).
- The paper reports "virtually no instances of slowdown for compute-bound problems" versus cuBLAS, and that cuBLAS's kernel ensemble is about 20× more executable code than Stream-K's single kernel per precision.
- Stream-K is open-sourced in CUTLASS 2.11.

## Limitations and open questions
- Small, memory-bound shapes do not beat cuBLAS reliably and results are "noisy"; the paper notes Stream-K adds memory traffic (partials) to computations that are already memory-bound.
- More splitting means more seams and fixup work, so strong scaling has diminishing returns.
- The cost-model constants are per-GPU and per-tile-size and must be measured.
- Future work listed: separate modelling of the memory-bound regime, a two-kernel ensemble with a smaller tile, cache-aware tile orders such as Morton order.

## What it means for BitSieve
- **End-of-matrix load imbalance.** BitSieve's 4 slices take work units dynamically and suffer some imbalance at the end of each matrix. That is the same "partial last wave" problem: if a matrix has, say, 9 equal work units for 4 slices, the last round has one busy slice and three idle ones (75% utilisation in that matrix).
- **Stream-K fix for BitSieve.** Batch-1 decoding is a matrix-*vector* product, so "k-splitting" means splitting the reduction (column) dimension of a group of rows. Stream-K's recipe would be: count total work in fine units (e.g. column chunks), give each slice an equal contiguous share that may cut through a work unit, and have the slice that finishes a split unit add the other slice's partial sum. For matrix-vector, a "partial tile" is just a short vector of partial dot products, so the fixup is cheap (a few accumulators), much cheaper than on a GPU.
- **Hybrid is the practical choice.** The paper's "data-parallel waves + Stream-K only for the tail" maps neatly: keep BitSieve's dynamic dispatch for most units, and only split the last ⌈units mod 4⌉ units across slices.
- **Cost model.** The a/b/c/d model is a good template for Khalid's own analysis: per-unit fixed cost (DMA set-up), per-iteration cost (column streaming), and per-peer fixup cost decide whether splitting the tail is worth it.
- **Cross-matrix overlap** is the alternative: let idle slices start the next matrix. Stream-K argues for equalising within a kernel when there is a dependency barrier between matrices (as between transformer layers).

## Diagram
```mermaid
flowchart TB
  G["GEMM m x n x k"] --> T["cut into tiles<br/>BLK_M x BLK_N"]
  T --> I["linearise MAC iterations<br/>tile by tile, k innermost"]
  I --> S["split total T into g<br/>equal contiguous ranges"]
  S --> C0["CTA 0 range"]
  S --> C1["CTA 1 range"]
  S --> C2["CTA g-1 range"]
  C1 -->|"partial tile and flag"| WS["global workspace<br/>partials plus flags"]
  C2 -->|"partial tile and flag"| WS
  WS -->|"wait then add"| C0
  C0 --> OUT["final C tiles"]
  C1 --> OUT
  C2 --> OUT
```
