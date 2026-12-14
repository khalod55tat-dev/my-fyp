# SISA: A Scale-In Systolic Array for GEMM Acceleration
**Authors / venue / year:** Luigi Altamura, Alessio Cicero, Mateo Vázquez Maceiras, Mohammad Ali Maleki, Pedro Trancoso (Chalmers University of Technology and University of Gothenburg, Sweden). arXiv preprint 2603.29913 (cs.AR), March 2026. No venue is named. · **Link:** https://arxiv.org/html/2603.29913v1 · **Read from:** full text (HTML)

## The problem
Big AI chips such as Google's TPU use one large square **systolic array** (for example 128×128 multiply-accumulate units). That works well when the matrices are big and square. But LLM inference often produces **skewed GEMMs**: one dimension is tiny. The paper cites a median prompt of 12 tokens, giving a GEMM shape like (12, 8192) for Llama3.2-3B in prefill. In decode, the number of rows equals the batch size, which the paper says is capped at roughly 32–64 by latency and KV-cache memory. When only 12 of 128 rows have work, about 90% of the array sits idle but still draws power.

"Scale-out" means adding more arrays; "scale-up" means making one array bigger. SISA's "scale-in" means cutting one array into smaller pieces that can work separately or be joined back.

## Background you need
- **Systolic array.** A grid of processing elements (PEs), each a multiply-accumulate (MAC) unit. Operands enter at the edges and move one PE per clock, so each value is reused by a whole row or column without re-reading memory.
- **Output-stationary (OS) dataflow.** Each PE owns one output element and keeps its running sum locally; only inputs move. Partial sums never travel.
- **GEMM shape (M, K, N).** Output is M×N; K is the reduction length. In LLM linear layers, M = tokens (prefill) or batch size (decode).
- **Power gating.** Cutting the supply to an idle block so it draws no leakage power.
- **EDP (energy-delay product).** Energy × time; lower is better. It rewards designs that are both fast and frugal.
- **BF16.** A 16-bit float format with 8 exponent bits.

## Key idea in one paragraph
Split the 128×128 array into **horizontal slabs** that each span the full width (128 columns) but only part of the height (16 rows). Each slab has its own small activation and weight buffers, so it can run its own tile independently. When a GEMM has more rows, neighbouring slabs can be **fused** vertically, by bypassing a slab's local weight buffer and forwarding weights from the slab above, so they act as one taller array. Fully fused, it behaves like the normal 128×128 array. Unused slabs are power-gated. Small-M GEMMs therefore run as several independent 16×128 tiles in parallel instead of wasting 112 rows.

## How it works — architecture and microarchitecture

### 1. Array organisation
1. 128×128 **BF16 MAC** PEs, split into **8 slabs of 16 rows × 128 columns**.
2. **Why 16 rows:** the slab height is set by off-chip bandwidth. More independent slabs mean more independent tiles, each needing its own operands from memory. The paper reports 8 slabs at BF16 need about 2.3 TB/s, versus up to about 2.8 TB/s for HBM4. Finer slabs would exceed this.
3. **PE internals:** the paper describes them as BF16 MACs with a single output accumulator and gives no more detail.

### 2. Dataflow
- **Output-stationary.** Each PE holds one output accumulator for the whole GEMM. Activations and weights stream through; partial sums stay put. *Why:* when slabs split or fuse, only the input paths need switching; no partial sums have to be rerouted between slabs.

### 3. Operand distribution and buffers
- A partitioned **global SRAM** for activations and weights (8 MB in the area table).
- **Slab-local buffers** at each slab's boundary. Each upper-boundary PE is fed by its own pair of banks (one for activation, one for weight), so a slab can read a full row of operands per cycle without contention.
- A **multi-banked global output buffer** (2 MB in the area table).
- All buffers are **double-buffered**: one half is filled while the other is consumed.
- **Fusion mechanism:** multiplexers at each slab boundary choose between "take weights from my local buffer" (independent mode) and "take weights from the slab above" (fused mode). This is the only change needed to stitch slabs together.

### 4. Power gating
Each slab, including its local buffers, has its own power domain. Unused slabs are switched off. The paper reports power-gating adds 2.7% chip area and extra SRAM adds about 2.74%, about 5.44% total over a TPU-like array.

### 5. Mapping rules (static scheduling)
The paper gives rules that depend on M versus slab height (16) and array height (128):
1. **M ≤ 16:** each slab takes a different slice of N (a different set of output columns, i.e. a different B tile). Up to 8 tiles run at once.
2. **16 < M ≤ 128:** fuse enough slabs to cover M, then tile N across the fused groups.
3. **M > 128:** run full-height 128-row tiles, then handle leftover rows with slab or fused configurations.
4. K is tiled when needed, accumulating partial tiles in place.
There is no automatic cost model beyond these rules.

### 6. Implementation and evaluation set-up
RTL synthesised with Cadence Genus at 1 GHz. The text says "28 nm technology node with the ASAP7 cell library", but ASAP7 is a 7 nm library, so the node is unclear. SRAM from CACTI; performance from an extended SCALE-Sim. Baselines are a TPUv4-like monolithic array and ReDas (a reconfigurable array), all with 10 MB on-chip memory. Workloads: linear-layer GEMMs of Qwen2.5-0.5B/1.5B/7B and Llama3.2-3B, with M swept from 1 to 150.

## Worked example
*Illustrative (my numbers, using the paper's 128×128 / 8-slab configuration).*
Decode with batch M = 8, one layer with K = 2048, N = 1024.
- **Monolithic 128×128 OS array:** one tile covers 8 rows × 128 columns of output. Only 8 of 128 PE rows hold real outputs (6% row use). Covering N = 1024 needs 1024/128 = 8 tiles in sequence.
- **SISA:** each 16-row slab takes one 128-column tile. 8 slabs × 128 = 1024 columns, so all 8 tiles run **at once**. Row use inside each slab is 8/16 = 50%.
- Ignoring fill/drain time and bandwidth limits, SISA finishes in about 1/8 of the time. The paper's reported best case for small M is 8.52×, which matches this intuition, but real numbers depend on pipeline fill and memory.
- If M = 40, SISA fuses 3 slabs (48 rows) per group, giving 2 groups (6 slabs used, 2 power-gated).

## Results the paper reports
- **Versus TPU-like array:** for M ≤ 16, up to 8.52× speed-up and up to 93% EDP reduction. For 16 < M ≤ 64, up to 4.12× and 2.06× speed-up with EDP reductions up to 85% and 65%. For 64 < M ≤ 128, similar speed with up to 18% EDP reduction from power gating; worst case (112 < M ≤ 128) 8.47% *higher* EDP. For M > 128, up to 1.79× speed-up and 46% EDP reduction.
- **Versus ReDas:** up to 2.61× speed-up for 1 ≤ M ≤ 32; ReDas is faster for M ≈ 33–50 (SISA trails by at most 1.36×); up to 1.17× for M > 128.
- **Area/power (Table 3):** array 192.91 mm² and 21.60 nJ/cycle; 8 MB global buffer 22.45 mm²; slab buffers 0.30 mm²; 2 MB output buffer 5.61 mm²; total 221.27 mm², 28.19 nJ/cycle static. The PE array is 87.2% of chip area.

## Limitations and open questions
- Only linear-layer GEMMs are evaluated. Attention, KV cache and non-linear ops are not.
- Only one configuration (8 slabs of 16) is studied.
- Simulation and synthesis only; the technology node statement is inconsistent.
- Needs very high bandwidth (about 2.3 TB/s) to feed 8 independent slabs.
- The mapping is rule-based, not optimised.

## What it means for BitSieve
- **BitSieve already "scales in" by design.** It has 4 slices of 64 lanes, which is a fixed partition rather than one monolithic array. SISA gives the academic vocabulary and evidence for why a sliced array suits small-M (batch-1) work.
- **Batch 1 is SISA's extreme case.** With M = 1, a 2D array wastes all but one row; BitSieve's 1D lanes avoid this completely because each lane computes one output (OS-like) with no idle second dimension.
- **Fuse vs split.** SISA's MUX that chooses "local buffer or neighbour" is a cheap way to let slices share a weight stream. BitSieve could cite it if slices ever cooperate on one long row.
- **Bandwidth sets the slice count.** SISA picks slab height from memory bandwidth. BitSieve should state the same argument: 4 slices × 64 lanes × 2 bits per cycle must match KV260 DDR4 bandwidth.
- **Power gating per slice** is a simple idea to mention for idle slices.
- **Related-work row:** yes, as a general GEMM-array design point (BF16, ASIC, HBM-class), but not an LLM-specific low-bit design.

## Diagram
```mermaid
flowchart TB
  GB["Global SRAM<br/>activations and weights"]
  subgraph S1["Slab 1: 16 x 128 PEs"]
    LB1["Local act and weight banks"]
    PE1["BF16 MAC rows<br/>output-stationary"]
  end
  subgraph S2["Slab 2: 16 x 128 PEs"]
    MX2["Bypass MUX<br/>local or fused"]
    PE2["BF16 MAC rows"]
  end
  S8["Slabs 3 to 8<br/>same structure, power-gated if idle"]
  OB["Global output buffer<br/>multi-banked"]
  CTRL["Static mapper<br/>split or fuse by M"]
  GB --> LB1
  LB1 --> PE1
  GB --> MX2
  PE1 -->|"weights forwarded when fused"| MX2
  MX2 --> PE2
  PE2 --> S8
  PE1 --> OB
  PE2 --> OB
  S8 --> OB
  CTRL -.-> MX2
```
