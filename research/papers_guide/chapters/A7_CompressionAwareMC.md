# Reimagining Memory Access for LLM Inference: Compression-Aware Memory Controller Design

**Authors / venue / year:** Rui Xie, Asad Ul Haq, Linsen Ma, Yunhua Fang, Zirak Burzin Engineer, Liu Liu, Tong Zhang (Rensselaer Polytechnic Institute; Wiseburn Da Vinci Science) · arXiv 2503.18869v3 [cs.AR], 21 April 2025; no peer-reviewed venue named · **Link:** https://arxiv.org/html/2503.18869 · **Read from:** full text

## The problem

LLM inference is limited by how many bytes the memory can deliver per second and how many bytes it can hold. The paper gives two examples: Llama 3.1 405B weights are about 750 GB, and for Llama 3.1 8B at long sequence lengths the KV cache can be over 90% of the memory footprint. Lossy methods (pruning, quantization, mixture-of-experts) save memory but can hurt accuracy. Lossless compressors such as LZ4 and ZSTD do not change accuracy, but they work poorly on floating-point tensors stored the normal way: the paper reports LZ4 saves 0% on BF16 weights of Llama 3.1 8B and ZSTD saves 20.6%; on KV caches, LZ4 saves 0% and ZSTD 0.9–6.5%.

The paper asks: can the **memory controller** of an AI accelerator rearrange data so that compression works, and so that lower-precision reads move fewer bytes, without changing the compute units or the software?

This paper is the predecessor of A6 (CXL-NDP / TRACE) by the same group. A7 places the logic in the on-chip memory controller of an accelerator; A6 moves it into a CXL memory device.

## Background you need

- **Memory controller.** The block that turns read/write requests from compute units into DRAM commands (activate row, read column, precharge). It sits between the compute fabric and DRAM.
- **Floating-point layout.** BF16 = 1 sign + 8 exponent + 7 mantissa bits. Neighbouring weights have similar exponents, but in a normal layout those exponent bits are interleaved with noisy mantissa bits, so a compressor cannot see the pattern.
- **Bit-plane disaggregation.** Gather bit i of many values into plane i. Exponent planes then look like long runs of the same bits, which compress well.
- **LZ4 / ZSTD.** Common lossless compressors. LZ4 is fast but simple; ZSTD compresses better but costs more logic.
- **KV cache structure.** Keys and values are stored token by token. Within one *channel* (one position in the hidden vector), values across tokens are similar, but token-major storage scatters a channel's values.
- **Exponent delta.** Store each exponent as its difference from a base exponent β for that channel. Small differences mean mostly-zero high bits.
- **MoDE-style router.** A router that picks, per component (e.g. per expert), which precision to use.

## Key idea in one paragraph

Put two cheap data transforms inside the memory controller. First, **bit-plane disaggregation**: store same-position bits of many values together, so exponent bits sit side by side and a standard compressor finds the redundancy; and so a reduced-precision read can fetch only the high planes. Second, for the KV cache, **cross-token clustering and de-correlation**: gather the same channel across n tokens, subtract a per-channel base exponent, and shuffle into bit-planes. The compute units still see normal BF16 tensors, because the controller undoes the transforms on reads.

## How it works — architecture and microarchitecture

### Blocks in the controller

1. **Bit-plane aggregator.** A crossbar or shuffle network that routes incoming bits into plane-specific buffers, typically 1–4 KB each. It also de-shuffles on the way back. Why buffers: a compressor needs a reasonably large block to find patterns.
2. **Compression engine.** LZ4, ZSTD or custom IP, for both encode and decode. It compresses each plane once a full block has been assembled.
3. **Metadata header.** A compact header per block holds things such as partial-plane indices (where each plane starts). For KV blocks, one base exponent per channel is stored.
4. **Channel-wise KV aggregator.** Buffers a batch of n tokens and rearranges them so each channel's values are contiguous.
5. **Small integer subtractor.** Computes δ(t, j) = Exponent(k(t, j)) − β_j, where β_j is the minimum or most common exponent for channel j. β_j goes to a per-channel metadata buffer.
6. **Bit-plane shuffle network.** Splits deltas and mantissa bits into planes.
7. **Control logic and buffers.** Handle block I/O (2 KB or 4 KB in the RTL; 4 KB in the evaluation), schedule reads and writes, and interface with the DRAM controller.

The paper does not detail address mapping, pipeline depth or a separate decompression engine; decompression is part of the compression engine.

### Write path (weights)

1. Compute fabric writes BF16 weights.
2. Aggregator shuffles a block's bits into 16 planes.
3. Each plane is compressed; header records plane offsets.
4. Compressed block is written to DRAM.

### Write path (KV cache)

1. Buffer n new tokens.
2. Rearrange channel-major.
3. Subtract β_j from every exponent in channel j.
4. Shuffle deltas and mantissas into planes; compress; store β_j in the header.

### Read path

1. Identify whether the request is for weights or KV.
2. If reduced precision is requested, select only the needed high-order planes. The paper's example: the top 8 planes of BF16 for an FP8 view.
3. Fetch and decompress those planes using the header.
4. For KV, rebuild exponents as β_j + δ(t, j) and undo the transforms.
5. Rebuild standard floating-point words and return them.

### Dynamic quantization on top

- **KV:** pages of 16 tokens. More important pages stay in BF16, less important ones drop to FP8 or FP4 (fetch fewer planes).
- **Weights:** a MoDE-style router sets precision per component; router layers stay BF16.

## Worked example

*Illustrative numbers, mine.* Key channel j over n = 4 tokens has BF16 exponents 124, 125, 124, 126.

- Choose β_j = 124 (the minimum). Deltas δ = 0, 1, 0, 2. These need only 2 bits instead of 8.
- In plane form, delta bit-planes 7 down to 2 are all zeros for all four tokens. A compressor turns each all-zero plane into a few bytes.
- The sign plane might be 1, 1, 1, 1 if all values are negative, which also compresses well.
- Mantissa planes look random and stay roughly the same size.
- For an FP8-style read, the controller reads only the sign, delta and top mantissa planes and skips the low mantissa planes entirely.

## Results the paper reports

- Raw compression (Table I, no transform; Llama 3.1 8B / Gemma 2 2B / Mistral 7B / OPT 13B / Mixtral 8×7B): the paper reports weights LZ4 0.0 / 11.5 / 0.0 / 0.0 / 18.0%, ZSTD 20.6 / 23.0 / 17.3 / 19.4 / 21.3%; KV (BookSum) LZ4 0% for all, ZSTD 6.5 / 2.9 / 0.9 / 2.0 / 3.8%.
- KV with the proposed transforms (Llama 3.1 8B, 32 layers, 4 KB blocks): the paper reports overall footprint −44.8% (WikiText) and −46.9% (BookSum); overall ZSTD ratio 1.21 → 1.81 (WikiText) and 1.33 → 1.88 (BookSum); best single-layer ratio 2.69 (ZSTD) and 2.31 (LZ4) on WikiText.
- Weights (Table III, ZSTD): the paper reports Llama 3.1 8B BF16 ratio 1.34 (25.2% lossless), FP8 1.09 (8.3% lossless, 54.1% total), INT4 1.01 (0.9%, 75.2% total). Llama 3.1 70B BF16 1.34 (25.6%); Mixtral BF16 1.32 (24.4%).
- Dynamic KV quantization (Table II, Llama 3.1 8B, BookSum perplexity): the paper reports full KV 10.49; sliding window (64 tokens) 14.33; Quest top-5 pages BF16 12.49; dynamic 5 BF16 / 3 FP8 / 2 FP4 11.87; dynamic 5 BF16 / 5 FP8 11.60.
- DRAM (DRAMSim3, 4 channels per module, 10 ×4 DDR5-4800 devices per channel): the paper reports access-energy reduction up to 29.9% (BF16: 27.8% Llama 8B, 25.9% 70B, 29.9% Mixtral); Mixtral BF16 model load latency 705.90 → 495.06 ms (30.0%); Llama 3.1 70B BF16 910.58 → 674.73 ms (25.9%).
- Hardware (Table IV, 7 nm PDK, 2 GHz, 32 lanes, 512 Gb/s per lane, about 2 TB/s total): the paper reports, for 32 lanes, LZ4 1.81 / 2.42 / 4.83 mm² and 2.23 / 2.83 / 5.25 W for 16,384 / 32,768 / 65,536-bit blocks; ZSTD 2.67 / 3.28 / 5.69 mm² and 4.36 / 4.97 / 7.38 W.

## Limitations and open questions

- **Weight gains are small after quantization.** About 25% for BF16, under 10% for FP8, about 1–2% for INT4. For BitSieve-style INT4/INT8 weights, the compression part brings little.
- **Simulation and synthesis only.** DRAM results from DRAMSim3; area and power from synthesis; no end-to-end inference speed on real hardware.
- **Dynamic quantization shown on one model and one dataset**, and the MoDE conversion needed LoRA fine-tuning and router calibration.
- **Pipeline, address mapping and decompression throughput are not detailed.**
- **Precision is per page or per component**, chosen by policy, not per element per token from activations.

## What it means for BitSieve

- **Cite as the origin of "bit-plane layout inside the memory controller"** for LLMs, alongside its follow-up A6. It argues the same point as BitSieve: data layout below the compute units decides how many DRAM bytes a precision choice actually costs.
- **Differences:** A7 is floating-point and compression-centric. BitSieve is integer (4-bit and nested 8-bit), uncompressed, and its precision choice is per column, per token, under an exact byte budget. A7's per-page KV precision is a coarse cousin of BitSieve's per-column weight precision.
- **Useful negative result:** the near-zero lossless gain on INT4 weights (0.9–2.1%) is evidence that BitSieve is right not to add a compressor; the saving must come from *not reading* bits, which is what the skip/4-bit/8-bit tiers do.
- **Borrow:** the DRAMSim3 energy methodology (energy per access with and without plane-aligned reads) is a model for an energy section in Khalid's thesis; the 4 KB block and per-block header idea could inform how BitSieve stores per-group scales next to its planes.

## Diagram

```mermaid
flowchart TB
  CF["Compute fabric<br/>sees normal BF16"]
  subgraph MC["Compression-aware memory controller"]
    KA["Channel-wise KV aggregator<br/>buffer n tokens"]
    SUB["Exponent delta<br/>minus base beta_j"]
    BA["Bit-plane aggregator<br/>shuffle network, 1-4 KB buffers"]
    CE["Compression engine<br/>LZ4 / ZSTD, encode + decode"]
    HD["Block header<br/>plane offsets, beta_j"]
    CL["Control logic<br/>plane select for FP8/FP4 view"]
  end
  subgraph DR["DRAM"]
    BL["Compressed bit-plane blocks<br/>4 KB"]
  end
  CF -->|"KV write"| KA --> SUB --> BA
  CF -->|"weight write"| BA
  BA --> CE --> BL
  CE --> HD
  CF -->|"read, precision"| CL
  CL -->|"fetch needed planes"| BL
  BL -->|"decompress, unshuffle"| CE
  CE -->|"rebuilt BF16"| CF
```
