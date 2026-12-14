# SkipOPU: An FPGA-based Overlay Processor for Large Language Models with Dynamically Allocated Computation

**Authors / venue / year:** Zicheng He (UCLA), Anhao Zhao (equal contribution), Xiaoyu Shen, Chen Wu, He Lei (corresponding author); most authors are at the Eastern Institute of Technology, Ningbo. arXiv 2603.14785v1 [cs.AR], 16 March 2026. The arXiv metadata lists JACM. · **Link:** https://arxiv.org/html/2603.14785v1 · **Read from:** full text. I read the HTML in two parts, covering Sections 1–7. The last about 30,000 characters (mainly references and appendix) were not read.

## The problem

Large language model (LLM) inference is expensive. Each generated token in the **decode** phase needs every weight to be read once. So inference on a single request (batch size 1) is **memory-bandwidth-bound**: speed is set by how fast weights and the KV cache stream from off-chip memory.

**Dynamic computation allocation** reduces work by letting each token *skip* some sub-layers. The paper uses SkipGPT, where a small learned **router** decides per token and per layer whether to run the attention block and the FFN (feed-forward network) block. On paper this saves compute and traffic. On real hardware, however, three things go wrong:
1. **The router and nonlinear operations serialise the pipeline.** The router (Gumbel-Softmax sampling) and RMSNorm add latency before the main matrix work can start.
2. **Hybrid precision wastes DSPs.** Weights are 4-bit integers but activations are FP16, a mix that DSP-based processing elements handle poorly.
3. **Skipped tokens create irregular memory access.** A skipped token reuses its KV (key/value) entries from the last layer where it was computed. That scatters KV reads across memory and **fragments AXI bursts**, so bandwidth efficiency drops.

The paper's goal is an FPGA overlay that turns the theoretical savings into real throughput.

## Background you need

- **Overlay processor.** A fixed, programmable architecture built on the FPGA: an instruction-driven PE (processing element) array plus memory engines. Different models run on it without re-synthesis.
- **HBM on the Alveo U280.** The U280 has HBM2 stacks exposed to the FPGA as many **AXI ports** (pseudo-channels). Each port reaches a slice of memory, and bandwidth adds up only if all ports are kept busy with long bursts. The U280 also has DDR4.
- **AXI bursts.** Long INCR bursts of contiguous addresses give high efficiency. Short bursts, or addresses scattered across ports, waste cycles on address handshakes and on DRAM activates and precharges.
- **KV cache.** In attention, each past token's key and value vectors are stored and re-read for every new token.
- **Bandwidth efficiency.** Achieved bytes/s ÷ peak bytes/s. This is the paper's main metric.
- **GPTQ.** A post-training method that quantises weights to 4 bits.

## Key idea in one paragraph

Make dynamic skipping hardware-friendly in three ways:
1. **Fuse the router with RMSNorm** (and the attention softmax with QKᵀ, FlashAttention-style), so control decisions do not stall the datapath.
2. Build a **mixed-precision PE array** that packs INT4×FP16 work into DSPs ("overpacking").
3. **Redesign the memory layout** so that skipping does not break bursts:
   - map each token's KV entry **wholly into one HBM port** (token-wise mapping, tokens assigned to ports round-robin);
   - keep reused, unchanging KV entries in an on-chip **KV invariance buffer** in URAM, so HBM traffic carries only the current layer's fresh KV.

## How it works — architecture and microarchitecture

### 1. Compute datapath
1. **Fused router + RMSNorm (Sec. 3.1).** The RMSNorm reduction runs in parallel with the router's linear projection. Activation tiles stay on chip and feed the next submodule without another off-chip load.
2. **Fused self-attention (Sec. 3.2).** Softmax statistics are updated incrementally, using the FlashAttention rule, and pipelined with QKᵀ. Several heads are packed into the PE array to improve KV locality.
3. **Mixed-precision PE array.** It uses **4096 DSPs**. DSP "overpacking" with FP16 truncation and block-floating-point-style fixed-point accumulation handles INT4 weights × FP16 activations.
4. **Nonlinear Processing Engine (NPE).** Streams tiles through RoPE, SwiGLU and similar operations.

### 2. Dynamic skip mechanism
1. For each token, at each layer, a **linear router** produces a two-way probability: run or skip. The decision is sampled (Gumbel-Softmax).
2. Attention and FFN are routed **separately**, so a token can run attention but skip FFN, or the reverse.
3. A skipped token **reuses KV** from the most recent layer where it was computed.
4. The routing decisions form **bitmasks**. The hardware uses these masks ahead of time to plan memory traffic.

### 3. Memory system (Sec. 4.4)
1. **Token-wise KV mapping.** Each unskipped token's KV entry sits entirely in one HBM port's address space, with tokens spread round-robin over ports. The paper gives the per-token span as D × DW / HBM_PORT_WIDTH, which it says is enough for long bursts. Contrast this with **interleaved mapping**, where one token's KV is spread across all ports. Interleaving fragments the bursts once some tokens are skipped.
2. **KV invariance buffer.** KV entries known to be reused (from skipped tokens) are pinned in on-chip **URAM**. The update for layer i+1 is computed in advance from the bitmasks, which the paper calls "zero-latency". HBM then serves only the current layer's KV, which avoids cross-port conflicts.
3. **Scheduling (their Fig. 7, illustrated with 4 HBM ports and 2 buffer ports).**
   - *Case 1, consecutive-layer reuse:* reused entries come from the buffer, so HBM streams only current-layer KV.
   - *Case 2, non-consecutive reuse:* the buffer has been evicted, so the reused KV must come from HBM. The schedule is **serialised** to avoid port collisions, which lowers throughput.
4. The paper does **not** state an AXI burst length or the total number of HBM channels used, in the part I read.

### 4. Experimental setup
- Model: **Llama-2 7B and 13B**, pruned with SkipGPT to about **25%** skip probability.
- Precision: weights **4-bit (GPTQ)**; KV cache and activations FP16.
- Workload: prefill of 128–1024 tokens, decode of 512 and 1024 tokens, **batch size 1**.
- Platform: **Xilinx Alveo U280**, Vivado 2020.1. Core and DDR4 at **225 MHz**, HBM2 at **450 MHz**.

## Worked example

**From the paper (Sec. 5.4), KV bandwidth under different layouts:**
- Dense KV with no skipping: **408.7 GB/s**, which the paper says is **88.7%** of peak. *My arithmetic:* that implies a peak of about 461 GB/s for the ports used.
- Interleaved mapping with skipping and reuse: worst case falls to **55.8%**, because bursts fragment.
- Token-wise mapping: **360.2 GB/s**.
- Token-wise mapping plus the invariance buffer: HBM utilisation **83.1%**, and **aggregate effective bandwidth 467.8 GB/s**. This exceeds the HBM figure because part of the data now comes from on-chip URAM.

*Illustrative, my numbers, scaled to a DDR4 Kria.* Suppose a 256-B weight read is split into four 64-B fragments scattered over different rows. Each fragment may pay a row conflict, about 40 ns using the typical DDR4-2400 values in D1, instead of streaming 256 B in about 13 ns. Effective bandwidth can then fall by more than half. That is the same fragmentation effect SkipOPU measures as 88.7% → 55.8%.

## Results the paper reports

- **End-to-end (Table 3):** about **143.4 tokens/s** (Llama-2 7B) and **75.6 tokens/s** (13B), with bandwidth efficiency of about **88.4%** and **89.1%**. *The table's column alignment was hard to read in the HTML, so treat this pairing as my best reading.*
- **Compared designs:** **1.23×–3.83×** higher bandwidth efficiency than GPUs and prior FPGA accelerators for dynamic-allocation LLM inference.
- **KV storage:** about **25%** less (Sec. 5.4), and "up to **25.4%**" in the abstract and conclusion.
- **Dataflow ablation (prefill, multi-head attention throughput):** PartialSkip about **1.14×**, KV reuse about **1.29×**, fused dataflow up to **1.40×**.
- **Arithmetic error:** the FP16 PE variant reports about **0.035–0.064%** error on random inputs, versus **0.410%** for a cascaded FP MAC IP. The paper claims about **57.2%** LUT savings at the same DSP count.
- **Resources (Table 2):**

  | Resource | Used | Share of device |
  |---|---|---|
  | LUT | 1,288,673 | 98.85% |
  | FF | 1,668,477 | 63.99% |
  | DSP | 4,618 | 51.17% |
  | BRAM | 775 | 38.44% |
  | URAM | 512 | 53.33% |

## Limitations and open questions

- **One model family** (Llama-2) at **batch size 1**. There is no explicit limitations section.
- **Accuracy and perplexity** of the skipped model are not reported in the parts I read. The paper relies on SkipGPT's prior results.
- **KV-reuse benefit shrinks with long context** in decode, and **non-consecutive reuse forces serialised scheduling**.
- **HBM-specific.** It relies on many independent HBM ports, very different from a single DDR4 channel.
- **The AXI burst length and port count are not given**, so the burst-efficiency claims cannot be checked against AXI parameters.
- **About 99% LUT use** suggests the design is hard to scale or port.

## What it means for BitSieve

- **Strongly supports BitSieve's central thesis.** For batch-1 LLM inference on an FPGA, the figure of merit is **bandwidth efficiency**, and skipping work only pays off if the **memory layout keeps bursts long and contiguous**. SkipOPU's measured fall from **88.7% to 55.8%** with burst fragmentation is an excellent citation for why BitSieve must keep its 256-B reads contiguous even when it skips bits.
- **A design lesson to copy.** SkipOPU plans its memory traffic *ahead of time* from routing bitmasks and puts reused data on chip. BitSieve likewise knows in advance which weight bits or planes it will fetch. Lay those bits out so that each fetched set fills whole 16-beat bursts, and do not issue sparse, short reads.
- **The port-mapping lesson matches D4.** SkipOPU assigns whole tokens to single HBM ports to avoid cross-port collisions. On the KV260, the equivalent is to assign whole weight streams to HP ports **with the HP1/HP2 shared-P4 effect in mind**: balance the bytes by *DDRC* port, not just by HP port.
- **Scale difference.** SkipOPU has hundreds of GB/s from HBM. BitSieve has at most 19.2 GB/s. SkipOPU's absolute tokens/s are not comparable, but its *efficiency percentages* are. Comparing your achieved/peak ratio (for example 16/19.2 ≈ 83%) with SkipOPU's **88.4–89.1%** is a fair benchmark.
- **The "dynamic skip" idea is related work** for any input-dependent pruning BitSieve does. Cite it as an FPGA precedent showing that data-dependent skipping can keep high bandwidth efficiency with the right memory layout.

## Diagram

```mermaid
flowchart LR
  subgraph PL["U280 FPGA overlay"]
    RT["Fused router plus RMSNorm<br/>skip bitmask per token"]
    PE["Mixed-precision PE array<br/>INT4 x FP16, 4096 DSP"]
    NPE["Nonlinear engine<br/>RoPE SwiGLU softmax"]
    KVB["KV invariance buffer<br/>URAM, reused KV"]
    SCH["Memory scheduler<br/>token-wise port mapping"]
  end
  subgraph MEM["Off-chip memory"]
    HBM["HBM2 ports<br/>weights and current-layer KV"]
    DDR["DDR4"]
  end
  RT -->|"bitmask"| SCH
  RT -->|"bitmask"| KVB
  SCH -->|"long AXI bursts"| HBM
  HBM -->|"weights and KV"| PE
  KVB -->|"reused KV"| PE
  PE --> NPE
  NPE --> RT
  SCH -.-> DDR
```
