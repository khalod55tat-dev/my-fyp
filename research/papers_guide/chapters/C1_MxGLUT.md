# MxGLUT: A Reconfigurable LUT-Centric Broadcast Dataflow Accelerator for Mixed-Precision GEMM
**Authors / venue / year:** Weiyu Zhou, Chen Ding, Mingyuan Liu, Hao Jia, Haoming Chu, Lirong Zheng, Ning Ma, Yuxiang Huan, Liangyu Gan, Yukun Feng (University of Macau; Guangdong Institute of Intelligence Science and Technology). arXiv preprint 2607.01607 (cs.AR), July 2026. No venue is named. · **Link:** https://arxiv.org/pdf/2607.01607 · **Read from:** full text (as extracted from the arXiv PDF; one table, Table III, came out garbled, see the Results section)

## The problem
Large language models (LLMs) are often run with **weight-only quantisation**: weights are stored as 4-bit integers (INT4) while activations stay in a small floating-point format, here **FP8** (an 8-bit float with 1 sign bit, 4 exponent bits and 3 mantissa bits, called E4M3). This mix is written **W4A8** or **FP8×INT4**. The cheap way to compute FP8×INT4 is to *dequantise* the weight back to a float and use a normal floating-point multiplier. The paper argues this "reactivates the full FP multiply path" and gives back much of the energy saved by quantisation.

Earlier **lookup-table (LUT)** accelerators such as FIGLUT remove the FP8×INT4 multipliers, but they only handle the linear layers. The attention products QKᵀ and AV are FP8×FP8 (both operands are activations, so neither can be pre-quantised to INT4). FIGLUT sends these to a separate vector processing unit (VPU). The paper reports that FP8×FP8 attention is about 52% of weighted compute for Llama-3-1B at an 8K-token prefill, and that this share grows with sequence length. So leaving attention outside the efficient fabric becomes a bigger loss for long prompts. A second problem is the **dataflow**: prior LUT designs reuse a fixed weight-stationary (WS) dataflow. The paper argues LUT execution is really an *outer product* (one scalar times a vector), so with WS the output matrix is written back to SRAM many times, overflowing SRAM and causing extra external memory access (EMA) in compute-bound prefill.

## Background you need
- **Prefill vs decode.** Prefill processes the whole prompt at once, so it is a matrix-matrix multiply (GEMM) and is compute-bound. Decode produces one token at a time, so it is matrix-vector (GEMV) and is memory-bound.
- **LUT-based multiplication.** If a weight has only a few possible values, you can precompute "activation × every possible weight value" once, store the results in a small table, and then each multiply becomes a table read (a multiplexer, MUX) plus an add. This is a "read-accumulate" (RAC) operation.
- **Binary-coded quantisation (BCQ) and bit-planes.** A 4-bit weight can be split into 4 one-bit planes. FIGLUT-style designs treat each bit as ±1 (bit 0 → −1, bit 1 → +1). For a group of r activations, there are 2^r sign patterns; because a pattern and its negation give opposite sums, only 2^(r−1) need to be stored. With r = 4 that is 8 entries.
- **Dataflows.** In a *weight-stationary* (WS) array each processing element (PE) keeps one weight and the activations and partial sums move. In an *output-stationary* (OS) array each PE keeps one output accumulator and the inputs move past it. A *systolic* array passes data PE-to-PE in a skewed wave; a *broadcast* array sends the same value to a whole row at once.
- **Flush-to-zero (FTZ).** Very small (subnormal) floats are rounded to zero to simplify hardware.

## Key idea in one paragraph
MxGLUT runs both FP8×INT4 linear layers and FP8×FP8 attention on **one** LUT-based fabric. Every GEMM is split into three stages: (i) **build** a small table from the activations, (ii) **query** it with weight bits, (iii) apply a mode-dependent **transform** and accumulate in FP32. For FP8×FP8, the expensive parts of a float multiply (mantissa multiply, normalise, round) are moved into table *construction*, so the per-element runtime work is only a table read, a sign XOR, an exponent add and an FP32 add. Table entries are **broadcast row-wise** to all read-accumulate units, and the array can switch per kernel between output-stationary (used in prefill) and weight-stationary (used in decode). The paper calls this the reconfigurable LUT broadcast (RLB) dataflow.

## How it works — architecture and microarchitecture

### 1. Top level
1. **MxMPU** (mixed-precision compute unit): 64 **MxLPEs** (mixed-precision LUT-based PEs), each containing 64 **RAC** units, so the fabric is a 64×64 grid of RACs.
2. **VPU**: kept, but only for Softmax and LayerNorm. It does no GEMM work.
3. **Memory system:** the paper reports 16 activation, 16 weight and 16 output SRAM macros of 8 KB each, 384 KB total (128 KB per type in the block diagram). Activation and output macros have 128-bit interfaces; weight macros have 32-bit interfaces. Each SRAM has two banks for ping-pong (double) buffering with the DMA engine, so one bank is filled while the other is used.
4. **Interconnect and control:** a 256-bit AXI bus, a DMA engine, an instruction controller and a SoC finite-state machine.
5. **Mode-dependent buses:** the activation bus carries 32 bits (four FP8 values) in FP8×INT4 mode and 8 bits (one FP8) in FP8×FP8 mode. The weight path carries INT4 or FP8.

### 2. Inside one MxLPE
Each MxLPE has a **LUT generator**, a **LUT block**, and 64 **RACs**.

**(a) FP8×INT4 LUT generator (shared).** Four FP8 activations arrive together. Using the BCQ ±1 trick, the generator only computes the 8 unique signed sums (2^(4−1) = 8). It does this with six shared FP8 add/subtract units (SFASUs), reusing partial sums between entries instead of building each entry from scratch. *Why:* the paper reports this shared generator cuts area by 27.23% and power by 36.96% versus the conventional generator from FIGLUT.

**(b) FP8×FP8 LUT generator.** One FP8 activation arrives. The generator unpacks it (1 sign, 4 exponent, 3 mantissa bits), adds the hidden leading 1, and multiplies its mantissa by **each of the 8 possible 4-bit weight mantissas** (1000 to 1111 in binary, i.e. the hidden 1 plus 3 mantissa bits). Each product is normalised and rounded, and the shift amount is recorded. Each table entry is packed into **8 bits**: a 5-bit signed intermediate exponent plus a 3-bit mantissa. The activation's sign is kept aside as metadata. *Why:* the multiply happens once per activation, then is reused by every weight that meets that activation.

**(c) LUT block.** Eight flip-flop LUTs, each 8 bits wide. Each entry has its own FP shifter for bit-plane recombination. The key choice is that each entry is shifted **once** and then broadcast to all 64 RACs, instead of every RAC having its own shifter (as in LUT Tensor Core). This moves shifter cost from "per RAC" to "per entry".

**(d) RAC (read-accumulate) unit.**
- *FP8×INT4 path:* an 8-to-1 MUX picks an entry using the lower 3 bits of the INT4 weight code. A 2-to-1 MUX then uses the top bit to choose the value or its negation (sign symmetry, which is why only 8 entries are stored).
- *FP8×FP8 path:* the 8-to-1 MUX picks an entry using the weight's 3-bit mantissa. A sign XOR (activation sign XOR weight sign) and an exponent adder rebuild an FP8-like product. The exponent bias (7 for FP8) is corrected by sign-extension and addition. Subnormals are flushed to zero. The 2-to-1 MUX is bypassed.
- Both paths feed an **FP32 adder** that keeps FP32 partial sums. The RAC also has local weight and output registers so it can act as WS or OS.

### 3. How weights index the table
Weights are preprocessed off-chip into bit-planes, then regrouped by column into a "reinterpretation matrix". Each element becomes a bit-packed column code that is the LUT index. Results from each bit-plane are shifted left by b and accumulated; the paper uses B = 4 planes for FP8×INT4 and B = 1 for FP8×FP8.

### 4. The RLB broadcast dataflow
- LUT entries are broadcast along a row to all RACs in parallel; weight bit-planes move horizontally.
- The paper's Table I compares latency for an N×N array: systolic WS/OS takes 3N + S − 3 cycles, RLB takes 2N + S − 2 (S is the MAC pipeline depth). Register overhead for distributing data: systolic WS needs 3N(N−1)/2 registers, RLB needs N(N−1)/2.
- **OS mode (prefill):** each RAC keeps one output element and accumulates locally. Only the final FP32 result goes back to SRAM. *Why:* in prefill the output matrix is large and partial sums would otherwise bounce to SRAM once per bit-plane/K-slice.
- **WS mode (decode):** each RAC keeps one weight. Activations are re-streamed across bit-planes and partial sums move between RACs. *Why:* in decode the weights are the large, costly data, so holding them maximises reuse.
- The mode is picked per kernel call at whole-array granularity. The paper says switching overhead is negligible but does not give a cycle count.

### 5. Pipeline
The paper describes three conceptual stages (build, query, transform/accumulate). It does not give a clock-level pipeline depth; S appears only as a symbol in the latency formula.

## Worked example
*Illustrative (my numbers, following the paper's FP8×INT4 scheme with r = 4).*
Take four activations x = (1.5, −0.5, 2.0, 0.25). One bit-plane of four weights has bits (1, 0, 1, 1), read as signs (+1, −1, +1, +1).
1. The generator builds the 8 sums whose first sign is fixed (say "−" for x0), e.g. entry for pattern (−,−,+,+) = −1.5 + 0.5 + 2.0 + 0.25 = 1.25. Patterns starting with "+" are the negatives of these, so they are not stored.
2. Our pattern (+,−,+,+) is the negation of (−,+,−,−) = −1.5 − 0.5 − 2.0 − 0.25 = −4.25. The RAC uses the low 3 bits to select the (−,+,−,−) entry, and the top bit tells the 2-to-1 MUX to negate it: result +4.25. Check: 1.5 + 0.5 + 2.0 + 0.25 = 4.25.
3. The result is shifted for its bit-plane position and added into the FP32 accumulator. Four planes (B = 4) give the full INT4 weights.
One table of 8 entries, built once, serves all 64 RACs in the row, so the four FP8 multiplies per weight group are replaced by one MUX read and one add.

## Results the paper reports
- **Implementation:** Verilog, Synopsys Design Compiler, UMC 28 nm, 200 MHz; power from PrimeTime PX; SRAM/DRAM energy from CACTI; mappings by Timeloop. Synthesis only, not silicon.
- **Workloads:** Llama-3 1B, 3B, 8B; prefill and KV-cache lengths 1K–8K; batch size 64.
- **Arithmetic level:** shared FP8×INT4 generator −27.23% area, −36.96% power versus FIGLUT's.
- **PE level:** up to −56.92% area (FP8×INT4 mode); up to −77.07% (FP8×INT4) and −78.35% (FP8×FP8) power. Versus FIGLUT in FP8×INT4 mode, +31.95% area and +8.23% power to add FP8×FP8 support.
- **Accelerator level:** 0.492 TFLOPS/mm² and 11.58 TFLOPS/W; up to 1.22× area efficiency and 1.65× energy efficiency over the baselines; versus FIGLUT −2.57% area efficiency and −3.34% energy efficiency.
- **Layer level (Llama-3-8B, 2K):** prefill FP8×INT4 up to 2.09× speed-up (0.33× energy); prefill attention up to 2.27× (0.60×); decode FP8×INT4 up to 2.19× (0.54×); decode attention up to 1.24× (0.97×). DRAM is over 93.93% of attention-layer energy.
- **End-to-end:** prefill up to 2.16× speed-up and 0.44× energy versus an FP8 systolic OS array; decode up to 1.49× and 0.71×.
- **Ablations:** versus FIGLUT+VPU, up to 5.94× latency speed-up; picking the right RLB mode versus the wrong one gives up to 3.00× speed-up and 2.10× energy reduction.
- **Accuracy (WikiText-103 perplexity):** Llama-3 1B 13.54 (GPU) → 13.77; 3B 10.94 → 11.07; 8B 7.14 → 7.20; maximum increase 1.70%.
- **Chip summary (Table III):** 3.33 mm², peak 1.638 TFLOPS, 0.9 V. The paper claims 6.15× area efficiency and 1.41× energy efficiency over an ISSCC'23 design, but the table did not extract cleanly, so check those two ratios against the PDF before quoting them.

## Limitations and open questions
- Designed for FP8. The paper says FP16/BF16 are not targeted because wider mantissas grow table cost.
- The FP8×FP8 path stores a rounded 8-bit product, which the paper says adds "a larger perturbation" than FTZ alone; accuracy is checked only by WikiText-103 perplexity.
- Decode attention gains are small (1.24×, 0.97× energy) because single-token QK and AV are GEMV-like and DRAM dominates.
- All results use batch 64. Batch-1 decode, BitSieve's case, is not reported.
- Claims about other formats (FP8×INTx for x = 1–16, E5M2) are not evaluated.
- Baselines are partly built by the authors under equal array size and SRAM.

## What it means for BitSieve
- **Same core trick, different side of the table.** BitSieve broadcasts {0, x, 2x, 3x}, which is a 4-entry "LUT" of activation multiples indexed by a 2-bit weight code. MxGLUT broadcasts 8 entries of signed activation *sums* indexed by a 3-bit code plus a sign bit. Both build the table once and share it across many lanes. This is a strong related-work row: "operand/LUT broadcast to multiplier-free lanes".
- **Shift-once-then-broadcast.** MxGLUT shifts each table entry once before broadcast rather than shifting in each RAC. BitSieve could ask the same question: is the per-bit-plane shift done per lane or once on the bus? Doing it on the bus saves 64 shifters per slice.
- **Integer vs float accumulation.** MxGLUT uses FP32 adders in every RAC; BitSieve uses 24-bit integer accumulators and applies scales afterwards on 4 DSPs per slice. This is a clear, defensible difference: BitSieve's lanes are much cheaper because floats are confined to the scale stage.
- **WS vs OS.** For batch-1 decode MxGLUT chooses WS. BitSieve streams weights and keeps outputs in accumulators, so it is closer to OS. Worth one sentence in the thesis on why OS fits a streaming-weight batch-1 design.
- **Attention.** MxGLUT pulls attention into the LUT fabric; BitSieve keeps it in an online-softmax vector unit (VU). MxGLUT's own decode-attention gains are small (1.24×), which supports BitSieve's choice for batch-1 decode.

## Diagram
```mermaid
flowchart LR
  subgraph MEM["On-chip SRAM 384 KB"]
    ACT["Activation SRAM<br/>FP8"]
    WGT["Weight SRAM<br/>INT4 bit-planes or FP8"]
    OUT["Output SRAM<br/>FP32"]
  end
  subgraph LPE["One MxLPE"]
    GEN["LUT generator<br/>8 entries"]
    LUT["LUT block<br/>8 x 8-bit entries<br/>shift once per entry"]
    subgraph RACS["64 RAC units"]
      MUX["8-to-1 MUX<br/>plus sign or exponent fix"]
      ACC["FP32 adder<br/>WS or OS registers"]
    end
  end
  VPU["VPU<br/>Softmax and LayerNorm only"]
  ACT -->|"4 x FP8 or 1 x FP8"| GEN
  GEN --> LUT
  LUT -->|"row broadcast"| MUX
  WGT -->|"3-bit index plus MSB"| MUX
  MUX --> ACC
  ACC -->|"final FP32"| OUT
  OUT --> VPU
```
