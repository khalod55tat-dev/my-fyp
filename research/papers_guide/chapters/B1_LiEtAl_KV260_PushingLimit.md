# Pushing up to the Limit of Memory Bandwidth and Capacity Utilization for Efficient LLM Decoding on Embedded FPGA
**Authors / venue / year:** Jindong Li, Tenglong Li, Guobin Shen, Dongcheng Zhao, Qian Zhang, Yi Zeng (Institute of Automation, Chinese Academy of Sciences). arXiv:2502.10659, 15 Feb 2025. The follow-up paper (Hummingbird) cites it as DATE 2025. · **Link:** https://arxiv.org/html/2502.10659v1 · **Read from:** full text (arXiv HTML)

## The problem
A large language model (LLM) generates text one token at a time. This phase is called **decoding**. With batch size 1 (one user), each new token needs one matrix-vector product per weight matrix. Every weight is read from DRAM once and used for only one multiply-add. Arithmetic is cheap, but moving the bytes is slow. Decode is therefore **memory-bound**: the token rate is roughly the memory bandwidth divided by the model size in bytes.

The paper notes that edge devices have about 4 GB of memory and under 20 GB/s of bandwidth. A 4-bit LLaMA2-7B needs about 3.5 GB for its weights. That leaves two hard limits. **Capacity**: will the model even fit next to the operating system and the KV cache? **Bandwidth**: how close can the accelerator get to the DRAM's peak rate? Earlier embedded-FPGA LLM designs used only a small fraction of peak bandwidth. The paper reports 15.2% for SECDA-LLM and 7.7% for LlamaF, and those designs ran small models (TinyLLaMA 1.1B). The authors claim to be the first to run a 7B model on a standalone embedded FPGA.

## Background you need
- **Memory-bound decode and "bandwidth utilisation".** The paper defines utilisation as measured tokens/s divided by the number of complete model-weight transfers possible in one second at peak bandwidth. 100% would mean every DRAM cycle carries useful weight bytes.
- **KV260 / Zynq UltraScale+ MPSoC.** One chip holds a **PS** (Processing System: Arm CPUs plus the DDR4 controller) and a **PL** (Programmable Logic: the FPGA fabric). The 4 GB DDR4 hangs off the PS. The paper reports a 64-bit DDR4 interface at 2400 Mbps, which gives **19.2 GB/s**. The PL reaches DDR through **AXI** (Advanced eXtensible Interface) slave ports on the PS. The paper says these ports are at most 128 bits wide.
- **AXI bursts.** An AXI read carries many beats per address. Long sequential bursts keep the DDR controller efficient. Scattered small reads waste cycles on row/bank switches.
- **Weight quantisation (AWQ, W4A16).** AWQ (Activation-aware Weight Quantization) stores weights as 4-bit integers. Each **group** of 128 consecutive weights shares one scale and one zero point, so w ≈ scale × (q − zero). "W4A16" means 4-bit weights and 16-bit (FP16) activations.
- **KV cache.** In attention, every past token's Key and Value vectors are kept so they need not be recomputed. Each step reads the whole cache, so its size grows with context length.
- **RMSNorm, RoPE, SiLU, softmax.** These are the non-linear and normalisation operations in LLaMA. RoPE (Rotary Position Embedding) rotates pairs of Q/K elements by position-dependent angles. Softmax needs a max, an exp and a sum, so it takes several passes over the data.
- **Bare metal.** The program runs with no operating system. This frees the memory Linux would use.

## Key idea in one paragraph
Use every byte of capacity and every cycle of bandwidth. On capacity, drop Linux, run bare-metal C, and split the 4 GB address space carefully so 4-bit LLaMA2-7B, its embedding table and an 8-bit KV cache all fit. The paper reports 93.3% of capacity in use. On bandwidth, run four 128-bit AXI ports in lock-step as one 512-bit stream. Interleave weights, scales and zero points in DRAM so the whole model is read as long sequential bursts. Build a 128-multiplier vector unit that consumes one full 512-bit word every cycle, so compute never stalls the memory. Hide all the small non-linear operations (RoPE, softmax, norm, quantisation) inside the time the dense dot products take. The paper reports 4.9 tok/s at about 85% bandwidth utilisation.

## How it works — architecture and microarchitecture

### 1. SoC partition (PS vs PL)
- **PS (Arm):** tokenises the input text. It sends the **token index** to the PL's memory command generator over **AXI-Lite**, a simple register interface. There is no OS. The control program is bare-metal C.
- **PL (fabric, 300 MHz):** three blocks.
  - **MCU – Memory Control Unit.** Generates DDR read commands and assembles the 512-bit stream.
  - **VPU – Vector Processing Unit.** Does the dense dot products.
  - **SPU – Scalar Processing Unit.** Does RoPE, RMSNorm, softmax, SiLU and on-line KV quantisation.

The paper reports per-block resources. VPU: 34K LUT and 266 DSP. MCU: 30 BRAM and 7 URAM. SPU: 29K LUT and 24 DSP.

### 2. Getting 19.2 GB/s into the fabric
1. The memory command generator turns "read layer *l*, matrix *m*" into address commands. The paper says the commands are "split into four, one for each AXI port". Each port reads its own quarter of the data.
2. Each port returns 128 bits per cycle. The four streams are **synchronised and concatenated into one 512-bit stream**.
3. A **demultiplexer** sorts each 512-bit word by type: scales, zero points, quantised weights or token embeddings.

Why four ports at 300 MHz? My own arithmetic (not stated in the paper): 4 × 128 bit × 300 MHz = 512 bit × 300 MHz = 19.2 GB/s. That exactly matches the DDR4 peak. The fabric is therefore never the bottleneck, and only the DDR controller limits throughput.

The paper does not name the ports (HP0–3 vs HPC0–1) and does not give burst lengths.

### 3. Data layout in DRAM (the "compact weight arrangement")
- Scales, zero points and weights are **interleaved** in the order the VPU needs them. A whole matrix is then one long sequential read with no jumps to a separate scale table.
- The paper reports what fits in one 512-bit transaction: **64 four-bit weights**, **64 zero points**, or **16 scales**. One scale transaction covers 2048 weights (32 transactions).
- Why this matters: separate scale/zero arrays would force extra short bursts at other addresses. Short scattered bursts are exactly what lowers DDR efficiency.

### 4. Capacity plan (93.3%)
- The paper splits the address map into a low 2 GB region (0x00000000–0x7FF00000, with 1 MB reserved by the compiler) and a high 2 GB region (0x80000000–0xFFFFFFFF).
- The embedding table, weights and a KV reserve for **1024 tokens** of the first 16 layers go in the high region. Everything else goes in the low region.
- The paper notes that Linux could not fit alongside the model. That is why the design is bare-metal.

### 5. VPU (dense compute)
- A **dot engine with 128 multipliers**, an **adder tree**, a **scaling multiplier** and an **accumulator**. Arithmetic is FP16.
- Each 512-bit weight word is "dequantized to 128 sets of 16-bit floating points". Each 4-bit weight has its zero point subtracted, then the group scale is applied.
- Why 128 multipliers? They match the stream width, so one word in means one word consumed.
- The paper does not state cycles per word or exactly how the accumulator carries across quantisation groups.

### 6. SPU (non-linear operations)
- **RoPE:** a rotator, a sin/cos ROM of 4096 quarter-wave points (a quarter of a sine wave is enough by symmetry), and an address generator.
- **RMSNorm:** two passes. Pass one computes the sum of squares, pass two scales.
- **Softmax:** three passes for numerical stability (max, then exp-and-sum, then normalise).
- **SiLU:** a pipeline.
- **Online quantisation:** two passes, used to compress new K/V vectors to 8 bits as they are produced.

### 7. KV cache handling
- The KV cache is stored as **8-bit linear** values (the paper calls this KV8). It is quantised on-chip as K and V are generated, and dequantised on fetch.
- Each token's KV scale/zero is packed into **32 bits**: a 16-bit scale, an 8-bit zero point and 8 bits of padding.
- These packs collect in a FIFO covering **16 tokens**. They are written back to DDR at the 16th token, so the write fills a whole 512-bit word instead of being many tiny writes.

### 8. Dataflow for one decode token
The paper does not list a complete ordered sequence. This list is assembled from what it describes.
1. The PS sends the token index. The MCU fetches that row of the embedding table, which the demux routes on-chip.
2. **Per layer, attention:** a **head-wise fused pipeline**. For each head:
   1. Compute the Q projection, then the K projection. Q and K elements are produced as the DOT runs.
   2. Apply RoPE on the fly.
   3. Dot the rotated query with the stored (dequantised) K cache, and compute the current Q·K.
   4. Compute the V projection. Quantise new K/V concurrently and write them to DDR.
   5. Finish softmax, then take the weighted sum over V.
3. Concatenate all heads and run the output projection. The **residual add** and the **sum of squares for the next RMSNorm** are computed during that projection, so they cost no extra pass.
4. **MLP:** gate and up projections, SiLU, then the down projection.
5. **Hidden states never leave the chip.** They circulate through a DOT operand FIFO with two in/out state machines.

The paper does not describe the LM head or sampling.

Why "head-wise fused"? Earlier designs such as DFX finished all of Q, then all of K, and so on. Fusing per head lets the small sequential operations (RoPE, softmax) for head *h* overlap with the weight streaming for other work. The paper says the miscellaneous operations are "hidden in the dense computation" with "no cycle penalties".

## Worked example
*Illustrative (my numbers, using the paper's format and bandwidth).* Take one 4096 × 4096 projection matrix in LLaMA2-7B.
- Weights: 4096 × 4096 × 4 bit = 8,388,608 bytes (8 MiB).
- Group metadata: there are 16.8 M / 128 = 131,072 groups. Each has a 16-bit scale and a 4-bit zero, or 20 bits. That adds about 327,680 bytes, roughly 3.9% overhead.
- Total is about 8.72 MB. At the paper's peak 19.2 GB/s that is 0.454 ms. At the reported 84.5% utilisation (about 16.2 GB/s) it is about 0.54 ms.
- A LLaMA layer has four such attention matrices, plus three MLP matrices of 4096 × 11008 (the standard LLaMA2-7B shape), across 32 layers. Summing gives about 3.3 GB per token. That matches the paper's theoretical 5.8 tok/s at 19.2 GB/s (19.2 / 5.8 ≈ 3.3 GB). The measured 4.9 tok/s is 84.5% of that.
- Lesson: every percentage point of utilisation is worth about 0.06 tok/s here. Gains come from the memory system, not from adding multipliers.

## Results the paper reports
- **Board:** AMD/Xilinx Kria KV260, 4 GB DDR4, 19.2 GB/s, PL at 300 MHz.
- **Model / precision:** LLaMA2-7B, W4A16 (AWQ, group 128), 8-bit KV cache, context capped at 1024 tokens.
- **Speed:** about 5 tok/s in the abstract. Table: 4.9 tok/s measured vs 5.8 tok/s theoretical.
- **Bandwidth utilisation:** 84.5% (about 85% in the abstract).
- **Capacity utilisation:** 93.3%.
- **Resources:** LUT 78K (67%), FF 105K (45%), CARRY 3.8K (26%), DSP 291 (24%), URAM 10 (16%), BRAM 36.5 (25%).
- **Power:** 6.57 W (a Vivado estimate, not a measurement).
- **Baselines (as the paper reports them):** SECDA-LLM on PYNQ (TinyLLaMA 1.1B) 0.58 tok/s at 15.2%. LlamaF on ZCU102 (TinyLLaMA) 1.5 tok/s at 7.7%. Raspberry Pi 4B with llama.cpp 0.11 tok/s at 2.8%. Jetson Orin Nano with NanoLLM 16.4 tok/s at 79.2%. Jetson AGX Orin up to 47.1 tok/s at 75.4%. Cloud FPGAs (DFX on U280 at 13.7%, FlightLLM on U280 at 65.9%, EdgeLLM at 73.8%) are listed with the caveat that comparisons are "hard".

## Limitations and open questions
- **Decode only, batch 1.** Prefill is explicitly sacrificed and no prefill numbers are given. Time-to-first-token on long prompts is therefore unknown.
- One model (LLaMA2-7B) and a 1024-token context. The KV reserve is a fixed slab.
- No OS. That is hard to integrate into a real product, with no file system or networking.
- Power is a tool estimate.
- **The design reads every weight at full 4-bit precision every token.** It runs at about 85% of a fixed ceiling, so the only remaining headroom is about 15%. The theoretical ceiling (5.8 tok/s) cannot be beaten without reading fewer bytes.
- Missing details: AXI burst length, exact port names, VPU cycles per word, instruction/command encoding, LM head and sampling.

## What it means for BitSieve
- **This is the most direct baseline.** It uses the same board (KV260), the same 4 × 128-bit AXI ports into the PS DDR4, a 300 MHz fabric and batch-1 decode. BitSieve should report the same metrics in the same way: tok/s, **bandwidth utilisation as defined here** (tok/s ÷ weight-transfers/s), LUT/DSP/BRAM/URAM, and power, stating whether it is measured or estimated.
- **Clock and port matching.** 4 × 128 bit × 300 MHz = 19.2 GB/s (my arithmetic) gives the fabric exactly the DDR peak. BitSieve's 4 slices × 64 lanes can map one slice per AXI port, as long as each slice consumes 128 bits per cycle at the PL clock. If BitSieve runs slower than 300 MHz, the fabric side, not the DDR, becomes the limit.
- **The key argument.** Li et al. show that a dense W4 design is stuck below 5.8 tok/s on this board, whatever it does. BitSieve's per-column skip/4-bit/8-bit choice under an exact byte budget attacks the **numerator**: it reads fewer bytes per token. Compare at an equal byte budget, and also report "effective bits per weight".
- **Ideas worth borrowing:**
  - Interleave metadata (scales, zero points, or BitSieve's column masks and plane headers) with the weight stream so every read is one long sequential burst. Per-column skipping risks breaking bursts, so the budget layout should keep the kept columns contiguous.
  - Use a bare-metal or minimal-memory runtime if a 7B-class model is targeted.
  - Hide non-linear operations under weight streaming, and keep hidden states on-chip.
  - Batch the tiny KV-metadata writes into full-word writes.
- **Fairness caveat.** The model differs (LLaMA2-7B vs whatever BitSieve runs). Normalise by bandwidth utilisation, and quote accuracy (perplexity) alongside tok/s, because BitSieve trades accuracy for bytes.

## Diagram
```mermaid
flowchart LR
  subgraph PS["PS - Arm, bare metal"]
    TOK["Tokenizer<br/>bare-metal C"]
    DDR["DDR4 4 GB<br/>19.2 GB/s<br/>interleaved W4 + scales + zeros"]
  end
  subgraph PL["PL - 300 MHz"]
    CMD["Memory command<br/>generator - MCU"]
    CAT["Sync + concat<br/>4 x 128b to 512b"]
    DMX["Demux<br/>scales / zeros / weights / embeddings"]
    VPU["VPU<br/>128 FP16 multipliers<br/>adder tree + scale + acc"]
    SPU["SPU<br/>RoPE, RMSNorm, softmax,<br/>SiLU, KV quant"]
    FIFO["DOT operand FIFO<br/>hidden state stays on-chip"]
  end
  TOK -->|"AXI-Lite token index"| CMD
  CMD -->|"4 split command streams"| DDR
  DDR -->|"4 AXI ports x 128b"| CAT
  CAT --> DMX
  DMX -->|"weights + scales"| VPU
  VPU --> SPU
  SPU --> FIFO
  FIFO --> VPU
  SPU -->|"8-bit K/V + 16-token scale packs"| DDR
```
