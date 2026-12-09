# Run 13 (2026-12-09 AM): sampling after the two-pass LM head + the A7-Lite head (Qwen3-0.6B)

Questions (BACKLOG "Two-pass head follow-ups" (a) and (c)):
1. With `topk_en` the screen logits outside the top-K are never stored (A3 §6.6). Can the VU still sample correctly?
2. Can the two-pass head work without the 157 MB row-major copy (A7-Lite)?

Labels: quality numbers are **measured** in software on **real Qwen3-0.6B weights** (tied head) and **real final hidden
states**; pass-1 head times are **simulated** (Run-9 cycle model, real head plans); block-refine read times are **estimates**.

## Commands (repo root; ≈ 25 min on 2 CPUs, peak ≈ 4 GB RAM)
```
bash scripts/get_qwen3.sh
curl -L -o work/data/wikitext2_test_head.txt https://raw.githubusercontent.com/Nathanw1014/strix-halo-llamacpp/master/tools/prompts/prose-32k-wikitext.txt
python3 sim/2026-12-09_run13_head_sampling/capture.py FP       # h, FP layers   (1 min)
python3 sim/2026-12-09_run13_head_sampling/capture.py N3.0     # h, N3.0 layers (1.5 min)
NDRAW=32 python3 sim/2026-12-09_run13_head_sampling/sampling.py FP     # E1 + E2 (7 min) -> work/run13/samp_FP.pkl
NDRAW=32 python3 sim/2026-12-09_run13_head_sampling/sampling.py N3.0   # (7 min)
python3 sim/2026-12-09_run13_head_sampling/gumbel_check.py     # Gumbel tracker in hardware integers (1 min)
python3 sim/2026-12-09_run13_head_sampling/a7_head.py          # block refine + head times (2 min)
python3 sim/2026-12-09_run13_head_sampling/analyse.py          # results.json, tables.md, R13_2..R13_4
python3 tools/runs/r13_fig1.py                                 # Figure R13.1 (F5)
```

## Inputs
- Text: WikiText-2 raw test (first 131 KB, public copy, sha256 c102257d…) windows 24–31 + numpy-source code windows 4–7,
  every second position → 768 positions (the Run-12 set). Layers FP (isolates the head) and uniform N3.0 (Run-7 datapath).
- Head as specified (A3 §4, §6.6 after Run 12): pass 1 = N3.0 screen (golden front-end), uniform-super-scale planes, ranking by
  y_int with ties → lower row; pass 2 = INT8 from the row-major copy (q = 16t + r, per-row S).

## Variants and samplers (`sampling.py`)
FP head (reference) · I8 full INT8 head · M&lt;K&gt; merged (screen tail + refined top-K; software only) · **T&lt;K&gt; truncated = what
the hardware has** · A7T&lt;K&gt; truncated, refined from the uniform-S column planes (block refine) · SCR screen only.
Samplers (HF order temperature → top-k → top-p → min-p): greedy; Qwen3 think T0.6 k20 p0.95 (its generation_config.json);
Qwen3 no-think T0.7 k20 p0.8; T0.7 p0.9; T1 p0.95; T1 min-p 0.1; T1 full.
E1: exact total-variation distance per position; FP mass outside the hardware top-K. E2: Gumbel-max sampling with common
random numbers, P(token ≠ FP-head sample). `gumbel_check.py`: Gumbel noise in the y_int domain (16-bit u, LUT), golden
tracker (`topk_tracker`), 4 096 draws, sampled token vs the full-INT8-head sample; tracker load.

## Results (`tables.md`, `results.json`, `gumbel_check.json`, `a7_results.json`)
- Truncation is exact for greedy, top-k ≤ K and min-p 0.1: TV 0.031 = INT8 head (FP and N3.0 layers) [meas].
- Not for T = 1 sampling: FP mass outside the top-128 mean 9.8 % (median 4.5 %, p99 53 %); TV T1-full 0.105 (K = 32 0.166,
  K = 512 0.066) vs INT8 head 0.028 [meas]. With N3.0 layers end to end: 0.238 vs 0.193.
- Gumbel tracker: identical to the full-INT8-head sample in 4 096 / 4 096 draws (K = 32 and 128, T = 1.0 and 0.7); tracker load
  ≤ 656 inserts (K = 128), ≤ 180 (K = 32), stalls hidden; |noise| ≤ 2^23 [meas / sim].
- Block refine: ≈ 90 distinct 64-row blocks per token at K = 128 (≈ 25 at K = 32) → 5.9 / 1.6 MB; A7-Lite pass 2 ≈ 5.0 / 1.4 ms
  [est] after a 38.8 ms screen [sim]; Qwen3 A7-Lite 4.7 → 6.5 tok/s. KV260: 59.2 vs 64.8 tok/s with the row copy → keep it.

## Files
capture.py, sampling.py, gumbel_check.py, a7_head.py, analyse.py, README.md, results.json, tables.md, gumbel_check.json,
a7_results.json, logs, R13_2_sampler_tv.png, R13_3_tail_gumbel.png, R13_4_block_refine.png.
