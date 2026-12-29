# Run 46 (2026-12-29 AM): fp16 Y writer at the reduce output (RTL block 13)

BACKLOG item "fp16 Y writer at the reduce output" (A4 §7 item 2): a near-memory unit applies the A3 §7.5 final scale to its
own rows and returns **fp16** (the A4 Y packet, 2 B per row) instead of 36-b y_int in 64-b words. New `rtl/bs_ywr.sv`,
wired into `rtl/bs_core.sv` / `rtl/bs_ctrl.sv` behind descriptor bit **w0.y16_en[7]**.

**Labels.** [meas] real Qwen3-0.6B weights through the golden model (numpy). [sim] Icarus Verilog 12, `bs_core` in
`sv/tb_core46.sv` (copy of tb_core41) with the Run-12 randomised AXI BFM (nominal ARREADY 90 % / RVALID 95 % / latency
40–160; harsh 40 % / 50 % / 100–400; ideal 100 % / 40). [est] Yosys 0.33, not Vivado. Synthetic = random weights /
activations; real = Qwen3-0.6B weights × activations from an FP forward pass of the Run-19 'en' prompt (q8 at the matrix
input, so x and s_x are real). No board.

## Design (golden: `model/golden/bitsieve_a3.py`, Run-46 section)
- z_i = fp32(y_int)·c_i, c_i = fp32(s_x·2⁻⁴)·fp32(S_i) (= `vu_a3.final_scale`); y16 = fp16(z): RNE, fp16 subnormals kept,
  |z| > 65 504 → ±65 504 (no inf), −0 kept (`f32_to_f16_sat`, checked against numpy's cast on 3.1 M values, `check_f2h.py`).
- s_x: the scratchpad word after x (x_src + d_in/4) = the A4 X packet; bs_ctrl reads it as a 9th descriptor word.
- S_i: new **SS region** after SC (SS_base = SC_base + n_tiles·(d_in/128)·h), 4 bank sub-regions (rows with row[5:4] = k
  in sub-region k); at start a loader reads sub-region k on HP port k into SS bank k (256 × 128 b); the engine waits
  (ARREADY 0) until the load is done.
- Output: one 64-b word per reduce beat {y16 of rows r+48, r+32, r+16, r} at y_dst + τ·h/4 + r[9:6]·16 + r[3:0], via the
  sk port; n_tiles·h/4 words (4× fewer than y_int).
- Pipeline: 9 cycles (i2f 4 ‖ SS read + fp16→fp32 + fmul 4, fmul 3, fp32→fp16 2), free running, 16-entry FIFO + credits.
- Descriptor checks: y16_en with topk_en / STREAM / YWR = 0 / more than SSMAX = 8 192 rows → rejected; x bound + 1 word,
  y bound n_tiles·h/4 words.

## Commands (repo root)
```
bash scripts/get_qwen3.sh                                              # real cases and realdata.py only
python3 sim/2026-12-29_run46_y16_writer/check_f2h.py                   # fp32 -> fp16 reference vs numpy
python3 sim/2026-12-29_run46_y16_writer/realdata.py                    # real outputs through the Y writer (~3 min)
python3 sim/2026-12-29_run46_y16_writer/gen_vectors.py syn real        # vectors/syn (committed), work/run46/real (git-ignored)
python3 sim/2026-12-29_run46_y16_writer/worked_example.py              # Figure R46.1 worked example (needs real)
bash sim/2026-12-29_run46_y16_writer/sv/run_sv.sh all                  # syn, bp, harsh, real, yint, faults, cost
(cd sim/2026-12-29_run46_y16_writer/synth && bash synth.sh)            # Yosys estimate
python3 sim/2026-12-29_run46_y16_writer/analyse.py && python3 sim/2026-12-29_run46_y16_writer/charts.py
```

## Files
`check_f2h.py` → `check_f2h.json`; `realdata.py` → `realdata.json`, `realdata.log`; `gen_vectors.py` → `vectors/syn/`
(20 cases), `vectors_summary.json`, `gen_real.log`; `worked_example.py` → `worked_example.json`; `sv/` (tb_core46.sv,
build.sh, run_sv.sh); `sv_results.txt`, `cycles.csv`; `synth/` (synth.sh, *_stat.txt, *_depth.txt, synth_summary.txt);
`analyse.py` → `analysis.json`, `tables.md`; `charts.py` → `R46_2_y16_writer.png`; `ci_part2.txt`.

## Results
See `tables.md` and `research/reports/2026-12-29_Run46_AM_report.md`.
