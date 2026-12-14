# On-Device Qwen2.5: Efficient LLM Inference with Model Compression and Hardware Acceleration
**Authors / venue / year:** Maoyang Xiang, Ramesh Fernando, Bo Wang (Singapore University of Technology and Design). arXiv:2504.17376v1, 24 Apr 2025. No peer-reviewed venue is listed on the page. · **Link:** https://arxiv.org/html/2504.17376v1 · **Read from:** full text (arXiv HTML). The paper is short and leaves out many hardware details. Where it is silent, this guide says so.

## The problem
Small LLMs such as **Qwen2.5-0.5B** (0.5 billion parameters) are meant for phones and embedded boards. Even so, running one on a low-power Arm CPU is slow. The authors profile a pure software version on the KV260's Arm Cortex-A53 cores (the PS). They report that **multiply-accumulate (MAC) operations take 91.61% of the latency**. In their Table I, the FFN gate+up projections alone take 51.08%. The model also takes 988 MB in its original form, which is a lot for an edge board.

The paper therefore asks two things. First, how to shrink the model without losing much accuracy. Second, how to move the MAC-heavy part onto the FPGA fabric while leaving the rest on the CPU. This "hybrid" split is a common, practical starting point for student and contest-style KV260 projects.

## Background you need
- **PS / PL** on the Zynq UltraScale+ (see B1). The PS is the Arm CPU complex and DDR controller. The PL is the programmable fabric.
- **AWQ (Activation-aware Weight Quantization).** Weights are stored as INT4 in groups. Each group has a scale and a zero point: w ≈ scale × (q − zero). AWQ picks scales so that the roughly 1% of "salient" weights, those that see large activations, are protected. The paper's Fig. 2 shows that keeping only 1% of salient weights in FP16 gives accuracy similar to the original model.
- **Group size (GS).** How many weights share one scale/zero. Smaller groups give better accuracy but more metadata bytes.
- **Prefill vs decode.** Prefill processes the prompt (matrix × matrix). Decode generates one token at a time (matrix × vector). The paper mentions this difference but gives no decode-specific schedule.
- **llama2.c.** A minimal single-file C implementation of LLaMA inference. The authors' software is in C and cites it.
- **NEON/SIMD.** The Arm CPU's vector instructions. The software baseline is compiled with -Ofast and SIMD.

## Key idea in one paragraph
Compress Qwen2.5-0.5B with AWQ INT4 at a **group size of 64**. The paper chose 64 instead of the default 128 because it scored better on the WNLI benchmark. Pack weights, scales and zeros into a custom memory block called **AWQ_MACRO**, laid out in 128-bit strips, so the fabric can stream them over **four 128-bit AXI channels** into **four MACRO_MAC units**. Each unit unpacks INT4 values, dequantises them and multiplies them in a PE (processing element) array with an adder tree. Everything else (RMSNorm, RoPE, SiLU, attention bookkeeping) stays on the Arm CPU. The paper reports a 55.1% smaller model and a co-simulated decode rate of 5.1 tok/s, up from 2.8 tok/s.

## How it works — architecture and microarchitecture

### 1. SoC partition (PS vs PL)
- **PS (Arm Cortex-A53):** runs the C inference program (llama2.c style). It does RoPE, RMSNorm and SiLU-multiply. The text says MAC results go back to the PS "for non-linear operation computation". The paper does not describe how softmax and attention are split.
- **PL:** only the matrix-multiply (MAC) work, at **200 MHz**.
- **Why this split:** the profile shows MACs are about 92% of time (Amdahl's law). Speeding up only the MACs gives most of the benefit for the least hardware design effort.

### 2. Model compression and memory format
1. Quantise with AutoAWQ to INT4 at GS = 64. The paper reports the model shrinks from **988 MB to 443.81 MB** (55.1%).
2. Build **AWQ_MACRO** blocks. Each packs **GS × 8 quantised weights** with **8 scales and 8 zeros**, so one macro serves 8 groups (8 output rows or 8 slices).
3. Store weights, scales and zeros as **128-bit strips**, zero-padded to fill. Each strip matches one AXI beat. This way the fabric receives whole, aligned words and never needs to re-align data that crosses word boundaries.

### 3. Streaming over four AXI channels
- The paper's Fig. 4 shows the "order of loading AWQ_MACRO to the MAC units using 4 AXI channels".
- **Four 128-bit AXI channels** stream data "directly into custom-designed MACRO_MAC units", one channel per unit.
- The paper does not say which physical HP ports these are, or give burst sizes or buffer depths.

### 4. Inside one MACRO_MAC unit
1. **Unpacking unit.** Splits each 32-bit word into **8 INT4 chunks** using shifts and bit masks. Scales stay in FP16 at this stage.
2. **PE array.** The text says "an 8×8 Processing Elements (PE) array". Each PE **subtracts the zero point and multiplies by the scale** (dequantisation), then multiplies by the activation.
3. **Adder tree.** Reduces the PE outputs into partial sums.
4. **Pipeline.** The text says the design uses "a pipelined architecture to exploit parallelism".
5. **Numerics.** All MACs run in **FP32**. The paper says this is because the KV260 lacks lower-precision float support. In practice the DSP48E2 has no native float, so FP32 here is built from DSPs plus LUTs.

Note an inconsistency in the paper. The text describes an 8×8 PE array, while Table II reports a "4-MAC_MACRO accelerator" using 384 DSPs. Read it as four units that each contain a PE array, but the paper does not state the exact PE count per unit.

### 5. One decode token (reconstructed)
1. The PS computes the embedding and RMSNorm in software.
2. For each projection (QKV, output, gate/up, down), the PS triggers the PL. AWQ_MACRO blocks stream from DDR over 4 AXI channels into the unpack, dequantise, PE array and adder-tree pipeline. The partial sums return to the PS.
3. The PS applies RoPE, attention and softmax, SiLU-multiply and residuals.
4. The paper does not describe instructions or the control interface, LM head or sampling.

## Worked example
*Illustrative (my arithmetic).*
- **Fabric-side bandwidth ceiling:** 4 channels × 128 bit × 200 MHz = 102.4 Gbit/s = **12.8 GB/s**. That is below the KV260's 19.2 GB/s DDR peak (which the paper cites). Running the fabric at 200 MHz therefore caps the reachable bandwidth at about 67% of DDR peak, even before any other loss.
- **Bytes per token:** the compressed model is 443.81 MB. Reading all of it once at 12.8 GB/s takes about 34.7 ms, a ceiling near 29 tok/s. Reading it at 19.2 GB/s takes 23.1 ms, about 43 tok/s.
- **Reported 5.1 tok/s** ⇒ about 196 ms per token ⇒ an effective ~2.3 GB/s if every byte were read once per token. That is roughly 12% of DDR peak. So this design is **not** bandwidth-bound. The time goes into FP32 compute, the PS-side software (non-linear operations, attention), and PS↔PL hand-offs.
- **Metadata cost of GS = 64 (illustrative):** per 64 weights (32 bytes) there is an FP16 scale (2 bytes) plus a zero. That is about 6–9% extra bytes versus about 3–5% at GS = 128.

## Results the paper reports
- **Board:** Xilinx Kria KV260. PL at 200 MHz. The paper cites 19.2 GB/s DDR bandwidth.
- **Model:** Qwen2.5-0.5B, AWQ INT4, GS = 64.
- **Accuracy (WNLI):** 64.79% baseline → 61.97% compressed.
- **Size:** 988 MB → 443.81 MB (55.1% reduction; the abstract says 55.08%).
- **Speed:** 2.80 tok/s baseline → **5.10 tok/s**, marked as **co-simulation, not measured on the board**.
- **Score metric** (theirs): 0.4·accuracy + 0.2·memory + 0.2·prefill + 0.2·decode, each normalised. The baseline scores 0.40 and the compressed design 0.55.
- **Resources (4-MAC_MACRO):** DSP 384 (30%), FF 110,405 (47%), LUT 96,553 (82%). BRAM/URAM and power are not reported.
- **Profiling (PS-only):** 15,952 µs total, with 14,650 µs in MAC. FFN gate+up 8148 µs (51.08%), FFN down 4651 µs (29.15%), QKV 1815 µs (11.38%), output projection 839 µs (5.26%). These rows do not sum exactly to the stated totals.

## Limitations and open questions
- **The throughput is simulated**, not measured. Treat 5.1 tok/s as an estimate.
- FP32 MACs throw away the main FPGA advantage, cheap low-precision integer arithmetic. They also cost 82% of LUTs for little speed.
- The fabric clock (200 MHz) with 4 × 128-bit ports cannot reach DDR peak (my arithmetic).
- Non-linear operations and attention run on a slow in-order Arm core, and each layer needs PS↔PL round-trips.
- The group size was chosen on one small benchmark (WNLI). No perplexity is given.
- Missing: BRAM/URAM, power, prefill numbers, port mapping and control scheme. The "baseline" row is not clearly defined.

## What it means for BitSieve
- **A weak but relevant baseline.** It is the same board and a small model of the kind BitSieve might run (Qwen-family). It is useful to show that a naive hybrid PS/PL W4 design reaches only about 12% of DDR bandwidth (my estimate), while bandwidth-tuned designs (B1, B2) reach 85–94%. Do not present it as state of the art, and always note "co-simulation".
- **What to match:** if BitSieve evaluates on Qwen2.5-0.5B or a similar small Qwen model, report the same accuracy or perplexity plus size plus tok/s, so this paper becomes a directly comparable row.
- **What to avoid:** float multipliers in the datapath, and a fabric clock too slow for 4 × 128 bits to cover 19.2 GB/s. With 4 slices × 64 lanes fed by 4 × 128-bit ports, BitSieve needs ≥ 300 MHz to match DDR peak, or wider/faster port use.
- **Idea worth borrowing:** pack all metadata into AXI-word-aligned strips (AWQ_MACRO). BitSieve's per-column masks and plane descriptors should likewise be padded to 128-bit beats so each slice receives aligned words.
- **Small-model note:** for a 0.5B model the embedding / LM-head matrix is a large share of the bytes. BitSieve's column-skip budget should state whether it also covers the LM head.

## Diagram
```mermaid
flowchart LR
  subgraph PS["PS - Arm Cortex-A53, C program"]
    SW["llama2.c-style runtime<br/>RMSNorm, RoPE, SiLU,<br/>attention bookkeeping"]
    DDR["DDR4<br/>AWQ_MACRO blocks<br/>INT4 GS=64 + scales + zeros"]
  end
  subgraph PL["PL - 200 MHz"]
    UNP["Unpacking unit<br/>32b word to 8 x INT4"]
    PE["PE array<br/>zero-subtract, x scale,<br/>FP32 multiply"]
    TREE["Adder tree<br/>partial sums"]
  end
  DDR -->|"4 AXI channels x 128b"| UNP
  UNP --> PE
  PE --> TREE
  TREE -->|"MAC results"| SW
  SW -->|"start next projection"| UNP
```
