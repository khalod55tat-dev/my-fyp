# Run 23 tables

## Failing-test-first: Run-22 RTL vs Run-23 RTL [sim]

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

## Yosys 0.33 synth_xilinx xcup [est, not Vivado]

| block | LUT before | LUT after | FF before | FF after | LUTRAM prims before → after | RAMB18 before → after | LUT levels before → after |
|---|---|---|---|---|---|---|---|
| bs_replay | 7048 | 4033 | 5199 | 5180 | 420 → 160 | 0 → 9 | 12 → 12 |
| bs_reduce | 571 | 586 | 251 | 89 | 0 → 14 | 0 → 0 | 15 → 15 |
| bs_planner | 1749 | 1767 | 901 | 904 | 0 → 0 | 0 → 0 | 16 → 16 |
| bs_ctrl | 1066 | 1251 | 898 | 899 | 0 → 0 | 0 → 0 | 20 → 20 |
