# Run 22 tables (simulated; Icarus Verilog 12 RTL + Run-12 AXI BFM)

## E1 Prefetch A/B/C, perf set (mean cycles; same seeds per row)

| case | profile | runs | PF 0 | PF 1 | PF 2 | PF 1 vs 0 | PF 2 vs 0 |
|---|---|---|---|---|---|---|---|
| real_L0_qkv_N30 | harsh | 3 | 22048 | 21988 | 22049 | -0.27 % | +0.00 % |
| real_L0_qkv_N30 | ideal | 1 | 13402 | 13402 | 13402 | +0.00 % | +0.00 % |
| real_L0_qkv_N30 | nominal | 3 | 14101 | 14143 | 14131 | +0.30 % | +0.21 % |
| real_L13_o_N35 | harsh | 3 | 27729 | 27641 | 27552 | -0.32 % | -0.64 % |
| real_L13_o_N35 | ideal | 1 | 16785 | 16785 | 16785 | +0.00 % | +0.00 % |
| real_L13_o_N35 | nominal | 3 | 17657 | 17718 | 17686 | +0.34 % | +0.16 % |
| real_L27_down_S25 | harsh | 3 | 28417 | 28416 | 28440 | -0.00 % | +0.08 % |
| real_L27_down_S25 | ideal | 1 | 17241 | 17241 | 17241 | +0.00 % | +0.00 % |
| real_L27_down_S25 | nominal | 3 | 18135 | 18147 | 18142 | +0.07 % | +0.04 % |

## E2 Attribution of slice-cycles (% of 4 x cycles)

| set | runs | beat | lane_stall | in_flight | entry_pipe | window | plan | claim | imbalance | tail | AR bubbles / k slice-cycles |
|---|---|---|---|---|---|---|---|---|---|---|---|
| perf_nominal_pf0 | 9 | 85.94 | 0.12 | 5.19 | 0.03 | 0.00 | 0.33 | 0.02 | 5.24 | 3.13 | 0.48 |
| perf_nominal_pf1 | 15 | 85.72 | 0.12 | 5.19 | 0.03 | 0.00 | 0.47 | 0.01 | 5.33 | 3.12 | 0.29 |
| perf_nominal_pf2 | 9 | 85.83 | 0.12 | 5.22 | 0.03 | 0.00 | 0.33 | 0.02 | 5.32 | 3.13 | 0.18 |
| perf_harsh_pf0 | 9 | 54.84 | 0.02 | 37.23 | 0.02 | 0.00 | 0.21 | 0.01 | 5.67 | 2.00 | 0.31 |
| perf_harsh_pf1 | 9 | 54.94 | 0.02 | 37.35 | 0.02 | 0.00 | 0.21 | 0.01 | 5.44 | 2.00 | 0.18 |
| perf_harsh_pf2 | 9 | 54.95 | 0.02 | 37.24 | 0.02 | 0.00 | 0.21 | 0.01 | 5.55 | 2.00 | 0.12 |
| perf_ideal_pf0 | 3 | 90.41 | 0.14 | 0.44 | 0.03 | 0.00 | 0.35 | 0.02 | 5.31 | 3.30 | 0.51 |
| perf_ideal_pf1 | 3 | 90.41 | 0.14 | 0.44 | 0.03 | 0.00 | 0.35 | 0.02 | 5.31 | 3.30 | 0.30 |
| perf_ideal_pf2 | 3 | 90.41 | 0.14 | 0.44 | 0.03 | 0.00 | 0.35 | 0.02 | 5.31 | 3.30 | 0.19 |
| real_nominal_pf1 | 48 | 90.07 | 0.04 | 5.21 | 0.02 | 0.00 | 0.37 | 0.01 | 2.44 | 1.84 | 0.17 |
| real_qkv | 12 | 91.46 | 0.00 | 5.23 | 0.02 | 0.00 | 0.39 | 0.01 | 1.14 | 1.76 | 0.17 |
| real_o | 12 | 83.80 | 0.00 | 5.24 | 0.03 | 0.00 | 0.60 | 0.02 | 7.11 | 3.22 | 0.30 |
| real_gate;up | 12 | 91.98 | 0.00 | 5.17 | 0.01 | 0.00 | 0.27 | 0.01 | 1.39 | 1.18 | 0.11 |
| real_down | 12 | 89.03 | 0.19 | 5.24 | 0.02 | 0.00 | 0.38 | 0.01 | 2.85 | 2.28 | 0.18 |

## E3 Real set, PF 1 vs Run 21 (PF 0), seed 7

51/51 PASS; port utilisation 0.8865 -> 0.8862; cycles PF1/PF0 mean 1.0003 (min 0.9970, max 1.0034)

## E4 bs_core (descriptor -> x -> y in the scratchpad)

{
 "runs": 65,
 "pass": 65,
 "real_runs": 51,
 "cyc_core_over_engine_mean": 1.0233679137191185,
 "cyc_core_minus_engine_mean": 511.2352941176471,
 "cyc_core_minus_engine_min": 198,
 "cyc_core_minus_engine_max": 920,
 "front_pct_mean": 2.2699298599043662,
 "slice_idle_pct_mean": 8.150422931957259,
 "stall_dram_pct_mean": 5.112082175822327,
 "util_mean": 0.8665090770030642
}
