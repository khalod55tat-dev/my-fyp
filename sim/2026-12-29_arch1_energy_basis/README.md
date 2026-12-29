# Architecture study 1 (29 Dec 2026): how to need fewer weight bytes per token

Result: `docs/A5_Shared_Fetch_Draft.md`. Real Qwen3-0.6B weights, numpy, held-out text; calibration text (26 572 tokens) is separate.

| Script | Does | Output |
|---|---|---|
| `ebasis.py` | shared code: texts, statistics, bases, weight codes, the ladder (`ladder_hw`) | |
| `calib.py`, `means.py` | activation covariances and means (8 min each) | `work/arch1/*.npz` |
| `energy.py` | columns that hold 90 / 95 / 99 % of the output energy, per basis | `energy.json` |
| `proxy2.py` | output error of single matrices: basis x mean shift x weight code x tier rule | `proxy2.json`, `proxy2.log` |
| `proxy_k.py` | output error when K tokens share one column choice | `proxy_k.json` |
| `kl_eval.py` | KL to the full-precision model, many variants at once (2 to 4 min per variant) | `kl*.json`, `kl*.log` |
| `head_k.py` | LM head screen for K tokens, today's and rotated basis | `head_k.json` |
| `gen.py`, `draft.py` | 16 real outputs, then replay of text lookup guesses | `gen.json`, `draft.json` |
| `acts.py`, `speed.py` | tok/s with the Run-39 engine model and the Run-11 token model | `speed.json`, `speed.log` |

Order: calib, means, then any; `acts.py` before `speed.py`. Needs `scripts/get_qwen3.sh`, `work/data/wikitext2_test_head.txt` (Run 7 README) and `pip install numpy tokenizers`. RAM: 7 GB, with swap for `kl_eval.py`.

Variant names in `kl*.json`: `basis:rule:bits[:options]`, for example `raw:lad:3.5:x9:K=4:hw` = today's basis, ladder, 3.5 bits per weight, 9-bit x, 4 tokens per fetch, hardware scales. `old` = the {8, 4, skip} rule of A3. `mix` = the K tokens come from K different texts.

Limits: one 0.6B model, five windows of 512 tokens, 8 prompts for the guesses.
