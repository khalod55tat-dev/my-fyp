# PCCX (Parallel Compute Core eXecutor): an open-source LLM decode NPU for the Kria KV260
**Authors / venue / year:** pccxai / Altifigence (the GitHub organisation; the docs also link a personal repo, hwkim-dev/pccx). An open-source GitHub project, not a peer-reviewed paper. The README describes the status as "public alpha" (`v0.1.0-alpha` prerelease), and the docs describe the v002 architecture. Read in late 2026. · **Link:** https://github.com/pccxai/pccx , plus docs pages https://8eacb855.pccx.pages.dev/en/docs/v002/overview , https://docs.pccx.ai/en/docs/v002/Architecture/top_level.html and https://docs.pccx.ai/en/docs/v002/Architecture/dsp48e2_w4a8.html · **Read from:** full text of the README and three documentation pages (not the RTL source itself)

**Important status warning.** The README states that its figures are "design descriptions or targets, not measured board or model throughput". It makes no claim of a board run, closed timing or measured tok/s. Every performance number below is a **design target or calculated peak**, not a result.

## The problem
PCCX aims at the same job as BitSieve: **batch-1, one-token-at-a-time decoding** of Transformer LLMs on a **Kria KV260**. In this regime the work is dominated by **GEMV** (matrix × vector). Each weight is used once per token, so speed is set by how fast weights stream from DDR4.

A design that only had a big systolic array, which is good for matrix × matrix, would sit mostly idle during decode. A design with only GEMV units would be slow at prefill. PCCX's approach is an NPU-style (Neural Processing Unit) processor with **separate matrix, vector and special-function cores**, programmed by a small custom instruction set, so one bitstream can run different models ("model-agnostic ISA").

## Background you need
- **Systolic array.** A 2-D grid of multiply-accumulate cells. Data enters from the edges and pulses through neighbour to neighbour, giving heavy reuse. It is excellent for GEMM, but for GEMV (one input vector) most cells have nothing to reuse.
- **W4A8.** 4-bit integer weights × 8-bit integer activations.
- **DSP48E2 dual packing.** The DSP48E2 multiplier is 27 × 18 bits. Two 4-bit weights can sit in the 27-bit A port, separated by guard bits, and both be multiplied by one 8-bit activation in the 18-bit B port. That gives two products per DSP per cycle ("1 DSP = 2 MACs").
- **VLIW (Very Long Instruction Word).** One wide instruction word carries several fields controlling several units at once.
- **AXI HP vs ACP.** HP (High-Performance) ports read DDR directly, bypassing the CPU caches. ACP (Accelerator Coherency Port) goes through the Arm cache system, so the CPU and PL see coherent data. ACP is lower-bandwidth but convenient for shared data.
- **CDC (clock-domain crossing) / asynchronous FIFO.** Moving data safely between logic running on two unrelated clocks.
- **CORDIC.** An iterative shift-and-add algorithm for computing trig, exp and other functions without multipliers.
- **BF16.** A 16-bit float with FP32's exponent range. It is often used for non-linear operations.

## Key idea in one paragraph
PCCX is a small programmable NPU with three kinds of execution cores sharing a central on-chip **L2 cache in URAM**. There is a **32 × 32 systolic GEMM core** for matrix work, **four 32-MAC GEMV cores** with reduction trees for decode, and one **SFU** for Softmax, GELU, RMSNorm and RoPE in BF16/FP32. Weights stream in as INT4 over the AXI **HP ports**: HP0/HP1 feed the GEMM core and HP2/HP3 feed the GEMV cores. Activations and intermediate results stay in L2. Control is a **64-bit VLIW ISA with five opcodes** (GEMV, GEMM, MEMCPY, MEMSET, CVO) issued by a C/C++ driver on the Arm. The compute clock (400 MHz) is decoupled from the AXI clock (250 MHz) by async FIFOs. DSPs are dual-packed (two INT4×INT8 MACs each). The stated design target for v002.1 is 20 tok/s on Gemma 3N E4B, which is not yet measured.

## How it works — architecture and microarchitecture

### 1. Clocks and partition
- **PS (Arm):** runs the C/C++ driver (hardware abstraction layer plus high-level API). It dispatches instructions, maps memory and synchronises with the device. It also enforces a `KV_MAX_TOKENS` cap on the KV cache.
- **PL, AXI/control plane: 250 MHz.** Host interface and AXI ports.
- **PL, compute core: 400 MHz.** Decoder/dispatcher, control unit, weight buffer, L2, constant cache, all cores. The docs say 400 MHz is the DSP48E2 timing ceiling. They call the change from v001 (one systolic array on one port at 250 MHz) a "×1.6 frequency gain".
- **CDC:** asynchronous FIFOs between the 250 MHz and 400 MHz domains. The docs say bursts are sized so the 400 MHz side is "never starved".

### 2. Ports
- `S_AXIL_CTRL` (from an HPM master port): control registers.
- `S_AXI_HP0/HP1`: **weights → GEMM core**.
- `S_AXI_HP2/HP3`: **weights → GEMV cores**.
- The top-level page says "Four 128-bit AXI-HP ports plus one ACP port" move bulk data.
- `S_AXIS_ACP_FMAP` (in) and `M_AXIS_ACP_RESULT` (out): feature maps and results over ACP. `MEMCPY` moves data between host DDR4 and L2 over ACP.

### 3. Memory hierarchy
- **L1:** a per-core activation row buffer in BRAM.
- **L2:** a central shared URAM cache, "1.75 MB (114,688 × 128-bit)" per the README. It holds activations, intermediate results and (per the top-level page) KV-cache data. All cores and the memory dispatcher share it.
- **Weight Buffer:** receives INT4 weights from the HP ports and broadcasts them to GEMM/GEMV cores.
- **Constant Cache:** listed as a major block. Its contents are not detailed in what I read.
- **KV cache:** the README calls it external/off-chip, accessed via the ACP path. The top-level page shows it in L2. Reconciling these is my reading: probably a working window in L2, with the full cache in DDR. The README's system model puts a 32K-token KV cache for Gemma 3N E4B at "~1.31 GB", far bigger than L2.
- **GEMV → SFU direct FIFO:** bypasses L2, so the next non-linear step starts as soon as GEMV results appear.

### 4. Compute cores
| Core | Configuration (as documented) | Stated peak (a calculation, not measured) |
|---|---|---|
| GEMM | 32 × 32 systolic array, cascade split at row 16 (two 32 × 16 sub-chains) | 819 GMAC/s @ 400 MHz |
| GEMV | 4 cores × 32-MAC LUT pipeline, 5-stage reduction tree | ~51.2 GMAC/s @ 400 MHz, "weight-streaming limited" |
| SFU (CVO) | 1 × scalar BF16 pipeline, 1 element/clk, CORDIC + LUT hybrid | — |

- My check of the arithmetic: GEMM 32 × 32 × 2 (dual packing) × 400 MHz = 819.2 G. GEMV 4 × 32 × 400 MHz = 51.2 G.
- Why split the cascade at row 16? A DSP cascade of 32 in a column is long, and splitting it eases timing at 400 MHz. The docs state the split but this rationale is my reading.
- Note that the GEMV MACs are described as a **LUT pipeline**, not DSPs. The DSPs are concentrated in the systolic array.

### 5. DSP48E2 W4A8 dual-MAC packing (from the derivation page)
1. **Port A (27 bit):** weight W₁ at A[26:23]. Guard bits (sign extension) at A[22:4]. Weight W₂ at A[3:0].
2. **Port B (18 bit):** activation A₁ at B[7:0], sign-extended into B[17:8].
3. The product is W₁·A₁·2²³ + W₂·A₁. The accumulator splits as **acc[47:23] = ΣW₁·A₁** (25 bits) and **acc[22:0] = ΣW₂·A₁** (23 bits).
4. **Accumulation limit:** |W₂·A₁| ≤ 2¹⁰, so the lower field can take N_max = 2²² / 2¹⁰ = **4,096** accumulations before it can overflow into the upper field. Layers with K > 4,096 must be split by the driver or compiler. The RTL README quotes a tighter 1,024-cycle drain. The docs say which bound is used is still open.
5. **Sign correction:** a negative lower sum borrows 1 from the upper field. The fix is one adder at the end: `upper = acc[47:23] + acc[22]`.
6. **Constraint:** both products share one activation, so they must feed the same output position. That fits the GEMM M-axis.

### 6. ISA and control
- **64-bit VLIW**, five opcodes: `GEMV`, `GEMM`, `MEMCPY`, `MEMSET`, `CVO` (Complex Vector Operation, i.e. an SFU operation).
- **Decode and dispatch are decoupled** by a FIFO. The pipeline is `npu_controller_top → ctrl_npu_decoder → cores`. The dispatcher turns instructions into μops (micro-operations) for each core.

### 7. One decode token (reconstructed from the docs)
1. The driver writes the instruction stream for the token. `MEMCPY` brings the embedding/activation into L2 over ACP.
2. For each linear layer: a `GEMV` instruction streams INT4 weights over HP2/HP3 into the weight buffer and on to the 4 GEMV cores. The activation row comes from L2. The 4 cores split work "across batch and head", and results go to L2 or straight to the SFU FIFO.
3. `CVO` runs RMSNorm, RoPE, Softmax and GELU on the SFU (BF16/FP32).
4. Attention scores and the weighted V sum use KV data moved between DDR and L2 by `MEMCPY`/ACP.
5. Repeat per layer. The docs I read do not describe the LM head and sampling.

## Worked example
*Illustrative (my arithmetic, using the documented widths and clocks).*
- **Weight bandwidth into the GEMV path:** HP2 + HP3 = 2 × 128 bit × 250 MHz = **8 GB/s**. That is 16 G INT4 weights per second.
- **GEMV compute:** 51.2 G MAC/s, about 3.2× more than the weights can feed. This is why the README calls GEMV "weight-streaming limited". During decode only about 31% of the GEMV MACs can be busy, unless all four HP ports feed GEMV (16 GB/s at 250 MHz, still below the 19.2 GB/s DDR peak).
- **One 4096 × 4096 INT4 matrix** (8 MiB, without scales): at 8 GB/s ≈ **1.05 ms**. At B2's (Hummingbird's) about 18 GB/s it would be about 0.47 ms.
- **Systolic array in decode:** with one activation vector, a 32 × 32 array uses at most one row of its reuse. The 819 GMAC/s is useful only for prefill.

## Results the paper reports
(This is a repository, so these are **targets and calculated figures as the docs state them**. None are measured.)
- **Board:** Kria KV260 (target). **Precision:** W4A8, SFU in BF16/FP32.
- **Clocks:** 400 MHz core, 250 MHz AXI.
- **Peaks:** GEMM 819 GMAC/s, GEMV ~51.2 GMAC/s (calculated).
- **L2:** 1.75 MB URAM.
- **Throughput:** "3.125× total throughput gain" over v001 (1.6 frequency × 2 packing, rounded), a design target. **20 tok/s on Gemma 3N E4B** is a v002.1 target that relies on sparsity and speculative decoding.
- **KV cache at 32K context (Gemma 3N E4B):** "~1.31 GB" (a system model).
- **Not reported:** measured tok/s, LUT/FF/DSP/BRAM/URAM utilisation, power, timing closure.
- **License:** code is Apache-2.0. Documentation and diagrams are company assets (separate LICENSE).

## Limitations and open questions
- **Nothing is measured on hardware yet** (as of the README I read). Timing at 400 MHz is not confirmed. The accumulation bound (4,096 vs 1,024) is unresolved.
- The weight path for decode uses two of the four HP ports, so as documented it cannot reach the KV260's DDR peak in decode (my arithmetic).
- Running a 32 × 32 systolic array alongside the GEMV cores spends area that does little during batch-1 decode.
- The docs are inconsistent about where the KV cache lives (L2 vs external via ACP).
- The 20 tok/s target depends on sparsity and speculative decoding that are not yet built.

## What it means for BitSieve
- **The most similar open-source project in scope:** same board, same batch-1 decode focus, 4-bit weights, four HP ports. It is **not a fair performance baseline yet**, because it has no measured numbers. Cite it as related work and "concurrent open-source effort", not as a results row.
- **Contrast to highlight:** PCCX spends DSPs on dual-packed multipliers and a large systolic array. BitSieve's **multiplier-free bit-plane lanes** aim the logic at the real bottleneck (bytes), and its budgeted skip/4/8 decision reduces bytes per token. PCCX's own numbers show the GEMV cores waiting on weights, which is exactly the problem BitSieve attacks.
- **Match:** if BitSieve runs at 300 MHz with 4 × 128-bit ports (19.2 GB/s, as in B1/B2), note that PCCX's documented decode path delivers 8 GB/s at 250 MHz on 2 ports. Make the comparison on bytes/s into compute, not MAC peaks.
- **Ideas worth borrowing:**
  - Split clocks (AXI vs compute) with async FIFOs, if BitSieve's bit-plane lanes can close timing faster than the AXI side.
  - A direct GEMV→SFU FIFO that bypasses the shared buffer.
  - A tiny 5-opcode ISA as a clean way to document BitSieve's controller.
  - The careful guard-bit analysis style (overflow bounds, K-splitting) when justifying BitSieve's accumulator widths for 8 bit-planes.

## Diagram
```mermaid
flowchart LR
  subgraph PS["PS - Arm"]
    DRV["C/C++ driver<br/>64-bit VLIW instr,<br/>KV_MAX_TOKENS"]
    DDR["DDR4<br/>INT4 weights, KV cache"]
  end
  subgraph AXI["PL 250 MHz domain"]
    HP01["HP0/HP1 128b<br/>weights to GEMM"]
    HP23["HP2/HP3 128b<br/>weights to GEMV"]
    ACP["ACP<br/>MEMCPY fmap / results"]
  end
  subgraph CORE["PL 400 MHz domain"]
    DEC["Decoder / dispatcher<br/>GEMV GEMM MEMCPY MEMSET CVO"]
    WB["Weight buffer<br/>INT4 broadcast"]
    L2["L2 URAM 1.75 MB<br/>activations, intermediates"]
    GEMM["GEMM 32x32 systolic<br/>2 MAC per DSP"]
    GEMV["GEMV 4 x 32 MAC<br/>reduction tree"]
    SFU["SFU BF16<br/>softmax, RMSNorm, RoPE, GELU"]
  end
  DRV -->|"AXI-Lite control"| DEC
  DDR --> HP01
  DDR --> HP23
  DDR <--> ACP
  HP01 -->|"async FIFO"| WB
  HP23 -->|"async FIFO"| WB
  ACP <--> L2
  WB --> GEMM
  WB --> GEMV
  L2 --> GEMV
  L2 --> GEMM
  GEMV -->|"direct FIFO"| SFU
  SFU --> L2
  GEMM --> L2
  DEC -.-> GEMV
```
