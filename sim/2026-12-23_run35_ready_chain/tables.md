# Run 35 tables

## Before (Run-34 RTL, 3629fed) vs after (Run-35 RTL), same runs [sim]

| testbench | runs | PASS old / new | Δ cycles min / mean / max |
|---|---|---|---|
| tb_head2 | 20 | 20 / 20 | -31 / 7.4 / 202 |
| tb_core23 | 6 | 6 / 6 | -13 / 3.2 / 39 |
| tb_head | 8 | 8 / 8 | -92 / -14.4 / 20 |
| tb_gumbel_rtl | 6 | 6 / 6 | None / None / None |

Deterministic BFM (ideal, latency 40 fixed): Δ = [2, 2, 2, 2]; all runs: -1.271 … 0.593 % of the run's cycles.

## Chain testbench (reduce stream → bs_gumbel → bs_topk) [sim]

| RTL | case | verdict | latency | tracker stalls | input stalls | cycles | exposed |
|---|---|---|---|---|---|---|---|
| new | g_sat_o100_g0 | PASS | 31 | 356 | 356 | 1882 | 502 |
| new | g_rand_o100_g0 | PASS | 31 | 13012 | 13012 | 23465 | 5333 |
| new | g_sat_o100_g30 | PASS | 31 | 356 | 322 | 2243 | 502 |
| new | g_rand_o100_g30 | PASS | 31 | 12323 | 11123 | 23743 | 5333 |
| new | g_sat_o60_g0 | PASS | 31 | 356 | 356 | 1927 | 547 |
| new | g_rand_o60_g0 | PASS | 31 | 13012 | 13012 | 23799 | 5667 |
| new | g_sat_o60_g30 | PASS | 31 | 356 | 322 | 2291 | 550 |
| new | g_rand_o60_g30 | PASS | 31 | 12323 | 11123 | 24062 | 5652 |
| new | g_sat_o20_g0 | PASS | 31 | 356 | 356 | 2132 | 752 |
| new | g_rand_o20_g0 | PASS | 31 | 13012 | 13012 | 25413 | 7281 |
| new | g_sat_o20_g30 | PASS | 31 | 356 | 322 | 2491 | 750 |
| new | g_rand_o20_g30 | PASS | 31 | 12323 | 11123 | 25669 | 7259 |
| old | g_sat_o100_g0 | PASS | 30 | 356 | 356 | 1881 | 501 |
| old | g_rand_o100_g0 | PASS | 30 | 13012 | 13012 | 23464 | 5332 |
| old | g_sat_o100_g30 | PASS | 30 | 344 | 328 | 2281 | 501 |
| old | g_rand_o100_g30 | PASS | 30 | 11587 | 11169 | 23806 | 5332 |
| old | g_sat_o60_g0 | PASS | 30 | 356 | 356 | 1927 | 547 |
| old | g_rand_o60_g0 | PASS | 30 | 13012 | 13012 | 23799 | 5667 |
| old | g_sat_o60_g30 | PASS | 30 | 344 | 328 | 2320 | 540 |
| old | g_rand_o60_g30 | PASS | 30 | 11587 | 11169 | 24151 | 5677 |
| old | g_sat_o20_g0 | PASS | 30 | 356 | 356 | 2132 | 752 |
| old | g_rand_o20_g0 | PASS | 30 | 13012 | 13012 | 25413 | 7281 |
| old | g_sat_o20_g30 | PASS | 30 | 344 | 328 | 2560 | 780 |
| old | g_rand_o20_g30 | PASS | 30 | 11587 | 11169 | 25813 | 7339 |

## Real Qwen3-0.6B heads, Run-35 RTL (tb_head2, seed 7) [sim, real weights]

| case | verdict | cycles | Run 32 | Δ | pass 2 | pick |
|---|---|---|---|---|---|---|
| real_en_p37_S2G_K128_T0.7 | PASS | 790699 | 790712 | -13 | 2749 | 311 |
| real_en_p37_S2_K512 | PASS | 798706 | 798699 | 7 | 10595 | 311 |

## Planted faults [sim]

| case | verdict |
|---|---|
| reduce F15 YBP 0 | PASS |
| reduce F15 YBP 0 | PASS |
| reduce F15 YBP 30 | FAIL |
| reduce F15 YBP 30 | FAIL |
| reduce F15 YBP 70 | FAIL |
| reduce F15 YBP 70 | FAIL |
| gumbel F7 ORDY 100 | FAIL |
| gumbel F7 ORDY 100 | FAIL |
| gumbel F7 ORDY 60 | FAIL |
| gumbel F7 ORDY 60 | FAIL |
| gumbel F7 ORDY 20 | FAIL |
| gumbel F7 ORDY 20 | FAIL |

## Yosys 0.33 [est, not Vivado]

| block | RTL | LUT | FF | SRL | RAM32M16 | RAMB36 | DSP | LUT levels |
|---|---|---|---|---|---|---|---|---|
| bs_reduce | run34 | 586 | 89 | 0 | 14 | 0 | 0 | 15 |
| bs_gumbel | run34 | 5799 | 4115 | 170 | 0 | 4 | 4 | 16 |
| bs_reduce | run35 | 595 | 402 | 0 | 14 | 0 | 0 | 14 |
| bs_gumbel | run35 | 5709 | 4133 | 170 | 13 | 4 | 4 | 16 |

run34: chain_top longest path 16 LUT levels; bs_gumbel FF bits with an enable 9029 of 9030, largest enable net adv = 8607 loads (generic cells, before SRL packing)

run35: chain_top longest path 16 LUT levels; bs_gumbel FF bits with an enable 434 of 9048, largest enable net $auto$opt_dff.cc:219:make_patterns_logic$2702 = 336 loads (generic cells, before SRL packing)

## CI (local, 2 CPUs) [meas]

CI part 1 (347 s): 34 positive, 32 negative checks, 0 unexpected
CI part 2 (325 s): 19 positive, 2 negative checks, 0 unexpected
CI part 3 (2995 s): 2 positive, 5 negative checks, 0 unexpected
CI part 4 (624 s): 20 positive, 26 negative checks, 0 unexpected
