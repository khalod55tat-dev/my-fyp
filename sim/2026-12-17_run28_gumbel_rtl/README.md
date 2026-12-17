# Run 28 (2026-12-17 AM): RTL block 10, Gumbel noise unit (`rtl/bs_gumbel.sv`)

The A3 §6.6 Gumbel noise unit in RTL, between the reduce output and the top-K tracker (`rtl/bs_topk.sv`, Run 27):
Speck32/64 counter mode (22 pipeline stages) → leading-one count + 6 bits → segmented Gumbel ROM (2 048 × 17 b) →
g × GSCALE (DSP) → round + shift by GSH → sat36(y + n). Key schedule in hardware (`bs_gnu_ks`, 21 cycles after a GSEED
write). 4 lanes, one stall enable, latency 30 cycles. Golden: `model/golden/bitsieve_a3.py` (`gumbel_unit_seg`, Run 14).

## Files
| file | what |
|---|---|
| `gen_vectors.py` | `syn` → `vectors/syn_*` + `vectors/r14_gnu_real` (no weights); `real` → `work/run28/real_*` (needs `models/qwen3-0.6b`, `pip install tokenizers==0.21.1`, ≈ 1 min) |
| `sv/tb_gnu_lane.sv` | one lane + key schedule vs the Run-14 `gnu_*` vectors, every field (v, ROM index, g, n, key); `+SPECK`, `+CASE`, `+STALL`, `+GAP`, `+SEED`; `-Ptb_gnu_lane.FAULT=1..5` |
| `sv/tb_gumbel_rtl.sv` | reduce stream → `bs_gumbel` → `bs_topk`; key monitor (every row once, = keys.hex) + top-K result (= topk.hex); `+CASE +LK +NROWS +PERIOD +GAP +ORDY +SEED`; `-Ptb_gumbel_rtl.FAULT=1..7` |
| `sv/build.sh`, `sv/run_sv.sh`, `sv/run_real_half.sh` | builds; `run_sv.sh lane / syn / stress / real / faults / ci` → `sv_results.txt`; `run_real_half.sh 0|1` = the real set as two parallel jobs (≈ 8 min per real case in Icarus) |
| `synth/synth.sh` | Yosys 0.33 estimate (not Vivado): `bs_gumbel`, one lane (CARRY 0), key schedule → `synth_summary.txt` |
| `analyse.py`, `charts.py`, `worked_example.py` | → `analysis.json`, `tables.md`, `R28_2_gumbel_rtl_results.png`, `R28_3_noise_hist.png`, `noise_hist.json`, `worked_example.json` |

## Commands (repo root)
```
python3 sim/2026-12-17_run28_gumbel_rtl/gen_vectors.py syn
python3 sim/2026-12-17_run28_gumbel_rtl/gen_vectors.py real
cd sim/2026-12-17_run28_gumbel_rtl
bash sv/run_sv.sh lane; bash sv/run_sv.sh syn; bash sv/run_sv.sh stress; bash sv/run_sv.sh faults
bash sv/run_real_half.sh 0 >> sv_results.txt & bash sv/run_real_half.sh 1 >> sv_results.txt; wait
(cd synth && bash synth.sh); python3 analyse.py; python3 worked_example.py; python3 charts.py
```

## Labels
All PASS/FAIL lines and cycle counts are **simulated** (Icarus Verilog 12, RTL). Inputs: **real** = Qwen3-0.6B tied
head, S2.0 screen with the golden front-end on FP-model hidden states (prompts 'en' / 'code' of Run 27), Gumbel
keys from the golden unit (seed 1918111009080100, TOK = position, GSCALE / GSH from `gn_scale_csr(T, c)`);
**synthetic** = `vectors/syn_*`; the Run-14 `gnu_real` rows are real (position 384, FP layers). Resource numbers are
**estimates** from Yosys 0.33 `synth_xilinx -family xcup`; the LUT-level depth comes from a LUT-only recipe in which
carry chains count as LUT levels.
