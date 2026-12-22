# Run 32 (2026-12-22 AM): the two-pass LM head in one bs_core descriptor

RTL under test: `rtl/bs_core.sv` (REFINE = 1: bs_refine, block 11, wired behind bs_topk; HP-port mux; x snoop; token words),
`rtl/bs_ctrl.sv` (w0.refine_en[6] + checks), `rtl/bs_gumbel.sv` (rk_o), `rtl/bs_soc.sv` (CSRs 0x18-0x24, not exercised here).
Only the scratchpad and the 4 HP ports (Run-12 randomised AXI BFM) are modelled.

Labels: [sim] Icarus Verilog 12; real cases = real Qwen3-0.6B weights (Run-16 uniform-S planes for pass 1, Run-16 per-row-S
INT8 copy for pass 2, FP-model final hidden state); synthetic = random weights + random pass-2 records; [est] Yosys 0.33.

## Commands (repo root)
```
python3 sim/2026-12-22_run32_refine_core/gen_vectors.py syn            # vectors/syn_rf_* (in git)
python3 sim/2026-12-22_run32_refine_core/gen_vectors.py real           # work/run32/ (needs models/qwen3-0.6b; ~30 s with a cached head)
cd sim/2026-12-22_run32_refine_core
bash sv/run_sv.sh syn      # 4 cases x 5 BFM settings (20 runs)
bash sv/run_sv.sh bad      # BAD 10..13 must be rejected
bash sv/run_sv.sh p2err    # SLVERR on a pass-2 read
bash sv/run_sv.sh faults   # FAULT_CTL 9..13 must FAIL
bash sv/run_sv.sh real real_en_p37_S2_K512 real_en_p37_S2G_K128_T1.0     # ~25-35 CPU-min each, MAXW 2^24
python3 analyse.py && python3 charts.py && bash synth/synth.sh
```

## Files
- `gen_vectors.py`  Run-29 pass-1 case files + `rf.hex` (RQ_BASE, RSC_BASE, RSX, RINVT), `exp.hex` (K refine words in
  tracker-word order), `tok.hex` (row, score, z), `rfd.hex` (sparse DDR records of the K rows), `case.json`
- `sv/tb_head2.sv`, `sv/build.sh`, `sv/run_sv.sh`
- `sv_results.txt` (one line per run), `cycles.csv`, `analysis.json`, `tables.md`, `R32_2_head_timeline.png`, `R32_3_verif.png`
- `synth/` (Yosys glue estimate before / after, sub-blocks black boxes; `bs_core_run31.sv`, `bs_ctrl_run31.sv` = commit f8e2b3e)
- `gen_real.log` (real vector generation)
