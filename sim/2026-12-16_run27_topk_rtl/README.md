# Run 27 (2026-12-16 PM): RTL block 9 — LM-head top-K tracker (`rtl/bs_topk.sv`)

**Goal.** Build the A3 §6.6 top-K tracker (Run 10 two-pass head, Run 12 key / structure, Run 17 K = 512, Run 18 Gumbel
K = 128) in RTL and check it bit-exactly (set and order) against the golden `topk_reference` on synthetic and real
Qwen3-0.6B head screens, with the stream timing of the real head (tile period 4 418 cycles for S2.0, 6 443 for N3.0).

## Commands (from the repo root)
```bash
apt-get install -y iverilog yosys                 # Icarus Verilog 12, Yosys 0.33
python3 sim/2026-12-16_run27_topk_rtl/gen_vectors.py syn     # -> vectors/syn_* (in git)
bash scripts/get_qwen3.sh; pip install --break-system-packages "tokenizers==0.21.1"   # 1.0.0 has no encode()
python3 sim/2026-12-16_run27_topk_rtl/gen_vectors.py real    # -> work/run27/real_* (15 cases, ~1 min with the cached head)
cd sim/2026-12-16_run27_topk_rtl/sv
bash run_sv.sh syn; bash run_sv.sh stress; bash run_sv.sh faults; bash run_sv.sh real; bash run_sv.sh realbb   # ~10 min
cd .. && python3 analyse.py && python3 charts.py && (cd synth && bash synth.sh)
cd ../.. && python3 tools/runs/r27_fig1.py && node tools/drawio/render_dv.js diagrams/daily diagrams/daily/R27_1_TopK_Tracker_RTL_F6.drawio
```

## Files
| File | What |
|---|---|
| `../../rtl/bs_topk.sv` | block 9: beat register + 4-wide pre-filter, FIFO 8, min-heap (root register + sibling-pair RAM), fill / heapify / run / sorted output; FAULT 1–7 |
| `gen_vectors.py` | synthetic + real cases (y.hex, topk.hex = golden `topk_reference`, case.json with the golden `topk_tracker` counters) |
| `vectors/syn_*` | 8 synthetic cases; `vectors/real_summary.json` describes the 15 real cases (rebuilt, git-ignored) |
| `sv/tb_topk_rtl.sv`, `sv/build.sh`, `sv/run_sv.sh` | testbench (reduce order, tile period, random gaps / back-pressure, garbage padding rows), modes syn / stress / real / realbb / faults / ci |
| `analyse.py` → `analysis.json`, `tables.md`, `cycles.csv`; `charts.py` → `R27_2_topk_rtl_results.png`, `R27_3_inserts_per_tile.png` | summary |
| `synth/` | Yosys 0.33 estimate (LK = 9 and 7) |
| `sv_results.txt`, `run_*.log`, `gen_*.log` | regression output (`sv_results_v1.txt` = first RTL version, before the 3-compare and BRAM changes) |

## Labels
- PASS / FAIL, cycles, inserts, stalls: **simulated** (Icarus Verilog 12, RTL `bs_topk` with a behavioural reduce-stream
  driver; not the full bs_core). Inputs **real** (Qwen3-0.6B tied head with the Run-16 uniform-S planes; hidden states
  from the FP model on two own prompts, 'en' and 'code', 5 positions; screens S2.0 / N3.0 with the golden front-end;
  Gumbel keys from the golden segmented-ROM unit, T = 1) and **synthetic**.
- Golden counters: behavioural golden model (`topk_tracker`, rows in index order, 8-cycle inserts); the RTL gets rows
  in reduce order, so its counters differ by < 1 %; an exact replay in reduce order (`analyse.py`) equals the RTL count.
- LUT / FF / BRAM / levels: **estimated** with Yosys 0.33 (not Vivado). Per-token µs: **estimate** at 250 MHz.
