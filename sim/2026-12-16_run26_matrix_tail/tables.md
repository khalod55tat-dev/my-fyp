# Run 26 tables (simulated: Icarus Verilog 12, RTL engine + Run-12 AXI BFM, nominal, seed 7; real Qwen3-0.6B data)

## T1 ORD 1 (largest unit first) vs ORD 0 (plan order), by matrix group

| group | runs | cycles change mean | best | worst | imbalance ORD 0 → 1 (% slice-cycles) | fixed tail | port util ORD 0 → 1 |
|---|---|---|---|---|---|---|---|
| down | 9 | -0.99 % | -3.21 % | +0.27 % | 3.97 → 2.98 | 2.47 | 0.875 → 0.884 |
| gate;up | 9 | -1.11 % | -5.20 % | +0.38 % | 1.99 → 0.89 | 1.28 | 0.912 → 0.922 |
| o | 9 | -6.58 % | -9.65 % | -1.90 % | 9.77 → 3.39 | 3.41 | 0.808 → 0.865 |
| qkv | 9 | -0.74 % | -4.83 % | +0.63 % | 1.66 → 0.92 | 1.91 | 0.906 → 0.913 |
| all | 36 | -2.36 % | -9.65 % | +0.63 % | 4.35 → 2.05 | | 0.875 → 0.896 |

## T2 Per run

| run | units × tiles | cycles ORD 0 | ORD 1 | change | imbalance 0 → 1 |
|---|---|---|---|---|---|
| en.0.down.t1.N3.0 | 24 × 1 | 21453 | 20824 | -2.93 % | 4.11 → 1.23 % |
| en.0.down.t1.N3.5 | 24 × 1 | 24493 | 24125 | -1.50 % | 2.86 → 1.36 % |
| en.0.down.t1.S2.5 | 24 × 1 | 17970 | 17982 | +0.07 % | 3.55 → 3.55 % |
| en.0.gu.t1.N3.0 | 8 × 6 | 41303 | 40646 | -1.59 % | 2.17 → 0.58 % |
| en.0.gu.t1.N3.5 | 8 × 6 | 47517 | 47115 | -0.85 % | 1.17 → 0.34 % |
| en.0.gu.t1.S2.5 | 8 × 6 | 34706 | 34245 | -1.33 % | 2.10 → 0.78 % |
| en.0.o.t1.N3.0 | 16 × 1 | 15424 | 14223 | -7.79 % | 9.43 → 1.81 % |
| en.0.o.t1.N3.5 | 16 × 1 | 17814 | 17476 | -1.90 % | 9.45 → 7.68 % |
| en.0.o.t1.S2.5 | 16 × 1 | 13331 | 12424 | -6.80 % | 11.05 → 4.54 % |
| en.0.qkv.t1.N3.0 | 8 × 4 | 27576 | 27270 | -1.11 % | 1.26 → 0.16 % |
| en.0.qkv.t1.N3.5 | 8 × 4 | 32270 | 31997 | -0.85 % | 2.16 → 1.31 % |
| en.0.qkv.t1.S2.5 | 8 × 4 | 22995 | 23047 | +0.23 % | 0.46 → 0.68 % |
| en.13.down.t1.N3.0 | 24 × 1 | 20895 | 20701 | -0.93 % | 1.35 → 0.43 % |
| en.13.down.t1.N3.5 | 24 × 1 | 24224 | 24092 | -0.54 % | 1.35 → 0.79 % |
| en.13.down.t1.S2.5 | 24 × 1 | 18100 | 17519 | -3.21 % | 4.59 → 1.50 % |
| en.13.gu.t1.N3.0 | 8 × 6 | 41310 | 40749 | -1.36 % | 1.96 → 0.61 % |
| en.13.gu.t1.N3.5 | 8 × 6 | 47686 | 47613 | -0.15 % | 1.61 → 1.46 % |
| en.13.gu.t1.S2.5 | 8 × 6 | 35809 | 33948 | -5.20 % | 5.32 → 0.12 % |
| en.13.o.t1.N3.0 | 16 × 1 | 15225 | 14322 | -5.93 % | 8.03 → 2.22 % |
| en.13.o.t1.N3.5 | 16 × 1 | 17473 | 16539 | -5.35 % | 7.53 → 2.30 % |
| en.13.o.t1.S2.5 | 16 × 1 | 13105 | 12356 | -5.72 % | 9.74 → 4.26 % |
| en.13.qkv.t1.N3.0 | 8 × 4 | 27671 | 27670 | -0.00 % | 1.52 → 1.53 % |
| en.13.qkv.t1.N3.5 | 8 × 4 | 31770 | 31760 | -0.03 % | 0.64 → 0.62 % |
| en.13.qkv.t1.S2.5 | 8 × 4 | 24247 | 23075 | -4.83 % | 5.67 → 0.86 % |
| en.27.down.t1.N3.0 | 23 × 1 | 23065 | 23127 | +0.27 % | 9.96 → 10.19 % |
| en.27.down.t1.N3.5 | 23 × 1 | 24947 | 24896 | -0.20 % | 4.01 → 3.85 % |
| en.27.down.t1.S2.5 | 23 × 1 | 18162 | 18171 | +0.05 % | 3.91 → 3.98 % |
| en.27.gu.t1.N3.0 | 8 × 6 | 41019 | 41050 | +0.08 % | 1.53 → 1.60 % |
| en.27.gu.t1.N3.5 | 8 × 6 | 47348 | 47526 | +0.38 % | 0.91 → 1.28 % |
| en.27.gu.t1.S2.5 | 8 × 6 | 34334 | 34360 | +0.08 % | 1.18 → 1.26 % |
| en.27.o.t1.N3.0 | 16 × 1 | 15778 | 14620 | -7.34 % | 11.40 → 4.40 % |
| en.27.o.t1.N3.5 | 16 × 1 | 18198 | 16442 | -9.65 % | 11.34 → 1.91 % |
| en.27.o.t1.S2.5 | 16 × 1 | 13164 | 12011 | -8.76 % | 9.96 → 1.34 % |
| en.27.qkv.t1.N3.0 | 8 × 4 | 27560 | 27631 | +0.26 % | 1.37 → 1.62 % |
| en.27.qkv.t1.N3.5 | 8 × 4 | 31656 | 31857 | +0.63 % | 0.42 → 1.04 % |
| en.27.qkv.t1.S2.5 | 8 × 4 | 23203 | 22978 | -0.97 % | 1.47 → 0.50 % |

## T3 Per-token estimate (28 layers, mean of layers 0/13/27 per group, 250 MHz; engine only)

| format | layers ms ORD 0 | ORD 1 | saved ms | saved % |
|---|---|---|---|---|
| N3.0 | 11.882 | 11.679 | 0.203 | 1.71 % |
| N3.5 | 13.641 | 13.494 | 0.148 | 1.08 % |
| S2.5 | 10.047 | 9.786 | 0.262 | 2.60 % |

Indicative only: thesis point 62.2 tok/s (Run 17, ctx 512) with 0.203 ms less → 63.0 tok/s.

## T4 Unit-level model (policies; fitted r, L to ORD 0; checked on ORD 1)

fit r = 0.95, L = 140 cycles; P0 vs RTL ORD 0 MAE 0.11 % (max 0.29 %); P1 vs RTL ORD 1 (not fitted) MAE 0.14 % (max 0.34 %)

| group | P1 largest-first after plan (= ORD 1) | P2 oracle largest-first | P3 P1 + Stream-K tail split | perfect balance |
|---|---|---|---|---|
| down | -0.84 % | -1.32 % | -3.09 % | -4.97 % |
| gate;up | -0.97 % | -1.35 % | -1.44 % | -2.42 % |
| o | -5.98 % | -6.86 % | -7.78 % | -10.50 % |
| qkv | -0.67 % | -1.20 % | -0.97 % | -2.49 % |

## synth

```
bs_dispatch_ord0: Longest topological path in bs_dispatch (length=9): |  Number of cells: 1675; FDCE 218; FDRE 416; LUT2 115; LUT3 59; LUT4 18; LUT5 98; LUT6 215;
bs_dispatch_ord1: Longest topological path in bs_dispatch (length=9): |  Number of cells: 2581; FDCE 294; FDRE 800; LUT2 209; LUT3 87; LUT4 22; LUT5 42; LUT6 500;
```

## formal

```
RESULT fv_dispatch_ord_f11 FAIL 6 steps=10 fv_dispatch_ord.sv:163 
RESULT fv_dispatch_ord_main FAIL 741 steps=48 fv_dispatch_ord.sv:186
```

## Planted faults (ORD 1)

- fault 1: 4/6 runs FAIL → DETECTED
- fault 2: 3/6 runs FAIL → DETECTED
- fault 3: 5/6 runs FAIL → DETECTED
- fault 4: 5/6 runs FAIL → DETECTED
- fault 5: 2/6 runs FAIL → DETECTED
- fault 6: 1/6 runs FAIL → DETECTED
- fault 7: 5/6 runs FAIL → DETECTED
- fault 8: 4/6 runs FAIL → DETECTED
- fault 9: 5/6 runs FAIL → DETECTED
- fault 10: 5/6 runs FAIL → DETECTED
- fault 11: 5/6 runs FAIL → DETECTED
