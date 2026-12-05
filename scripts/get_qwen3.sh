#!/usr/bin/env bash
# Downloads Qwen3-0.6B (BF16 safetensors, 1.5 GB) from this repo's GitHub release into models/qwen3-0.6b/.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd); D="$ROOT/models/qwen3-0.6b"; mkdir -p "$D"
URL=https://github.com/khalod55tat-dev/my-fyp/releases/download/Qwen3-0.6B
for f in model.safetensors config.json tokenizer.json tokenizer_config.json generation_config.json; do
  [ -f "$D/$f" ] && [ "$f" != model.safetensors -o -s "$D/$f" ] && continue
  echo "downloading $f"; curl -L --fail -o "$D/$f" "$URL/$f"
done
echo "f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b  $D/model.safetensors" | sha256sum -c -
