# Run 11 (2026-12-08 AM): VU and inter-matrix time → full decode-token time on the KV260

The Run-9 cycle model timed the BitSieve engine only. This study adds everything the firmware does between the matrices
(A3 §7.4): VU element-wise passes, attention with the KV-cache stream, the KV append, PicoRV32 firmware, and the LM head,
so the thesis gets a full tok/s. It also tests fixes that overlap or shorten the non-engine time.

**Labels.** Engine times: [sim, cycle-level, real Qwen3-0.6B plans of 8 decode tokens] (Run-9 model, nominal DRAM).
VU / attention / firmware: [sim, op-level model, `model/cycle/bitsieve_vu.py`] with [spec]/[est] parameters (below).
LM-head pass 1: Run-10 cycle results [sim]. No accuracy numbers are produced here (time only).

## Commands (repo root)
```
bash scripts/get_qwen3.sh                                  # weights (git-ignored)
pip install --break-system-packages tokenizers
python3 sim/2026-12-07_run9_cycle_model/capture.py         # real activations -> work/run9/acts.npz (~1 min)
cd sim/2026-12-08_run11_vu_token
python3 engine.py N3.0 S2.5 & python3 engine.py D4 N3.5    # engine_<point>.json (~10 s per point)
python3 study.py > study.log                               # results.json (~10 s)
python3 charts.py && python3 tables.py                     # R11_*.png, hist_example.json, tables.md
```

## Files
- `engine.py`: per-matrix engine times (total + per-tile reduce end) for D4 / N3.0 / N3.5 / S2.5 and engine variants
  base (A3.1), pf (descriptor prefetch), pfhf (pf + histogram filled by the VU quantise pass). Reproduces Run 9 exactly
  (D4 14.59 ms, N3.0 11.59 ms per token of layers).
- `study.py`: token composition + experiments E1–E7 → `results.json`; `tables.md` (tables.py); charts R11_2–R11_6 (charts.py).
- `hist_example.json`: real |x| log-bin histogram + scan result of layer 14 gate;up, token 0, N3.0 (for Figure S4 v2).

## VU model parameters (A3.1 = as specified; Run 11 = with fixes)
| parameter | A3.1 | Run 11 | label |
|---|---|---|---|
| clock | 250 MHz | 250 MHz | spec |
| element lanes E / pipeline fill P / SFU latency | 16 / 16 / 24 cycles | same | est |
| INT8 MAC array M | 128 MAC/cycle | 128 | spec (A3 §3.1) |
| KV-cache read path | S_AXI_HPC0, 1 port × 16 B/cycle, 400 ns | 4 HP ports via the slices (64 B/cycle), 300 ns | spec |
| PicoRV32 firmware | 40 cycles per VU command and per `bs` call | VU command queue (8 cycles per `bs`) | est |
| descriptor fetch | on the critical path (L + 8) | prefetched during the VU step | sim |
| front-end pass 1 | d_in / 4 cycles per matrix | histogram filled by the VU quantise pass | sim |
| VU post-processing of qkv / gate;up outputs | after the matrix | per tile while the engine streams the next tile | sim |
| KV cache | INT8 + FP16 scale per (pos, head) | same (INT4 tested for time only) | spec |
| softmax | scores of the whole context buffered | online, 256-position blocks | spec |

## Caveats
- The VU is an op-level model (one formula per pass); its parameters are design choices, not measurements. Scratchpad
  port conflicts between the engine reduce and the VU are ignored.
- The HPC0 path is modelled at its full 4 GB/s; HPC traffic also crosses the CCI-400, so the A3.1 attention time is,
  if anything, optimistic.
- KV-cache accuracy at INT8 is assumed (standard); the INT4 KV row is time only.
- A7-Lite numbers use Qwen3-0.6B only for comparison (its model is SmolLM2).
