# Run 12 (2026-12-08 PM): pre-RTL verification kit

RTL starts about 12 Dec. This run turns the golden model into a verification kit the RTL can be dropped into:
1. **Golden-model additions** (`model/golden/bitsieve_a3.py`): `agu16()` (the real 16-beat AXI reads, A3 §6.3), STREAM mode
   (`stream_descriptor`, `stream_reads`, `stream_fifo`: descriptor mode 2 with a fixed reorder contract), and the LM-head
   top-K tracker (`topk_key`, `topk_reference`, `topk_tracker` with timing).
2. **LM-head tracker study on real data** (`head_tracker.py`, `tracker_timing.py`): what the tracker must compare (the reduce
   output y_int is not the logit: logit = s_x·S_i·y_int/16 with a per-row FP16 S_i), and how big its FIFO / heap must be.
3. **New vectors** (`gen_vectors.py` → `vectors/`, format in `vectors/FORMAT_RUN12.md`).
4. **Clocked SystemVerilog testbenches** (`sv/`) with a randomised AXI read-slave BFM for the 4 HP ports
   (random ARREADY, latency, RVALID gaps, RREADY; protocol checks; fault injection), plus a top-K tracker check.

## Commands (repo root)
```bash
bash scripts/get_qwen3.sh; pip install --break-system-packages tokenizers     # weights (git-ignored)
# work/data/wikitext2_test_head.txt: the Run-7 WikiText-2 copy (sha256 c102257d…, see sim/2026-12-06_run7_qwen3_perlayer/README.md)
python3 sim/2026-12-08_run12_verif_kit/capture.py        # FP h (768 positions) + layer-13 q/K/V -> work/run12/ (~40 s)
python3 sim/2026-12-08_run12_verif_kit/head_tracker.py   # head ranking variants -> head_results.json (~2 min, ~4 GB RAM)
python3 sim/2026-12-08_run12_verif_kit/tracker_timing.py # tracker timing on 16 real screens -> tracker_timing.json (~3 min)
python3 sim/2026-12-08_run12_verif_kit/gen_vectors.py    # -> vectors/, vectors_summary.json (~30 s)
cd sim/2026-12-08_run12_verif_kit/sv && bash run_sv.sh   # Icarus Verilog 12 regression -> sv_results.txt (~40 min, 1 CPU)
cd ../../.. && python3 sim/2026-12-08_run12_verif_kit/charts.py   # R12_2..R12_4 PNGs, sv_summary.json
```

## Files
| File | What |
|---|---|
| `capture.py` → `capture_info.json` | real data: final-norm h at every 2nd position of wiki windows 24–31 + code windows 4–7 (768), layer-13 q/K/V of wiki window 24 |
| `head_tracker.py` → `head_results.json`, `head_tracker.log` | two-pass head (N3.0 screen + INT8 refine of K rows) with 4 pass-1 rankings: E exact S_i·y_int, F fp32 key, N y_int only, U uniform super-scale head |
| `tracker_timing.py` → `tracker_timing.json` | tracker timing (fill + heapify, 4-wide pre-filter, insert FIFO, heap insert time) on 16 real screens |
| `gen_vectors.py` → `vectors/`, `vectors_summary.json` | `engine_axi16/<case>/axi16.hex` for the 7 Run-8 cases; `stream_syn`, `stream_realK`, `stream_long`; `topk_real`, `topk_real_rowS`, `topk_ties`, `topk_ties_rowS` |
| `sv/axi_rd_bfm.svh` | reusable AXI4 read-slave BFM (4 ports, random back-pressure, protocol checks, faults) |
| `sv/tb_engine_axi.sv` | clocked 4-slice read path on the Run-8 cases (forced-assignment mode) |
| `sv/tb_stream_axi.sv` | STREAM descriptor: per-slice staging + in-order VU drain |
| `sv/tb_topk.sv` | tracker: key transform, tie rule, selection |
| `sv/run_sv.sh` → `sv/sv_results.txt` | regression (7 cases × profiles × seeds, STREAM sweep, negative controls) |
| `charts.py` → `R12_2_head_ranking.png`, `R12_3_tracker.png`, `R12_4_axi.png`, `sv_summary.json` | charts |

## Labels
- Head ranking quality: **measured**, real Qwen3-0.6B tied head and real h (FP layers; 512 wiki + 256 code positions), N3.0 screen with the golden front-end on INT8 x, hardware scale format.
- Tracker timing: **simulated**, behavioural golden model on 16 real screens; tile spacing 6 443 cycles = the Run-10 N3.0 screen [sim].
- Testbench cycles, port utilisation, STREAM efficiency: **simulated** in Icarus against a *randomised stress BFM*, not a model of the KV260's PS/DDR. They show the logic stays correct and where buffering matters, not KV260 bandwidth (use the Run-9 cycle model for that).
