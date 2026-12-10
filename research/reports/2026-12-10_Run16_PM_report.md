# BitSieve Run 16 · 2026-12-10 · PM · The whole-token golden case (28 layers + two-pass LM head + greedy), bit-exact

## Summary
- **One complete Qwen3-0.6B decode token now runs bit-exact through every A3 block at spec**: the N3.0 engine (golden beat-level replay in all 112 matrices = int64 GEMV, 10.54 M beats per token), the §7.5 VU with K smoothing, the INT8 KV caches, the final norm, the two-pass LM head (screen → top-128 tracker → INT8 pass 2) and the greedy pick [meas]. The independent SystemVerilog reference passes all 28 layers (59 458 values each), the 28 layer-to-layer links, the tracker and the head; 3 planted faults fail [sim].
- **Greedy generation through the hardware decode path** (KV caches, one position at a time) equals a teacher-forced pass over the final sequence bit for bit at all 32 steps. "def fibonacci(n):" gives the same 16 tokens as the FP model. "The capital of France is" gives " located in the city of Paris." (FP: " Paris."). The first token was FP's second choice; the hardware's two best logits were only 0.04 apart [meas].
- **First end-to-end quality with every block at spec at once** [meas, 1 980 positions]: KL 0.225 wiki / 0.199 code. The two-pass head adds +4 % / +2 % KL over an FP head on the same layers. **Its greedy token equals the full INT8 head's at 100 % of positions**, and the FP argmax is in the top-128 at 100 %.
- **New check of the first positions of a sequence** (Runs 6–15 scored positions ≥ 16 only): position 0 has 5–7× the KL of later positions under every weight format (N3.0 1.36, dense INT4 2.12), while the VU alone stays at KL ≤ 0.001. From position 4 on, the error is no larger than later in the text. A fixed "sink" prefix with offline-computed KV rows (PrefixQuant / CushionCache idea) was tested and **rejected**: it changes the FP model's own first-position predictions far more (KL 2.9–5.3) than it removes [meas].
- No datapath change. The A3 text now covers the head pass-2 and greedy bit rules, the Run-16 kit (§10) and the all-at-spec quality (§9). `tb_vu.sv` takes the position as a parameter and has a head mode. CI: 18 positive + 13 negative checks.

## What I did
All code is in `sim/2026-12-10_run16_whole_token/` (README with commands). The scripts reuse the Run-15 forward (`hwlin.py`), the Run-15 vector writer (`token_case.py`), the golden engine `model/golden/bitsieve_a3.py` and the golden VU `model/golden/vu_a3.py`.

| Step | Script | What it does |
|---|---|---|
| Head | `headspec.py` (new) | A3 head, bit-exact: uniform-S screen planes (Run 12 rule), per-row-S row-major INT8 copy, exact integer screen and pass 2, greedy (max z, ties → lower row), merged logits for KL. |
| E1 + E2 | `whole_token.py` | 2 prompts × 16 greedy tokens through the decode path. Checks: C1 decode = teacher-forced, C2 beat-level engine (prompt A, step 0, all 112 matrices), C3 timed tracker = reference. FP greedy and FP argmax on the same prefix. Vectors for every layer and the head. |
| E3 | `e2e_quality.py` | Run-15 text (3 × 512 WikiText-2 + 512 numpy tokens, positions 16–510). Head variants on the spec h: FP head, full INT8 head, two-pass K = 128 / 32, screen only. |
| E4 | `early_pos.py` | KL per position 0–63 on 6 texts (dense INT4, N4.0, N3.0 ideal VU, N3.0 spec, FP weights + spec). |
| E5 | `sink_prefix.py` | Fix candidate for E4: 1–2 fixed prefix tokens whose KV rows come from FP weights offline. |
| SV | `sv/run_sv.sh` | `tb_vu.sv` (Run 15, now `-Ptb_vu.P=<pos>` and a `+HEAD=` mode) on every layer + head; Run-12 `tb_topk.sv` on the real screen; planted faults. |

Decisions taken without asking: prompts A "The capital of France is" and B "def fibonacci(n):" (short = the board demo; no chat template). Greedy sampling (Qwen3's default sampler is exact on the K rows by Run 13; greedy makes the vectors deterministic). The repo keeps the vector directories of layers 0, 13 and 27 plus the head (4.3 MB). All 28 layers are 20 MB, so they are rebuilt by one command (~4 min) and checked against a committed sha256 manifest (1 414 files). The full 28-layer SV log of this run is committed (`sv/sv_results_full28.txt`).

## Results

### E1/E2: the whole token, bit-exact [meas + sim]
| Check | Result |
|---|---|
| C2 engine, prompt A step 0 | 112 / 112 matrices: golden beat-level replay (4 slices) = int64 GEMV; tier maps = hardware scan; **10.54 M beats = 168.6 MB of planes per token**, the same for every layer (budget-exact) |
| C1 decode path = teacher-forced pass | 32 / 32 steps bit for bit (final h of all 28 layers); teacher-forced tokens = decode tokens |
| C3 tracker (FIFO 8, 8-cycle inserts) | = reference at all 32 steps; 310–585 replacements after the fill; 2.1–3.4 k stall cycles per token (Run 12 max 3.2 k; still inside one 6 443-cycle tile) [sim] |
| FP argmax in the top-128 | 32 / 32 steps |
| tb_vu, 28 layers (P = 4) | 28 PASS, 59 458 values each (1.66 M values); 28 layer links h_in(l+1) = h_out(l) PASS |
| LM head | tb_topk: 151 936 rows, 428 replacements, PASS; tb_vu +HEAD: rmsnorm_final, q8, pass-2 y_int, pass-2 logits, greedy token (22 786 values) PASS |
| Planted faults | head s8 group address (FAULT 6): 257 mismatches FAIL; K smoothing off: FAIL; lane-order sum (FAULT 2): FAIL |

| Prompt | Hardware path (greedy, 16 tokens) | FP model (greedy) | HW token = FP argmax, same prefix |
|---|---|---|---|
| A "The capital of France is" | " located in the city of Paris. The capital of France is located in the city" | " Paris. The capital of Italy is Rome. The capital of Spain is Madrid." | 15 / 16 (step 0: FP rank 2, HW top-2 gap 0.04) |
| B "def fibonacci(n):" | "\n    if n == 0:\n        return 0\n    elif n" | identical | 16 / 16 |

![generation](../../sim/2026-12-10_run16_whole_token/R16_2_generation.png)

Caveat: two prompts, 32 steps. This checks correctness, not quality. Quality is E3.

### E3: end-to-end quality with every block at spec [meas, real weights, teacher forcing]
Layers: N3.0 + §7.5 VU + K smoothing (the Run-15 fp32-emulated integer GEMV; E1/E2 use the exact one). Mean over 495 positions per window.

| Head on the same spec h | KL wiki0 / wiki1 / wiki2 / code | KL wiki mean / code | top-1 wiki / code | PPL wiki0 / code |
|---|---|---|---|---|
| FP head (= Run-15 B3, reproduced) | 0.222 / 0.189 / 0.238 / 0.194 | 0.216 / 0.194 | 74.3 % / 83.6 % | 34.2 / 13.0 |
| full INT8 head (all rows) | 0.226 / 0.194 / 0.244 / 0.196 | 0.222 / 0.196 | 72.9 % / 84.2 % | 34.3 / 13.0 |
| **two-pass K = 128 (A3)** | 0.229 / 0.198 / 0.248 / 0.199 | **0.225 / 0.199** | **72.9 % / 84.2 %** | 34.5 / 13.1 |
| two-pass K = 32 | 0.232 / 0.201 / 0.251 / 0.202 | 0.228 / 0.202 | 72.9 % / 84.2 % | 34.8 / 13.2 |
| N3.0 screen only | 0.256 / 0.225 / 0.269 / 0.218 | 0.250 / 0.218 | 73.1 % / 82.2 % | 34.8 / 13.3 |

- Two-pass greedy token = full INT8 head token at **1 980 / 1 980** positions. FP argmax in the top-128: 100 %; in the top-32: 99.4–100 %.
- Where the hardware token differs from the FP argmax, the median FP logit margin is 0.57–0.86. For comparison, the median top-2 margin over all positions is 0.81–2.18. Flips happen at near-ties, as Integer Alibi (arXiv 2608.13756) reports for GPU INT8 kernels.
- The KL of the two-pass rows uses the merged logits (screen outside the K rows). The hardware never has them; they are for comparison only.

![e2e](../../sim/2026-12-10_run16_whole_token/R16_4_e2e_head.png)

### E4: the first positions of a sequence [meas, FP head]
KL to the FP model, mean over the 4 study windows (positions 0–62).

| Layers / VU | pos 0 | pos 1–3 | pos 4–15 | pos 16–62 | top-1 pos 0–15 / 16+ |
|---|---|---|---|---|---|
| dense INT4 + ideal VU | 2.12 | 0.41 | 0.39 | 0.44 | 59 % / 63 % |
| N4.0 + ideal VU | 0.94 | 0.14 | 0.10 | 0.14 | 73 % / 80 % |
| N3.0 + ideal VU | 1.37 | 0.28 | 0.12 | 0.21 | 70 % / 76 % |
| **N3.0 + §7.5 VU + K smoothing** | 1.36 | 0.24 | 0.12 | 0.23 | 69 % / 74 % |
| FP weights + §7.5 VU + K smoothing | 0.0000 | 0.0005 | 0.0005 | 0.0010 | 97 % / 98 % |

- The error at position 0 comes from the **weights**, not the VU, and is worst for dense INT4. A likely cause is the massive activations of the first token (Sun et al. 2024). The prompts show the same pattern (position 0: N3.0 0.87 / 2.39, dense INT4 2.31 / 3.41).
- From position 4 on, the error is no larger than later in the text, so scoring from 16 did not hide a generation problem. Prompt A's step-0 KL (1.69 at position 4) is a hard near-tie, not a trend.

![early](../../sim/2026-12-10_run16_whole_token/R16_3_early_positions.png)

### E5: sink prefix (rejected) [meas, N3.0 + §7.5 VU, 6 texts]
| Prefix (KV rows from FP weights, offline) | KL vs FP without prefix, pos 0 / 1–3 / 4–15 / 16+ | KL vs FP with the same prefix, pos 0 / 1–3 | FP(prefix) vs FP, pos 0 |
|---|---|---|---|
| none (A3) | **1.45 / 0.22 / 0.12 / 0.20** | 1.45 / 0.22 | 0 |
| EOT token (id 151643) | 3.97 / 0.58 / 0.27 / 0.20 | 1.64 / 0.55 | 2.94 |
| newline token (id 198) | 5.06 / 0.42 / 0.15 / 0.21 | **0.17** / 0.20 | 5.32 |
| EOT + newline | 5.11 / 0.42 / 0.22 / 0.28 | 0.23 / 0.20 | 5.19 |

The newline sink makes the quantised model 9× closer to *its own* FP reference at position 0. This supports the attention-sink explanation. But the prefix changes the FP model's predictions much more (KL 5.3), so measured against the model we approximate, every prefix is worse at positions 0–15 and no better after. Decision: **no prefix**. A3 is unchanged.

## Design changes
- **A3 §6.6 / §7.4 step 7 (bit rules, no hardware change):** the pass-2 rows use the per-row-S row-major copy; z_i = fp32(y2_i)·((s_x·2⁻⁴)·S_i) (§7.5 final scale); greedy = max z, ties → lower row id. These match the golden `headspec.py` and `tb_vu.sv +HEAD`.
- **A3 §9:** new "Run 16: quality with every block at spec" table (KL 0.225 / 0.199; first-position note).
- **A3 §10:** Run-16 kit (whole-token vectors + manifest, tb_vu parameter P and head mode, CI). **§11 item 2:** whole-token case done; left: the RTL in the DUT slot.
- **Rejected:** a fixed sink prefix with offline KV (E5).
- Edited in the project and in the repo `docs/`; §12 has the dated line.

## New in this run (papers and tools)
- **Karim, "Deterministic, reproducible inference in exact integer arithmetic"** (arXiv 2611.13730, Nov 2026). tritify runs decoder LLMs and MoE in exact integer arithmetic, with bit-identical outputs across ISAs, CPU/GPU and networked machines, verified by a SHA-256 of the output. *Why it matters:* it is the software counterpart of our "golden = RTL bit for bit" rule and of the sha256 manifest. Cite it in the verification chapter. https://arxiv.org/abs/2611.13730
- **Chen, "The Integer Alibi: localizing cross-kernel divergence in INT8-quantized LLM inference"** (arXiv 2608.13756, Aug 2026). Two GPU INT8 GEMM kernels never agree on greedy output. The INT32 accumulation is exact, and the difference lies in the floating-point scale multiplications after it. Token flips concentrate at small logit margins (AUC 0.94). *Why it matters:* it is independent evidence for A3 §7.5's choice to fix the rounding order of the final scale. It also explains our E1/E3 flips (all at near-ties). https://arxiv.org/abs/2608.13756
- **SigmanticAI apex-inference-chip** (GitHub, 2026). One Qwen2.5-0.5B decoder layer in RTL on an AWS F2 FPGA, bit-exact to a NumPy golden model, with mutation gates (planted faults), a Verilator twin of FPGA runs and machine-extracted numbers; 0.56 tok/s. *Why it matters:* it is the closest public example of our flow (golden → vectors → RTL → board, planted faults) and a sanity baseline for an FPGA tok/s claim. It is a repository, not a peer-reviewed paper. https://github.com/SigmanticAI/apex-inference-chip
- **Sun et al., "Massive activations in large language models"** (ICLR 2024, arXiv 2402.17762). A few huge activations at the first token act as fixed biases and attention sinks. *Why it matters:* this is the likely mechanism behind E4's position-0 error. https://arxiv.org/abs/2402.17762
- **PrefixQuant** (Chen et al., arXiv 2410.05265) and **CushionCache** (Son et al., arXiv 2406.12016): prefix fixed tokens with precomputed KV to remove token-wise outliers before quantisation. *Why it matters:* tested here as E5. It does not pay for BitSieve when the target is the original model's distribution. https://arxiv.org/abs/2410.05265 · https://arxiv.org/abs/2406.12016

<!-- FIGURES -->

## What I need from Khalid
- **Confirm the board-demo target before RTL starts:** the first top-level target is `vectors/tokA_*` (prompt A, decode position 4: 28 layers, the head and the greedy token 7407 " located"). The demo prints the 16-token hardware continuation of E1, which is not identical to the FP model's. If you prefer a demo that matches FP token for token, use prompt B ("def fibonacci(n):", identical for 16 tokens) [meas].
- Still open from earlier runs: which simulator (xsim, VCS or Questa); the Vivado version; the full WikiText-2 test split as a release asset.

## Next steps
- 11 Dec AM/PM: LM-head follow-up (d), a lower screen budget for the head alone, measured with `e2e_quality.py` (all-at-spec). Then the top BACKLOG items, or the first RTL block once Khalid starts. Week-2 digest on Saturday 12 Dec PM.
- From ~12 Dec: the RTL goes into the `tb_vu` / `tb_topk` / `tb_engine_axi` DUT slots; the whole-token case is the top-level regression.

## Sources
- Karim 2026, arXiv 2611.13730: https://arxiv.org/abs/2611.13730
- Chen 2026, arXiv 2608.13756: https://arxiv.org/abs/2608.13756
- SigmanticAI apex-inference-chip: https://github.com/SigmanticAI/apex-inference-chip
- Sun et al. 2024, arXiv 2402.17762: https://arxiv.org/abs/2402.17762
- PrefixQuant, arXiv 2410.05265: https://arxiv.org/abs/2410.05265
- CushionCache, arXiv 2406.12016: https://arxiv.org/abs/2406.12016
- Earlier runs: Run 12 tracker and head rule, Run 13 sampling, Run 15 VU formats and K smoothing (repo `sim/`).
