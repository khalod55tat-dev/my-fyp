# Run 37 (2026-12-24 PM): first vector-unit RTL block, `rtl/bs_vu_norm.sv` (RMSNorm on 16 fp32 lanes)

First item of the BACKLOG "order of work from 24 Dec": the vector unit (VU) had no RTL. This block computes the A3 §7.5
RMSNorm bit-exactly (`model/golden/vu_a3.py` `rmsnorm`): ss = vsum(h·h), a = ss·(1/d) + ε, r = rsqrt(a), y = (h·r)·γ,
for 1..8 vectors of d = 16·nbeat ≤ 1 024 per job, with the `bs_fp_mul` / `bs_fp_add` operators of Run 36.

Labels: [sim] = RTL simulation (Icarus Verilog 12 and Verilator 5.054), [meas] = golden-model numerics on real Qwen3-0.6B
vectors, [est] = Yosys 0.33 (not Vivado) or token-time arithmetic on the Run-11 / Run-17 model.

## Commands (repo root)

```bash
python3 sim/2026-12-24_run37_vu_rmsnorm/gen_rom.py          # rsqrt ROM table into rtl/bs_vu_norm.sv (idempotent)
python3 sim/2026-12-24_run37_vu_rmsnorm/gen_vectors.py      # vectors/ (4 cases); asserts golden = Run-15 x / x2 / qn / kn
bash sim/2026-12-24_run37_vu_rmsnorm/sv/run_sv.sh icarus faults       # FAULT 0..5 x 4 cases -> stdout (sv_results_icarus.txt)
bash sim/2026-12-24_run37_vu_rmsnorm/sv/run_sv.sh verilator faults    # same in Verilator 5 (--binary --timing)
python3 sim/2026-12-24_run37_vu_rmsnorm/order.py            # sum-order numerics -> order.json
bash sim/2026-12-24_run37_vu_rmsnorm/synth/synth.sh         # Yosys estimate (flattened) -> synth/synth_summary.txt
bash sim/2026-12-24_run37_vu_rmsnorm/synth/hier.sh          # per-module breakdown -> synth/hier_stat.txt
python3 sim/2026-12-24_run37_vu_rmsnorm/analyse.py          # analysis.json, tables.md
python3 sim/2026-12-24_run37_vu_rmsnorm/charts.py           # R37_2, R37_3 PNGs
```

## Inputs

- Synthetic: `syn_edge` (zeros, −0, squares that flush to zero, 1e17 values, one massive outlier, d = 16 / 128 / 1 024,
  ε = 1e-5, strides), `syn_rand1/2` (45 random jobs, n_vec 1..8, nbeat 1..64, log-normal magnitudes over 8 decades).
- Real (Qwen3-0.6B, no weights needed): the Run-15 token vectors of layers 0 / 13 / 27 at position 299 — input norm,
  post-attention norm, 16 q head norms (two jobs of 8), 8 k head norms; 15 jobs.

## Vector format (`vectors/<case>/`)

`mem.hex` 4 096 beats × 512 b (lane 0 = bits 31:0; y regions pre-filled with 0xDEADBEEF), `jobs.hex` (count, then
n_vec nbeat h_base h_stride g_base y_base y_stride inv_d eps per job), `chk_a.hex` / `chk_d.hex` (every expected y beat).
The testbench checks each y beat, that each is written exactly once, and that nothing else is written.

## Planted faults (`-Ptb_vu_norm.FAULT=n`)

1 tree levels 1-2-4-8 instead of 8-4-2-1 · 2 no Newton step · 3 ε not added · 4 first beat added to the stale
accumulator (needs a second job) · 5 rsqrt ROM index without the odd-exponent bit.

## Results

See `tables.md`, `analysis.json`, the run report `research/reports/2026-12-24_Run37_PM_report.md` and figure
`diagrams/daily/R37_1_VU_RMSNorm_Lanes_F6.png`.
