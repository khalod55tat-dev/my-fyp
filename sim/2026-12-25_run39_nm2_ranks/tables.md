# Run 39 tables (NM2, one BitSieve unit per rank / DIMM)

## 1. Tokens per second, ctx 512, shared DDR4-channel link (16.2 GB/s, RTT 100 ns, x broadcast, y 64-b, serial) [sim]

| model | point | HOST (1 engine on the channel) | NM N=1 | N=2 | N=4 | N=8 | N=8 / HOST | N=8 no link |
|---|---|---|---|---|---|---|---|---|
| Qwen3-0.6B | N3.0 | 62.2 | 61.4 | 115.8 | 204.5 | 341.3 | 5.49x | 369.5 |
| Qwen3-0.6B | D4 | 52.4 | 51.8 | 99.3 | 182.1 | 315.4 | 6.02x | 339.3 |
| Qwen3-4B | N3.0 | 9.7 | 9.7 | 18.8 | 36.2 | 67.3 | 6.90x | 70.4 |
| Qwen3-4B | D4 | 7.7 | 7.7 | 15.1 | 29.3 | 56.0 | 7.24x | 58.1 |
| Qwen3-8B | N3.0 | 5.4 | 5.4 | 10.6 | 20.6 | 38.9 | 7.23x | 40.2 |
| Qwen3-8B | D4 | 4.2 | 4.2 | 8.4 | 16.4 | 31.5 | 7.46x | 32.4 |

BitSieve (N3.0) over dense INT4 (D4) at equal N [sim]:

| model | N=1 | N=2 | N=4 | N=8 |
|---|---|---|---|---|
| Qwen3-0.6B | 1.18x | 1.17x | 1.12x | 1.08x |
| Qwen3-4B | 1.26x | 1.25x | 1.24x | 1.20x |
| Qwen3-8B | 1.27x | 1.27x | 1.26x | 1.23x |

## 2. Row policy and DRAM rule, N3.0, ctx 512 (tok/s; idle share of unit-time in the matrices) [sim]

| model | N | row, Run-9 rule | row, flat (Ramulator) | tile, Run-9 rule | tile idle share |
|---|---|---|---|---|---|
| Qwen3-0.6B | 2 | 115.8 | 118.2 | 95.0 | 25 % |
| Qwen3-0.6B | 4 | 204.5 | 210.1 | 123.5 | 52 % |
| Qwen3-0.6B | 8 | 341.3 | 354.8 | 145.4 | 72 % |
| Qwen3-4B | 2 | 18.8 | 19.2 | 16.0 | 19 % |
| Qwen3-4B | 4 | 36.2 | 37.0 | 29.9 | 23 % |
| Qwen3-4B | 8 | 67.3 | 69.4 | 39.5 | 49 % |
| Qwen3-8B | 2 | 10.6 | 10.8 | 10.6 | 0 % |
| Qwen3-8B | 4 | 20.6 | 21.0 | 19.8 | 4 % |
| Qwen3-8B | 8 | 38.9 | 39.9 | 29.5 | 28 % |

## 3. Token breakdown, N3.0 row, ctx 512, serial link (ms) [sim]

| model | N | matrices | attention | head (p1 + p2) | host VU | link | total |
|---|---|---|---|---|---|---|---|
| Qwen3-0.6B | 1 | 11.35 | 1.90 | 2.66 | 0.17 | 0.22 | 16.30 |
| Qwen3-0.6B | 2 | 5.87 | 0.97 | 1.36 | 0.21 | 0.22 | 8.63 |
| Qwen3-0.6B | 4 | 3.17 | 0.50 | 0.71 | 0.29 | 0.22 | 4.89 |
| Qwen3-0.6B | 8 | 1.74 | 0.27 | 0.37 | 0.33 | 0.22 | 2.93 |
| Qwen3-4B | 1 | 91.03 | 4.78 | 6.38 | 0.41 | 0.66 | 103.26 |
| Qwen3-4B | 2 | 46.33 | 2.42 | 3.26 | 0.47 | 0.66 | 53.13 |
| Qwen3-4B | 4 | 23.46 | 1.24 | 1.69 | 0.54 | 0.66 | 27.59 |
| Qwen3-4B | 8 | 11.95 | 0.65 | 0.89 | 0.70 | 0.66 | 14.87 |
| Qwen3-8B | 1 | 170.25 | 4.78 | 10.17 | 0.54 | 0.82 | 186.56 |
| Qwen3-8B | 2 | 85.49 | 2.42 | 5.19 | 0.60 | 0.82 | 94.52 |
| Qwen3-8B | 4 | 43.14 | 1.24 | 2.69 | 0.67 | 0.82 | 48.57 |
| Qwen3-8B | 8 | 21.93 | 0.65 | 1.41 | 0.86 | 0.82 | 25.68 |

## 4. ctx 4096, N3.0 row (tok/s) [sim]

| model | HOST | N=1 | N=2 | N=4 | N=8 |
|---|---|---|---|---|---|
| Qwen3-0.6B | 34.3 | 34.1 | 66.0 | 122.7 | 219.3 |
| Qwen3-4B | 7.4 | 7.3 | 14.4 | 27.9 | 52.6 |
| Qwen3-8B | 4.6 | 4.6 | 9.0 | 17.6 | 33.5 |

## 5. Shared host link, Qwen3-0.6B / Qwen3-8B, N=8, N3.0 row, ctx 512 (tok/s) [sim]

| model | link GB/s | RTT 100 ns | RTT 1 us | y as fp16 (RTT 100) | x unicast (RTT 100) | overlap (RTT 100) |
|---|---|---|---|---|---|---|
| Qwen3-0.6B | 2 | 226.4 | 220.1 | 295.4 | 195.1 | 226.4 |
| Qwen3-0.6B | 4 | 280.2 | 270.6 | 327.6 | 254.9 | 280.2 |
| Qwen3-0.6B | 8 | 318.0 | 305.7 | 346.4 | 301.1 | 318.0 |
| Qwen3-0.6B | 16.2 | 341.3 | 327.1 | 356.8 | 331.4 | 341.3 |
| Qwen3-0.6B | 32 | 353.8 | 338.6 | 362.1 | 348.4 | 353.8 |
| Qwen3-0.6B | 64 | 360.6 | 344.8 | 364.8 | 357.7 | 360.6 |
| Qwen3-8B | 2 | 31.9 | 31.7 | 36.8 | 29.0 | 34.5 |
| Qwen3-8B | 4 | 35.5 | 35.3 | 38.4 | 33.7 | 37.1 |
| Qwen3-8B | 8 | 37.7 | 37.5 | 39.3 | 36.7 | 38.6 |
| Qwen3-8B | 16.2 | 38.9 | 38.7 | 39.7 | 38.4 | 39.4 |
| Qwen3-8B | 32 | 39.5 | 39.3 | 40.0 | 39.2 | 39.8 |
| Qwen3-8B | 64 | 39.9 | 39.6 | 40.1 | 39.7 | 40.0 |

Link bytes per token (N3.0, x broadcast, y 64-b): Qwen3-0.6B 3.3 / 3.3 / 3.3 / 3.4 MB (N 1/2/4/8); Qwen3-4B 10.4 / 10.4 / 10.4 / 10.4 MB (N 1/2/4/8); Qwen3-8B 12.9 / 12.9 / 13.0 / 13.0 MB (N 1/2/4/8)

## 6. Head pass 2: local top-K per unit vs merged top-K split (est., + 2 RTT), N3.0 row (tok/s)

| model | N | local K per unit | split K/N |
|---|---|---|---|
| Qwen3-0.6B | 1 | 61.4 | 61.4 |
| Qwen3-0.6B | 2 | 115.8 | 116.1 |
| Qwen3-0.6B | 4 | 204.5 | 205.5 |
| Qwen3-0.6B | 8 | 341.3 | 344.7 |
| Qwen3-8B | 1 | 5.4 | 5.4 |
| Qwen3-8B | 2 | 10.6 | 10.6 |
| Qwen3-8B | 4 | 20.6 | 20.6 |
| Qwen3-8B | 8 | 38.9 | 39.1 |

## 7. Plan made at the host vs in every unit (Qwen3-0.6B N3.0, N=1 plans, per token) [meas, golden plans]

x (INT8 + s_x) 201.2 KB vs Plan RAM words 174.7 KB per token (0.87x): sending the plan instead of x does not remove x (the lanes need it), so the plan is made in every unit (replicated front-end + planner, ≈ 4.4 k LUT [est, Run 19]) unless a unit has no room for it.

## 8. Ramulator 2.1 check of one unit's read stream (layers 0 / 13 / 27, token 0, one tile each) [sim]

| point | h (rows per tile) | bytes | contiguous runs | B per run | Ramulator eff. (of 19.2 GB/s) | Run-9 rule eff. | row hits |
|---|---|---|---|---|---|---|---|
| N3.0 | 1024 | 8.43 MB | 4345 | 1940 | 94.0 % | 81.9 % | 81.7 % |
| N3.0 | 512 | 4.21 MB | 4345 | 970 | 93.8 % | 79.5 % | 77.4 % |
| N3.0 | 256 | 2.11 MB | 4345 | 485 | 94.2 % | 75.0 % | 74.8 % |
| N3.0 | 128 | 1.05 MB | 4345 | 242 | 94.8 % | 67.5 % | 73.1 % |
| D4 | 1024 | 11.18 MB | 336 | 33280 | 93.6 % | 84.3 % | 88.0 % |
| D4 | 512 | 5.59 MB | 336 | 16640 | 93.7 % | 84.2 % | 86.5 % |
| D4 | 256 | 2.80 MB | 336 | 8320 | 93.8 % | 83.9 % | 84.5 % |
| D4 | 128 | 1.40 MB | 336 | 4160 | 94.6 % | 83.3 % | 84.6 % |
