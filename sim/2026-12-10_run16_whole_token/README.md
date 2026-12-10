# Run 16 (2026-12-10 PM): the whole-token golden case (28 layers + final norm + two-pass LM head + greedy pick)

Questions (BACKLOG "Whole-token vector case", Run-15 "next main item"):
1. Does one complete decode token of Qwen3-0.6B run bit-exact through every A3 block at spec (N3.0 engine in the hardware weight
   format, §7.5 VU with K smoothing, KV caches, two-pass LM head, greedy), and can an independent SV reference check it?
2. Does the decode path (KV caches, one position at a time) equal the teacher-forced pass, over many generated tokens?
3. What is the end-to-end quality when everything is at spec at once (all earlier numbers had at least one block idealised)?
4. Short prompts (the board demo): what happens at the first positions of a sequence, which Runs 6–15 never scored?

Labels: quality numbers are **measured** in software on **real Qwen3-0.6B weights** (KL / top-1 against the FP model);
testbench results are **simulated** (Icarus Verilog 12; the SV reference sits in the future RTL slot).

## Commands (repo root; needs `bash scripts/get_qwen3.sh`, the WikiText-2 copy of Run 15 and `work/run15/kmax.npy`)
```
python3 sim/2026-12-10_run15_vu_formats/kcal.py                 # K-smoothing factors (2 min), if work/run15/kmax.npy is missing
python3 sim/2026-12-10_run16_whole_token/whole_token.py         # E1 + E2 (18 min, 4.5 GB): generation, checks, vectors
python3 sim/2026-12-10_run16_whole_token/e2e_quality.py         # E3 (12 min, ~5 GB) -> e2e_results.json
python3 sim/2026-12-10_run16_whole_token/early_pos.py           # E4 (~8 min) -> early_pos.json (needs whole_token.json)
bash sim/2026-12-10_run16_whole_token/sv/run_sv.sh              # Icarus: layers present + head + tracker + planted faults
python3 sim/2026-12-10_run16_whole_token/charts.py; python3 tools/runs/r16_fig1.py
```
The repo keeps the vector directories of layers 0, 13, 27 and the head (4.3 MB). All 28 layers: `PROMPT_KEYS=A NGEN=1
OUTJSON=regen.json python3 sim/2026-12-10_run16_whole_token/whole_token.py` (~4 min); `run_sv.sh` then checks every file
against `vectors/MANIFEST_sha256.json` (1 414 files) and the 28 layer links. `sv/sv_results_full28.txt` is the log of the
full 28-layer run made in this run.

## Inputs
- `headspec.py` (new): head quantisation (uniform-S screen planes, per-row-S row-major INT8 copy), exact screen / pass 2,
  greedy, merged logits; cached in `work/run16/head_q.npz` (git-ignored).
- Run 15: `hwlin.py` (layer forward with A3 engine + VU), `token_case.py` (beat-level engine + vector writer), `study.py`.
- Golden: `model/golden/bitsieve_a3.py` (engine, tracker), `model/golden/vu_a3.py` (VU).
- Prompts: A "The capital of France is" (5 tokens), B "def fibonacci(n):" (4 tokens); 16 greedy tokens each.
- E3/E4 text: Run-15 windows (WikiText-2 tokens 3072–4607, numpy source tokens 0–511).

## Experiments
- **E1** generation through the decode path (int64 engine), FP greedy and FP argmax on the same prefix; check C1
  (teacher-forced pass over the final sequence = decode path, bit for bit) and C3 (timed tracker = reference).
- **E2** prompt A step 0 with the golden beat-level engine for all 112 matrices (C2), vectors in the Run-15 token format
  for every layer (`vectors/tokA_L<l>_p4/`) and the head (`vectors/tokA_head/`, `FORMAT_RUN16.md`).
- **E3** `e2e_quality.py`: FP head / full INT8 head / two-pass K = 128, 32 / screen only, all on the spec h.
- **E4** `early_pos.py`: KL by position for positions 0–63 (dense INT4, N4.0, N3.0 ideal VU, N3.0 spec, FP weights + spec).
- SV: `tb_vu.sv` (Run 15) now takes the position as a parameter (`-Ptb_vu.P=4`) and has a `+HEAD=` mode (final RMSNorm, q8,
  pass-2 integer dot, final scale, greedy with the lower-row tie rule; FAULT 6 = wrong s8 group address); the screen goes
  through the Run-12 `tb_topk.sv`. CI (`scripts/ci_sv.sh`) runs layers 0 and 27, the tracker, the head and FAULT 6.

## Files
headspec.py, whole_token.py, e2e_quality.py, early_pos.py, charts.py, README.md, FORMAT_RUN16.md, whole_token.json,
e2e_results.json, early_pos.json, *.log, R16_2..R16_5 PNGs, vectors/ (tokA_L0/L13/L27_p4, tokA_head, MANIFEST_sha256.json),
sv/ (run_sv.sh, sv_results.txt, sv_results_full28.txt).
