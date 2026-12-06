FP reference: PPL wiki 42.07 (H0 35.52, H1 49.81), code 12.66

### Uniform, per-type and per-layer (RTN)
| Config | fetched b/w | stored b/w | KL H0 (fit) | KL H1 (held-out) | KL code | top-1 wiki | PPL wiki | PPL code |
|---|---|---|---|---|---|---|---|---|
| dense INT4 | 4.00 | 4.00 | 0.450 | 0.469 | 0.357 | 62.8 % | 57.9 | 17.71 |
| uniform {4,skip} 2.5 | 2.50 | 4.00 | 0.654 | 0.682 | 0.585 | 58.2 % | 72.8 | 21.91 |
| per-type plan 2.5 (Run 6 plan) | 2.47 | 5.87 | 0.620 | 0.645 | 0.566 | 59.7 % | 65.9 | 21.90 |
| **per-layer plan 2.5** | 2.50 | 5.78 | 0.499 | 0.544 | 0.410 | 61.1 % | 61.6 | 18.02 |
| uniform {4,skip} 3.0 | 3.00 | 4.00 | 0.513 | 0.541 | 0.403 | 60.0 % | 61.3 | 18.30 |
| uniform nested N3.0 | 3.00 | 8.00 | 0.240 | 0.255 | 0.239 | 74.5 % | 46.4 | 15.93 |
| per-layer plan 3.0 (no floor) | 3.00 | 7.28 | 0.275 | 0.332 | 0.215 | 70.4 % | 50.2 | 15.04 |
| per-layer 3.0, family-corrected model (F1) | 3.00 | 7.55 | 0.273 | 0.275 | 0.233 | 71.6 % | 48.7 | 15.51 |
| per-layer 3.0 + low-bit floor (F2) = N3.0 | 3.00 | 8.00 | 0.240 | 0.255 | 0.239 | 74.5 % | 46.4 | 15.93 |
| per-type plan 3.0, cap 5 (Run 6 plan) | 3.00 | 4.80 | 0.476 | 0.452 | 0.347 | 66.1 % | 54.7 | 17.09 |
| per-layer plan 3.0, cap 5 | 3.00 | 5.00 | 0.393 | 0.472 | 0.334 | 63.0 % | 55.3 | 16.27 |
| uniform {4,skip} 3.5 | 3.50 | 4.00 | 0.451 | 0.469 | 0.376 | 64.8 % | 58.0 | 17.15 |
| uniform nested N3.5 | 3.50 | 8.00 | 0.158 | 0.180 | 0.134 | 77.3 % | 43.3 | 14.28 |
| per-layer plan 3.5 (no floor) | 3.50 | 7.91 | 0.172 | 0.201 | 0.160 | 76.1 % | 46.4 | 14.29 |
| **per-layer 3.5 + low-bit floor (F2)** | 3.50 | 8.00 | 0.158 | 0.168 | 0.125 | 77.1 % | 44.3 | 14.36 |
| uniform nested N4.0 | 4.00 | 8.00 | 0.105 | 0.135 | 0.093 | 80.9 % | 43.1 | 13.84 |

### GPTQ-rounded t (calibration: 2048 WikiText-2 tokens)
| Config | fetched b/w | stored b/w | KL H0 (fit) | KL H1 (held-out) | KL code | top-1 wiki | PPL wiki | PPL code |
|---|---|---|---|---|---|---|---|---|
| dense INT4, RTN | 4.00 | 4.00 | 0.450 | 0.469 | 0.357 | 62.8 % | 57.9 | 17.71 |
| dense INT4, GPTQ | 4.00 | 4.00 | 0.230 | 0.291 | 0.656 | 75.9 % | 50.0 | 22.92 |
| {4,skip} 3.0, RTN | 3.00 | 4.00 | 0.513 | 0.541 | 0.403 | 60.0 % | 61.3 | 18.30 |
| {4,skip} 3.0, GPTQ | 3.00 | 4.00 | 0.296 | 0.361 | 0.704 | 71.7 % | 53.3 | 23.98 |
| nested N3.0, RTN | 3.00 | 8.00 | 0.240 | 0.255 | 0.239 | 74.5 % | 46.4 | 15.93 |
| nested N3.0, GPTQ t + residual r | 3.00 | 8.00 | 0.360 | 0.405 | 0.433 | 67.2 % | 57.5 | 19.88 |
| per-layer 3.0 plan, GPTQ | 3.00 | 7.28 | 0.329 | 0.359 | 0.374 | 70.6 % | 53.4 | 17.71 |

### GPTQ: share of weights whose t differs from RTN, and residual clip rate (r outside [-8, 7])
| group | t changed | r clipped |
|---|---|---|
| qkv | 24.9 % | 25.0 % |
| o | 27.2 % | 27.4 % |
| gu | 22.3 % | 22.5 % |
| down | 30.7 % | 30.9 % |

### Additive KL model: predicted vs measured (H0)
| Config | predicted | measured | ratio |
|---|---|---|---|
| U\|I4 | 0.415 | 0.450 | 1.08 |
| U\|N3.0 | 0.271 | 0.240 | 0.89 |
| U\|S3.0 | 0.485 | 0.513 | 1.06 |
| U\|S2.5 | 0.650 | 0.654 | 1.01 |
| U\|N3.5 | 0.173 | 0.158 | 0.92 |
| U\|S3.5 | 0.425 | 0.451 | 1.06 |
| U\|N4.0 | 0.121 | 0.105 | 0.87 |
| L\|layer\|B3.0\|cap8.0 | 0.238 | 0.275 | 1.16 |
| L\|layer\|B2.5\|cap8.0 | 0.447 | 0.499 | 1.12 |
| L\|layer\|B3.5\|cap8.0 | 0.150 | 0.172 | 1.15 |
| L\|layer\|B3.0\|cap5.0 | 0.323 | 0.393 | 1.22 |
| T\|B2.5\|cap8.0 | 0.678 | 0.620 | 0.91 |
| T\|B3.0\|cap5.0 | 0.417 | 0.476 | 1.14 |
| F2\|floor\|B3.0 | 0.271 | 0.240 | 0.89 |
| F1\|famcorr\|B3.0 | 0.217 | 0.273 | 1.26 |
| F2\|floor\|B3.5 | 0.151 | 0.158 | 1.05 |
| F12\|both\|B3.0 | 0.241 | 0.240 | 0.99 |

### Key deltas (KL, %)
| comparison | H1 | code |
|---|---|---|
| per-layer 2.5 vs uniform S2.5 | -20.2 | -29.9 |
| per-layer 2.5 vs per-type 2.5 | -15.7 | -27.6 |
| per-layer 3.0 (no floor) vs N3.0 | +30.0 | -10.0 |
| F1 3.0 vs N3.0 | +7.9 | -2.6 |
| per-layer 3.5 (no floor) vs N3.5 | +11.8 | +19.6 |
| F2 3.5 vs N3.5 | -6.4 | -6.1 |
| per-layer cap 5 vs per-type cap 5 | +4.3 | -4.0 |
| per-layer cap 5 vs S3.0 | -12.8 | -17.2 |
| GPTQ vs RTN, dense INT4 | -37.9 | +83.5 |
| GPTQ vs RTN, nested N3.0 | +58.8 | +81.1 |
| RTN N3.0 vs GPTQ INT4 | -12.4 | -63.6 |
