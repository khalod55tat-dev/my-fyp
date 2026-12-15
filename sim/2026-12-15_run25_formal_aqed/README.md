# Run 25 (2026-12-15 PM): A-QED-style bounded formal checks of the replay control RTL

BACKLOG item "A-QED-style response-bound check" (added in Run 23 after two Astra bugs were hangs that 117 random-stimulus
runs never reached). Three RTL blocks are checked with SymbiYosys + ABC `bmc3`, each in its own harness, with every
input and every handshake timing symbolic (within a fairness limit). The harnesses only add assumptions and assertions;
the RTL files are used unchanged from `rtl/` (and from commit 04316ab for the "pre" jobs).

| harness | DUT | what is symbolic | properties |
|---|---|---|---|
| `formal/fv_planner.sv` | `rtl/bs_planner.sv` (G reduced to 8 or 16, CPC 4) | tier codes of 1–2 groups, mode, θ, valid/ready timing; symbolic word index J, column C, group Q | FC (two copies A/B, independent back-pressure, J-th words equal), RB (done within BOUND), handshake, SAC (format, maximal runs, every non-skip column read once, SC / group_end / last / empty correct) |
| `formal/fv_dispatch.sv` | `rtl/bs_dispatch.sv` (S 4, MAXU 32) | plan of 0–3 units × 1–2 entries, 1–3 tiles, d_in, write gaps, slice requests, reduce progress | grants one-hot to requesters; each (tile, unit) exactly once, in order, complete; window τ ≤ tiles_done + 1; exact tile offsets; done once after NU·n_tiles grants; RB |
| `formal/fv_agu.sv` | `rtl/bs_agu.sv` (OUT 16, PF 0) | 1–2 units of 1–2 Plan RAM entries of free content, bases, tiles, Plan RAM / AR / tag-FIFO / completion timing | ≤ 16 beats, 16-B aligned, no 4 KB crossing; every entry read once, contiguous and complete; region / tile / length in the tag; unit_end once on the last read; ≤ 16 outstanding; one Plan RAM read per entry |

Labels: all results are **formal, bounded** (BMC to the depth given; "BOUNDED" = solver timeout, no violation up to the
frame reached). Inputs are symbolic (all values), not real-weight data. The planner is checked at G = 8 / 16 instead of
128 (the RTL is parametric in G; the search / merge logic is the same but the 128-column instance is too deep for BMC).

## Commands (from this folder)
```
apt-get install yosys iverilog            # Yosys 0.33 (+ yosys-abc, yosys-smtbmc)
git clone --branch yosys-0.33 https://github.com/YosysHQ/sby && make -C sby install PREFIX=/usr/local
cd formal && ./run_all.sh                 # 14 jobs, 2 in parallel, ~25 min -> results.txt
./run_extra.sh                            # AGU with bases < 2^20, planner at G = 16
cd .. && python3 analyse.py && python3 charts.py
```
`formal/fvrun.sh <sby> <task>` runs one job; on FAIL it converts the ABC witness (`yosys-witness aiw2yw`) and replays it
with `yosys sim` to name the failing assertion and write `engine_0/trace.vcd` (`replay.sh` does only the replay).
Ubuntu's Boolector (1.5, 2013) cannot read SMT-LIB2 from smtbmc and z3 4.8 was too slow, so the ABC engines are used
with `aigsmt none`. `vcd_rows.py` extracts per-cycle values from a counterexample for Figure R25.1.

## Files
- `formal/*.sby`, `formal/fv_*.sv`, `formal/fvrun.sh`, `formal/replay.sh`, `formal/run_all.sh`, `formal/run_extra.sh`, `formal/results.txt`
- `rtl_pre/`: the Run-22 RTL (commit 04316ab) of the four blocks, for the failing-first jobs
- `cex_planner_pre.vcd`, `cex_dispatch_pre.vcd`, `cex_planner_pre.json`: the two real counterexamples
- `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → `R25_2_formal_results.png`
