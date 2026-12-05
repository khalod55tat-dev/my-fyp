#!/usr/bin/env bash
# Recreates the BitSieve research environment (GPT-2 validation model + draw.io renderer) in a fresh Linux box.
# Run from the repo root: bash scripts/daily_setup.sh
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$ROOT/work/gpt2"
cd "$ROOT/tools/drawio"
[ -f viewer-static.min.js ] || curl -sS -f -o viewer-static.min.js https://raw.githubusercontent.com/jgraph/drawio/dev/src/main/webapp/js/viewer-static.min.js
[ -f stencils.min.js ] || curl -sS -f -o stencils.min.js https://raw.githubusercontent.com/jgraph/drawio/dev/src/main/webapp/js/stencils.min.js
pip install -q onnx numpy matplotlib 2>/dev/null || pip install --break-system-packages -q onnx numpy matplotlib
cd "$ROOT/work/gpt2"
if [ ! -f gpt2_weights.npz ]; then
  curl -sS -L -o gpt2-lm-head-10.onnx https://media.githubusercontent.com/media/onnx/models/main/validated/text/machine_comprehension/gpt-2/model/gpt2-lm-head-10.onnx
  python3 - <<'PY'
import onnx, numpy as np
from onnx import numpy_helper
m = onnx.load("gpt2-lm-head-10.onnx")
W = {i.name: numpy_helper.to_array(i).astype(np.float32) for i in m.graph.initializer
     if np.prod(i.dims) > 100 and not i.name.endswith(".attn.bias") and i.name != "3272"}
np.savez("gpt2_weights.npz", **W); print("gpt2 weights:", len(W))
PY
  rm -f gpt2-lm-head-10.onnx
fi
echo "setup done (GPT-2 weights in work/gpt2; pass that path to model/gpt2np.load())"
