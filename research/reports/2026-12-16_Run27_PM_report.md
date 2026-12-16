# BitSieve Run 27 · 2026-12-16 · PM · RTL block 9: the LM-head top-K tracker (`rtl/bs_topk.sv`)

## Summary
- **The LM-head top-K tracker is now RTL.** It is bit-exact with the golden top-K, both the set and the descending order, in **58 / 58 runs**. These include 20 runs on real Qwen3-0.6B head screens: S2.0 with K = 512 (normal mode), S2.0 Gumbel keys with K = 128, and N3.0 with K = 128. The runs used random stream gaps and random result back-pressure. All 7 planted faults are caught [sim].
- **It keeps up with the real head.** On 5 positions × 3 modes the RTL insert count equals an exact replay of the heap rule (1 286–1 662 inserts per token at K = 512; 420–592 at K = 128). The reduce stalls (7.9–10.2 k cycles per token at K = 512) all fall inside tile periods, so **the last tile is never late** [sim].
- **Three numbers in A3 §6.6 changed:**
    - fill is 1 row per cycle (was 4), and this is hidden in the first tile;
    - an insert takes log2K + 1 cycles: 8 at K = 128 (as Run 12 assumed) but **10 at K = 512**;
    - the sorted output (K extract-min steps, in the golden order that HEAD_CRC uses) costs **5.3 k cycles ≈ 21 µs per token at K = 512**, exposed after the last tile. That is ≈ 0.13 % of a 62 tok/s token [sim + est].
- **Cost (Yosys estimate, not Vivado):** ≈ 2.6 k LUT, 1.2 k FF and 2 RAMB36 at K ≤ 512, with 13 LUT levels. Two RTL changes got it there: a read-address register without reset, so that the RAM maps to block RAM (it was 64 RAM64M8 with ≈ 4.9 k LUT), and three parallel compares in the sift step (18 → 13 levels) [est].

## What I did
- **Decision (unattended):** I took the main item that Run 26 named next, the top-K tracker RTL (A3 §6.6). The Gumbel noise unit and the bs_core integration (the topk_en path) are the next item.
- **RTL** `rtl/bs_topk.sv` (block 9; plain SV-2012, `rst_n`, valid/ready, FAULT 1–7):
    - **Input side.** A beat register takes the reduce beat (4 rows, rows 1024τ + y_row + 16k). Each lane gets a key {y + 2^35, ~row} (54 b). Rows ≥ n_rows are the last tile's padding and are ignored.
    - **Pre-filter.** Each key is compared with the root (the heap minimum) when the beat is accepted. A stale threshold only lets extra candidates through, because every FIFO key is compared again with the live root when it is popped.
    - **FIFO.** 8 entries; all candidates of a beat are pushed at once, or the beat waits (this wait is the reduce stall).
    - **Heap.** The root is a register. Nodes {2p, 2p+1} share one 108-b word at address p − 1 of a simple dual-port RAM. Sift-down handles one level per cycle: read the children's pair, compare, write the parent, read the next pair.
    - **Phases.** Fill (1 row/cycle) → Floyd heapify → run (pop → heapreplace) → K extract-min steps, written min → o_base + K − 1 … max → o_base. The output words use the Run-12 topk.hex format ([57:40] row, [39:0] ok).
- **Testbench** `sim/2026-12-16_run27_topk_rtl/sv/tb_topk_rtl.sv`:
    - It drives the stream in the RTL reduce order, with the tile period (S2.0: 4 418 cycles, N3.0: 6 443; Run 18), random valid gaps and random result-ready, and puts garbage in the padding rows.
    - It checks that each result address is written exactly once and that every word equals topk.hex.
    - `run_sv.sh` modes: syn / stress / real / realbb / faults / ci.
- **Vectors** `gen_vectors.py`:
    - 8 synthetic cases (random 20 000 rows with a partial last tile, ascending K = 128 / 512 where every row inserts, descending, all-equal, extremes with K = 2 and 16, 600 rows with K = 512);
    - the Run-12 `topk_real` / `topk_ties` and Run-14 `topk_gumbel_real` vectors, unchanged;
    - 15 new **real** cases. Hidden states come from the FP Qwen3-0.6B on two prompts of my own (an English sentence about Johor Bahru and a Python function), at positions 4 / 19 / 37 and 18 / 35. They go through the golden front-end and the Run-16 uniform-S head planes, as S2.0 / K 512, S2.0 + golden segmented-ROM Gumbel keys (T = 1) / K 128, and N3.0 / K 128.
- **Other:** the Yosys estimate (`synth/`); `analyse.py`, which also replays the heap rule in reduce order to get inserts per tile; `charts.py`; diagram `tools/runs/r27_fig1.py`; CI gains 3 positive and 7 negative checks (`scripts/ci_sv.sh`).
- **Gotcha** (noted for later runs): `pip` now installs `tokenizers` 1.0.0, which has no `Tokenizer.encode`. Pin `tokenizers==0.21.1`.

## Results
**T1: real head screens** [sim: Icarus RTL; real Qwen3-0.6B head; 5 positions per mode; golden = behavioural model in row order]

| mode | inserts per token, RTL (min / mean / max) | golden | reduce stall cycles, RTL | golden | fill | heapify | sorted output (exposed) | last-tile delay |
|---|---|---|---|---|---|---|---|---|
| S2.0, K = 512 (normal) | 1 286 / 1 528 / 1 662 | 1 283 / 1 525 / 1 661 | 7 943 / 9 267 / 10 214 | 9 226 | 519 | 1 104 | **5 326** | **0** |
| S2.0 Gumbel, K = 128 | 429 / 528 / 592 | 420 / 522 / 579 | 1 822 / 2 215 / 2 484 | 2 689 | 135 | 298 | 1 082 | 0 |
| N3.0, K = 128 | 431 / 488 / 556 | 424 / 480 / 546 | 1 841 / 2 134 / 2 352 | 2 602 | 135 | 300 | 1 080 | 0 |
| S2.0, K = 512, back-to-back tiles | same | | 8 310 / 9 711 / 10 689 | | | | 5 326 | — |

- The golden count differs from the RTL by < 1 % only because the golden model visits rows in index order. An exact replay in reduce order gives the RTL count in every case (asserted in `analyse.py`).
- 90 % of the inserts fall in the first 7–19 tiles of 149 (Figure R27.3): Qwen3's frequent tokens have low ids, as Run 12 found.

**T2: insert cost** [sim, ascending synthetic input, every row after the fill is an insert]: **7.98 cycles at K = 128, 9.98 at K = 512** = log2K + 1. Run 12 sized the FIFO for ≤ 8 cycles. At K = 512 the real stalls are still hidden, but the margin is smaller.

**T3: regression** [sim]

| set | runs | result |
|---|---|---|
| synthetic + Run-12/14 vectors, back-to-back | 11 | 11 PASS |
| stress: random valid gaps 30 %, result ready 40 %, o_base 100, 3 seeds | 27 | 27 PASS |
| real, with tile period / back-to-back | 15 + 5 | 20 PASS |
| planted faults 1–7 × 4 cases | 28 | each fault caught by ≥ 1 case (17 FAIL) |

The faults are: F1 tie-break ignores the row; F2 FIFO pop without re-compare; F3 right child ignored; F4 heapify skips node K/2; F5 ascending output order; F6 padding rows not masked; F7 FIFO overflow. F2 and F4 are caught only by the all-equal case, which is in CI for that reason.

**T4: Yosys 0.33** [est, `synth_xilinx -family xcup`, not Vivado]

| version | LUT (logic) | FF | RAM | LUT levels |
|---|---|---|---|---|
| first RTL (address register with reset, min-child → compare) | ≈ 4.9 k | 1.1 k | 64 RAM64M8 | 18 |
| **final, LK = 9 (K ≤ 512)** | **≈ 2.6 k** | **1.2 k** | **2 RAMB36E2** | **13** |
| final, LK = 7 (K ≤ 128) | ≈ 5.1 k (RAM kept in LUTRAM) | 1.1 k | 16 RAM64M8 | 12 |

13 levels is above the ≈ 10 that the other blocks keep. The likely path is pre-filter compare → candidate mask → FIFO push; this is in BACKLOG.

**Caveats.**

- The tracker was tested alone, with a behavioural reduce-stream driver. It is not yet wired into `bs_core`: the topk_en path, single-word scratchpad writes, and DONE after the output are still missing.
- The real hidden states come from the FP model on two own prompts, not from the Run-17 at-spec capture. The tracker only sees integer keys, so this does not affect the bit-exactness check, only how representative the load numbers are.
- Per-token µs is an estimate at 250 MHz.

## Design changes
A3 edited in the project and in the repo `docs/`: version line, §6.6 new "RTL (Run 27)" bullet, §10 Run-27 kit, §11 item 4, §12.
- **Fill at 1 row per cycle** instead of 4. One write port suffices; 519 cycles at K = 512, inside the first tile.
- **Insert = log2K + 1 cycles** (10 at K = 512). The Run-12 "≤ 8" holds only for K ≤ 128.
- **Heap layout:** root register + sibling-pair RAM (2 RAMB36 at K ≤ 512).
- **Output:** K extract-min steps in the golden descending order, 5.3 k cycles exposed at K = 512 (≈ 21 µs per token [est]). I kept the sorted order because HEAD_CRC and the golden vectors are defined on it. Two ways to hide the cost are in BACKLOG: let pass 2 consume the rows as they are extracted, or dump the heap unsorted (K/2 cycles) and define HEAD_CRC over row-sorted order.
- No interface change to blocks 1–8.

## New in this run
- **TRINE** (Oh et al., arXiv 2603.22867): an FPGA engine (U50 / ZCU104) with an in-stream top-k for token pruning, built as a bitonic network plus a small merge sorter, up to k = 256. It is the closest FPGA top-k unit I found. Their sorter suits wide per-cycle inputs. Our stream has only ≈ 1 % candidates after the pre-filter, so a heap with a threshold is far cheaper. https://arxiv.org/abs/2603.22867
- **VitaLLM** (Lin & Chang, arXiv 2605.00320): an edge LLM accelerator with a "comparison-free" top-K. It buckets the scores, finds the cut bin with a prefix scan, and uses priority encoders, which is the same idea as our front-end budget scan. A histogram-threshold top-K would need two passes over the head screen (store or recompute), so it does not fit the tracker. It is a related-work row. https://arxiv.org/abs/2605.00320
- **Pipelined heaps for line-rate priority queues:** Bhagwan & Lin (INFOCOM 2000) and Ioannou & Katevenis (IEEE/ACM ToN 2007). They put one heap level per pipeline stage with per-level memories, which gives one insert per 1–2 cycles. This is the upgrade path if the insert load ever outgrows log2K + 1 cycles (larger K, Gumbel at high T). https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/infocom2000-1.pdf · https://ics.forth.gr/sites/default/files/carvfiles/heap/pipeHeap_ioan_ton07.pdf
- **Re-used:** Qrita (2602.01518) and SonicSampler (2607.20475) from Run 12 came up again in the search. Their GPU top-k/top-p selects from a small candidate set, as our tracker does. BASIL (2612.19859) still could not be found or verified, so it is not cited.

<!-- FIGURES -->

## What I need from Khalid
- **Nothing blocking.**
- **For the 19–20 Dec merge:** Run 27 adds only new files (`rtl/bs_topk.sv`, `sim/2026-12-16_run27_topk_rtl/`) plus a CI block.
- **If you run Vivado on the blocks:** please include `bs_topk.sv` (LK = 9). Check that the pair RAM becomes 2 RAMB36 (or 3 RAMB18) and whether the 13-level path meets 250 MHz.
- **For Dr Arnidza:** a 2.6 k-LUT, 2-BRAM unit keeps the 512 best of 151 936 vocabulary rows bit-exactly while the engine streams the head. The work is hidden behind the engine except a 21 µs sorted output [sim + est].

## Next steps
1. Wire `bs_topk` into `bs_core`: the topk_en path from descriptor w0, y to the tracker, single-word scratchpad writes, DONE after the output. Test with a synthetic multi-tile head through tb_core.
2. The Gumbel noise-unit RTL (Speck32/64 + segmented ROM + scale + sat36) in front of the tracker, against the Run-14 vectors.
3. A pipeline register to bring bs_topk from 13 to ≤ 10 LUT levels.
4. The Week-3 digest on Saturday 19 Dec (PM run).

## Sources
- TRINE: https://arxiv.org/abs/2603.22867
- VitaLLM: https://arxiv.org/abs/2605.00320
- Bhagwan & Lin, Fast and Scalable Priority Queue Architecture for High-Speed Network Switches (INFOCOM 2000): https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/infocom2000-1.pdf
- Ioannou & Katevenis, Pipelined Heap (Priority Queue) Management (IEEE/ACM ToN 2007): https://ics.forth.gr/sites/default/files/carvfiles/heap/pipeHeap_ioan_ton07.pdf
- Qrita: https://arxiv.org/abs/2602.01518 · SonicSampler: https://arxiv.org/abs/2607.20475
- Floyd's heap construction (Floyd, "Algorithm 245: Treesort 3", CACM 1964): https://doi.org/10.1145/355588.365103
