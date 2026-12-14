# Hummingbird: A Smaller and Faster Large Language Model Accelerator on Embedded FPGA
**Authors / venue / year:** Jindong Li, Tenglong Li, Ruiqi Chen, Guobin Shen, Dongcheng Zhao, Qian Zhang, Yi Zeng. arXiv:2507.03308 (v1 4 Jul 2025). The arXiv comments field says "Accepted by ICCAD 2025". · **Link:** https://arxiv.org/html/2507.03308v2 (abstract page: https://web3.arxiv.org/abs/2507.03308) · **Read from:** full text (arXiv HTML). Some table cells were hard to parse, so verify exact table values against the PDF before quoting them in the thesis.

## The problem
This is the same group's follow-up to Li et al. (B1, "Pushing up to the Limit…"). B1 showed that a KV260 can run a 4-bit 7B model at about 85% of DRAM bandwidth, but it had three weaknesses:
1. It was **big**: 78K LUTs and 291 DSPs. That rules out cheaper, smaller FPGAs.
2. About 15% of the bandwidth was still lost.
3. Context was capped at 1K tokens because the 4 GB was full.

Hummingbird asks whether the same job can be done with far less logic and power, at even higher bandwidth utilisation, with a longer context and a slightly bigger model (LLaMA3-8B). The paper names the lost-bandwidth problem "1+1+1+1<4". Four AXI ports that each reach near-peak alone do not add up to four times the bandwidth when they share one DDR controller.

## Background you need
- **Memory-bound decode** (see B1). Token rate ≈ bandwidth ÷ bytes read per token.
- **DDR row/bank/column.** DRAM is organised in banks. Each bank has rows, and a row holds many columns. Reading another column in an already-open row is fast. Switching row (precharge plus activate) costs many cycles. When several requesters hit different rows of the same bank, the controller keeps switching rows and throughput drops.
- **AXI arbitration.** The PS DDR controller takes requests from several AXI ports and picks an order (arbitration). If the four ports send unrelated addresses, the interleaving the controller chooses can break sequential access.
- **BTT (bytes to transfer).** The size of one DMA/AXI transfer request.
- **DSP48E2.** The hard multiply-accumulate block in UltraScale+ FPGAs. It has a 27-bit pre-adder, a 27×18 multiplier, a 48-bit accumulator, and input registers (A1/A2, B1/B2). It also has cascade paths (PCIN/PCOUT) so adjacent DSPs can form an adder chain with no fabric logic. INMODE and the Z multiplexer choose what the DSP adds.
- **GEMV.** General Matrix-Vector multiply, the core operation of batch-1 decode.
- **GQA (Grouped-Query Attention).** Used in LLaMA3. Several query heads share one K/V head, which cuts KV cache size.
- **GPTQ.** A post-training method that quantises weights to 4 bits. The paper uses symmetric GPTQ, which needs no zero points.

## Key idea in one paragraph
Hummingbird makes four changes to B1. **(1) Smaller compute:** a GEMV engine in 24-bit fixed point (INT24) instead of FP16, built from DSP48E2 chains. These use the DSP's own registers, pre-adder, cascade and Z-mux for prefetch, multiplexing, accumulation and offloading, so almost no fabric logic is needed. **(2) Column-aligned DRAM access:** in every transaction, all four AXI ports read the *same DRAM row and bank*, each taking a different column segment. The controller then never thrashes rows. **(3) Capacity offload:** the embedding table moves to the SD card, with a direct SD-to-PL path. Only one row is needed per token, so it does not need to sit in DDR. **(4) A GQA dataflow** that reorders work to hide RoPE and softmax tail latency and supports a 4096-token context. The paper reports 4.8 tok/s for LLaMA3-8B on KV260 at about 94% bandwidth utilisation, using 26K LUT, 179 DSP and 3.81 W.

## How it works — architecture and microarchitecture

### 1. Platforms and SoC partition
- **KV260:** 4 GB DDR4 on the PS at 19.2 GB/s, reached through **four 128-bit AXI ports at 300 MHz** (the paper reports these numbers).
- **ZCU104:** 2 GB PS DDR4 plus a PL-side DDR4 DIMM, 34 GB/s total. The PL DIMM uses a 512-bit MIG (Memory Interface Generator) AXI port.
- **Alveo U250:** 76.8 GB/s, used only to show scaling.
- The PS handles control and host duties. The paper does not describe the OS, the CMA (contiguous memory allocator) setup or the instruction encoding.

### 2. PL blocks
The paper's Fig. 5 numbers the connections (1)–(11).
- **MMU (Memory Management Unit):** "coordinating both on-chip and off-chip memory access, including buffering of the key-value (kv) cache".
- **VPU (Vector Processing Unit):** the INT24 dense GEMV engine. The paper reports 150 DSPs.
- **SPU (Scalar Processing Unit):** RoPE, softmax, LayerNorm, SiLU and quantisation, in FP16. The paper reports 29 DSPs. It also receives the weight scales and norm parameters, so **dequantisation by the per-group scale happens after the integer dot product**.
- **DCU (Dataflow Control Unit):** "orchestrates system-wide data movement and computational flow across modules".
- **Embedding buffer:** a FIFO that receives the embedding row from SD.
- **Interconnect:** for tensor parallelism across several cores on bigger chips.

Data paths: weights and KV cache flow to the VPU (connection 3). Activations reach the VPU through an activation buffer (7, 8). VPU results convert from INT24 to FP16 and go to the SPU (9).

### 3. Why INT24 GEMV makes the engine "smaller"
- FP16 multipliers and adder trees in B1 cost many LUTs. Integer arithmetic maps directly onto DSP48E2 blocks.
- Because GPTQ is symmetric with a per-group scale, the engine can sum integer products first and apply the scale once per group in the SPU. That is one floating multiply per group instead of one per weight.
- The paper does not state the activation bit-width going into the INT24 engine, or how many MACs each DSP performs. Do not assume a packing factor.

### 4. DSP-level tricks ("in-DSP" everything)
The paper lists four techniques:
1. **In-DSP prefetching:** the A1/A2 input registers hold the next operand, so no fabric register is needed.
2. **In-DSP multiplexing:** the pre-adder plus the INMODE control selects between operands inside the DSP, instead of using a LUT multiplexer.
3. **In-DSP accumulation along cascades:** partial sums travel DSP to DSP over the dedicated cascade wires.
4. **In-DSP offloading via the Z mux:** the Z multiplexer injects an external value into the final add.

The reduction building block is a **six-input adder chain made of a length-3 DSP chain**. These are combined in a "hybrid" chain/adder-tree.

Ablation (the paper's Table I): the "hybrid+ w/ opt" engine uses 4,355 FF and 148 DSP. The same engine without the optimisations uses 11,856 FF and 160 DSP.

### 5. Column-aligned DRAM access (the bandwidth fix)
- **Problem ("1+1+1+1<4"):** with four ports reading four independent regions, the controller's arbitration interleaves requests from different rows and banks. The result is extra precharge/activate cycles.
- **Fix:**
  1. Lay out data so that one logical transaction is split across the four ports by **column**. All four read the **same row in the same bank**, each a distinct column segment.
  2. Make the base address **column-aligned**.
  3. Keep each port's **BTT no larger than the column size**.
- The paper reports the best BTT is **2^13 or 2^14 bytes** on both KV260 and ZCU104.
- **Effect:** utilisation rises from the earlier 84% to 93–94% for model bandwidth, with peaks up to 95%. The paper notes a 1–2% drop can occur during real inference. Weight-transfer latency per token (the paper's Table II): **LLaMA2-7B 201 → 178 ms, LLaMA3-8B 228 → 202 ms**.

### 6. Capacity: moving the embedding table to SD
- Each token needs only one embedding row. Keeping the whole table in DDR wastes capacity that the KV cache could use for a longer context.
- **Fast seek:** at start-up the file's cluster chain (the file-system list of where each piece of the file sits on the card) is scanned once into a cluster link map, so any row can be reached directly.
- **DDR bypass:** a dedicated PL address region receives SD data directly. There is no PS DDR buffer and no extra DMA.
- The paper reports embedding fetch latency of **152 ms** without optimisation, **2.8 ms** with fast seek plus buffering, and **1.5 ms** with fast seek plus bypass.
- Total memory per inference for LLaMA3-8B: **3690 MB** (paper's Table II). Context reaches 4096 tokens. The paper says 8K exceeds memory.

### 7. GQA attention dataflow
- Query computation is reordered to hide the **78-cycle RoPE tail**.
- Online softmax (a running max and sum, so one pass suffices) has a **47-cycle tail**.
- It stores softmax outputs, costing about 2 extra URAMs, instead of keeping both K and V on-chip.
- AXPY results (y = a·x + y) route locally to the next projection, so they avoid a round trip.

### 8. One decode token (reconstructed from the description)
1. The DCU starts the token. The embedding row comes from SD through the PL bypass into the embedding buffer.
2. For each layer, the MMU issues column-aligned 4-port reads of 4-bit weights. The VPU computes INT24 dot products. The SPU applies group scales, converts to FP16 and does norm and RoPE.
3. Attention with GQA: Q·K against the 8-bit KV cache (fetched by the MMU), online softmax, then multiply by V. New K/V are quantised to 8 bits and written back.
4. MLP: gate and up projections, SiLU, then down.
5. The paper does not detail the LM head or sampling.

### 9. Scaling (Spartan UltraScale+ and multi-core)
- The paper reports one core at 18K LUT, 25K FF, 179 DSP. Two cores use 34K LUT and 359 DSP.
- It argues this is "the only LLM accelerator small enough" for the Spartan SU150P/SU200P (384 DSP each).
- There are no tok/s results on Spartan.

## Worked example
*Illustrative (my arithmetic on the paper's numbers).*
- The paper reports a per-token weight-transfer time of 202 ms for LLaMA3-8B with the new access pattern. 1 / 0.202 s ≈ 4.95 tok/s from weights alone. The measured 4.8 tok/s is close, so compute and attention are almost fully hidden.
- Bytes: at 94% of 19.2 GB/s ≈ 18.05 GB/s × 0.202 s ≈ 3.65 GB per token. That is consistent with the paper's 3690 MB memory footprint (most of it weights).
- Gain from the layout alone: 228 → 202 ms is an 11.4% cut in time per token **with no change in bytes read**. A pure memory-controller-friendliness gain like this is available to BitSieve too.

## Results the paper reports
- **KV260, LLaMA3-8B W4 (GPTQ), 8-bit KV:** 4.8 tok/s, 94% bandwidth utilisation, 26K LUT, 35K FF, 179 DSP, 59 BRAM / 18 URAM, 300 MHz, 3.81 W.
- **ZCU104:** 8.6 tok/s, 93%, 66K LUT, 92K FF, 362 DSP, 133 BRAM / 40 URAM, 266 MHz, 7.09 W.
- **U250:** 19.4 tok/s, 91%, 168K LUT, 218K FF, 771 DSP, 361 BRAM / 76 URAM, 300 MHz, 14.61 W.
- **Compared with B1 on KV260** (LLaMA2-7B, 4.9 tok/s, 84%, 78K LUT, 291 DSP, 6.57 W): the paper claims savings of 67% LUT, 39% DSP and 42% power.
- **Jetson comparison:** Orin Nano 15 tok/s at 79%, AGX Orin 40 tok/s at 71% (paper's Table VI).
- **Context:** 4096 tokens (vs 1K in B1).

## Limitations and open questions
- 4.8 tok/s is slightly *below* B1's 4.9 tok/s, because LLaMA3-8B is about 10% larger. The design is faster per byte, not per token.
- Still reads every weight at 4 bits every token. At 94% there is only about 6% left to gain from the memory system.
- No Spartan throughput, and multi-core is not fully evaluated.
- Context is capped at 4K.
- Not stated: activation bit-width, MACs per DSP, OS/CMA, and instruction or control encoding.

## What it means for BitSieve
- **The strongest KV260 baseline for "bytes per second"**: about 94% of 19.2 GB/s. BitSieve cannot beat it by streaming better. It must read **fewer bytes**, which is exactly what per-column skip/4-bit/8-bit under a byte budget does. Plot BitSieve's tok/s against Hummingbird's ceiling (≈ 18 GB/s ÷ bytes per token).
- **Match:** KV260, four 128-bit ports, 300 MHz, batch 1. Report LUT/DSP/power next to Hummingbird's 26K/179/3.81 W. BitSieve's multiplier-free bit-plane lanes should be very DSP-light, which is a good talking point, but LUT count will be the comparison that matters.
- **Borrow column-aligned access.** This is the most directly useful idea. When BitSieve splits a weight tile across 4 AXI ports (one per slice), make all four ports read the same DRAM row and bank, column-aligned, with BTT ≤ column size (the paper found 8–16 KiB best). Per-column skipping produces variable-length streams, so packing kept columns contiguously per budget level is important to keep transfers inside one row.
- **Borrow** "integer dot product, scale once per group". BitSieve's bit-plane shift-and-add is also integer, so apply scales only at the end.
- **Borrow** the SD-card embedding offload if capacity becomes tight with 8-bit columns.

## Diagram
```mermaid
flowchart LR
  subgraph EXT["Off-chip storage"]
    SD["SD card<br/>embedding table"]
    DDR["PS DDR4 4 GB<br/>W4 GPTQ + 8-bit KV"]
  end
  subgraph PL["PL - 300 MHz"]
    EMB["Embedding buffer<br/>FIFO via PL bypass"]
    MMU["MMU<br/>column-aligned 4-port reads<br/>KV cache buffering"]
    VPU["VPU<br/>INT24 GEMV<br/>150 DSP chains"]
    SPU["SPU FP16<br/>scales, RoPE, softmax,<br/>LayerNorm, SiLU, quant"]
    ACT["Activation buffer"]
    DCU["DCU<br/>dataflow control"]
  end
  SD -->|"fast seek + bypass"| EMB
  DDR -->|"4 x 128b AXI, same row + bank"| MMU
  MMU -->|"weights + KV"| VPU
  EMB --> ACT
  ACT --> VPU
  VPU -->|"INT24 to FP16"| SPU
  SPU --> ACT
  SPU -->|"new K/V 8-bit"| MMU
  DCU -.-> MMU
  DCU -.-> VPU
```
