# Qwen3-0.6B (main demo model)

The config and tokenizer files are in this folder. The weights (`model.safetensors`, BF16, 1.50 GB) are too large for git, so they are a **release asset**:

- Release: https://github.com/khalod55tat-dev/my-fyp/releases/tag/Qwen3-0.6B
- Download everything: `bash scripts/get_qwen3.sh` (from the repo root)

| File | Size | Notes |
|---|---|---|
| model.safetensors | 1 503 300 328 B | sha256 `f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b` · 311 BF16 tensors |
| config.json | 726 B | hidden 1024 · 28 layers · 16 q heads / 8 kv heads × 128 · FFN 3072 (SwiGLU) · RMSNorm · rope θ 1e6 · vocab 151 936 · tied embeddings |
| tokenizer.json | 11.4 MB | |

Checked on 2026-12-05: all release assets download, the safetensors header is consistent, the shapes match the config and sampled tensors are finite. The file stores a separate `lm_head.weight`, even though the config says the embeddings are tied.

Linear-layer parameters: 440.4 M (28 × [q 1024×2048, k 1024×1024, v 1024×1024, o 2048×1024, gate/up 1024×3072, down 3072×1024]). Embedding / LM head: 155.6 M.
