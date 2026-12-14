# BitSieve Run 23 · 2026-12-14 · PM · Astra port: six RTL corner-case fixes, each with a failing test first

**Main item (decided unattended):** the one-time job in INPUTS.md (Khalid, 14 Dec): port the useful fixes of the Astra review (`my-fyp-astra`, notes in `claude/fyp2/daily/ASTRA_PORT_NOTES.md`) into `my-fyp`, a failing test before each fix, every fix in CI, clean commits for Khalid's merge on 19–20 Dec. It replaces the Run-22 next item (PCPI decoder), which moves to Run 24.

## Summary
- **All six fixes are in the RTL** (`rtl/`), one commit each (fixes 1 and 2 share one because they touch the same lines): Plan RAM 4 096 → **4 128** entries, **empty plans** finish with zero rows, the planner pulses done **only after its last word is accepted**, the reduce obeys **y_ready**, the Plan RAM read is **one block-RAM port**, and the controller **rejects bad descriptors and RRESP bus errors**.
- **Failing test first:** 14 of 15 new tests fail on the Run-22 RTL (2 hangs, wrong or missing y, an ignored bus error, done before the last word was accepted); all pass on the Run-23 RTL [sim]. The 1-tile max plan passes on the old RTL by luck: the 4 096-entry RAM wraps, but entries 0–31 were already consumed; with 2 tiles, tile 1 re-reads the overwritten entries.
- **No cost on real data:** 55 / 55 real Qwen3-0.6B matrix runs bit-exact, and on the 51 runs also simulated in Run 22 (same seed 7, nominal BFM) the cycle counts are identical in every run (the extra planner cycle is hidden behind replay); base regression 25 / 25 PASS (2-descriptor chains, scratchpad ready 100 % / 70 %, STREAM) [sim].
- **Yosys [est, not Vivado]:** the single enabled read port moves the Plan RAM from 260 RAM64M8 LUTRAM primitives to 9 RAMB18 and cuts bs_replay from 7 048 to 4 033 LUTs; the controller checks cost +185 LUT.
- **New this run:** A-QED / A-QED2 (formal "response bound" checks would have caught both hangs that 117 random runs missed) → BACKLOG idea; Astra's prior-work rows checked (Mutlu PIM primer, FlightLLM, PowerInfer, UG1085).

## What I did (repo paths)
| # | Fix (A3 section) | RTL | Failing test → after |
|---|---|---|---|
| 0 | test infrastructure | — | `sim/2026-12-14_run23_astra_port/gen_vectors.py` (golden corner cases), `sv/tb_core23.sv` (+YBP / +RERR / +BAD), `sv/tb_planner_hold.sv`, BFM `rresp` (`sim/2026-12-08_run12_verif_kit/sv/axi_rd_bfm.svh`) |
| 1 | Plan RAM depth 4 128, 13-b addresses, full → err (§6.2) | `bs_replay.sv`, `bs_dispatch.sv`, `bs_agu.sv` | max plan d_in 4 096, 2 tiles: 3 136 beats short, wrong y → PASS |
| 2 | empty plan → zero rows (§6.2) | `bs_planner.sv` (`empty`), `bs_dispatch.sv` (`plan_empty`), `bs_replay.sv`, `bs_engine.sv`, `bs_core.sv`, `bs_ctrl.sv` | N_any = 0 (M0, and M1 with 2 tiles): hang → PASS |
| 3 | planner `finishing` (§6.2) | `bs_planner.sv` | last word refused 100 cycles: done / busy dropped early on 7 / 7 cases → PASS (done 1 cycle after acceptance) |
| 4 | reduce y_ready, 4-entry queue (§6.6) | `bs_reduce.sv`, `bs_engine.sv`, `bs_core.sv` (`sb_ready`) | scratchpad ready 70 % / 30 %: rows lost → PASS |
| 5 | Plan RAM read = one enabled synchronous port (§6.3) | `bs_replay.sv` | Yosys: 260 RAM64M8 → 9 RAMB18 [est]; cycles unchanged |
| 6 | descriptor checks, RRESP, sticky err, irq on error (§6.7, §7.1) | `bs_ctrl.sv`, `bs_core.sv` (`rresp`) | 8 invalid descriptors (2 hung, 6 ran) and an SLVERR (ignored) → PASS |

- `sv/run_pre.sh` runs every new test against a snapshot of the Run-22 RTL (`work/run23/rtl_run22`, from commit 04316ab) → `pre_results.txt`, `hold_pre.txt`; `sv/run_post.sh` runs them on the fixed RTL plus the base and real regressions → `post_results.txt`, `post_cycles.csv`; `synth/synth.sh` gives the Yosys before / after numbers; `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → R23_2, R23_3.
- CI (`scripts/ci_sv.sh`): +14 positive checks (max plan 2 tiles, 2 empty plans, y_ready 30 %, 8 bad descriptors, RRESP, planner hold); the workflow installs numpy so CI rebuilds the max-plan vectors (17 MB, not in git).
- Not ported (as the notes allow): REUSE_X (energy only), ZERO_ELIDE (turns the byte budget into a ceiling and would change the C1 claim), `bs_refine_agu` (pass-2 work). All three are in BACKLOG.
- Conventions kept: M0 descriptors carry N_hi = 0 (our golden `budgets()` / `descriptor()` already do; so the Astra rule "reject M0 with N_hi ≠ 0" matches our golden model, contrary to the guess in the port notes). An error always raises irq (otherwise a chained job with an error would never wake the CPU); a rejected descriptor does not count in JOBS.

## Results

### Failing-test-first: Run-22 RTL vs Run-23 RTL [sim]

| test | Run-22 RTL | why | Run-23 RTL |
|---|---|---|---|
| 1 maxplan (2 tiles) | FAIL | reads / beats differ | PASS |
| 1 maxplan (2 tiles) harsh | - |  | PASS |
| 1 maxplan_t1 | PASS |  | PASS |
| 2 empty_m0 | FAIL | wrong / missing y | PASS |
| 2 empty_m1_2t | FAIL | wrong / missing y | PASS |
| 2 empty_m1_2t chain | - |  | PASS |
| 3 planner hold (Run-8 cases x HOLD 0/1/100) | FAIL |  | PASS (21 runs) |
| 4 y_ready 30% | FAIL | wrong / missing y | PASS |
| 4 y_ready 70% | - |  | PASS |
| 6 bad desc 1 | FAIL | error flag not set | PASS |
| 6 bad desc 2 | FAIL |  | PASS |
| 6 bad desc 3 | FAIL |  | PASS |
| 6 bad desc 4 | FAIL | TIMEOUT (hang) | PASS |
| 6 bad desc 5 | FAIL |  | PASS |
| 6 bad desc 6 | FAIL |  | PASS |
| 6 bad desc 7 | FAIL | wrong / missing y | PASS |
| 6 bad desc 8 | FAIL | wrong / missing y | PASS |
| 6 rresp | FAIL | error flag not set | PASS |
| 6 rresp id 0 | - |  | PASS |
| 6 rresp id 5 | - |  | PASS |
| 6 rresp id 60 | - |  | PASS |

Base regression (Run-8 + relocated, 2-descriptor chains, scratchpad ready 100 % / 70 %, 3 STREAM): 25 / 25 PASS.  Real Qwen3-0.6B: 55 / 55 PASS.

Cycles vs Run 22 on 51 real runs (same seed 7, nominal BFM): mean +0.0 cycles (+0.0000 %), range +0 … +0.

Scratchpad ready 70 % (YBP 30) on 4 layer-13 runs: +0.42 % cycles mean, +0.62 % max.

### Yosys 0.33 synth_xilinx xcup [est, not Vivado]

| block | LUT before | LUT after | FF before | FF after | LUTRAM prims before → after | RAMB18 before → after | LUT levels before → after |
|---|---|---|---|---|---|---|---|
| bs_replay | 7048 | 4033 | 5199 | 5180 | 420 → 160 | 0 → 9 | 12 → 12 |
| bs_reduce | 571 | 586 | 251 | 89 | 0 → 14 | 0 → 0 | 15 → 15 |
| bs_planner | 1749 | 1767 | 901 | 904 | 0 → 0 | 0 → 0 | 16 → 16 |
| bs_ctrl | 1066 | 1251 | 898 | 899 | 0 → 0 | 0 → 0 | 20 → 20 |


Caveats: all pass/fail and cycle numbers are from Icarus Verilog 12 with the Run-12 randomised BFM (not the KV260 PS); the max-plan and empty-plan cases are synthetic corner cases from the golden model; LUT / RAM numbers are Yosys 0.33 estimates, not Vivado. The scratchpad back-pressure is random (the real port B conflicts are not modelled yet).

![R23.2](../../sim/2026-12-14_run23_astra_port/R23_2_fail_first_matrix.png)
![R23.3](../../sim/2026-12-14_run23_astra_port/R23_3_real_cycles.png)

## Design changes (A3 edited in the project and in `docs/`)
- Version line; §6.2 depth 4 128 + Run-23 planner note (empty, finishing); §6.3 Plan RAM line + read-port note; §6.6 y_ready queue; §6.7 error rules; §7.1 descriptor checks; §10 Run-23 kit; §11 item 2; §12 dated line.
- New interfaces (for Khalid's merge): bs_core inputs `sb_ready`, `rresp[2S−1:0]`; bs_engine `p_empty`, `y_ready`; bs_replay `p_empty`; bs_planner output `empty`; 13-b Plan RAM addresses (`g_first`, `pr_addr`).
- **Thesis framing (not changed; for Khalid and Dr Arnidza):** Astra points out that on the KV260 the engine sits in the PL behind the PS DDR controller, not in or next to the DRAM, and suggests the title "BitSieve — An Activation-Steered FPGA Accelerator for Reducing DDR Traffic in LLM Decoding". The spec still says "near-memory"; I made no change.

## New in this run
- **A-QED (Singh et al., DAC 2020)** — bounded model checking of an accelerator for functional consistency and a *response bound* (every input answered within n cycles); found ≈ 13 % more bugs than the conventional flow with 6-cycle counterexamples. Why it matters: two of the six Astra bugs were hangs (empty plan; d_in not a multiple of 128) that 117 random-stimulus runs never reached. https://vast.cs.ucla.edu/sites/default/files/publications/AQED.DAC_.2020.pdf
- **A-QED2 (Chattopadhyay et al., FMCAD 2021)** — scales A-QED by decomposing the accelerator into functional sub-blocks; all simulation-found bugs on 109 buggy designs, ~5× less effort. Why: our blocks already have clean valid/ready boundaries (planner, dispatcher, replay), so a per-block SymbiYosys proof is realistic. https://trippel-lab.stanford.edu/pubs/Chattopadhyay-2021-fmcad.pdf
- Astra's prior-work rows, links checked: Mutlu et al., *A Modern Primer on Processing in Memory* (background for the near-memory framing question; https://arxiv.org/abs/2012.03112); FlightLLM (FPGA 2024, complete mapping flow for LLM inference on FPGAs; https://arxiv.org/abs/2401.03868); PowerInfer (activation locality, hot/cold neurons on a consumer GPU; https://arxiv.org/abs/2312.12456); AMD UG1085 Zynq UltraScale+ TRM (PS–PL interfaces, HP ports; https://docs.amd.com/v/u/en-US/ug1085-zynq-ultrascale-trm). The "FPGA near-memory computing survey" Astra mentions is not yet identified, so I do not cite it.

## Diagrams
- Figure R23.1 (format F6): the six fixes on the bs_core microarchitecture, with the embedded R23.2 chart. `diagrams/daily/R23_1_Astra_Port_Fixes_F6.{drawio,png}`.
- Charts R23.2 (failing-test-first matrix + Yosys Plan RAM mapping) and R23.3 (real-matrix cycles Run 22 vs 23, scratchpad back-pressure).
- Solid redraw: none left (S1–S10 done by Run 15).

<!-- FIGURES -->

## What I need from Khalid
1. **For the weekend merge:** the Astra fixes are commits 01fc043 (tests), then "Astra port 1+2/6" … "6/6" (`git log --grep "Astra port"`). Interface additions are listed above; please keep our conventions (M0 N_hi = 0, irq on error, rejected descriptor not counted in JOBS) or tell me which Astra variant to follow.
2. **Framing decision with Dr Arnidza:** "near-memory" vs "FPGA accelerator for reducing DDR traffic" (no change made).
3. Still the most useful input: **Vivado OOC** on `rtl/bs_lanes.sv` and `rtl/bs_core.sv` (xck26-sfvc784-2LV-c, 250 MHz): utilisation + WNS; check that the Plan RAM now maps to block RAM.

## Next steps
- Run 24: block 8 `bs_pcpi` + PicoRV32 firmware running one real layer's descriptor chain through `bs_core` (the Run-22 next item).
- Then end-of-matrix imbalance (Stream-K-style split); a SymbiYosys response-bound proof for planner + dispatcher (A-QED idea).

## Sources
- [A-QED Verification of Hardware Accelerators (DAC 2020)](https://vast.cs.ucla.edu/sites/default/files/publications/AQED.DAC_.2020.pdf)
- [Scaling Up Hardware Accelerator Verification using A-QED with Functional Decomposition (FMCAD 2021)](https://trippel-lab.stanford.edu/pubs/Chattopadhyay-2021-fmcad.pdf)
- [A Modern Primer on Processing in Memory](https://arxiv.org/abs/2012.03112)
- [FlightLLM](https://arxiv.org/abs/2401.03868)
- [PowerInfer](https://arxiv.org/abs/2312.12456)
- [AMD UG1085 Zynq UltraScale+ Device TRM](https://docs.amd.com/v/u/en-US/ug1085-zynq-ultrascale-trm)
- Earlier: Stream-K (https://arxiv.org/abs/2301.03598), Run-12 BFM, Run-22 report.
