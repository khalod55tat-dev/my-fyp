# BitSieve research run 9 · 7 Dec 2026 · AM · Cycle-level model of the KV260 engine

## Summary
- **A cycle-level model of the KV260 build now gives tok/s from real plans.** On Qwen3-0.6B (8 real decode tokens), nested N3.0 takes 11.59 ms per token for the 112 layer matrices against 14.59 ms for dense INT4 (1.26×; the byte ratio is 1.33×). With the INT8 LM head that is **46.6 vs 40.9 tok/s (1.14×)** [sim, engine only]. The earlier estimate was 48.7 vs 42.1.
- **The LM head is now the bottleneck:** at INT8 it takes 9.85 ms, **46 % of an N3.0 token**. With INT4 heads the gain grows to 60.4 vs 51.1 tok/s (1.18×). This confirms the LM-head study as the next item.
- **The RTL must keep 16 reads of 256 B in flight per HP port.** With 4 (the A3.1 minimum) the engine reaches only 66 % of the ideal at 300 ns HP latency; with 16 it holds 90 % up to 800 ns [sim].
- **The KV260 is balanced:** 4 HP ports (16 GB/s) ≈ the DDR4's sustained 16.2 GB/s. Any DRAM inefficiency of sparse reads therefore costs time, and more slices do not help (8 slices: −0.8 %). Under a pessimistic DRAM model the N3.0 gain falls to 1.03× per token.
- Spec fixes (A3 §3, §6.1, §6.3, §6.6, §9): 256-B reads, 16 outstanding, look-ahead unit claim, pass 2 at 4 columns/cycle, reduce at 4 rows/cycle, and a note that HP1 and HP2 share a DDR-controller port. Solid redraw **S5 → F2** done.

## What I did
1. **Real plans for 8 tokens.** `sim/2026-12-07_run9_cycle_model/capture.py`: an FP forward of `model/qwen3np.py` on two prompts (the Run-8 English paragraph and a short Python function), with the inputs of all 112 linear groups at the last 4 positions of each prompt. The A3.1 golden model (`model/golden/bitsieve_a3.py`: `front_end`, `plan`, `units`) turns each token's activations into the exact work units and read lists.
2. **Cycle-level model** `model/cycle/bitsieve_cycle.py` (reusable). It is a discrete-event model with one event per 256-B read, at a PL clock of 250 MHz.
    - **HP ports:** each port issues ≤ 1 read per cycle, with at most O reads in flight. The PS slices bursts longer than 16 beats, so the engine issues 16-beat reads directly. The HP issuing capability is a 4-bit field (≤ 16) ([AMD wiki](https://xilinx-wiki.atlassian.net/wiki/spaces/A/pages/688128001/Traffic+Shaping+of+HP+Ports+on+Zynq+UltraScale)).
    - **DRAM:** one shared FCFS DDR4 server, plus a penalty for each read that starts a new run (a proxy for row misses).
    - **Lanes:** each slice takes ≤ 1 beat per cycle.
    - **Scale stage:** a 256-cycle drain, with ping-pong banks (STALL_SCALE).
    - **Dispatch:** dynamic group dispatch without a tile barrier (Run 8).
    - **Front-end:** overlapped (A3 §6.1).
    - **Matrix end:** the last tile's reduce.
3. **DRAM calibration** (`calib.py`). The run-start penalty (3.77 ns) is fitted so that N3.0 loses 3.25 % against dense, as Ramulator 2.1 showed in Run 3. Without any refit, the same value predicts 0.950 for S2.0; Run 3 measured 0.95. Three DRAM bounds:
    - optimistic: 91.4 % of peak, no penalty;
    - nominal: 84.5 % of peak (measured on a KV260 by Li et al.) plus the calibrated penalty;
    - pessimistic: 84.5 %, 28 ns per run start (tRP + tRCD), 600 ns HP latency.
4. **Experiments** (`study.py`, ≈ 2.5 min on 1 CPU):
    - E1: operating points × DRAM bounds, plus the INT8 / INT4 LM head;
    - E2: outstanding reads O ∈ {1 … 32} × HP latency L ∈ {100 … 800 ns};
    - E3: ablations (claim rule, half-group units, reduce and pass-2 rates, drain length, slice count);
    - E4: per-group loss breakdown;
    - E5: the A7-Lite.
    - Charts: `charts.py`; tables: `tables.py` → `tables.md`.
5. **Diagrams:**
    - R9.1, the cycle model (format F6, `tools/runs/r9_fig1.py`);
    - S5 v2, the DRAM layout (format F2, `tools/solid_v2/s5_layout_f2.py`), with addresses from the golden-model packer.

## Results
All numbers are **simulated** (cycle-level model) on **real** Qwen3-0.6B plans and byte counts. They are engine only: VU time between matrices is not modelled.

### E1: tok/s on the KV260

| Point | MB (layers) | Ideal ms at 16 GB/s | Layers ms (opt / **nom** / pess) | Port utilisation | + INT8 head, tok/s (opt / **nom** / pess) | + INT4 head, tok/s | + INT8 head + 1.8 ms attention |
|---|---|---|---|---|---|---|---|
| Dense INT4 | 223.6 | 13.98 | 14.58 / **14.59** / 14.67 | 0.99 | 40.9 / **40.9** / 40.8 | 51.1 | 38.1 |
| **N3.0** | 168.6 | 10.54 | 11.41 / **11.59** / 13.96 | 0.94 | 47.0 / **46.6** / 42.0 | 60.4 | 43.0 |
| N3.5 | 196.1 | 12.26 | 13.14 / **13.29** / 15.60 | 0.95 | 43.5 / **43.2** / 39.3 | 54.8 | 40.1 |
| Per-layer 3.5 b/w (Run 7) | 196.1 | 12.26 | 13.13 / **13.28** / 15.60 | 0.95 | 43.5 / **43.2** / 39.3 | 54.8 | 40.1 |
| S2.5 | 141.1 | 8.82 | 9.65 / **9.85** / 12.19 | 0.93 | 51.3 / **50.8** / 45.4 | 67.5 | 46.5 |

- **LM head:** INT8 157.5 MB → 9.85 ms; INT4 79.3 MB → 4.96 ms.
- **Spread over the 8 tokens:** ±0.2 % (the plans change per token, the bytes do not).
- **Losses at N3.0 (nominal):**
    - front-end 0.26 ms (2.3 %);
    - matrix tails 0.23 ms (2.0 %);
    - the DRAM run-start cost plus imbalance at matrix end: the rest of the 9 % gap to bytes/16 GB/s.
- **Scale stalls:** about 300 cycles per token, negligible. **Partial-y buffer reuse conflicts:** 0.
- **Against the A3 §9 estimate:** dense INT4 + INT8 head 40.9 vs 42.1 (est.); N3.0 46.6 vs 48.7 (est.).
- **Per group** (N3.0): o and down each expose about 4 % front-end and 2–3 % tail. qkv and gate;up stay below 2 % each.

![](../../sim/2026-12-07_run9_cycle_model/R9_2_toks.png)

### E2: outstanding reads against HP latency (N3.0, efficiency vs the ideal 16 GB/s)

| L \ O | 1 | 2 | 4 | 8 | 16 | 32 |
|---|---|---|---|---|---|---|
| 100 ns | 0.37 | 0.73 | 0.91 | 0.91 | 0.91 | 0.91 |
| 300 ns | 0.17 | 0.34 | 0.66 | 0.91 | 0.91 | 0.91 |
| 500 ns | 0.11 | 0.22 | 0.43 | 0.83 | 0.91 | 0.91 |
| 800 ns | 0.07 | 0.14 | 0.28 | 0.56 | 0.90 | 0.90 |

- By Little's law one port needs 4 GB/s × L in flight: 1.2 KB at 300 ns and 3.2 KB at 800 ns, i.e. 5 and 13 reads of 256 B.
- **Measured HP latency in the literature:**
    - Restuccia et al. report ≈ 500 ns PS/DRAM read delay plus SmartConnect on a ZCU102 at 100 MHz.
    - A 250 MHz HP-port test on an Ultra96 shows ≈ 70 cycles (280 ns) for one run.
- So 16 outstanding reads (the hardware maximum) is the right setting, with little margin above ≈ 800 ns.

### E3: ablations at N3.0 (change in layer time)

| Variant | Δ | Decision |
|---|---|---|
| Claim the next unit only after its data is consumed (vs at last issue) | +0.9 % | **Look-ahead claim** in the spec |
| Reduce at 1 row/cycle (vs 4) | **+3.0 %** | **Reduce at 4 rows/cycle** in the spec |
| Pass 2 at 1 column/cycle (vs 4) | +0.6 % | **4 columns/cycle** in the spec |
| Half-group units for o and down (each half re-reads the 1 KB scale burst) | −0.3 % time, +0.7 % bytes | Rejected (not worth the extra AGU case) |
| Half-group units for every group | +0.7 % | Rejected |
| Drain in 128 cycles (8 DSPs) | −0.5 % | Rejected (keeps 4 DSPs) |
| 3 / 2 / 8 slices | +29 % / +88 % / −0.8 % | **Keep 4** (DRAM-bound above 4) |

### E5: A7-Lite (1 slice, DDR3 ×16 via MIG at 100 MHz; Qwen3-0.6B for comparison only, as N3.0 does not fit in 512 MB)
- Dense INT4 + INT8 head: 4.02 tok/s.
- N3.0: 4.70 tok/s.
- S2.5: 5.13 tok/s.
- The INT8 head takes 102 ms per token here, again the largest single cost.

### Caveats
- **Engine only:** VU time between matrices is not modelled (the attention estimate is only added in one column). Full tok/s needs the VU item (new in the backlog).
- **DRAM model:** a single FCFS server with a row-miss proxy, not a DDR4 timing model. Its parameters come from Li et al. (dense) and Run 3 (sparse). The pessimistic bound brackets the risk.
- **Not modelled:** HP-port QoS and the shared DDRC port of HP1/HP2 (see "New in this run"), refresh beyond the η factor, and CPU traffic.
- **LM head:** modelled as dense with 149 full tiles (the last tile padded, ≈ 0.4 % extra).

## Design changes (A3 edited: version line, §3, §5 header, §6.1, §6.3, §6.6, §9, §11, §12; project and repo `docs/`)
1. **§6.3 AXI reads:**
    - one 16-beat (256 B) read per chunk;
    - **16 outstanding reads per HP port** (was "≥ 4"), with the HP issuing capability set to its maximum;
    - **look-ahead claim** (a slice takes its next unit when it issues its last read).
2. **§6.1:** pass 2 + planner at 4 columns/cycle.
3. **§6.6:** tile-end reduce at 4 rows/cycle. Two partial-y buffers confirmed.
4. **§3:** HP1/HP2 share a DDRC port. Measure per-port bandwidth at bring-up; QoS registers if needed.
5. **§9:** the simulated tok/s table replaces the estimate as the reference; the estimate is kept below it. **§11:** item 3 done.

## New in this run
- **Serrano-Cases et al., "Leveraging Hardware QoS to Control Contention in the Xilinx Zynq UltraScale+ MPSoC", ECRTS 2021.**
    - Under saturation with equal QoS, HP1 and HP2 each get ≈ 1/6 of the bandwidth, against 1/3 for HP0 and HP3, because they share a memory-controller port.
    - QoS, issuing-capability (4–16) and DDRC CAM registers change the split.
    - Why it matters: BitSieve uses all four HP ports, so this is a bring-up risk and an input for the cycle model. Added to the backlog. https://drops.dagstuhl.de/opus/volltexte/2021/13934/pdf/LIPIcs-ECRTS-2021-3.pdf
- **Restuccia, Pagani, Biondi, Marinoni, Buttazzo, "Bounding Memory Access Times in Multi-Accelerator Architectures on FPGA SoCs", IEEE Trans. Computers 2023.**
    - On a Zynq UltraScale+ (ZCU102, 100 MHz PL): ≈ 50-cycle PS/DRAM read delay, SmartConnect address / data delays of 12 / 11 cycles, typical accelerators with 6 outstanding transactions.
    - Why it matters: it grounds the 300–800 ns latency range of E2 and shows why 4 outstanding reads are not enough. https://retis.santannapisa.it/~a.biondi/papers/ToC22-intc.pdf (DOI 10.1109/TC.2022.3214117)
- **AMD wiki, "Traffic Shaping of HP Ports on Zynq UltraScale+"** (re-read this run):
    - the issuing capability is a 4-bit field (1–16 commands);
    - bursts longer than 16 beats are sliced;
    - 128-bit width and BL16 are recommended.
    - This sets the read size and O = 16 in A3 §6.3. https://xilinx-wiki.atlassian.net/wiki/spaces/A/pages/688128001/Traffic+Shaping+of+HP+Ports+on+Zynq+UltraScale
- **Marjanović, "Exploring the PS-PL AXI interfaces on Zynq UltraScale+ MPSoC"** (technical blog, not peer-reviewed): one measured HP read of 70 cycles at 250 MHz (≈ 280 ns) on an Ultra96, described as "quite high and also quite variable". It is used only as a sanity check for the nominal 300 ns. https://j-marjanovic.io/exploring-the-ps-pl-axi-interfaces-on-zynq-ultrascale-mpsoc.html
- Checked and not adopted: LLaMCAT (ICPP 2025, arXiv 2512.00083) uses a Timeloop → Ramulator2 hybrid simulator for LLM decode on GPUs. Its method is close to our Run-3 / Run-9 approach, but its target (LLC arbitration) does not apply. https://arxiv.org/abs/2512.00083

<!-- FIGURES -->

## What I need from Khalid
- **Confirm the Run-9 spec changes before RTL** (A3 §12): 256-B reads with 16 outstanding per HP port, look-ahead unit claim, reduce at 4 rows/cycle, pass 2 at 4 columns/cycle.
- **Still open from earlier runs:**
    - the Run-8 spec changes (36-b reduce, no tile barrier, exact budgets in w7, M2 dropped);
    - the simulator you will use (xsim / VCS / Questa);
    - the Vivado version;
    - SD card with the kit;
    - the full WikiText-2 test split.
- **Framing for Dr Arnidza:** per token, the speed-up at 3 b/w is 1.14× with an INT8 LM head (1.26× on the layers). The head is the remaining lever (next run).

## Next steps
- **Next main item: the LM-head study** (8-bit head, outlier-channel keep-list, budget tiering of the head). It is 46 % of an N3.0 token [sim].
- **Backlog:** VU / inter-matrix time in the cycle model; HP-port QoS and shared DDRC port; measured HP latency at bring-up.
- **Solid redraw next:** S2 storyboard → F1.

## Sources
- Li et al., "Pushing up to the Limit of Memory Bandwidth and Capacity Utilization for Efficient LLM Decoding on Embedded FPGA" (KV260 dense, 84.5 % bandwidth): https://arxiv.org/abs/2502.10659
- Serrano-Cases et al., ECRTS 2021: https://drops.dagstuhl.de/opus/volltexte/2021/13934/pdf/LIPIcs-ECRTS-2021-3.pdf
- Restuccia et al., IEEE TC 2023: https://retis.santannapisa.it/~a.biondi/papers/ToC22-intc.pdf
- AMD wiki, Traffic Shaping of HP Ports on Zynq UltraScale+: https://xilinx-wiki.atlassian.net/wiki/spaces/A/pages/688128001/Traffic+Shaping+of+HP+Ports+on+Zynq+UltraScale
- J. Marjanović, Exploring the PS-PL AXI interfaces on Zynq UltraScale+ MPSoC: https://j-marjanovic.io/exploring-the-ps-pl-axi-interfaces-on-zynq-ultrascale-mpsoc.html
- LLaMCAT (Zhou, Lai, Zhang), ICPP 2025: https://arxiv.org/abs/2512.00083
- Run 3 (Ramulator 2.1 DDR4 calibration) and Run 8 (golden model) in this repo: `research/reports/2026-12-04_Run3_PM_report.md`, `sim/2026-12-06_run8_golden_vectors/`
