# FlightLLM: Efficient Large Language Model Inference with a Complete Mapping Flow on FPGAs
**Authors / venue / year:** Shulin Zeng, Jun Liu, Guohao Dai, Xinhao Yang, Tianyu Fu, Hongyi Wang, Wenheng Ma, Hanbo Sun, Shiyao Li, Zixiao Huang, Yadong Dai, Jintao Li, Zehao Wang, Ruoyu Zhang, Kairui Wen, Xuefei Ning, Yu Wang (Tsinghua University, Shanghai Jiao Tong University, Infinigence-AI). FPGA '24 (ACM/SIGDA International Symposium on FPGAs), March 2024. arXiv:2401.03868. · **Link:** https://arxiv.org/html/2401.03868v2 · **Read from:** full text (arXiv HTML)

## The problem
FlightLLM targets **data-centre FPGAs** with HBM (High Bandwidth Memory): AMD Alveo U280 and Versal VHK158. It asks whether an FPGA can beat GPUs on energy and cost for LLM inference. The authors identify three problems with earlier FPGA designs.
1. **Compression doesn't map well to hardware.** Model compression (sparsity, mixed-precision quantisation) cuts compute and memory. But flexible sparsity patterns leave FPGA DSPs idle, so **compute efficiency is low**.
2. **Decode wastes bandwidth.** The decode stage "repetitively accesses fine-grained data from off-chip memory". The paper reports bandwidth utilisation of only 29–43%.
3. **Compiling instructions is impractical.** Instructions depend on the token length, so a naive compiler would need one instruction stream per possible length. The paper estimates "∼TB storage overhead" at 2048 input tokens.

## Background you need
- **HBM.** Stacked DRAM beside the FPGA die with many independent channels. The paper reports 460 GB/s on the U280, about 24× the KV260's 19.2 GB/s.
- **SLR (Super Logic Region).** Big AMD FPGAs are several dies stitched together. Crossing between SLRs is slow, so designs often put one core per SLR.
- **Sparsity, N:M.** In every block of M weights, at most N are non-zero. N:M lets hardware skip zeros in a regular way. **Block-sparse attention** zeroes whole tiles of the attention score matrix.
- **Mixed precision.** Different layers or blocks use different bit-widths (here 2, 3 or 4 bits), chosen per sensitivity.
- **DSP packing.** One DSP48 multiplier is wide enough to compute two narrow (INT8) products sharing one operand at once, if the operands are placed with guard bits.
- **GEMM / GEMV / SpMM / SpMV / SDDMM.** Dense matrix-matrix, dense matrix-vector, sparse matrix-matrix, sparse matrix-vector, and sampled dense-dense matrix multiply (used for sparse attention scores).
- **Instruction Set Architecture (ISA).** The list of commands a programmable accelerator understands. A compiler turns the model into a sequence of these commands.
- **Operator fusion.** Running several operations back-to-back on-chip without writing intermediate results to DRAM.

## Key idea in one paragraph
FlightLLM is a **programmable overlay** (a fixed accelerator driven by instructions) plus a **compiler flow** that maps compressed LLMs onto it. Three hardware ideas tackle the three problems. **(1) A configurable sparse DSP chain (CSD-Chain)** inside a unified Matrix Processing Engine (MPE) can be split into groups to skip zeros for N:M sparsity, or run dense. It packs two INT8 MACs per DSP. **(2) An "always-on-chip decode"** scheme fuses operators so activation vectors stay in on-chip URAM during decode, and only weights and KV cache come from HBM. **(3) Length-adaptive compilation** lets ranges of token lengths share one instruction stream, cutting instruction storage from about 1.67 TB to 3.25 GB (the paper's figures). Mixed 2/3/4-bit weights are dequantised to INT8 on the fly.

## How it works — architecture and microarchitecture

### 1. System and memory partition
- **Platforms:**
  - **U280:** 8 GB HBM at 460 GB/s plus 32 GB DDR at 38 GB/s. Kernel clock 225 MHz. Implemented on real hardware.
  - **VHK158:** 32 GB HBM at 819 GB/s plus DDR at 51 GB/s. Evaluated with a cycle-accurate simulator verified against RTL emulation.
- **Data placement:** large data that is read once per use (weights, KV cache) goes in **HBM**. Small lookup tables for non-linear functions (softmax, SiLU, GELU) go in **DDR**.
- **Host CPU:** issues work and synchronises with the device through the SYS instruction. The paper does not detail the CPU's role further.

### 2. Hierarchy of compute
- **Top level:** a **task scheduler** and **memory controller** over several **cores**. The SYS instruction handles synchronisation across SLRs and with the host.
- **Each core contains:**
  - **MPE (Matrix Processing Engine):** built from MPUs (matrix processing units), which are built from VPUs (vector processing units). One engine runs GEMM, SpMM, GEMV, SpMV and SDDMM.
  - **MMU (memory management unit):** moves data between HBM channels and on-chip buffers.
  - **SFU (Special Function Unit):** handles everything that is not a matrix multiply.
  - **Instruction scheduler.**
- **Resource scale (U280):** the MPE uses **6,144 DSPs (68.1%)**. Whole-design utilisation is DSP 70.2%, URAM 82.5%, BRAM 62.1%, LUT 44.0% and FF 36.2%. The text I read does not give counts of cores, MPUs or VPUs.

### 3. Configurable Sparse DSP Chain (CSD-Chain)
1. DSP48s are grouped into **DSP groups (DGs)**. The paper says "Each DG has two DSP48 cores", and **two INT8 MACs are packed on each DSP48**.
2. DGs are cascaded into a chain. Partial sums flow along the DSP cascade instead of through fabric adder trees, which saves LUTs and routing.
3. A **sparse MUX** in front of each DG selects which activation goes with each non-zero weight, using the sparse index.
4. The paper also lists a **reduction node** and an **overflow adjust unit**. My reading: these combine the chain's partial results and correct the overflow that packing two products into one DSP can cause. The text I read does not detail them.
5. **N:M support:** the paper reports M = 16 and N ∈ {0, 2, 4, 8, 16}. "A CSD-Chain can be splited into N groups", so a chain handling a 16-weight block with only N non-zeros does N useful MACs, not 16.
6. **Block-sparse attention:** 64 × 64 blocks. If the mask zeroes a whole block, "the corresponding LD and MM can be skipped". The N:M block size is 16 × 16.

### 4. Mixed precision
- Weights use **2, 3 or 4 bits**, averaging **3.5 bits**. Activations are 8 bits.
- Weights are **dequantised to INT8 on the fly** before entering the MPE. The MPE therefore only ever sees INT8 × INT8, so the DSP packing works for every precision.
- Why: the DSP datapath stays uniform and simple, and the memory savings of low-bit weights still apply, because dequantisation happens after the HBM read.

### 5. Always-on-chip decode
- **Problem:** in decode each operator's output is a short vector. Writing it to HBM and reading it back for the next operator causes many tiny transfers, which explains the 29–43% bandwidth utilisation.
- **Fix:** fuse operators so **activation vectors stay in on-chip buffers**. Activations sit in **URAM**. Weight, global and index buffers use **BRAM36**. Only weights and KV cache move through HBM, in long streams.
- The paper reports utilisation improves from about **35.6% to 65.9%** on the U280. In the ablation, adding sparsity plus the CSD-chain gives 1.1–1.2×, and adding always-on-chip decode raises the total to 1.6–1.7×.
- In decode (GEMV) mode the paper sets M = 1 and p_M = 1. It notes "the computing resources in the MPE are partially idle at this time". Decode is limited by bandwidth, not DSPs.

### 6. SFU (non-linear operations)
- Per the paper's Fig. 7 caption, the SFU contains a **MISC ALU**, an **instruction controller**, a **micro-operator controller** and a **remote SFU access engine** (so one core's SFU can reach another's data).
- Softmax and LayerNorm run in **FP16**. Two-phase operations (e.g. softmax: max/sum, then normalise) read the vector twice.

### 7. ISA and compilation flow
- **Six instructions:** **LD** (load from HBM/DDR), **ST** (store), **MM** (matrix-matrix), **MV** (matrix-vector), **MISC** (SFU operations) and **SYS** (synchronisation).
- **Flow:** PyTorch model → compression (sparsify, quantise) → intermediate representation (IR) → operator fusion → HBM/DDR address and channel assignment → instruction generation.
- **Length-adaptive compilation:** token lengths inside a range share one instruction set, with lengths handled as parameters. The paper reports instruction storage falls from about 1.67 TB to 3.25 GB.
- An **RTL generator** chooses parallelism and buffer sizes for each target FPGA.

### 8. One decode token (reconstructed)
1. The host triggers the instruction stream for this token-length range.
2. For each layer: **LD** streams mixed-precision weights from HBM (8 HBM channels feed the A and global buffers, per the paper). They are dequantised to INT8 and **MV** runs on the MPE. The activation vector stays in URAM.
3. Attention: **LD** loads the KV cache from HBM. **MV** computes the scores (sparse blocks skipped). The SFU runs softmax (**MISC**). **MV** applies V.
4. **MISC** handles LayerNorm/RMSNorm and activations. Residuals stay on-chip.
5. **SYS** synchronises cores across SLRs, and at the end of the token, with the host.

## Worked example
*Illustrative (my arithmetic, using the paper's bandwidth and bit-width figures).*
- **One 4096 × 4096 projection at 3.5 bits average:** 16.78 M × 3.5 / 8 ≈ **7.34 MB**.
- **U280:** 460 GB/s × 65.9% ≈ 303 GB/s effective ⇒ 7.34 MB / 303 GB/s ≈ **24 µs**.
- **KV260 for comparison:** at about 16.2 GB/s effective (B1's 84.5%), the same matrix takes about 450 µs, about 19× slower. This is why FlightLLM's absolute tok/s cannot be compared with any KV260 design. Only **bandwidth utilisation** and **bytes per weight** transfer across platforms.
- The paper reports **92.5 tok/s** for LLaMA2-7B on the VHK158, against 196.8 tok/s for gpt-fast INT4 on an A100.

## Results the paper reports
- **Models:** LLaMA2-7B and OPT-6.7B, batch size 1.
- **Precision / compression:** 2/3/4-bit weights (average 3.5), INT8 activations, N:M weight sparsity, block-sparse attention. WikiText-2 perplexity: LLaMA2-7B 21.2 → 21.9 with all compression, OPT-6.7B 10.0 → 12.5.
- **Bandwidth utilisation:** U280 35.6% → **65.9%**. VHK158 **64.8%**. For reference, A100-opt 57.4%, V100S-opt 65.5%, gpt-fast on A100 44.6%.
- **Energy efficiency:** "6.0× higher" than V100S (abstract). Per model vs V100S-naive / A100-naive / V100S-opt / A100-opt: OPT-6.7B 6.7× / 4.6× / 6.0× / 4.2×, LLaMA2-7B 6.0× / 4.4× / 5.5× / 3.8×. On the VHK158, 2.9× better than gpt-fast on A100.
- **Cost efficiency:** "1.8×" vs V100S (abstract), with assumed prices of about $8k (U280), $12k (V100S) and $17k (A100).
- **Throughput:** VHK158 reaches 1.2× an A100 (abstract). LLaMA2-7B on VHK158 runs at 92.5 tok/s.
- **Latency:** U280 end-to-end is 1.5×/1.6× (vs V100S-naive) and 1.3×/1.2× (vs V100S-opt) better for OPT/LLaMA.
- **vs DFX (OPT-6.7B, geomean):** 2.7× latency (U280) and 4.6× (VHK158).
- **Resources (U280):** DSP 70.2% (MPE 6,144), URAM 82.5%, BRAM 62.1%, LUT 44.0%, FF 36.2%. Clock 225 MHz.

## Limitations and open questions
- It is a **cloud/HBM design**, not embedded. Absolute numbers do not transfer to the KV260.
- The paper notes that as batch size grows, the advantage over GPUs shrinks.
- The VHK158 results come from a simulator, not hardware.
- Compression costs accuracy (OPT-6.7B perplexity 10.0 → 12.5), and the sparsity needs a pruned model.
- Not in the text I read: absolute power in watts, absolute U280 tok/s, and core/MPU/VPU counts.
- **Static compression:** sparsity and bit-widths are fixed offline, the same for every token.

## What it means for BitSieve
- **Not a fair head-to-head baseline** (different class of board: HBM vs 19.2 GB/s DDR4, 6,144 DSPs vs BitSieve's few). It is the standard **reference design** that B1 and B2 compare against. Cite it to show that even HBM designs reach only about 65% bandwidth utilisation, while embedded designs reach 85–94%.
- **Conceptual link:** FlightLLM uses **mixed precision (2/3/4-bit) plus sparsity** chosen **offline**. BitSieve chooses **skip / 4-bit / 8-bit per column at run time, per token**, under an exact byte budget. That is a clean way to position BitSieve's novelty: dynamic, budgeted, per-token precision versus FlightLLM's static compression.
- **Ideas worth borrowing:**
  - **Dequantise to one internal format.** FlightLLM's MPE only sees INT8. BitSieve's bit-plane lanes similarly only see 1-bit planes, whatever the column's precision.
  - **Always-on-chip activations.** Keep the hidden vector in URAM/BRAM for the whole layer.
  - **A tiny ISA** (LD/ST/MV/MISC/SYS) is a clean way to describe BitSieve's control in the thesis, even if it is implemented as a fixed FSM (finite state machine).
  - **Skip whole loads** when a block is zero. This is analogous to BitSieve skipping a column's fetch entirely.

## Diagram
```mermaid
flowchart LR
  subgraph HOST["Host and compiler"]
    COMP["Mapping flow<br/>compress, IR, fuse,<br/>length-adaptive instr"]
  end
  subgraph MEM["Off-chip memory"]
    HBM["HBM<br/>weights 2/3/4-bit + KV cache"]
    DDRm["DDR<br/>softmax / SiLU LUT tables"]
  end
  subgraph CORE["FPGA core, several per device"]
    SCH["Instruction scheduler<br/>LD ST MM MV MISC SYS"]
    MMU["MMU<br/>8 HBM channels to buffers"]
    BUF["On-chip buffers<br/>URAM activations,<br/>BRAM weight / index"]
    MPE["MPE<br/>CSD-Chain, 2 INT8 MAC per DSP,<br/>sparse MUX"]
    SFU["SFU<br/>FP16 softmax, LayerNorm"]
  end
  COMP -->|"instruction stream"| SCH
  SCH --> MMU
  HBM -->|"LD weights / KV"| MMU
  DDRm --> SFU
  MMU --> BUF
  BUF -->|"dequant to INT8"| MPE
  MPE --> SFU
  SFU -->|"activation stays on-chip"| BUF
```
