# Run 6 (2026-12-05 PM): first BitSieve validation on Qwen3-0.6B

Part 1 of backlog item 1 (Qwen3-0.6B validation). All numbers are **measured** in software on **real Qwen3-0.6B weights** with a **simulated** BitSieve datapath (same rules as the GPT-2 runs).

## Commands (repo root)
```bash
bash scripts/get_qwen3.sh                       # 1.5 GB BF16 safetensors -> models/qwen3-0.6b/ (sha256-checked, git-ignored)
mkdir -p work/data && curl -sfL -o work/data/prose32k.txt \
  https://raw.githubusercontent.com/Nathanw1014/strix-halo-llamacpp/main/tools/prompts/prose-32k-wikitext.txt
pip install --break-system-packages tokenizers markdown
cd sim/2026-12-05_run6_qwen3_validation
python3 prep_data.py                            # -> work/data/run6_seqs.npz + data_info.json
python3 sanity.py                               # tied-embedding check, FP perplexity, greedy continuation
python3 qwen3_study.py U A J                    # ~55 min on 2 CPUs; resumable (results_run6.json)
python3 charts.py                               # R6_2 ... R6_5 png
```

## Inputs
- Model: `model/qwen3np.py` (numpy Qwen3: RMSNorm, q/k-norm, RoPE θ = 1e6, GQA 16/8 × 128, SwiGLU, tied LM head). `lm_head.weight` in the release file **equals** `embed_tokens` (checked: `sanity.json`).
- Sanity [meas]: greedy "The capital of France is" → " Paris. The capital of Italy is Rome. …"; FP perplexity 32.5 on the wiki windows (128-token context, positions 16–126 scored) and 7.0 on code.
- **Text, wiki:** the first ~131 KB (≈ 31.5 k Qwen3 tokens) of the **WikiText-2 raw test split**, from a public copy on GitHub (`prose-32k-wikitext.txt` in Nathanw1014/strix-halo-llamacpp; sha256 in `data_info.json`). The full split (≈ 1.3 MB) is not on an allowed host; Khalid's release upload is still pending. 8 windows × 128 tokens, evenly spaced; fit half H0 = windows 0–3, held-out half H1 = 4–7.
- **Text, code (domain shift):** Python source of the installed numpy package (`numpy/lib/_*_impl.py`), 4 windows × 128 tokens.
- Activations INT8 per token; weights INT4 sign-magnitude (G = 128, RTN, max scaling) + residual nibble; hardware log-bin scan; LM head FP.

## Phases and outputs (`results_run6.json`)
- `U|<opt>`: every input group at one format. Options: `S<B>` = {4,skip} at B b/w; `N<B>` = nested {8,4,skip} (r = 0.05 / 0.1 / 0.15 for B = 3 / 3.5 / 4); `I4` dense INT4; `A8` = FP weights, INT8 activations; `TOPK2.0` / `WINA2.0` = exact top-k by |x| or by |x|·‖W_j‖; `T42_3.0` = {4,2,skip} r = 0.5.
- `A|<group>|<opt>`: one group type (all 28 layers) quantised, the rest FP (isolated menu).
- `J|type|h0|B<B>|cap<c>|...`: per-type plan from the exact 2-D knapsack (fetch ≤ B, stored ≤ c b/w) on the additive KL model fitted on H0; scored on H1 (held-out) and code.
- Keys per entry: `kl_*`, `top1_*`, `ppl_*` for h0, h1, wiki (all 8), code; `b` fetched b/w; `store` stored b/w.

## Caveats
- Small evaluation set (8 + 4 windows, 1 332 scored positions); halves differ (S2.0: KL 1.12 on H0 vs 2.02 on H1).
- RTN INT4 is a weak quantiser for Qwen3 (see the Qwen3 quantisation study, arXiv 2505.02214); GPTQ-style rounding is a backlog item and changes no hardware.
- 128-token context only; LM head FP; per-type (not per-layer) allocation in this part.
- `sanity.py` / the first runs used batch 3; the study was restarted with batch 2 after the sandbox's 6 GB memory limit killed it (results are per token, so batch size does not change them).
