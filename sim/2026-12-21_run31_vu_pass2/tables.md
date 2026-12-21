# Run 31 tables (rtl/bs_refine.sv, LM-head pass 2)

Positive runs: 100 / 100 PASS [sim]. Planted faults caught: 9 / 9.

| case | K | mode | ideal cyc | nominal cyc | harsh cyc | OUT 4 cyc | cyc/row ideal | µs nominal @250 MHz |
|---|---|---|---|---|---|---|---|---|
| syn_k512 | 512 | greedy | 8378 | 10588 | 17476 | 22964 | 16.36 | 42.4 |
| syn_g128 | 128 | Gumbel | 2139 | 2745 | 4622 | 5817 | 16.71 | 11.0 |

List period sweep (nominal BFM): syn_k512: 1→10588, 5→10675, 10→10615, 16→10598, 20→10654, 25→12964; syn_g128: 1→2745, 5→2787, 10→2776, 16→2755, 20→2790, 25→3355

| real case | K | mode | pick | = full INT8 head | done (seed 1 / harsh) | result |
|---|---|---|---|---|---|---|
| real_code_p18_greedy_K512 | 512 | greedy | 5035 | True | 10588 / 17615 | PASS |
| real_code_p18_gumbel_T1.0_K128 | 128 | Gumbel T 1.0 | 5035 | True | 2745 / 4700 | PASS |
| real_code_p35_greedy_K512 | 512 | greedy | 2750 | True | 10588 / 17615 | PASS |
| real_code_p35_gumbel_T0.7_K128 | 128 | Gumbel T 0.7 | 2750 | True | 2745 / 4700 | PASS |
| real_code_p35_gumbel_T1.0_K128 | 128 | Gumbel T 1.0 | 2750 | True | 2745 / 4700 | PASS |
| real_code_p35_gumbel_T1.5_K128 | 128 | Gumbel T 1.5 | 2750 | True | 2745 / 4700 | PASS |
| real_en_p19_greedy_K512 | 512 | greedy | 323 | True | 10588 / 17615 | PASS |
| real_en_p19_gumbel_T1.0_K128 | 128 | Gumbel T 1.0 | 9396 | True | 2745 / 4700 | PASS |
| real_en_p37_greedy_K512 | 512 | greedy | 311 | True | 10588 / 17615 | PASS |
| real_en_p37_gumbel_T0.7_K128 | 128 | Gumbel T 0.7 | 311 | True | 2745 / 4700 | PASS |
| real_en_p37_gumbel_T1.0_K128 | 128 | Gumbel T 1.0 | 311 | True | 2745 / 4700 | PASS |
| real_en_p37_gumbel_T1.5_K128 | 128 | Gumbel T 1.5 | 311 | True | 2745 / 4700 | PASS |
| real_en_p4_greedy_K512 | 512 | greedy | 269 | True | 10588 / 17615 | PASS |
| real_en_p4_gumbel_T1.0_K128 | 128 | Gumbel T 1.0 | 269 | True | 2745 / 4700 | PASS |

| matrix (16 384 sampled rows; layers all rows) | S_i fp16 subnormal | weight-error energy change with S·2^10 stored |
|---|---|---|
| head (embed) | 70.9 % | +0.001 % |
| 0.qkv | 62.7 % | -0.020 % |
| 0.o | 55.3 % | +0.001 % |
| 0.gu | 58.8 % | -0.004 % |
| 0.down | 65.5 % | -0.015 % |
| 13.qkv | 78.4 % | -0.004 % |
| 13.o | 86.8 % | +0.033 % |
| 13.gu | 73.7 % | -0.001 % |
| 13.down | 48.5 % | +0.005 % |
| 27.qkv | 60.3 % | -0.006 % |
| 27.o | 55.0 % | -0.022 % |
| 27.gu | 54.2 % | +0.002 % |
| 27.down | 37.5 % | -0.002 % |

Fault matrix (FAIL = caught):

| fault | syn_k64 | syn_ties | syn_subS | syn_g128 |
|---|---|---|---|---|
| 1 | FAIL | FAIL | FAIL | FAIL |
| 2 | FAIL | FAIL | FAIL | FAIL |
| 3 | FAIL | FAIL | FAIL | FAIL |
| 4 | FAIL | FAIL | FAIL | FAIL |
| 5 | PASS | FAIL | PASS | PASS |
| 6 | PASS | PASS | PASS | FAIL |
| 7 | FAIL | FAIL | FAIL | FAIL |
| 8 | FAIL | FAIL | FAIL | FAIL |
| 9 | PASS | PASS | FAIL | PASS |

Yosys [est, not Vivado]: bs_refine: Longest topological path in bs_refine (length=41): |  Number of cells: 18727; CARRY4 466; DSP48E2 71; FDCE 577; FDRE 7107; FDSE 5; LUT1 29; LUT2 2508; LUT3 2601; LUT4 382; LUT5 304; LUT6 1952; RAM32M16 40; RAMB36E2 1; SRL16E 17;
