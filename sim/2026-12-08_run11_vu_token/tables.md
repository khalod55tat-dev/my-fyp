# Run 11 tables (generated from results.json by tables.py)

## E1: full token at context 512 [sim: engine cycle model on real plans + op-level VU]

| configuration | engine only tok/s | A3.1 VU tok/s | Run-11 VU tok/s | Run-11 ms: engine / head / attention / VU / fw |
|---|---|---|---|---|
| D4+INT8 | 40.9 | 30.9 | 38.1 | 14.35 / 9.85 / 1.90 / 0.166 / 0.004 |
| D4+INT4 | 51.1 | 36.4 | 46.8 | 14.35 / 4.96 / 1.90 / 0.166 / 0.004 |
| D4+2P | 54.3 | 37.9 | 49.3 | 14.35 / 3.84 / 1.90 / 0.166 / 0.004 |
| N3.0+INT8 | 46.6 | 34.1 | 43.0 | 11.35 / 9.85 / 1.90 / 0.166 / 0.004 |
| N3.0+2P | 64.8 | 42.8 | 57.9 | 11.35 / 3.84 / 1.90 / 0.166 / 0.004 |
| N3.5+2P | 58.4 | 39.9 | 52.7 | 13.05 / 3.84 / 1.90 / 0.166 / 0.004 |
| S2.5+2P | 73.1 | 46.2 | 64.4 | 9.61 / 3.84 / 1.90 / 0.166 / 0.004 |

## E2: fix ladder (cumulative), context 512, tok/s

| step | dense+INT8 | dense+INT4 | N3.0+2P |
|---|---|---|---|
| A3.1 as specified (VU on HPC0, firmware per command) | 30.9 | 36.4 | 42.8 |
| + descriptor prefetch | 30.9 | 36.4 | 42.8 |
| + histogram filled by the VU quantise pass | 31.1 | 36.7 | 43.2 |
| + tile-streamed VU post-processing | 31.3 | 36.9 | 43.5 |
| + VU command queue (firmware off the critical path) | 31.4 | 37.0 | 43.7 |
| + KV cache read through the 4 engine HP ports | 38.1 | 46.8 | 57.9 |

## E3: context sweep, tok/s (KV via 4 HP ports / via HPC0)

| configuration | 128 | 256 | 512 | 1024 | 2048 | 4096 |
|---|---|---|---|---|---|---|
| D4+INT8 | 40.2 / 38.0 | 39.5 / 35.5 | 38.1 / 31.4 | 35.5 / 25.4 | 31.4 / 18.4 | 25.4 / 11.9 |
| D4+INT4 | 50.0 / 46.7 | 48.9 / 43.0 | 46.8 / 37.0 | 43.0 / 29.0 | 37.1 / 20.3 | 29.0 / 12.6 |
| N3.0+INT8 | 45.7 / 42.9 | 44.8 / 39.8 | 43.0 / 34.6 | 39.8 / 27.5 | 34.7 / 19.5 | 27.5 / 12.3 |
| N3.0+2P | 63.0 / 57.8 | 61.2 / 52.2 | 57.9 / 43.7 | 52.3 / 32.9 | 43.8 / 22.1 | 33.0 / 13.3 |
| S2.5+2P | 70.8 / 64.3 | 68.6 / 57.4 | 64.4 / 47.3 | 57.5 / 35.0 | 47.4 / 23.0 | 35.0 / 13.6 |
| attention ms/token | 0.50 / 1.90 | 0.97 / 3.77 | 1.90 / 7.50 | 3.76 / 14.95 | 7.49 / 29.86 | 14.95 / 59.68 |

## E5: KV precision x MAC array (N3.0+2P, KV via 4 HP), tok/s [time only]

| variant | 128 | 256 | 512 | 1024 | 2048 | 4096 |
|---|---|---|---|---|---|---|
| kv8_M128 | 63.0 | 61.2 | 57.9 | 52.3 | 43.8 | 33.0 |
| kv8_M256 | 63.0 | 61.2 | 57.9 | 52.3 | 43.8 | 33.0 |
| kv4_M128 | 63.1 | 61.3 | 58.0 | 52.4 | 44.0 | 33.2 |
| kv4_M256 | 64.0 | 63.0 | 61.2 | 57.8 | 52.1 | 43.5 |

## E6: scratchpad peak bytes [est]

| context | scores buffered | online softmax, 256-pos blocks |
|---|---|---|
| 128 | 29696 | 29696 |
| 256 | 29696 | 29696 |
| 512 | 30720 | 29696 |
| 1024 | 47104 | 29696 |
| 2048 | 79872 | 29696 |
| 4096 | 145408 | 29696 |

## E7: A7-Lite (Qwen3-0.6B for comparison only; INT8 head; VU 16 MAC + 4 lanes at 100 MHz)

| point | engine ms | VU ms | attention ms | tok/s | attention bound |
|---|---|---|---|---|---|
| D4|ctx128 | 248.5 | 12.5 | 9.3 | 3.83 | MAC |
| D4|ctx512 | 248.5 | 40.1 | 36.9 | 3.47 | MAC |
| N3.0|ctx128 | 212.8 | 12.5 | 9.3 | 4.44 | MAC |
| N3.0|ctx512 | 212.8 | 40.1 | 36.9 | 3.95 | MAC |

## Per-layer VU steps, Run-11 VU, context 512 (µs)

| phase | step | µs |
|---|---|---|
| pre_qkv | rmsnorm (sum sq + rsqrt, scale·γ, max) | 0.74 |
| pre_qkv | quantise x (INT8) | 0.32 |
| post_qkv | final scale y (4096) | 1.09 |
| post_qkv | q/k head RMSNorm (24 heads) | 1.76 |
| post_qkv | RoPE q, k | 0.83 |
| post_qkv | quantise q, k, v (INT8, per head) | 1.09 |
| post_qkv | KV append (write 2 KB) | 0.16 |
| attn | attention QK + softmax | 33.58 |
| attn | attention AV | 33.58 |
| attn | attention normalise | 0.67 |
| attn | quantise attn out (INT8) | 0.58 |
| post_o | final scale + residual add | 0.32 |
| post_o | rmsnorm | 0.74 |
| post_o | quantise x (INT8) | 0.32 |
| post_gu | final scale y (6144) | 1.60 |
| post_gu | SiLU(g)·u (+ max) | 0.83 |
| post_gu | quantise (INT8) | 0.83 |
| post_down | final scale + residual add | 0.32 |
