# BitSieve: Activation-Guided Near-Memory Bit-Plane Streaming for Bandwidth-Bound LLM Decoding

**Status:** concept proposal (Part A → B input) · 28 Nov 2026 · Khalid Ahmed Elzubair Ahmed (UTM)
**"BitSieve" is a working name.** All performance targets below are hypotheses until the Part B golden model validates them.

---

## 1. One-sentence claim

> A memory-side engine reads the live activation vector, fetches **only the bit-planes of each weight column that matter for this token**, coalesces those fine-grained fetches into long DRAM bursts, and consumes them with **multiplier-free plane-serial lanes**, so weights never enter on-chip SRAM. This cuts DRAM bytes and energy per token and raises useful bandwidth.

## 2. The gap (why this is new)

| Work | What it does | Where the logic sits | Who picks precision | Evidence | What it leaves open |
|---|---|---|---|---|---|
| **GRINQH** (arXiv 2606.23419, 2026) | Per-input-channel precision (0–8 b) from \|x_j\| vs thresholds; bit-planar weights, 2-bit segments, midpoint correction | **Software** (Triton GEMV in vLLM, GPU) | Activation magnitude, per token | RTX GPUs; ~1.28× over 4-bit MARLIN at 2 effective bits | **No hardware**; paper does not address DRAM fragmentation or small transfers |
| **TRACE** (arXiv 2509.03377) | Plane-aligned fetch + compression inside a CXL memory controller; plane-aware DRAM scheduler | **Memory-side hardware** (CXL Type-3 controller) | **Runtime, per expert/head/neuron**; controller never inspects values | Trace model + DRAMSim3 + ASAP7 synthesis | **No per-token, activation-driven plan**; no compute at memory side |
| Any-Precision LLM (ICML'24), MoBiQuant (2602.20191) | Bit-plane layout so lower precision reads fewer bytes | GPU kernels | Static, or per token / per layer | GPU | No per-channel activation guidance; no hardware |
| TEAL (ICLR'25), Deja Vu (ICML'23), LLM-in-a-flash (ACL'24) | Skip weight channels for small or predicted-zero activations | Software | Activation (binary skip) | GPU / CPU | Binary only (skip or full); no graded precision; no NMP hardware |
| MCBP (MICRO'25), BitMoD (HPCA'25), Stripes (MICRO'16) | Bit-serial / bit-slice accelerators | On-chip PEs | Static data type / bit-slice sparsity | ASIC simulation | Weights pass through on-chip SRAM; precision not driven by the current activation |
| Li et al. (DATE'25), Hummingbird (arXiv 2507.03308) | Max-bandwidth LLM decode on KV260 | FPGA | Fixed INT4 | Real FPGA | Already near the bandwidth limit (85–94 %), so the only way up is to **move fewer bytes** |

**BitSieve fills the empty cell:** an activation-driven plan made *in hardware at the memory side*, made DRAM-friendly by coalescing, and consumed in place by add-only lanes, with an FPGA prototype on DDR-class edge memory plus an ASIC to GDS.

## 3. Contributions

**C1. Activation Significance Encoder + Fetch Planner (memory-side, exact).**
As x streams in, each |x_j| is compared against per-layer thresholds τ1, τ2 → tier k_j ∈ {skip, 2 b, 4 b}. The plan is exact because x is known before W·x, so there is no predictor and no retraining. The planner emits one request per non-skipped column. Optional: a **bandwidth-budget monitor** nudges τ per token, giving a QoS knob for energy and bandwidth.

**C2. DRAM-Aware Plane Coalescer (DAPC).**
Prefix-contiguous layout (column → S0 → S1) plus a **gap-fill rule**: if the hole to the next needed chunk is ≤ Θ chunks, read through it and drop it in the router. Fewer, longer bursts mean fewer row activations and higher bus efficiency. Θ is a programmable trade-off. This addresses the fragmentation problem that software methods leave open.

**C3. Multiplier-free Plane-Serial Accumulation Lanes (at the memory side).**
A shared broadcast generator makes {0, x, 2x, 3x}≪shift once per column. Each lane does a **4:1 mux + add** per 2-bit digit. Weights go DRAM → router → lanes and are **never written to SRAM** (buffer bypass).

**C4. Row-Invariant Correction Folding.**
The midpoint φ and zero-point z do not depend on the output row, so per-weight correction collapses to **one scalar C_g per group**, computed with shift-adds in the planner. The fold then does **one multiply per row per group** (y_i += s_{i,g}·s_x·(acc_i + C_g)) instead of one per weight.

*(Optional C5: memory-side Logit Top-k for the LM head, returning only the k best (value, index) pairs.)*

### How each goal is met

| Goal | Mechanism |
|---|---|
| **More useful bandwidth** | Fewer bits per weight cross the bus (b_eff(x) ≤ 4); coalescing keeps burst efficiency high; telemetry measures the **Useful-Bandwidth Ratio** |
| **Less energy** | Fewer DRAM bytes and activations; zero SRAM traffic for weights; add-only lanes; one multiply per group; clock-gated idle lanes; only y returns to the compute side |

### Metrics to define in the thesis
- **b_eff** = average bits fetched per weight per token
- **UBR** (Useful-Bandwidth Ratio) = bytes consumed by lanes ÷ bytes transferred over the DRAM bus
- **EWB** (Effective Weight Bandwidth) = INT4-equivalent weights delivered per second (can exceed raw bandwidth)
- tok/s, energy/token (measured board power + ASIC PrimeTime + DRAM energy model), perplexity, area/power

## 4. Figures (draw.io, editable)

| File | Caption |
|---|---|
| Fig1_System_Architecture | BitSieve SoC: RISC-V compute domain, memory-side NMP engine, DRAM path |
| Fig2_Data_Movement_Comparison | Conventional dequantize-then-MAC path vs BitSieve path, with per-weight cost table |
| Fig3_BitPlane_Layout_and_Fetch_Plan | 4-bit → 2 segments; DRAM layout hierarchy; worked example (2.0 b/weight, 1.68× fewer bytes, UBR 84 %, 5 vs 8 bursts) |
| Fig4_NMP_Engine_Microarchitecture | Engine block diagram: plan path, coalescer, router, lanes, fold, output |
| Fig5_ASE_and_Fetch_Planner | Comparator/encoder pipeline, tier map, compaction, shift-add correction, budget monitor |
| Fig6_Coalescer_and_Stream_Router | Address gen, gap evaluator, burst builder, tag FIFO, keep/drop, demux, telemetry |
| Fig7_PlaneSerial_Lane_and_Fold | Broadcast operand gen, one lane (mux + add + acc bank), group fold, equations |

## 5. Evaluation plan (sketch for Part B)

**Baselines (same SoC, board, clock, models):**
B0 pure RISC-V · B1 dense INT8 stream + MAC · B2 dense INT4 (AWQ-format) + dequant-MAC · B3 TEAL-style binary skip in hardware · B4 GRINQH-style graded fetch **without** coalescing (ablation) · **BitSieve**.

**Sweeps:** thresholds (b_eff vs perplexity), gap-fill Θ, lanes L, chunk size T, budget monitor on/off.
**Models (A7-Lite):** SmolLM2-135M/360M, Gemma-3-270M, Qwen2.5-0.5B, Qwen3-0.6B. **Projection:** 1B–8B with the validated performance model.

## 6. Risks / what to check first
1. **Accuracy on small models.** GRINQH reports results down to 0.6B, but per-model thresholds must be calibrated. Validate in the golden model before any RTL.
2. **Gain over INT4 depends on b_eff.** The target is ≈ 2–3 bits at < ~0.5 ppl loss. If tiers land near 4 bits, the gain shrinks.
3. **DDR3 ×16 granularity on the A7-Lite.** Chunk = T/4 B (256 B at T = 1024) = 16 beats at 128 b. Check MIG efficiency with short bursts early (Week-6 bandwidth test).
4. **Accumulator read-modify-write ports** for L = 64 lanes. Use banked LUTRAM, one bank per lane.
5. **Scope:** attention/KV cache stays on the compute side. Query-guided KV bit-planes are future work.

---

## 7. Literature (40 sources, grouped)

### A. Memory wall, energy, PIM/NMP foundations
1. Gholami et al., "AI and Memory Wall," *IEEE Micro*, 2024. https://arxiv.org/abs/2403.14123: compute scaled 3.0×/2 yr vs DRAM bandwidth 1.6×/2 yr.
2. Horowitz, "Computing's Energy Problem (and what we can do about it)," *ISSCC*, 2014. https://doi.org/10.1109/ISSCC.2014.6757323: data movement energy ≫ compute.
3. Mutlu et al., "A Modern Primer on Processing in Memory," arXiv 2012.03112. https://arxiv.org/abs/2012.03112
4. "The Landscape of Compute-near-memory and Compute-in-memory: A Research and Commercial Overview," arXiv 2401.14428. https://arxiv.org/pdf/2401.14428
5. Gómez-Luna et al., "Benchmarking a New Paradigm: Experimental Analysis and Characterization of a Real PIM System" (UPMEM, PrIM), *IEEE Access*, 2022. https://arxiv.org/abs/2105.03814
6. Ke et al., "RecNMP: Accelerating Personalized Recommendation with Near-Memory Processing," *ISCA*, 2020. https://arxiv.org/abs/1912.12953: DIMM-based NMP on commodity DDR4.

### B. Industry PIM
7. Lee et al., "Hardware Architecture and Software Stack for PIM Based on Commercial DRAM Technology" (Samsung HBM-PIM), *ISCA*, 2021. https://doi.org/10.1109/ISCA52012.2021.00013
8. He et al., "Newton: A DRAM-maker's Accelerator-in-Memory (AiM) Architecture for Machine Learning," *MICRO*, 2020. https://microarch.org/micro53/papers/738300a372.pdf
9. SK hynix GDDR6-AiM (ISSCC 2022 announcement). https://www.tomshardware.com/news/sk-hynix-next-generation-ai-accelerator

### C. PIM / NMP for LLM inference
10. Park et al., "AttAcc! Unleashing the Power of PIM for Batched Transformer-based Generative Model Inference," *ASPLOS*, 2024. https://doi.org/10.1145/3620665.3640422
11. Heo et al., "NeuPIMs: NPU-PIM Heterogeneous Acceleration for Batched LLM Inferencing," *ASPLOS*, 2024. https://arxiv.org/abs/2403.00579
12. Seo et al., "IANUS: Integrated Accelerator based on NPU-PIM Unified Memory System," *ASPLOS*, 2024. https://arxiv.org/abs/2410.15008
13. Yun et al., "Duplex: A Device for LLMs with MoE, GQA, and Continuous Batching," *MICRO*, 2024. https://arxiv.org/abs/2409.01141
14. Gu, Khadem et al., "PIM Is All You Need: A CXL-Enabled GPU-Free System for LLM Inference" (CENT), *ASPLOS*, 2025. https://arxiv.org/abs/2502.07578
15. Kim et al., "Pimba: A PIM Acceleration for Post-Transformer LLM Serving," *MICRO*, 2025. https://arxiv.org/abs/2507.10178
16. Li et al., "H²-LLM: Hardware-Dataflow Co-Exploration for Heterogeneous Hybrid-Bonding-based Low-Batch LLM Inference," *ISCA*, 2025. https://chenzhangsjtu.github.io//files/2025-H2_LLM_ISCA25.pdf: edge, low batch.
17. Fu et al., "H2EAL: Hybrid-Bonding Architecture with Hybrid Sparse Attention for Long-Context LLM Inference," arXiv 2508.16653. https://arxiv.org/abs/2508.16653
18. Yu et al., "Cambricon-LLM: A Chiplet-Based Hybrid Architecture for On-Device Inference of 70B LLM," *MICRO*, 2024. https://arxiv.org/abs/2409.15654
19. Jung, Min, Kim, "NOVA: Technology-Architecture Co-Design of NMP for Attention-SSM-MoE Hybrid LLM Inference," *MICRO*, 2026. arXiv 2608.22613
20. "MVDRAM: Enabling GeMV Execution in Unmodified DRAM for Low-Bit LLM Acceleration," arXiv 2503.23817. https://arxiv.org/pdf/2503.23817
21. "SLIM: A Heterogeneous Accelerator for Edge Inference of Sparse LLM via Adaptive Thresholding," arXiv 2507.09201. https://arxiv.org/pdf/2507.09201: fetches only activated neurons.
22. Xie et al., "TRACE: Unlocking Effective CXL Bandwidth via Lossless Compression and Precision Scaling," arXiv 2509.03377. https://arxiv.org/abs/2509.03377: **closest hardware work**.

### D. Bit-planes, precision, compression (bandwidth side)
23. Park et al., "Any-Precision LLM: Low-Cost Deployment of Multiple, Different-Sized LLMs," *ICML*, 2024. https://arxiv.org/abs/2402.10517
24. Oberländer et al., "GRINQH: Graded Input-based Quantization Hierarchy for Efficient LLM Generation," arXiv 2606.23419. https://arxiv.org/abs/2606.23419: **closest algorithm**.
25. "StrataFlux: Memory-Hierarchy-Native Low-Bit LLM Inference," arXiv 2611.08363. https://arxiv.org/pdf/2611.08363: activation-guided precision refinement from host RAM/SSD.
26. "MoBiQuant: Mixture-of-Bits Quantization for Token-Adaptive Any-Precision LLM," arXiv 2602.20191. https://arxiv.org/pdf/2602.20191
27. Cheng et al., "Ecco: Improving Memory Bandwidth and Capacity for LLMs via Entropy-aware Cache Compression," *ISCA*, 2025. https://arxiv.org/abs/2505.06901: hardware decompressor near L2.
28. Lin et al., "AWQ: Activation-aware Weight Quantization," *MLSys*, 2024 (best paper). https://arxiv.org/abs/2306.00978

### E. Bit-serial / bit-slice accelerators (compute side)
29. Judd et al., "Stripes: Bit-Serial Deep Neural Network Computing," *MICRO*, 2016. https://people.ece.ubc.ca/aamodt/papers/stripes-final.pdf
30. Chen et al., "BitMoD: Bit-serial Mixture-of-Datatype LLM Acceleration," *HPCA*, 2025. https://arxiv.org/abs/2411.11745
31. Wang et al., "MCBP: A Memory-Compute Efficient LLM Inference Accelerator Leveraging Bit-Slice-enabled Sparsity and Repetitiveness," *MICRO*, 2025. https://arxiv.org/abs/2509.10372

### F. Activation sparsity (which weights to skip)
32. Liu et al., "TEAL: Training-Free Activation Sparsity in LLMs," *ICLR*, 2025. https://arxiv.org/abs/2408.14690
33. Liu et al., "Deja Vu: Contextual Sparsity for Efficient LLMs at Inference Time," *ICML*, 2023. https://arxiv.org/abs/2310.17157
34. Alizadeh et al., "LLM in a Flash: Efficient LLM Inference with Limited Memory," *ACL*, 2024. https://arxiv.org/abs/2312.11514: row-column bundling (similar to our coalescing, but for flash).
35. "Practical Activation Sparsity for Quantized LLMs on Personal Devices," arXiv 2511.04477. https://arxiv.org/pdf/2511.04477

### G. FPGA / edge LLM accelerators (implementation baselines)
36. Zeng et al., "FlightLLM: Efficient LLM Inference with a Complete Mapping Flow on FPGAs," *FPGA*, 2024. https://arxiv.org/abs/2401.03868
37. Xu et al., "LlamaF: An Efficient Llama2 Architecture Accelerator on Embedded FPGAs," arXiv 2409.11424. https://arxiv.org/abs/2409.11424
38. Li et al., "Pushing up to the Limit of Memory Bandwidth and Capacity Utilization for Efficient LLM Decoding on Embedded FPGA," *DATE*, 2025. https://arxiv.org/abs/2502.10659: KV260, LLaMA2-7B, ~5 tok/s at 85 % bandwidth.
39. "Hummingbird: A Smaller and Faster LLM Accelerator on Embedded FPGA," arXiv 2507.03308. https://arxiv.org/abs/2507.03308: LLaMA3-8B 4.8 tok/s on KV260, 93–94 % bandwidth utilization.
40. "TENET: An Efficient Sparsity-Aware LUT-Centric Architecture for Ternary LLM Inference on Edge," arXiv 2509.13765 (FPGA + ASIC). https://arxiv.org/abs/2509.13765 · see also SPARTA (ResearchGate): https://www.researchgate.net/publication/416920537

*Verify each entry's final venue and author list before citing in the thesis; several 2025–2026 entries are arXiv preprints.*
