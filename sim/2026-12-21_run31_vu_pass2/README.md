# Run 31 (2026-12-21 AM): LM-head pass 2 in RTL — block 11 `rtl/bs_refine.sv`

The top-K rows of the LM-head screen (pass 1, `bs_topk`) are re-read from the row-major INT8 copy on the engine's 4 HP
ports, refined with 64 INT8 MACs, scaled to fp32 logits exactly as A3 §7.5 and the token is picked (greedy, or Gumbel:
argmax fp32(z·1/T) + g·2⁻¹¹ with g regenerated from {TOK, row}). Golden: `model/golden/bitsieve_a3.py`
(`refine_records`, `refine_reads`, `refine_ref`, `vu_gumbel_pick`) and the Run-16 `headspec.py` (pass 2, final scale, greedy).

Labels: tb results are **simulated** (Icarus Verilog 12, Run-12 randomised AXI BFM); real cases use **real weights**
(Qwen3-0.6B tied head, Run-16 per-row-S INT8 copy, FP-model final hidden states); `s_subnormal.py` is **measured** on real
weights; Yosys numbers are **estimates** (Yosys 0.33, not Vivado).

## Layout and read schedule (new, A3 §5 / §6.6)
- Q region: row r at q_base + 1024 r (1 024 INT8 q = 16 t + r); scale region: row r at sc_base + 16 r ({S_i fp16, s8 × 8}).
- List entry k (row r): port c reads Q chunk c (256 B, 16 beats); port k mod 4 first reads the scale beat (1 beat).

## Commands (repo root)
```
python3 sim/2026-12-21_run31_vu_pass2/gen_vectors.py syn     # vectors/syn_* (no model needed)
python3 sim/2026-12-21_run31_vu_pass2/gen_vectors.py real    # work/run31/real_* (needs models/qwen3-0.6b; ~1 min with work/run16/head_q.npz)
bash sim/2026-12-21_run31_vu_pass2/sv/run_sv.sh syn|stress|perf|faults|rerr|real   # -> sv_results.txt, cycles.csv
python3 sim/2026-12-21_run31_vu_pass2/s_subnormal.py         # fp16-subnormal S_i check -> s_subnormal.json
python3 sim/2026-12-21_run31_vu_pass2/analyse.py && python3 sim/2026-12-21_run31_vu_pass2/charts.py
cd sim/2026-12-21_run31_vu_pass2/synth && bash synth.sh      # Yosys estimate (share pass skipped: it runs out of memory)
python3 tools/runs/r31_fig1.py                               # Figure R31.1 (F6)
```
tb_refine args: `+CASE=<dir> +RLP=<cycles per list row> +RLG=<% gaps> +ZR=<% result ready> +RERR=<port> +RERRID=<read>`,
BFM `+SEED +PAR +PRV +LMIN +LMAX +OUT`; build options `-Ptb_refine.FAULT=1..9`, `-Ptb_refine.OUTP=<outstanding>`.

## Files
- `gen_vectors.py`, `vectors/syn_*` (cfg / x / rows / exp / tok / sparse ddr.hex / case.json), `vectors/syn_summary.json`,
  `vectors/real_summary.json` (real images stay in work/: they hold weight rows)
- `sv/tb_refine.sv`, `sv/build.sh`, `sv/run_sv.sh`; results `sv_results.txt`, `cycles.csv`
- `s_subnormal.py`, `s_subnormal.json`; `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → `R31_2_refine_time.png`, `R31_3_refine_verif.png`
- `synth/synth.sh`, `synth/*_stat.txt`, `synth/*_depth.txt`, `synth/synth_summary.txt`
- `gen_real.log`

## Planted faults (FAULT parameter of bs_refine)
1 slice-2 x word + 1 · 2 group 0 closed one beat late · 3 i2f truncates · 4 fmul truncates · 5 ties → higher row ·
6 g·2⁻¹⁰ · 7 slice c reads Q chunk 3 − c · 8 s8 groups reversed · 9 fp16 subnormal S_i flushed to zero.
