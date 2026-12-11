# BitSieve Run 17 · 2026-12-11 · AM · How cheap can the LM-head screen be? (+ the first-token error)

## Summary
- **The LM-head screen can read a third fewer bytes with no change to the greedy token.** With every A3 block at spec (Run-16 path, 1 980 real positions), the full-INT8-head argmax is never deeper than **rank 20** in an **S2.0** screen (half the columns at 4 b, P0/P1 planes only); in today's N3.0 screen it is never deeper than rank 8 [meas]. So S2.0 with any K ≥ 32 gives the same greedy token as a full INT8 head at 1 980 / 1 980 positions.
- **New A3 default (normal mode): S2.0 screen + K = 512.** KL 0.231 wiki / 0.203 code vs 0.225 / 0.199 for N3.0 + K = 128 (+2.5 % / +1.9 %) [meas]. Pass 1 falls from 59.8 to 40.3 MB and 3.83 to 2.63 ms per token, and the full token goes **57.9 → 62.2 tok/s at ctx 512** (46.1 at ctx 2048) [sim]. The thesis point is now **1.63× dense INT4 + INT8 head** (Run 11: 1.52×).
- Going lower does not pay: S1.5 / S1.0 change the greedy token at 0.05–2.6 % of positions for K ≤ 128 (S1.0 needs K = 1 024 to be exact) and cost +7–22 % KL at K = 512 for only 2–5 tok/s more [meas + sim]. Gumbel mode keeps the N3.0 screen until it is re-checked.
- **First-token error (Run-16 open item): not fixed, and Run 16's explanation was incomplete.** "FP weights + VU = exact at position 0" also removed the engine's INT8 activation quantiser. FP weights with INT8 x still give KL 0.92 at position 0 (spec 1.45), INT8 weights with a 16-bit x give 0.82; a per-token budget boost (N4.0 / N5.0 / INT8 weights for position 0) only reaches 1.05–1.10 [meas]. Position 0 is sensitive to both errors; it only affects the first token after a 1-token prompt, so no hardware change.
- A3 edited (version line, §6.6 screen-budget rule, §7.4 step 7, §9 Run-17 table + corrected first-position note, §11 item 4, §12). Datapath unchanged: the screen budget is a descriptor field.

## What I did
All code is in `sim/2026-12-11_run17_head_screen/` (README with commands). It reuses the Run-15 forward (`hwlin.py`), the Run-16 bit-exact head (`headspec.py`), the golden model `model/golden/bitsieve_a3.py`, the cycle models `model/cycle/bitsieve_cycle.py` / `bitsieve_vu.py`.

| Step | Script | What it does |
|---|---|---|
| Capture | `capture.py` | Runs the complete spec path once (N3.0 layers, §7.5 VU, K smoothing) on the Run-15/16 text (3 × 512 WikiText-2 + 512 numpy tokens) and stores the head input hn and the FP hidden (git-ignored `work/run17/`). |
| E1 | `screens.py` | 7 screens (N3.0, S3.0, S2.5, S2.0, S1.5, S1.0, I4) on the same uniform-S planes, golden scan; K = 32 / 128 / 256 / 512 / 1 024; merged KL, greedy token vs FP and vs full INT8 head, recall, screen rank of the INT8 / FP argmax. Positions 16–510 (1 980). |
| E2 | `head_time.py` | Pass-1 time per screen with the Run-9 cycle model on 8 real spec head inputs (nominal / pessimistic DRAM); full token with the Run-11 model (all fixes, KV via 4 HP ports) at ctx 512 / 2048; timed tracker with each screen's tile period. |
| E3 | `boost.py`, `boost2.py` | Position 0 only at N4.0 / N5.0 / INT8 weights / FP weights; FP weights + INT8 x; N3.0 or INT8 weights + 16-bit x (two INT8 engine passes). Six texts of Run-16 E4, positions 0–63, FP head. |
| Charts | `charts.py`, `tools/runs/r17_fig1.py` | R17.2–R17.4, `tables.md`; Figure R17.1 (F2). |

Reproduction checks: N3.0 + K = 128 gives KL 0.2252 / 0.1987 (Run 16: 0.225 / 0.199); 57.9 tok/s (Run 11: 57.9); prompt A position 0 KL 0.874 (Run 16: 0.874); K-smoothing calibration median 9.6 / max 100.1 (Run 15: the same).

Decisions taken without asking: (1) the screen menu reuses the existing descriptor modes (M0 {4,skip}, M1 nested, M3 all-4-bit), so any winner needs no RTL change; (2) default K = 512 rather than 128 for S2.0, because K costs almost nothing in time (pass 2 ≈ 50 µs) and keeps the merged KL within 2.5 %; (3) Gumbel mode stays on N3.0 until tested, since the noise pushes the perturbed argmax deeper in the screen order.

## Results

### E1/E2: screen budget [KL meas, real weights, every block at spec; time sim]
| Head (pass 1 + K) | pass-1 MB / ms (nom) | pess. ms | KL wiki / code | greedy = full INT8 head | tok/s ctx 512 / 2048 |
|---|---|---|---|---|---|
| one-pass INT8 head (reference) | 157.5 / 9.85 | 9.85 | 0.2215 / 0.1955 | — | 43.0 / — |
| N3.0 + 128 (A3 until now) | 59.8 / 3.83 | 4.73 | 0.2252 / 0.1987 | 100 % | 57.9 / 43.8 |
| N3.0 + 512 | 59.8 / 3.83 | 4.73 | 0.2233 / 0.1968 | 100 % | 57.8 / 43.7 |
| I4 + 128 | 79.3 / 4.96 | 4.96 | 0.2285 / 0.2010 | 100 % | 54.4 / 41.7 |
| S3.0 + 512 | 59.8 / 3.81 | 4.53 | 0.2256 / 0.1984 | 100 % | 57.9 / 43.8 |
| S2.5 + 512 | 50.0 / 3.23 | 4.12 | 0.2271 / 0.1995 | 100 % | 59.9 / 44.9 |
| S2.0 + 128 | 40.3 / 2.63 | 3.56 | 0.2406 / 0.2131 | 100 % | 62.3 / 46.2 |
| **S2.0 + 512 (new A3)** | **40.3 / 2.63** | **3.56** | **0.2309 / 0.2025** | **100 %** | **62.2 / 46.1** |
| S1.5 + 512 | 30.5 / 2.02 | 2.85 | 0.2408 / 0.2098 | 100 % | 64.6 / 47.5 |
| S1.0 + 128 | 20.8 / 1.39 | 2.07 | 0.3440 / 0.3106 | 99.70 % | 67.5 / 49.0 |
| S1.0 + 512 | 20.8 / 1.39 | 2.07 | 0.2751 / 0.2314 | 99.95 % | 67.4 / 48.9 |

Dense INT4 layers + one-pass INT8 head: 38.1 tok/s at ctx 512 [sim]. FP head on the same spec layers: KL 0.2164 / 0.1940. Full table (35 rows): `sim/2026-12-11_run17_head_screen/tables.md`.

| Screen | screen-only KL wiki / code | rank of the INT8-head argmax: p99 / max |
|---|---|---|
| I4 | 0.259 / 0.224 | 2 / 5 |
| N3.0 | 0.250 / 0.218 | 3 / 8 |
| S2.5 | 0.297 / 0.255 | 3 / 10 |
| **S2.0** | 0.375 / 0.322 | **7 / 20** |
| S1.5 | 0.596 / 0.506 | 15 / 131 |
| S1.0 | 1.228 / 1.020 | 59 / 588 |

![pareto](../../sim/2026-12-11_run17_head_screen/R17_2_screen_pareto.png)

Tracker with each screen's tile period [sim, 8 positions]: K = 128 ≤ 623 replacements, ≤ 3.4 k stall cycles; **K = 512 ≤ 1 887 replacements, ≤ 11.4 k stall cycles** (≤ 46 µs, < 0.3 % of a 16 ms token); K = 1 024 ≤ 19.7 k. At K = 512 the stalls are no longer hidden inside one tile period, but they are small; the tok/s above do not include them (−0.2 tok/s at most). Heap of 512 entries × 54 b = one BRAM36.

Caveats: (1) the KL is of the *merged* logits (screen logits in the tail). The hardware never has the tail; it greedily picks or samples from the K refined rows only (Run 13), so the greedy column is the one that matters for the demo, and the merged KL is a conservative quality figure. (2) The 1 980 positions are WikiText-2 + one numpy file; the rank margin (20 vs K = 512) is large, but chat-style text is untested. (3) Times are simulated with real plans of 8 tokens; the HP-port latency is still assumed (Run 9).

### E3: the first-token error [meas, 6 texts, positions 0–63, FP head]
| Position 0 only (all else at spec) | KL pos 0 | pos 1–3 | pos 4–63 |
|---|---|---|---|
| N3.0 (spec) | 1.448 | 0.222 | 0.178 |
| N4.0 / N5.0 budget boost | 1.050 / 1.098 | 0.305 / 0.200 | 0.182 / 0.148 |
| INT8 weights (M1 all hi), INT8 x | 1.094 | 0.196 | 0.171 |
| FP weights, INT8 x | 0.919 | 0.209 | 0.175 |
| INT8 weights, 16-bit x | 0.824 | 0.213 | 0.183 |
| N3.0 tier map, 16-bit x | 1.603 | 0.235 | 0.172 |
| FP weights, FP x | 0.000 | 0.207 | 0.167 |

![first token](../../sim/2026-12-11_run17_head_screen/R17_4_first_token.png)

- Neither the weights nor the INT8 activation alone explain position 0: removing either leaves 57–63 % of the KL. This matches the "activation spike" picture of Yang et al. (first / BOS tokens in GLU models, large errors in down_proj) and the massive-activation work cited in Run 16.
- Later positions barely change with any fix (positions 4–63: 0.15–0.18 for all variants, inside the run-to-run spread), so the first token's KV rows are not what makes positions ≥ 1 worse.
- One result I cannot explain yet: a 16-bit x with the N3.0 tier map is worse than the 8-bit x (1.60 vs 1.45). The same 16-bit path with all columns (0.82) behaves as expected. Position-0 KL swings by 2–3× between texts, so a single variant on 6 texts is noisy; I do not base any decision on it.
- Decision: **no first-token boost in A3**. It costs one token's extra bytes only, but it does not fix the problem. The demo prompts have ≥ 4 tokens, so the first generated token is at position ≥ 4.

## Design changes
- **A3 §6.6 (new bullet "screen budget"):** LM-head pass 1 = M0 S2.0 (N_any = 512, P0/P1 only, uniform super-scale), normal-mode K = 512 (log2K = 9). N3.0 / K = 128 stays available (descriptor fields only). Gumbel mode keeps the N3.0 screen until re-checked. Rejected: S1.0 / S1.5 screens.
- **A3 §7.4 step 7, §9 (new Run-17 table: thesis point 62.2 tok/s at ctx 512, 1.63× dense INT4 + INT8 head), §11 item 4, §12, version line.**
- **A3 §9 correction:** the Run-16 first-position note said the VU alone is exact at position 0 so "the weights cause it"; Run 17 shows the INT8 activation matters as much. A position-0 budget boost is rejected.
- Side effect (not used): with an S2.0 screen the head's R0/R1 planes (79 MB) are only needed in Gumbel mode. The KV260 has room, so A3 keeps them.

## New in this run
- **CSV-Decode** (Liu, Yu, Lengerich, arXiv 2511.21702): clusters the output embeddings and uses Cauchy–Schwarz bounds per cluster to *certify* that the top-k of a sub-vocabulary equals the full top-k, with a fallback. Why it matters: it is the closest prior art to our screen-then-refine head; it gives a certificate, which ours does not. Idea for BitSieve: bound the S2.0 screen's per-row error from the skipped columns' |x| and certify the greedy token at run time (backlog). https://arxiv.org/abs/2511.21702
- **FlashHead** (Tranheden et al., Embedl, arXiv 2603.14591, Mar 2026): training-free replacement of the LM head with equal-size spherical k-means clusters, multi-probe retrieval and quantised centroid scoring; 1.31× model-level on Qwen3-1.7B, 1.75× on Llama-3.2-1B. Why it matters: a recent baseline for the head on small Qwen3 models; our head keeps a dense streaming read (better for DRAM) and the full vocabulary reachable. https://arxiv.org/abs/2603.14591
- **SpecVocab** (Williams et al., Samsung AI Center, arXiv 2602.13836): picks a vocabulary subset per step for the draft model, because the output embedding dominates drafting time; +8.1 % throughput over EAGLE-3. Why it matters: related work for the self-speculative idea (BS-Spec, backlog); our screen is a per-step subset chosen by the hardware. https://arxiv.org/abs/2602.13836
- **Activation spikes in GLU LLMs** (Yang, Kim, Kim, arXiv 2405.14428): large activations on a few tokens (BOS, newline) in early/late down_proj layers cause most W8A8 error; QFeM leaves those modules unquantised, QFeP precomputes a prefix KV. Why it matters: it explains our position-0 result; QFeP is the sink-prefix idea we rejected in Run 16 (it changes the model's first predictions); QFeM per-matrix suggests a test with only the down matrices of position 0 at higher precision. https://arxiv.org/abs/2405.14428
- **KVSink** (Su, Yuan et al., arXiv 2508.04257): sink tokens widen KV quantisation ranges; excluding them from a group cuts key error by up to 81 %. Why it matters: our K cache uses one scale per (position, head), so a sink position never shares a scale with other positions; K smoothing (Run 15) is per channel and calibrated on all positions, so it should be re-checked with sinks excluded (backlog). https://arxiv.org/abs/2508.04257

<!-- FIGURES -->

## What I need from Khalid
- **Confirm the new head default before RTL starts:** LM-head pass 1 as an S2.0 screen (M0, P0/P1 planes only) with K = 512 in normal mode (log2K = 9, tracker heap 512 entries = one BRAM36). The greedy token is unchanged at every measured position, KL +2.5 % / +1.9 %, and the thesis point rises from 57.9 to 62.2 tok/s at ctx 512 (1.63× dense INT4 + INT8 head) [meas + sim]. Nothing changes in the datapath; only the head descriptor and the tracker depth.
- For Dr Arnidza: the first-token error is not a weight-format problem we can fix with BitSieve's budget. It is shared by the weights and the INT8 activation, as in published activation-spike work. It affects only the first predicted token.
- Still open from earlier runs: the Vivado version and the simulator choice (xsim / VCS / Questa).

## Next steps
- Next run (Fri PM): the top BACKLOG items until RTL starts. First the Gumbel-mode check with the S2.0 screen (exact TV with `tv_full.py`), then the output hash for the board demo (A3 §7.3).
- Week-2 digest on Saturday 12 Dec PM.

## Sources
- CSV-Decode: https://arxiv.org/abs/2511.21702
- FlashHead: https://arxiv.org/abs/2603.14591
- SpecVocab: https://arxiv.org/abs/2602.13836
- Yang et al., activation spikes (QFeM / QFeP): https://arxiv.org/abs/2405.14428
- KVSink: https://arxiv.org/abs/2508.04257
- Massive activations (Sun et al., ICLR 2024; cited in Run 16): https://arxiv.org/abs/2402.17762
- Earlier runs used here: Run 9 cycle model, Run 10 two-pass head, Run 11 full token, Run 13 sampling, Run 16 whole token (repo `sim/`).
