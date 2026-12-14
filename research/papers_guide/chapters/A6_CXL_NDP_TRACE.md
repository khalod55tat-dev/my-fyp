# TRACE: Unlocking Effective CXL Bandwidth via Lossless Compression and Precision Scaling (versions 1–2: "Amplifying Effective CXL Memory Bandwidth for LLM Inference via Transparent Near-Data Processing", system named CXL-NDP)

**Authors / venue / year:** Rui Xie, Asad Ul Haq, Yunhua Fang, Linsen Ma, Zirak Burzin Engineer, Liu Liu, Tong Zhang (Rensselaer Polytechnic Institute; Engineer at Wiseburn Da Vinci Science) · arXiv 2509.03377 [cs.AR]; v1 September 2025, v3 dated 30 January 2026; no venue named · **Link:** https://arxiv.org/html/2509.03377v3 (also opened https://arxiv.org/html/2509.03377v1) · **Read from:** full text (v3 read in two parts covering all sections; v1 read for its CXL-NDP block list and end-to-end numbers)

Note on naming: the user's list calls this paper "CXL-NDP". That is the system name in v1. In v3 the same design is renamed **TRACE** and the evaluation is updated. Numbers below say which version they come from.

## The problem

Big LLMs, and especially their KV caches at long context, no longer fit in a GPU's high-bandwidth memory (HBM). One way to add capacity is **CXL memory**: extra DRAM attached over Compute Express Link. CXL gives lots of capacity, but much less bandwidth than HBM. Once part of the weights or KV cache spills to CXL, decoding becomes limited by the CXL link and the device's DRAM.

Two obvious fixes do not work well:
1. **General lossless compression** (LZ4, ZSTD) on the raw tensors saves little. The paper reports ZSTD saves about 17–23% on BF16 weights and only 0.9–6.5% on KV caches; LZ4 often saves 0%.
2. **Reading lower precision** (e.g. FP8 instead of BF16) normally still moves whole 16-bit words, because each value's bits are stored together.

## Background you need

- **CXL (Compute Express Link).** A cache-coherent interconnect built on PCIe. **CXL.mem** lets a host load and store to memory on a device as if it were ordinary memory. A **Type-3 device** is a memory expander: DRAM plus a controller, no general compute.
- **Near-data processing (NDP).** Putting simple logic next to the memory so data is transformed before it crosses the slow link.
- **BF16 format.** 1 sign bit, 8 exponent bits, 7 mantissa bits. Exponents of nearby values are similar, so the exponent bits are very compressible if they are grouped together.
- **Bit-plane disaggregation.** For a block of m values of B bits each, store plane P_i = bit i of all m values. Same idea as BitSieve's planes, but at 1-bit granularity.
- **Lossless vs lossy.** Lossless compression gives back exactly the original bits. Precision scaling (dropping mantissa planes) is lossy, but chosen by the host.
- **MSHR.** Miss-status holding register; tracks outstanding memory requests.
- **FR-FCFS.** "First-ready, first-come-first-served", a standard DRAM scheduler that prefers requests hitting an already open DRAM row.
- **Row buffer / tRCD / tCL.** A DRAM opens a row into its row buffer (tRCD delay) and then reads a column from it (tCL delay). Reading within an open row is cheap; opening new rows is expensive.

## Key idea in one paragraph

Keep the CXL.mem interface unchanged, but change how the *device* stores data internally. Store every tensor block as bit-planes, channel-major. For KV caches, first group many tokens per channel and replace each exponent by its difference from a per-channel base exponent, so the planes are mostly zeros. Then ordinary LZ4/ZSTD compress these planes well. Because the planes are separate, the same layout also lets the host read a lower-precision "view" of the same data just by using a different address alias; the controller then fetches only the sign, top exponent and top mantissa planes. Fewer bytes come out of DRAM and cross the link, which raises *effective* bandwidth.

## How it works — architecture and microarchitecture

All logic is in the CXL device's memory controller. The host sees normal memory.

### Blocks (v3 Fig. 11; v1 Fig. 9)

1. **Request front-end.** Parses CXL.mem reads and writes. Decodes whether the address is in the **base region** (full precision, lossless) or an **alias region** (reduced precision). For aliases it makes a **plane mask** that travels with the request. v1 gives it a 64-entry MSHR.
2. **Metadata management (Plane Index).** For each 4 KB block, a 64 B entry maps the logical block to its planes, DRAM rows and codec tags. The paper reports 1.56% capacity overhead. Entries live in device DRAM, with a subset cached on-chip (v1: a 2 MB, two-bank SRAM). On a miss, one extra DRAM read fetches the entry.
3. **Write buffer / SRAM staging buffer.** Collects n tokens, merges cache-line writes into 4 KB blocks, performs the channel-major transpose and the exponent-delta step.
4. **KV aggregator and bit-plane shuffle network** (named in v1). Reorders KV by channel and splits bits into planes.
5. **Codec complex.** 32 parallel lanes doing compression, decompression and the inverse transform at line rate. v1 reports each lane sustains 512 Gb/s at 2 GHz (2 TB/s total). The inverse shuffle is a hardware network on the read path.
6. **Plane-aware DRAM scheduler.** Per-bank plane FIFOs (v1: 4–8 KB) and row-buffer prioritization (v1: FR-FCFS). Issues bursts that stay within one plane stripe, so unneeded planes' rows are never opened.
7. **Bypass path.** Incompressible blocks skip the codec.
8. **On-device rounding.** Round-to-nearest using optional **guard planes**, before sending data back.

### Data layout

- **Weights:** bit-plane pack and compress each 4 KB block directly. No delta step.
- **KV cache:** buffer n tokens → transpose to channel-major → subtract a per-channel base exponent to get small deltas → bit-plane pack → compress.
- **Precision view:** an alias selects sign plane + top r_E exponent planes + top r_M mantissa planes, plus optional guard planes d_E, d_M for rounding. The controller does *not* look at the values to decide; the host picks precision by address (pointer arithmetic), with no sideband signals.

### Write path

1. Host writes cache lines (e.g. new KV entries).
2. Staging buffer accumulates n tokens / a 4 KB block.
3. Transpose to channel-major, compute exponent deltas (KV only).
4. Shuffle into bit-planes.
5. Compress each plane (or bypass), write to DRAM, update the Plane Index.

### Read path (step by step)

1. Front-end decodes base vs alias address; makes the plane mask.
2. Metadata cache lookup; on a miss, one DRAM read for the Plane Index entry.
3. Scheduler issues plane-aligned DRAM bursts for the masked planes only.
4. Codec lanes decompress those planes.
5. Reconstruction: guard-plane rounding, zero-fill missing low planes.
6. Inverse transform (identity for weights, transpose back for KV).
7. Return standard 64 B cache lines over CXL.

### Pipeline and cost (v3 Section IV-E)

Pipeline stages: F (front-end), M (metadata), S (scheduler), tRCD, tCL, B (burst). The paper reports load-to-use latency of 71 cycles (35.5 ns) for a plain CXL controller, 84 cycles with generic compression (GComp), 89 cycles (44.5 ns) for TRACE, and 76 cycles for incompressible blocks on the bypass path.

## Worked example

*Illustrative numbers, mine.* A 4 KB block holds 2,048 BF16 values = 16 planes of 2,048 bits (256 bytes each).

- **Full read:** 16 planes × 256 B = 4 KB, before compression. If the sign and 8 exponent planes compress well (say 4:1) and the 7 mantissa planes don't, compressed size ≈ 9 × 64 B + 7 × 256 B = 576 + 1,792 = 2,368 B.
- **FP8-like alias** (sign + 4 exponent + 3 mantissa planes): read 5 × 64 B + 3 × 256 B = 1,088 B, about a quarter of the raw 4 KB.
- With bit-packed storage, the same FP8 view would still read the whole 4 KB.

## Results the paper reports

- Lossless compression with TRACE layout (v3 abstract and IV-C): the paper reports BF16 weight footprint −25.2% (LLaMA 3.1 8B, ratio 1.34×), and BF16 KV footprint −44.8% (WikiText) and −46.9% (BookSum), with ZSTD ratios 1.81 and 1.88 vs 1.21 and 1.33 for generic compression. Per-layer KV ratio peaks at 2.69×.
- Under INT4 weights, the paper reports lossless savings of only 0.9% (total 75.2% vs BF16); on Mixtral, savings taper to 19.6% (FP8) and 17.9% (INT4).
- Throughput, GPT-OSS-120B-MXFP4 (analytic model, link 512 GB/s per direction, device DDR 256 GB/s, f_rd = 0.2): the paper reports all designs at 68.99 tok/s up to 64K context; at 128K, 16.28 (CXL-Plain) → 68.99 tok/s (4.24×); at 196K about 8.21 → 32.03 (3.90×); at 256K 5.49 → 16.28 (2.97×).
- GPT-OSS-120B BF16: at 128K the paper reports 40.29 tok/s for TRACE vs 10.97–11.30 for baselines (about 3.6×).
- DRAM (DRAMSim3): the paper reports up to 29.9% lower weight-read DRAM energy for per-expert precision, Mixtral load latency 705.90 → 495.06 ms (30.0%), and up to 40.3% lower DRAM energy for per-head/per-neuron precision on OPT 30B (heads at 4.8 bits: 118.9 → 70.8 pJ per weight).
- Hardware (ASAP7 7 nm, 2 GHz, 0.7 V): the paper reports area 3.91 / 6.66 / 7.14 mm² and power 9.0 / 21.4 / 22.4 W for CXL-Plain / CXL-GComp / TRACE, i.e. +7.2% area, +4.7% power and +6.0% load-to-use latency over GComp, sustaining 256 GB/s device-side.
- v1 (CXL-NDP), end-to-end: the paper reports LLaMA 3.1 70B on one H100 with a 256 GB CXL tier runs "+43% faster" at 65K tokens in 5 bit/weight mode, and extends usable context by 87% (the baseline exhausts the tier at about 105K tokens). v1 Table V: 32-lane LZ4 (65,536-bit block) 4.83 mm² and 5.25 W; ZSTD 5.69 mm² and 7.38 W.

## Limitations and open questions

- **Throughput is from a first-order bytes-per-token model**, not a cycle simulation; no queuing effects; assumed bandwidths and f_rd = 0.2.
- **Lossless gains on weights are modest** (about 20–25% for BF16) and almost vanish for INT4.
- **Precision choice is coarse and host-driven.** The host picks a precision per address range (per expert, head or neuron), not per element per token. The controller does not look at activations.
- **No accuracy results for the reduced-precision views** were found in v3.
- **Needs allocator/runtime support** to use the alias addresses.
- Hardware is a synthesis study at 7 nm; numbers are relative to a compression-enabled baseline.

## What it means for BitSieve

- **Same layout insight, placed in the memory controller.** TRACE shows that a bit-plane layout lets a memory system read "fewer planes = fewer bytes" and that a **plane-aware scheduler** that keeps bursts within one plane stripe saves DRAM energy (rows of unneeded planes are never opened). This supports BitSieve's choice of a plane layout tuned to DRAM bursts.
- **Differences:** TRACE's precision choice is static per address region and made by the host. BitSieve's is per column per token, made in hardware from the activation, under an exact byte budget. TRACE targets BF16/FP8 floats and lossless compression; BitSieve targets integer weights and does not compress.
- **Cite for:** the DRAM-level argument (energy and row activations, DRAMSim3 numbers) and the idea of "precision by address alias", which is a clean interface BitSieve could mention for software control.
- **Borrow:** per-bank plane FIFOs and row-buffer-aware ordering are ideas for BitSieve's burst-list replay across 4 AXI HP ports, e.g. ordering bursts so consecutive ones hit the same DRAM row. TRACE's latency breakdown by pipeline stage (F, M, S, tRCD, tCL, B) is a good template for presenting BitSieve's own latency.

## Diagram

```mermaid
flowchart LR
  H["Host CPU/GPU<br/>CXL.mem load"]
  subgraph DEV["CXL Type-3 device controller"]
    FE["Request front-end<br/>base or alias, plane mask"]
    MD["Plane Index metadata<br/>64 B per 4 KB block, SRAM cache"]
    SC["Plane-aware scheduler<br/>per-bank plane FIFOs"]
    CD["Codec complex<br/>32 lanes LZ4/ZSTD"]
    RC["Rounding with guard planes<br/>inverse transpose"]
    WB["Write staging buffer<br/>transpose + exponent delta"]
  end
  subgraph DRAM["Device DDR"]
    PL["Compressed bit-planes<br/>sign, exponent, mantissa"]
  end
  H -->|"read address"| FE --> MD --> SC
  SC -->|"only masked planes"| PL
  PL --> CD --> RC
  RC -->|"64 B cache lines"| H
  H -->|"write"| WB --> CD
  CD -->|"compressed planes"| PL
```
