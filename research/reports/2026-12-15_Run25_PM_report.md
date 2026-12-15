# BitSieve Run 25 · 2026-12-15 · PM · A-QED-style bounded formal checks of the replay control (planner, dispatcher, AGU)

**Main item (decided unattended):** the next item named by Run 24 and the BACKLOG item added in Run 23: an A-QED-style formal check with SymbiYosys of the response bound and of "every accepted plan word is read once", on the planner, the dispatcher and the replay AGU. The end-of-matrix imbalance (Stream-K split) moves to Run 26.

## Summary
- **Three replay-control blocks now have formal harnesses** (`sim/2026-12-15_run25_formal_aqed/formal/`). Every input value and every handshake timing is symbolic (a stall lasts at most 1–2 cycles). The solver searches all of them up to a fixed depth (bounded model checking, ABC `bmc3` through SymbiYosys). The RTL files are used unchanged.
- **No violation was found in the current RTL** [formal, bounded]:
  - planner: every Plan RAM word, coverage of every column, response bound, at G = 8 (1–2 groups, depth 44) and G = 16 (depth 56), with the source always valid and the sink always ready;
  - planner with free back-pressure: handshake and every written word, to depth 32;
  - planner functional consistency (two copies with independent back-pressure must write the same words): to depth 18 (timeout);
  - dispatcher with the real S = 4, MAXU = 32, response bound included: to depth 48;
  - AGU: to depth 23 (timeout).
- **The formal checks find both Run-22 bugs that random testing missed.** On the pre-Astra RTL (commit 04316ab), the planner bug is found in 4 s: a 14-cycle trace in which `done` pulses while the last Plan RAM word is still refused. The empty-plan hang in the dispatcher is found in 37 s (48-cycle trace, response bound violated). Runs 20–22 needed 117 random runs and still missed both.
- **All 7 planted faults are caught** (planner 1–3, dispatcher 5, AGU 1–3), each by the expected property, in 3–6 s, with traces of 7–15 cycles.
- **No design change.** The run adds verification only. Limits: the bounds are short (BMC, not unbounded proofs), and the planner is checked at G = 8/16 instead of 128.

## What I did (repo paths)
- **Tools:** Yosys 0.33 (apt) and SymbiYosys built from the `yosys-0.33` tag of YosysHQ/sby. The solver is ABC `bmc3` (bit-level SAT). Ubuntu's Boolector (2013) cannot read smtbmc's SMT-LIB2, z3 4.8 was too slow, and ABC `pdr` (unbounded) did not converge in 10 min on the planner. A counterexample is turned back into a trace with `yosys-witness aiw2yw` + `yosys sim -r` (`formal/fvrun.sh`, `formal/replay.sh`). The replay names the failing assertion and writes a VCD.
- **`formal/fv_planner.sv`** (A-QED: functional consistency + response bound + single-action correctness):
  - The input is an `$anyconst` tier matrix (1–2 groups), together with mode M0/M1/M3 and θ 0–7.
  - Two copies A and B read the same matrix with independent `$anyseq` valid/ready.
  - FC: the J-th word of A equals the J-th word of B, for a symbolic J.
  - Format of every word.
  - N0 runs start and end on non-skip columns and are maximal. N1 runs contain only hi columns and are maximal.
  - Coverage (symbolic column C): a non-skip column is read by exactly one N0 word. A skip column is read by none at θ = 0, and by at most one (a merged gap) otherwise.
  - Symbolic group Q: exactly one SC word and one group_end, SC first. 'last' appears exactly once, on the last word. `empty` is set if and only if every column is skip.
  - Handshake: the word is held while refused; no word after done.
  - RB: done within BOUND.
- **`formal/fv_dispatch.sv`:** an abstract planner writes 0–3 units of 1–2 entries (0 units ends with a `plan_empty` pulse). Four abstract AGUs request and return. An abstract reduce lets `tiles_done` grow only for fully granted tiles. Checked:
  - grants are one-hot and go only to a requesting slice;
  - the k-th grant is (tile ⌊k/NU⌋, unit k mod NU) with the correct `g_first`, and only after that unit's group_end entry was written;
  - τ ≤ tiles_done + 1 and τ < n_tiles;
  - g_noff = τ·d_in·512 and g_scoff = τ·d_in·8;
  - done exactly once, after NU·n_tiles grants;
  - n_units = NU;
  - RB.
- **`formal/fv_agu.sv`:** an abstract dispatcher grants 1–2 units of 1–2 Plan RAM entries. The Plan RAM content is free but well-formed (the planner's guarantee), and the bases, tiles and all timing are free. Checked:
  - every read is ≤ 16 beats, 16-B aligned and never crosses 4 KB;
  - the reads of each entry are contiguous from the entry's base address and sum to its beats (SC 64, N0/N1 ncols·32);
  - the region, tile and length in the tag are correct;
  - unit_end appears only on the unit's last read;
  - at most 16 reads are outstanding;
  - each Plan RAM entry is read once;
  - a new unit is asked for only after the previous one has been fully issued.
- **Failing-first:** `rtl_pre/` holds the Run-22 versions of the blocks (commit 04316ab). The harnesses take `-D PRE` for the old port lists.
- `formal/run_all.sh` (14 jobs, 2 in parallel), `formal/run_extra.sh` (AGU with bases < 2^20, planner at G = 16), `analyse.py` → `analysis.json` / `tables.md`, `charts.py` → `R25_2_formal_results.png`, `vcd_rows.py` (per-cycle values of a counterexample for Figure R25.1), and the counterexample VCDs.

## Results
### Formal jobs [formal, bounded; symbolic inputs, not real-weight data; 1 CPU per job]

| job | check | result | time (s) | depth / counterexample |
|---|---|---|---|---|
| planner sac | SAC + coverage + RB, always ready, G = 8, 1–2 groups | **PASS** | 31 | no violation to depth 44 (RB = 40) |
| planner sac16 | the same at G = 16, 1 group | **PASS** | 31 | depth 56 (RB = 52) |
| planner bp | handshake + per-word SAC, free back-pressure | **PASS** | 416 | depth 32 |
| planner fc | two copies, independent back-pressure | BOUNDED | 602 | no violation to depth 18 (timeout) |
| planner bp_pre | Run-22 planner (pre-Astra) | **FAIL** (expected) | 4 | 14 cycles: done + busy low while the last word is refused |
| planner f1 / f2 / f3 | planted faults | **FAIL** ×3 | 3–4 | 13–15 cycles (N1 hi-only, last flag, words ⇔ non-empty) |
| dispatch main | D1–D5 + RB | **PASS** | 40 | depth 48 (RB = 46) |
| dispatch pre | Run-22 dispatcher (no `plan_empty`) | **FAIL** (expected) | 37 | 48 cycles: an empty plan never finishes (RB) |
| dispatch f5 | planted fault (tile offset d_in·256) | **FAIL** | 4 | 7 cycles (g_noff) |
| agu main / main20 | A1–A5, bases < 2^31 / < 2^20 | BOUNDED ×2 | 601 / 602 | no violation to depth 23 |
| agu f1 / f2 / f3 | no 4 KB split / N1 base / unit_end position | **FAIL** ×3 | 3–6 | 9 cycles each (4 KB check, address, unit_end) |

![R25.2](../../sim/2026-12-15_run25_formal_aqed/R25_2_formal_results.png)

### What the numbers mean (caveats)
- **Bounded, not unbounded.** "PASS" in BMC mode means that no input or timing violates any assertion within the depth. Depths:
  - planner `sac` (44 cycles at G = 8, 2 groups) and dispatcher `main` (48 cycles): a whole matrix completes, so the response bound itself is proved for those sizes;
  - planner `bp` (32), `fc` (18) and AGU (23): these cover the first words, or the first entry and its reads, under back-pressure, not a full matrix.
  - ABC `pdr`, which would give an unbounded proof, did not converge on the planner (frame 13 after 2 min). Unbounded proofs need hand-written invariants (next step).
- **Reduced sizes.** The planner runs at G = 8/16 instead of 128. The search, merge and flag logic is parametric and the same at every G, but a 128-column group needs ≈ 170 cycles per group, which is too deep for BMC here. The dispatcher and the AGU use the real S = 4, MAXU = 32, OUT = 16 and 13-b addresses, with at most 3 units / 3 tiles.
- **Response bound at full size [est from the RTL structure, not proved]:** planner ≤ 32 + (1 + 64 + 64 + 2) + 4 ≈ 167 cycles per group when the sink is always ready. Each refused cycle adds one cycle. The dispatcher grants one unit per cycle when a slice asks.
- **Time to find a bug:** 3–6 s for every planted fault and for the planner bug, and 37 s for the empty-plan hang. In Runs 20–22, 117 random runs + 65 bs_core runs found neither of the two real bugs. They were found by Astra's review and targeted tests (Run 23).

## Design changes
- **None to the RTL or the A3 datapath.** A3 §10 gains a "Run 25 formal kit" line and §12 a dated line. The planner's guarantees (well-formed, maximal runs, each column once, flags) are now written down as the dispatcher's and AGU's formal assumptions: the A-QED2-style interface contract between blocks 2 and 3.
- Not adopted: ABC `pdr` (no convergence in 10 min); z3 / old Boolector for smtbmc (too slow / incompatible).

## New in this run (papers and tools)
- **A-QED2 — Chattopadhyay et al., "Scaling Up Hardware Accelerator Verification using A-QED with Functional Decomposition", FMCAD 2021** ([arXiv 2108.06081](https://arxiv.org/abs/2108.06081)). Splits an accelerator into sub-blocks, checks each with A-QED, and links them by interface contracts. This is the method of this run (planner → dispatcher → AGU). It matters because it justifies checking the blocks separately instead of the whole of bs_core, which is too big for BMC.
- **G-QED — Chattopadhyay et al., "G-QED: Generalized QED Pre-silicon Verification beyond Non-Interfering Hardware Accelerators", DAC 2023** ([PDF](https://cs.stanford.edu/~trippel/pubs/chattopadhyay_DAC23.pdf)). Extends A-QED to "interfering" designs that keep state between actions, using three copies. On two industrial accelerators it found 9 corner-case bugs with counterexamples of ≤ 32 cycles and cut verification effort from 370 to 21 person-days. It matters for BitSieve because `bs_ctrl` and `bs_core` keep state across descriptors (sticky err, counters, w6 chains), so they are interfering. G-QED is the right next step for them, and it matches our trace lengths (7–48 cycles).
- **AutoSVA — Orenes-Vera et al., "AutoSVA: Democratizing Formal Verification of RTL Module Interactions", DAC 2021** ([PDF](https://oar.princeton.edu/bitstream/88435/pr17d2q72b/1/AutoSva.pdf)). Generates liveness ("every request gets a response") and safety properties (stable pending requests, no extra responses) from short annotations on interfaces, for JasperGold and SymbiYosys. It matters because our valid/ready and AXI handshake properties were written by hand per block; AutoSVA-style annotations could generate them for all 8 RTL blocks, including the router and the reduce, which have no harness yet.
- **Original A-QED — Singh et al., DAC 2020** ([PDF](https://vast.cs.ucla.edu/sites/default/files/publications/AQED.DAC_.2020.pdf)): functional consistency + response bound. This run follows it.
- Tools: SymbiYosys ([YosysHQ/sby](https://github.com/YosysHQ/sby)), ABC `bmc3` / `pdr`.

## Figures
<!-- FIGURES -->

## What I need from Khalid
- **Nothing blocking.** Please keep `sim/2026-12-15_run25_formal_aqed/rtl_pre/` (copies of the Run-22 RTL) when you merge Astra on 19–20 Dec. The failing-first jobs use it.
- For Dr Arnidza: formal checks rediscovered both Run-22 bugs (a done/handshake race and an empty-plan hang) in 4 s and 37 s, with 14- and 48-cycle traces. A random testbench with 117 runs missed both [formal, bounded].
- Still open from earlier runs: Vivado OOC numbers for `bs_lanes.sv`, `bs_core.sv` and `bs_soc.sv` (250 MHz), and the thesis framing question (Run 23).

## Next steps
- **Run 26:** end-of-matrix imbalance (Stream-K-style split of the last units, `tb_engine +ATT`), then the top-K tracker RTL. Week-3 digest Sat 19 Dec PM.
- Formal follow-ups (BACKLOG):
  - G-QED harness for `bs_ctrl` (descriptor checks, chain stop after an error) and the router / reduce;
  - invariants to turn the planner and dispatcher BMC results into unbounded k-induction / PDR proofs;
  - a formal CI job (sby + ABC on the runner) for the 9 fault jobs, ≈ 1 min.

## Sources
- Singh et al., A-QED Verification of Hardware Accelerators, DAC 2020: https://vast.cs.ucla.edu/sites/default/files/publications/AQED.DAC_.2020.pdf
- Chattopadhyay et al., A-QED with Functional Decomposition, FMCAD 2021: https://arxiv.org/abs/2108.06081
- Chattopadhyay et al., G-QED, DAC 2023: https://cs.stanford.edu/~trippel/pubs/chattopadhyay_DAC23.pdf
- Orenes-Vera et al., AutoSVA, DAC 2021: https://oar.princeton.edu/bitstream/88435/pr17d2q72b/1/AutoSva.pdf
- SymbiYosys: https://github.com/YosysHQ/sby
