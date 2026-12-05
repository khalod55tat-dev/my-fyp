"""Minimal numpy GPT-2 (124M) forward pass with a pluggable linear layer, for BitSieve accuracy studies."""
import numpy as np
W = None
def load(path="/home/claude/day1/gpt2/gpt2_weights.npz"):
    global W
    W = dict(np.load(path)); return W
def ln(x, g, b, eps=1e-5):
    m = x.mean(-1, keepdims=True); v = ((x - m) ** 2).mean(-1, keepdims=True)
    return (x - m) / np.sqrt(v + eps) * g + b
def gelu(x): return 0.5 * x * (1 + np.tanh(0.7978845608028654 * (x + 0.044715 * x ** 3)))
def dense_linear(x, w, b, name): return x @ w + b
def forward(ids, linear=dense_linear, lm_head=None, n_layer=12, n_head=12):
    """ids: (B, T) int -> logits (B, T, V). linear(x2d, w(in,out), b, name) -> y2d"""
    B, T = ids.shape
    x = W["transformer.wte.weight"][ids] + W["transformer.wpe.weight"][:T][None]
    mask = np.triu(np.full((T, T), -1e10, np.float32), 1)
    for l in range(n_layer):
        p = f"transformer.h.{l}."
        h = ln(x, W[p + "ln_1.weight"], W[p + "ln_1.bias"])
        qkv = linear(h.reshape(B * T, -1), W[p + "attn.c_attn.weight"], W[p + "attn.c_attn.bias"], p + "attn.c_attn").reshape(B, T, 3, n_head, -1)
        q, k, v = [qkv[:, :, i].transpose(0, 2, 1, 3) for i in range(3)]
        att = q @ k.transpose(0, 1, 3, 2) / np.sqrt(q.shape[-1]) + mask
        att = np.exp(att - att.max(-1, keepdims=True)); att /= att.sum(-1, keepdims=True)
        o = (att @ v).transpose(0, 2, 1, 3).reshape(B * T, -1)
        x = x + linear(o, W[p + "attn.c_proj.weight"], W[p + "attn.c_proj.bias"], p + "attn.c_proj").reshape(B, T, -1)
        h = ln(x, W[p + "ln_2.weight"], W[p + "ln_2.bias"])
        f = gelu(linear(h.reshape(B * T, -1), W[p + "mlp.c_fc.weight"], W[p + "mlp.c_fc.bias"], p + "mlp.c_fc"))
        x = x + linear(f, W[p + "mlp.c_proj.weight"], W[p + "mlp.c_proj.bias"], p + "mlp.c_proj").reshape(B, T, -1)
    x = ln(x, W["transformer.ln_f.weight"], W["transformer.ln_f.bias"])
    wte = W["transformer.wte.weight"]
    if lm_head is None: return x @ wte.T
    return lm_head(x.reshape(B * T, -1)).reshape(B, T, -1)

def generate(start_ids, steps, rng, top_k=40, temp=1.0, n_layer=12, n_head=12):
    """KV-cached sampling with the FP model. start_ids: (B,) -> (B, steps+1)"""
    B = len(start_ids); ids = [np.array(start_ids)]
    K = [[] for _ in range(n_layer)]; V = [[] for _ in range(n_layer)]
    tok = np.array(start_ids)
    for t in range(steps):
        x = W["transformer.wte.weight"][tok] + W["transformer.wpe.weight"][t]
        for l in range(n_layer):
            p = f"transformer.h.{l}."
            h = ln(x, W[p + "ln_1.weight"], W[p + "ln_1.bias"])
            qkv = (h @ W[p + "attn.c_attn.weight"] + W[p + "attn.c_attn.bias"]).reshape(B, 3, n_head, -1)
            K[l].append(qkv[:, 1]); V[l].append(qkv[:, 2])
            k = np.stack(K[l], 2); v = np.stack(V[l], 2)          # (B, H, t+1, hd)
            att = np.einsum("bhd,bhtd->bht", qkv[:, 0], k) / np.sqrt(k.shape[-1])
            att = np.exp(att - att.max(-1, keepdims=True)); att /= att.sum(-1, keepdims=True)
            o = np.einsum("bht,bhtd->bhd", att, v).reshape(B, -1)
            x = x + o @ W[p + "attn.c_proj.weight"] + W[p + "attn.c_proj.bias"]
            h = ln(x, W[p + "ln_2.weight"], W[p + "ln_2.bias"])
            x = x + gelu(h @ W[p + "mlp.c_fc.weight"] + W[p + "mlp.c_fc.bias"]) @ W[p + "mlp.c_proj.weight"] + W[p + "mlp.c_proj.bias"]
        logits = ln(x, W["transformer.ln_f.weight"], W["transformer.ln_f.bias"]) @ W["transformer.wte.weight"].T / temp
        top = np.argpartition(-logits, top_k, -1)[:, :top_k]
        tl = np.take_along_axis(logits, top, -1); pr = np.exp(tl - tl.max(-1, keepdims=True)); pr /= pr.sum(-1, keepdims=True)
        tok = np.array([top[b, rng.choice(top_k, p=pr[b])] for b in range(B)])
        ids.append(tok)
    return np.stack(ids, 1)
