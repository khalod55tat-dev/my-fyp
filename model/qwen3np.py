"""Minimal numpy Qwen3 (dense, e.g. Qwen3-0.6B) forward pass with a pluggable linear layer, for BitSieve studies.

Weights: BF16 safetensors from the repo release (scripts/get_qwen3.sh) -> fp32, stored as (d_in, d_out) so that y = x @ w.
Input groups are stacked the way BitSieve packs them (A3 §5): qkv = [q;k;v] (1024 -> 4096), gu = [gate;up] (1024 -> 6144),
o (2048 -> 1024), down (3072 -> 1024). The linear callback gets (x2d, w, name) with name = "<layer>.<group>".
Architecture: RMSNorm (eps 1e-6), per-head q_norm / k_norm, RoPE (rotate-half, theta 1e6), GQA 16 q / 8 kv heads x 128,
SwiGLU, tied LM head (checked at load).
(Run 6, restored into the repo in Run 7 because the Run-6 push was refused.)
"""
import numpy as np, json, os
W = {}; CFG = {}
GROUPS = ("qkv", "o", "gu", "down")

def _read_safetensors(path):
    with open(path, "rb") as f:
        n = int.from_bytes(f.read(8), "little"); hdr = json.loads(f.read(n))
    mm = np.memmap(path, np.uint8, "r", offset=8 + n)
    out = {}
    for k, v in hdr.items():
        if k == "__metadata__": continue
        a, b = v["data_offsets"]; assert v["dtype"] == "BF16", v["dtype"]
        u = np.frombuffer(mm[a:b], np.uint16).astype(np.uint32) << 16
        out[k] = u.view(np.float32).reshape(v["shape"])
    return out

def load(d="models/qwen3-0.6b"):
    global W, CFG
    CFG.update(json.load(open(os.path.join(d, "config.json"))))
    raw = _read_safetensors(os.path.join(d, "model.safetensors"))
    W["embed"] = np.ascontiguousarray(raw.pop("model.embed_tokens.weight"))
    lm = raw.pop("lm_head.weight", None)
    W["tied_equal"] = bool(lm is None or np.array_equal(lm, W["embed"]))
    del lm
    W["norm"] = raw.pop("model.norm.weight")
    for l in range(CFG["num_hidden_layers"]):
        p = f"model.layers.{l}."
        g = lambda n: raw.pop(p + n)
        W[f"{l}.qkv"] = np.ascontiguousarray(np.concatenate([g("self_attn.q_proj.weight"), g("self_attn.k_proj.weight"),
                                                             g("self_attn.v_proj.weight")], 0).T)
        W[f"{l}.o"] = np.ascontiguousarray(g("self_attn.o_proj.weight").T)
        W[f"{l}.gu"] = np.ascontiguousarray(np.concatenate([g("mlp.gate_proj.weight"), g("mlp.up_proj.weight")], 0).T)
        W[f"{l}.down"] = np.ascontiguousarray(g("mlp.down_proj.weight").T)
        for n in ("input_layernorm", "post_attention_layernorm", "self_attn.q_norm", "self_attn.k_norm"):
            W[f"{l}.{n}"] = g(n + ".weight").copy()
    assert not raw, list(raw)[:5]
    return W

def rms(x, g, eps=1e-6):
    return x / np.sqrt((x * x).mean(-1, keepdims=True) + eps) * g

def rope(T, hd=128, theta=1e6):
    inv = 1.0 / theta ** (np.arange(0, hd, 2, dtype=np.float64) / hd)
    f = np.outer(np.arange(T), inv); emb = np.concatenate([f, f], -1)
    return np.cos(emb).astype(np.float32), np.sin(emb).astype(np.float32)

def _rot(x, cos, sin):
    h = x.shape[-1] // 2; xr = np.concatenate([-x[..., h:], x[..., :h]], -1)
    return x * cos + xr * sin

def dense(x, w, name): return x @ w

def block(x, l, linear, cs):
    B, T, D = x.shape; nq, nk, hd = CFG["num_attention_heads"], CFG["num_key_value_heads"], CFG["head_dim"]
    cos, sin = cs
    h = rms(x, W[f"{l}.input_layernorm"]).reshape(B * T, D)
    qkv = linear(h, W[f"{l}.qkv"], f"{l}.qkv")
    q = qkv[:, :nq * hd].reshape(B, T, nq, hd); k = qkv[:, nq * hd:(nq + nk) * hd].reshape(B, T, nk, hd)
    v = qkv[:, (nq + nk) * hd:].reshape(B, T, nk, hd)
    q = _rot(rms(q, W[f"{l}.self_attn.q_norm"]).transpose(0, 2, 1, 3), cos, sin)
    k = _rot(rms(k, W[f"{l}.self_attn.k_norm"]).transpose(0, 2, 1, 3), cos, sin)
    v = v.transpose(0, 2, 1, 3); rep = nq // nk
    k = np.repeat(k, rep, 1); v = np.repeat(v, rep, 1)
    att = q @ k.transpose(0, 1, 3, 2) / np.sqrt(hd) + np.triu(np.full((T, T), -1e30, np.float32), 1)
    att = np.exp(att - att.max(-1, keepdims=True)); att /= att.sum(-1, keepdims=True)
    o = (att @ v).transpose(0, 2, 1, 3).reshape(B * T, nq * hd)
    x = x + linear(o, W[f"{l}.o"], f"{l}.o").reshape(B, T, D)
    h = rms(x, W[f"{l}.post_attention_layernorm"]).reshape(B * T, D)
    gu = linear(h, W[f"{l}.gu"], f"{l}.gu"); F = gu.shape[1] // 2
    g, u = gu[:, :F], gu[:, F:]
    a = g / (1 + np.exp(-g)) * u
    return x + linear(a, W[f"{l}.down"], f"{l}.down").reshape(B, T, D)

def hidden(ids, linear=dense):
    B, T = ids.shape; x = W["embed"][ids]; cs = rope(T, CFG["head_dim"], CFG["rope_theta"])
    for l in range(CFG["num_hidden_layers"]): x = block(x, l, linear, cs)
    return rms(x, W["norm"])

def logsoftmax(z):
    z = z - z.max(-1, keepdims=True); return z - np.log(np.exp(z).sum(-1, keepdims=True))
