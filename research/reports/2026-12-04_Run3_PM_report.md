# BitSieve Run 3 · 2026-12-04 · PM · DRAM validation of real burst plans with Ramulator 2.1

## Summary
- **Time tracks bytes on the A7-Lite's DRAM.** Real GPT-2 burst plans were run through Ramulator 2.1 (DDR3 ×16). Every tier mode reached the same 96.2–96.3 % of peak as dense INT4. Skipping columns costs no DRAM efficiency at 64 B, 256 B or 1 KB chunks. {4,skip} at B = 2 takes 0.500× the dense time (simulated, real-weight tier maps).
- **Θ > 0 is never free.** In the DRAM model, merging a gap only adds bytes. Θ = 2 makes {4,skip} B = 2 take 1.24× longer than Θ = 0. Θ = 1 does nothing for {4,skip}, because a skipped column always leaves a 2-chunk gap. Merging pays only if each AXI transaction costs ≳ 20 ns and chunks are 64 B on the wide KV260 bus (estimate).
- **The KV260 (DDR4 ×64) loses some efficiency.** With a bank-group-interleaving address map, B = 2 gives 1.90× (ideal 2.0) and B = 1 gives 3.57× (ideal 4.0) at C = 256 B. With the naive row-bank-column map the dense baseline drops to 74 % of peak, which inflates BitSieve to a misleading 4.77×. Baselines must use the best map.
- **Store the nested N1 planes in a separate region per tile.** Interleaving them with N0 needs 2.45× more AXI transactions, is 5 % slower on DDR4, and is 1.40× slower than sep at Θ = 2. BitNest (2026) arrived at the same dual-plane layout independently.
- **Novelty watch.** SpAx (2026) does three-tier read / 2-bit approximation / skip by activation magnitude for offloaded weights on GPUs. BitSieve differs: per token, inside a near-memory FPGA engine, with a budget-exact hardware selector and a bit-plane DRAM layout.

## What I did
1. Built **Ramulator 2.1** from GitHub (the successor of the Ramulator 2.0 Zafri used), with the `LoadStoreTrace` request generator, which keeps the controller queue full.
2. Captured **real per-token activations** from GPT-2 124M (8 decode tokens from 4 FP-sampled sequences) and ran the Ckt-1 hardware budget scan to get per-column tiers for every linear layer.
3. Wrote a **trace generator** for the A2 layout and plan: row tile T = 4C, one C-byte chunk per 2-bit plane, interleaved [S0_j S1_j] per column, need logic per tier, a coalescer that merges gaps ≤ Θ, 4 KB AXI splits, promotion accounting.
4. Swept **DDR3-1600 ×16** (RoBaRaCoCh = MIG ROW_BANK_COLUMN): 11 tier modes, chunk C ∈ {64 B, 256 B, 1 KB}, Θ ∈ {0…4}; 153 configurations.
5. Repeated key points on **DDR3-800 ×16** and **DDR4-2400 ×64** (KV260), with RoBaRaCoCh and MOP4CLXOR (a bank-interleaving map close to MIG's ROW_COLUMN_BANK); 106 more configurations.
6. Added an **estimated** AXI issue-limit model, T = max(T_DRAM, N_txn · t_issue), calibrated from measured FPGA DDR4 data (Galimberti et al.: about 21 ns per single-beat transaction).

Sample: 2 tokens × 12 matrices (layers 0, 5 and 11, all four types) = ¼ of GPT-2's linear weights per token. The LM head is excluded.

## Results
All DRAM numbers are **simulated** (Ramulator 2.1, cycle-level) on **real-weight** GPT-2 tier maps. The t_issue column is an **estimate**.

### Table 1 · DDR3-1600 ×16, C = 256 B, Θ = 0, RoBaRaCoCh
| Mode | Bytes / dense | Time / dense | Speed-up | % of peak | Row-hit | AXI txns | B / txn |
|---|---|---|---|---|---|---|---|
| Dense INT4 | 1.000 | 1.000 | 1.00× | 96.3 % | 99.1 % | 5 184 | 4 096 |
| {4,skip} B = 3 | 0.750 | 0.750 | 1.33× | 96.3 % | 98.9 % | 12 417 | 1 283 |
| {4,skip} B = 2 | 0.500 | 0.500 | 2.00× | 96.3 % | 98.4 % | 13 919 | 763 |
| {4,skip} B = 1 | 0.250 | 0.250 | 4.00× | 96.3 % | 97.7 % | 9 460 | 561 |
| {4,2,skip} B = 2 | 0.500 | 0.500 | 2.00× | 96.3 % | 98.4 % | 23 895 | 444 |
| Nested-sep B = 3 | 0.750 | 0.750 | 1.33× | 96.2 % | 98.7 % | 14 763 | 1 079 |
| Nested-intl B = 3 | 0.750 | 0.750 | 1.33× | 96.3 % | 97.9 % | 36 204 | 440 |

The 96.3 % ceiling is set mainly by refresh. Chunk size made no difference on this platform. DDR3-800 gave the same ratios.

### Table 2 · Θ sweep (time / dense, DDR3-1600, C = 256 B)
| Mode | Θ=0 | Θ=1 | Θ=2 | Θ=3 | Θ=4 |
|---|---|---|---|---|---|
| {4,skip} B = 2 | 0.500 | 0.500 | 0.621 | 0.621 | 0.738 |
| {4,skip} B = 1 | 0.250 | 0.250 | 0.302 | 0.302 | 0.365 |
| {4,2,skip} B = 2 | 0.500 | 0.612 | 0.683 | 0.787 | 0.835 |
| Nested-sep B = 3 | 0.750 | 0.750 | 0.889 | 0.889 | 0.976 |
| Nested-intl B = 3 | 0.750 | 0.750 | 1.242 | 1.242 | 1.259 |

### Table 3 · Platforms and address maps (C = 256 B, Θ = 0; speed-up vs dense INT4 on the same map)
| Mode | DDR3-1600 MOP4 | DDR4-2400 ×64 MOP4 | DDR4 ×64 RoBaRaCoCh |
|---|---|---|---|
| Dense INT4 (% of peak) | 93.2 % | 91.4 % | 74.2 % (weak baseline) |
| {4,skip} B = 3 | 1.33× | 1.31× | 1.41× |
| {4,skip} B = 2 | 1.99× | 1.90× | 2.28× |
| {4,skip} B = 1 | 3.96× | 3.57× (C = 64: 3.36×) | 4.77× |
| Nested-sep B = 3 | 1.33× | 1.29× | 1.42× |
| Nested-intl B = 3 | 1.31× | 1.23× | 1.62× |

### Estimated issue-limited model (DDR4 ×64, MOP4, {4,skip} B = 2)
At t_issue = 21 ns: C = 64 B: Θ = 0 drops to 1.39×, Θ = 2 recovers 1.55×. C = 256 B, Θ = 0: holds 1.90× up to t_issue = 40 ns. On DDR3 ×16, Θ = 0 stays optimal at C ≥ 256 B up to t_issue = 160 ns.

**Caveats:** Ramulator's FR-FCFS controller is not the Xilinx MIG (Li et al. measured 84.5 % on a KV260 with dense W4). t_issue must be measured on the board in Week 6. One GPT-2 sample. LM head, KV-cache and attention traffic not included.

## Design changes
1. **Θ default = 0** for C ≥ 256 B on both boards. Θ > 0 only if measured N_txn·t_issue > T_DRAM. PROMO_EN is an accuracy knob paid in bytes. Θ is counted in whole columns.
2. **Chunk C = 256 B (T = 1024) confirmed.**
3. **N1 placement: separate N1 region per row tile** (sep). Interleaved is rejected.
4. **MIG address map:** bank-(group-)interleaving map on DDR4. Fairness rule: the dense baseline always uses its best map.
5. **Claim wording:** "skipping columns costs no DRAM efficiency on DDR3 ×16 and ≤ 10 % on DDR4 ×64 at B ≥ 1 (simulated)."

## New in this run
- **SpAx** (Kim, Durvasula, Vijaykumar, 2026): https://arxiv.org/abs/2610.02598. Three tiers per column by |x|; closest prior art to C1 at the time; also a strong baseline.
- **BitNest** (Yang et al., 2026): https://arxiv.org/abs/2610.02800. Same nested residual INT8 with separate planes; must be cited for the format.
- **CXL-NDP** (Xie et al., 2025): https://arxiv.org/abs/2509.03377. Precision-scalable bit-plane regions in a CXL memory controller.
- **FPGA DDR4 benchmarking** (Galimberti et al., 2025): https://arxiv.org/abs/2501.15582. Calibration source for t_issue.
- **KV260 LLM decoding at 84.5 % bandwidth** (Li et al., 2025): https://arxiv.org/abs/2502.10659. Dense INT4 baseline to beat on the KV260.
- **Cleaning up the Mess** (Ramulator 2.0 accuracy, 2025): https://arxiv.org/abs/2510.15744. Supports our simulation method.
- **Ramulator 2.1** (Luo et al., 2026): https://arxiv.org/abs/2606.13844 · repo https://github.com/CMU-SAFARI/ramulator2 · Ramulator 2.0: https://arxiv.org/abs/2308.11030
