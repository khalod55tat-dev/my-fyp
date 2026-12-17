# Run 29 (2026-12-17 PM): LM-head pass 1 through `bs_core` (top-K tracker + Gumbel noise unit integrated)

Main item (BACKLOG, named by Run 28): wire `rtl/bs_gumbel.sv` (block 10) → `rtl/bs_topk.sv` (block 9) into `rtl/bs_core.sv`
so that one LM-head descriptor runs the whole pass 1 in RTL: descriptor → front-end → planner → 4 replay slices on the
HP ports → lanes → reduce → noise unit → tracker → K result words in the scratchpad.

## RTL changes
- `rtl/bs_ctrl.sv`: decodes w0.topk_en[25], log2K[29:26], gumbel_en[30] and **w6[31:16] = n_pad** (padding rows of the
  last tile, n_rows = 1024·n_tiles − n_pad; the chain pointer is w6[15:0]); new checks (blk_en, topk + STREAM, log2K 0 or
  > LK, n_pad > 1023, n_tiles > 256, K > n_rows, gumbel without topk or before any GSEED write); a Gumbel descriptor waits
  in START for rk_ok; RUN also waits for the tracker (`tk_busy`). Faults 5–7.
- `rtl/bs_core.sv`: parameter TOPK (1 = head path built), LK, ROM_FILE; y stream → `bs_gumbel` → `bs_topk` when topk_en
  (port B gets no y rows); new port `sk_we / sk_addr / sk_wdata` (one 64-b result word at y_dst + i, same ready as port B);
  Gumbel CSR inputs `g_seed`, `g_seed_load`, `g_tok`, `g_scale`, `g_sh`, output `g_rk_ok`; monitor registers 12–15 =
  tracker counters of the last head descriptor (cand, ins, stall, cyc). Faults 4, 8.
- `rtl/bs_soc.sv`: writes the result words into the 4-bank scratchpad; Gumbel CSRs tied off (not CPU-mapped yet).
- Build scripts of Runs 22 / 23 / 24 now also compile `bs_gumbel.sv` and `bs_topk.sv`.

## Files
| file | what |
|---|---|
| `gen_vectors.py` | `syn` → `vectors/syn_*` (4 cases, random weights, garbage padding rows aligned with x so an unmasked pad wins); `real` → `work/run29/` (4 full 149-tile head cases + shared DDR images, git-ignored) |
| `sv/tb_head.sv`, `sv/build.sh`, `sv/run_sv.sh` | testbench (tier words, Plan RAM, no port-B y write, K result words = golden set and order, counters, irq; `+BAD=1..9` rejected descriptors; `+SBR` port-B back-pressure; `+PREWAIT`), build, regression (`syn`, `bad`, `faults`, `real <cases>`) |
| `analyse.py`, `charts.py` | `analysis.json`, `tables.md`, `R29_2_head_core_timeline.png`, `R29_3_head_core_verif.png` |
| `synth/synth.sh` | Yosys 0.33 estimate of `bs_ctrl` (Run 29 vs Run 28) |
| `sv_results.txt`, `cycles.csv`, `gen_real.log` | raw results |

## Commands (repo root)
```
python3 sim/2026-12-17_run29_head_core/gen_vectors.py syn           # < 1 s
python3 sim/2026-12-17_run29_head_core/gen_vectors.py real          # ~1 min (+ headspec.build() once), needs models/qwen3-0.6b, tokenizers==0.21.1
bash sim/2026-12-17_run29_head_core/sv/run_sv.sh syn|bad|faults     # ~4 min each
bash sim/2026-12-17_run29_head_core/sv/run_sv.sh real real_en_p37_S2_K512 ...   # ~25-40 min per full head in Icarus
python3 sim/2026-12-17_run29_head_core/analyse.py && python3 sim/2026-12-17_run29_head_core/charts.py
```
Labels: [sim] = Icarus Verilog 12 cycle counts with the Run-12 randomised AXI BFM (tb defaults: ARREADY 70 %, RVALID 80 %,
latency 40–160 cycles, seed 7 for the real cases); inputs real (Qwen3-0.6B tied head, Run-16 uniform-S planes, FP-model
final hidden state, prompts 'en' / 'code' of Run 27) or synthetic; [est] = Yosys, not Vivado.
