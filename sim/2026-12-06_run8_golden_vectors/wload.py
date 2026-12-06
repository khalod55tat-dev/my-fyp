"""Light Qwen3-0.6B weight reader: one stacked BitSieve matrix at a time (memmap, BF16 -> fp32), as (d_out, d_in)."""
import json, os, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
P = f"{ROOT}/models/qwen3-0.6b/model.safetensors"
with open(P, "rb") as f:
    _n = int.from_bytes(f.read(8), "little"); HDR = json.loads(f.read(_n))
MM = np.memmap(P, np.uint8, "r", offset=8 + _n)
PARTS = {"qkv": ["self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj"], "o": ["self_attn.o_proj"],
         "gu": ["mlp.gate_proj", "mlp.up_proj"], "down": ["mlp.down_proj"]}
def tensor(k):
    v = HDR[k]; a, b = v["data_offsets"]
    return (np.frombuffer(MM[a:b], np.uint16).astype(np.uint32) << 16).view(np.float32).reshape(v["shape"])
def matrix(l, g):
    return np.concatenate([tensor(f"model.layers.{l}.{p}.weight") for p in PARTS[g]], 0).astype(np.float64)
