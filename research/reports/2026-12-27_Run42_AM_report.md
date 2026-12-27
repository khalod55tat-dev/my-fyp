# BitSieve Run 42 · 2026-12-27 · AM · Tile-height follow-ups: dispatcher strides, cycle budget, engine model checked against the RTL

## Summary
- **The rank-unit engine model now reproduces the RTL.** Once it models the bench's memory (the Run-12 BFM) and the bs_core dispatch order (ORD 1), it matches 15 real Qwen3-0.6B RTL runs within 0.5 % (mean error 0.19 %) [sim]. Run 41's open gap (the RTL 7 % slower than the model at h 128) came from two places: a longer effective latency in the bench (≈ 100 cycles, i.e. ≈ 400 ns, against 300 ns in the model) and the missing ORD 1 (up to 6 % on the single-tile o matrix).
- **16 outstanding reads per HP port are enough for the NM2 table** up to 600 ns latency: Qwen3-0.6B at N = 8 gives 336.9 tok/s (O 16) against 339.6 (O 32) at 600 ns. Run 39 gave 341.3, and with ORD 1 the figure is 344.9 [sim]. A single matrix at h 128 with single-column runs does lose 8 % (500 ns) to 14 % (600 ns). Run 41's proposal that rank units need ≥ 32 outstanding reads is therefore not adopted.
- **RTL:** the `bs_dispatch` tile strides are now computed once at start. All 30 Run-41 runs pass with cycle counts identical to Run 41, and Yosys puts the block at 11 → 10 LUT levels [sim / est].
- **Verification:** the tile-height testbench has an optional cycle budget (`+CYCMAX`). FAULT 17, which leaves results correct and only costs cycles, now fails in 3 of 4 runs. Two positive runs and one negative run were added to CI part 2 (21 positive, 4 negative, 0 unexpected locally).

## What I did
Main item: the top unchecked near-memory BACKLOG item, "Tile-height follow-ups (new, Run 41)". This run covers parts (a), (c) and (d); part (b), hs in the board layer, moves to the next run. It is not a Saturday, so there is no digest (Week 5 digest: Sat 2 Jan PM). The push check was OK and no catch-up was needed (Run 41 is complete at c48081a). Decisions taken unattended are given in each step below.

1. **(a) Dispatcher strides** (`rtl/bs_dispatch.sv`): nstr = d_in·512 ≫ hs and sstr = d_in·8 ≫ hs are registered at start, and the tile-offset update is a plain 32-b add. FAULT 5 still halves the N0/N1 stride. Lint: 0 warnings.
2. **(c) Cycle budget:** `tb_core41.sv` gains `+CYCMAX=<n>` (FAIL if the matrix takes more cycles). `sim/2026-12-27_run42_tile_followups/cycle_budget.csv` holds the Run-41 cycles of every case, seed and BFM setting. `sv/run_sv.sh` runs the 30 Run-41 runs with the budget set to 1.03 × Run 41 and reports whether each count is identical. Faults 5 / 16 / 17 / CTL 15 each run on 4 cases. I chose 3 % slack rather than exact equality so that a simulator update does not break CI; exact equality is still reported (column SAME / DIFF).
3. **(d) Model check and the O / L study:**

    - `nm_cycle42.py`: the Run-39 engine model plus a BFM memory mode (per-port service, AR acceptance 90 %, latency uniform 40–160 cycles, RVALID 95 %, `pipe` = fixed RTL cycles per read) and ORD 1 (largest unit first once the plan is complete). DDR mode equals Run 39 exactly (self-test).
    - `calib_bfm.py`: fits `pipe` to the 7 real O-16 runs and checks the fit on the 8 O-32 / 64 runs, which were not used for fitting.
    - `lat_sweep.py`: L13 o at h × O × L.
    - `nm2_o42.py`: the Run-39 NM2 table at O ∈ {16, 32} × L ∈ {300, 500, 600} ns, with ORD 1.

4. **Yosys** (`synth/`): bs_dispatch at Run 41 vs Run 42, ORD 0 and ORD 1.
5. **CI** (`scripts/ci_sv.sh`, part 2): 2 positive tile-height runs with a budget, and FAULT 17 with a budget as a negative run.

## Results

### RTL regression [sim, Icarus 12, Run-12 BFM]
| set | runs | PASS | cycles = Run 41 |
|---|---|---|---|
| synthetic, nominal (16 cases seed 1 + 3 seed 2, 2-descriptor chains) | 19 | 19 | 19 |
| synthetic shifted, harsh BFM | 4 | 4 | 4 |
| real Qwen3-0.6B (L0 qkv h 128, L13 o h 1 024–128, L13 gate;up h 512, L27 down h 256) | 7 | 7 | 7 |

| planted fault (with budget 1.03 × Run 41) | runs FAIL |
|---|---|
| FAULT 5 (N0/N1 tile stride halved, now in the start register) | 4 / 4 |
| FAULT 16 (router ignores hs) | 4 / 4 |
| FAULT 17 (drain always 256 addresses; results correct) | **3 / 4** (h 512 case: 8 440 vs budget 8 453, +2.8 %; all 4 differ from Run 41) |
| FAULT_CTL 15 (y tile stride stays 1 024) | 4 / 4 |

CI part 2 (local, 2 CPUs): 305 s, 21 positive / 4 negative, 0 unexpected [meas].

Yosys 0.33, bs_dispatch [est, not Vivado]: ORD 0 went from 328 LUT / 242 FF / 11 levels to 328 / 243 / **10**, and ORD 1 from 473 / 320 / 11 to 473 / 321 / **10**. The remaining 10-level path is the ping-pong window compare τ ≤ tiles_done + 1 into the grant. Registering that compare would cost a cycle per grant, so I left it.

### E2: engine model against the RTL [sim]
| case | h | RTL cycles | Run-39 model (DDR 300 ns, plan order) | BFM memory, plan order | BFM + ORD 1 (pipe 2) |
|---|---|---|---|---|---|
| L0 qkv N3.0 | 128 | 29 003 | −11.2 % | +0.5 % | **+0.2 %** |
| L13 gate;up N3.5 | 512 | 47 038 | −4.8 % | +0.2 % | **−0.1 %** |
| L13 o N3.0 | 1 024 | 14 857 | +1.3 % | +6.1 % | **+0.2 %** |
| L13 o N3.0 | 512 | 14 436 | −0.9 % | +3.5 % | **+0.2 %** |
| L13 o N3.0 | 256 | 14 242 | −2.7 % | +1.9 % | **−0.1 %** |
| L13 o N3.0 | 128 | 15 293 | −10.2 % | +0.9 % | **+0.2 %** |
| L27 down S2.5 | 256 | 18 102 | −4.5 % | −0.5 % | **−0.5 %** |

Check runs that were not fitted (O 32 / 64; Run 41 ran them above the HP limit): L0 qkv h 128 27 063 / 27 104 against 27 062 / 27 077 in the model; L13 o h 1 024 / 256 / 128 errors between −0.4 % and +0.4 %. Over all 15 runs: **MAE 0.19 %, max 0.50 %**. `pipe` is the only fitted number (2 cycles per read; MAE 0.25 % at 0, 0.99 % at 12).

### E4: what 16 outstanding reads cost (L13 o, one engine, calibrated model, DDR, ORD 1) [sim]
| h (mean read) | O | 300 ns | 500 ns | 600 ns | 800 ns |
|---|---|---|---|---|---|
| 1 024 (16.0 beats) | 16 / 32 | 14 194 / 14 195 | 14 294 / 14 295 | 14 344 / 14 345 | 14 444 / 14 445 |
| 256 (13.5) | 16 / 32 | 13 547 / 13 643 | 13 668 / 13 757 | 13 793 / 13 807 | 14 675 / 13 907 |
| 128 (9.8) | 16 / 32 | 13 576 / 13 502 | **14 642 / 13 602** | **15 568 / 13 652** | 18 477 / 13 907 |

A port needs about latency × 1 beat per cycle of data in flight. With 16 reads of 9.8 beats on average, the loss starts between 400 and 500 ns at h 128, and at 800 ns at h 256. O = 8 is already too few at 500 ns for every h (h 1 024: 15 686 cycles).

### E3: NM2 table with O and L (ctx 512, serial 16.2 GB/s link, row slices) [sim; 8B = proxy activations]
| variant | Qwen3-0.6B N3.0, N = 1 → 8 | 0.6B dense INT4 N = 8 | Qwen3-8B N3.0, N = 1 → 8 |
|---|---|---|---|
| Run 39 (O 16, 300 ns, plan order) | 62.2 → 341.3 | 315.4 | 5.4 → 38.9 |
| O 16, 300 ns, ORD 1 | 62.6 → 344.9 | 315.5 | 5.4 → 39.2 |
| O 16, 500 / 600 ns | 62.5 / 62.4 → 340.0 / 336.9 | 312.4 / 310.7 | 5.4 → 39.1 / 39.1 |
| O 32, 300 / 500 / 600 ns | 62.6 / 62.5 / 62.4 → 346.0 / 341.6 / 339.6 | 307.3 / 304.3 / 302.7 | 5.4 → 39.2 / 39.1 / 39.1 |

Caveats:

- In the NM2 table only o and down use h 128, and most of their column runs are ≥ 2 columns (16-beat reads), so the O limit costs ≤ 1.5 % per token.
- In DDR mode one FCFS queue serves all 4 ports. With O 32, dense INT4 becomes 2–4 % *slower*, because a slice runs ahead and the matrix tail grows. This is a property of the model's queue; the real HP arbitration may not show it.
- The board's real HP latency is still unmeasured. Published values are ≈ 280 ns (Marjanović) and ≈ 500 ns plus SmartConnect (Restuccia et al., ZCU102).

## Design changes
- `rtl/bs_dispatch.sv`: tile strides registered at start (no interface or cycle change). A3 §6.3 tile-height bullet edited.
- A3 §9 Run-39 table: note on the model check and the O / L sensitivity. §10 Run-42 kit, §11 item 9, §12 dated line. Edited in the repo `docs/` and in the project.
- **Not adopted:** a requirement of ≥ 32 outstanding reads for rank units (the Run-41 proposal). The cost is ≤ 1.5 % at N = 8 for latency ≤ 600 ns [sim]. Rank-unit hardware with longer latency than that would need it, so the requirement is now stated as a condition: O × mean read length ≥ latency in cycles.
- Verification: `tb_core41 +CYCMAX`; CI part 2 +2 positive / +1 negative.

## New in this run (papers)
- **DuoPD** (Han, Choi, Yoon, Park, Kim, Seoul National University, arXiv 2610.26131, https://arxiv.org/abs/2610.26131). One PNM unit on the logic die of each HBM4 stack, sharing the TSVs with the GPU through a forwarding path. The *whole decode phase* runs in PNM (sequence-parallel over the KV cache with a small softmax all-reduce), while the GPU does prefill: 1.46–2.23× throughput on GPT3-175B [their sim]. Why it matters: it is a recent example of the A4 direction (decode memory-side, host does what needs the whole vector), at HBM rather than DIMM level. It also supports our choice of attention by kv head per unit with an (m, l) merge at the host for n_kv < N (BACKLOG).
- **KARAT** (Ham, Bae, Lee, Jeon, Kim, POSTECH, arXiv 2608.03555, https://arxiv.org/abs/2608.03555). LPDDR5X devices with general-purpose PNM cores run the sparse-attention indexer (score / select / gather / attend), while GPUs keep the projections: 2.09–6.13× throughput per TDP [their sim]. Why it matters: it is a counter-design to ours, with the KV side in memory and the weights on the host. It is also a reference for a "select then fetch" step done memory-side, which is what our front-end scan does for weight columns.
- **Li et al., "Optimizing Memory Performance of Xilinx FPGAs under Vitis"** (HUST, arXiv 2010.08916, https://arxiv.org/abs/2010.08916, preprint). Measured on an Alveo U280: throughput grows roughly linearly with the number of outstanding AXI transactions, while burst length matters little when a request is issued every cycle. Why it matters: it is independent FPGA evidence for the E4 rule (outstanding reads × read length must cover the latency) and the reason the KV260 prototype keeps 16 outstanding 256-B reads per port.
- Seen but not read: Duet (arXiv 2612.35933, "harmonizing compute and memory demands for LLM decoding"). The fetch service's rate limit blocked the page twice; I will check it in a later run before citing it.

## Figures
<!-- FIGURES -->

## What I need from Khalid
- Nothing new for this run. The Vivado OOC results (INPUTS request 1) are still the most useful input. When the board is up, one AXI read-latency measurement on an HP port (an ILA on ARVALID → RVALID) would fix the L value that E3 / E4 now sweep.

## Next steps
1. Tile-height follow-up (b): hs in the board layer (`rtl/board/bs_dcheck.sv` range check n_tiles·h, `sw/bs_case.h`, Verilator bench cases at h 512 / 128).
2. fp16 Y writer at the reduce output (A4 §7.2).
3. Toolflow per-unit packing (A4 §3), then NM4 (link emulator).

## Sources
- Run-9 latency references: Restuccia et al., IEEE TC 2023, https://retis.santannapisa.it/~a.biondi/papers/ToC22-intc.pdf; AMD HP-port traffic shaping, https://xilinx-wiki.atlassian.net/wiki/spaces/A/pages/688128001/Traffic+Shaping+of+HP+Ports+on+Zynq+UltraScale
- DuoPD, https://arxiv.org/abs/2610.26131 · KARAT, https://arxiv.org/abs/2608.03555 · Li et al., https://arxiv.org/abs/2010.08916
- Run 26 ORD 1 (largest unit first): `sim/2026-12-16_run26_matrix_tail/`; Run 39 NM2: `sim/2026-12-25_run39_nm2_ranks/`; Run 41 tile height: `sim/2026-12-26_run41_tile_height/`
