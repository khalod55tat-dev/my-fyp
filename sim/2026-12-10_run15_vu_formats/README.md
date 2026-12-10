# Run 15 (2026-12-10 AM): VU op formats made bit-exact + a token-level vector case (one real layer through engine + VU)

Questions (BACKLOG "testbench left-overs", A3 §11 item 2, Run-14 "next main item"):
1. Which number formats should the VU (A3 §3.1, §7.4) use so that the RTL can be checked bit for bit (RMSNorm, RoPE,
   online-softmax attention, SiLU·mul, quantisers, final scale)?
2. Do those formats cost quality on real Qwen3-0.6B? Which parts matter?
3. Can one real decoder layer (one decode step) be replayed bit-exact through the golden engine + golden VU, and checked
   by an independent SystemVerilog reference?

Labels: quality numbers are **measured** in software on **real Qwen3-0.6B weights** (teacher forcing, KL to the FP model);
testbench results are **simulated** (Icarus Verilog 12, SV reference = the future RTL slot); ROM sizes are **spec**.

## Commands (repo root; ≈ 60 min on 2 CPUs, peak ≈ 5.8 GB — do not run two of the big scripts at once)
```
bash scripts/get_qwen3.sh
curl -L -o work/data/wikitext2_test_head.txt https://raw.githubusercontent.com/Nathanw1014/strix-halo-llamacpp/master/tools/prompts/prose-32k-wikitext.txt
python3 sim/2026-12-10_run15_vu_formats/sfu_check.py      # E1 SFU accuracy (15 s)
python3 sim/2026-12-10_run15_vu_formats/kcal.py           # E2b K-channel calibration (2 min) -> work/run15/kmax.npy
python3 sim/2026-12-10_run15_vu_formats/study.py          # E2 quality of the VU variants (≈ 45 min, resumable)
KSM_ALPHA=1.0 LAYERS="13 0 27" python3 sim/2026-12-10_run15_vu_formats/token_case.py   # E3 token case + vectors (≈ 6 min)
bash sim/2026-12-10_run15_vu_formats/sv/run_sv.sh         # Icarus: tb_vu on 3 token cases + SFU vectors, planted faults
python3 sim/2026-12-10_run15_vu_formats/charts.py         # R15_2 .. R15_4
python3 tools/runs/r15_fig1.py; python3 tools/solid_v2/s10_bytes_chart.py
```

## Inputs
- Golden VU: `model/golden/vu_a3.py` (new). Engine: `model/golden/bitsieve_a3.py` (Run 8), N3.0, hardware weight format.
- Study text: WikiText-2 tokens 3072–4607 (3 × 512) + numpy source tokens 0–511 (code); K calibration: WikiText-2 tokens
  1024–3071 (disjoint). 512-token windows so the 256-position online softmax runs two blocks.
- Token case: WikiText-2 tokens 3072–3371, decode position 299 (context 300, 2 blocks), layers 13, 0, 27.

## Experiments
- **E1** `sfu_check.py`: rcp / rsqrt over every mantissa at 4 exponents, exp2 over 2^24 inputs, SiLU over 2^22.
- **E2** `study.py` (+ `hwlin.py`): KL(FP ‖ variant) per token; variants in the script docstring (ideal VU, the spec, FP-weight
  isolation, ROM / block / P / element-format ablations, K smoothing).
- **E2b** `kcal.py`: per-(layer, kv head, channel) max |k| → smoothing factors c (fix candidate found by E2).
- **E3** `token_case.py`: decode step = teacher-forced pass (bit for bit), engine beat-level replay = int64 GEMV, VU error
  budget vs float64, vectors (`vectors/FORMAT_RUN15.md`), `sv/tb_vu.sv` (independent fp32 RNE/FTZ reference, written from A3 §7.5).

## Files
hwlin.py, sfu_check.py, kcal.py, study.py, token_case.py, charts.py, README.md, FORMAT_RUN15.md, *.json, *.log, R15_2..R15_4 PNGs,
vectors/ (sfu + token cases), sv/ (tb_vu.sv, run_sv.sh, sv_results.txt).
