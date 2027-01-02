"""The number formats of the board design (R4C / R4M, K = 1), exactly as in kv260_r4/sim/{fmt,cases}.py, in a fast form for whole-model runs.
  x   : 9-bit signed, one scale per token (max |x| = 255)
  INT4: -7..7, step = S_row * s8 / 7;   A5: 8-bit offset code of +-1 digits, step = S_row * s8 / 128;   s8 = 1..255 per row and group of 128 columns, S_row = float per row
  read: INT4 both planes of every non-zero x;  A5 the ladder with a budget of d * q / 20 planes, q = 27 or 33 (tenths of a bit per weight)
python3 board52.py = check against fmt.py: depths and integer y on real matrices must be identical"""
import os, sys, json, time, ctypes as C, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../.."); sys.path[:0] = [f"{ROOT}/sim/2027-01-01_run51_prompt_budget", f"{ROOT}/sim/2026-12-29_run47_column_order", f"{ROOT}/sim/2026-12-29_arch1_energy_basis", f"{ROOT}/kv260_r4/sim"]
import fast51; from common47 import *
HERE = os.path.dirname(os.path.abspath(__file__)); W52 = f"{ROOT}/work/run52"; os.makedirs(W52, exist_ok=True); p_ = fast51.p
class Lazy(dict):
    """weights as in qwen3np.load, layer matrices converted from BF16 on demand (from Run 51)"""
    def __init__(s, d):
        p = f"{d}/model.safetensors"; f = open(p, "rb"); n = int.from_bytes(f.read(8), "little"); s.h = json.loads(f.read(n)); s.m = np.memmap(p, np.uint8, "r", offset=8 + n); s.c = {}; s["embed"] = s.t("model.embed_tokens.weight"); s["norm"] = s.t("model.norm.weight")
        for l in range(NL):
            for k in ("input_layernorm", "post_attention_layernorm", "self_attn.q_norm", "self_attn.k_norm"): s[f"{l}.{k}"] = s.t(f"model.layers.{l}.{k}.weight")
    def t(s, k): a, b = s.h[k]["data_offsets"]; return np.ascontiguousarray((np.frombuffer(s.m[a:b], np.uint16).astype(np.uint32) << 16).view(F).reshape(s.h[k]["shape"]))
    def __missing__(s, k):
        if k not in s.c:
            l, g = k.split("."); q = {"qkv": ("self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj"), "o": ("self_attn.o_proj",), "gu": ("mlp.gate_proj", "mlp.up_proj"), "down": ("mlp.down_proj",)}[g]
            if len(s.c) > 3: s.c.pop(next(iter(s.c)))
            s.c[k] = np.ascontiguousarray(np.concatenate([s.t(f"model.layers.{l}.{n}.weight") for n in q]).T)
        return s.c[k]
def load(): Q.W = Lazy(f"{ROOT}/models/qwen3-0.6b"); Q.CFG.update(json.load(open(f"{ROOT}/models/qwen3-0.6b/config.json"))); return Q.W
def scales(w):
    """board scale format: s8 (ng, rows) 1..255 and S (rows,); group range = S * s8 >= max |w|"""
    m = np.abs(w.reshape(w.shape[0] // G, G, w.shape[1])).max(1).astype(np.float64); S = m.max(0) / 255; S[S == 0] = 1e-12; return np.clip(np.ceil(m / S[None]), 1, 255).astype(np.int64), S
def plain(w, st, fmt):
    """st (ng, 1, rows) = group range. INT4: rounded, A5: floor to the +-1-digit code"""
    g = w.reshape(w.shape[0] // G, G, w.shape[1]); q = np.clip(np.round(g / (st / 7)), -7, 7) if fmt == "i4" else np.clip(np.floor(g / (st / 128)), -128, 127); return q.astype(np.int8).reshape(w.shape)
def rng_of(sc, S): return (S[None] * sc)[:, None]
def dec(q, st, fmt, b=4):
    g = q.reshape(q.shape[0] // G, G, q.shape[1])
    if fmt == "i4": return (g * (st / 7).astype(F)).reshape(q.shape).astype(F)
    k = 8 - b; return (((g >> k).astype(F) + F(.5)) * F(2 ** k) * (st / 128).astype(F)).reshape(q.shape).astype(F)
def choose(x, q):
    """x (R, d) float -> x rounded to 9 bits (float), planes (R, d); one pass per row"""
    x = np.ascontiguousarray(x, F); R, d = x.shape; g = np.arange(R, dtype=np.int64); b = np.full(R, d * q // 20, np.int64); xh = np.empty_like(x); pl = np.empty((R, d), np.int8); fast51.L.choose(p_(x), C.c_long(R), C.c_long(d), p_(g), None, C.c_long(R), p_(b), C.c_int(20), p_(xh), p_(pl)); return xh, pl
def round9(x): s = np.abs(x).max(1, keepdims=True) / F(255); s[s == 0] = 1e-8; return np.clip(np.rint(x / s), -255, 255) * s
if __name__ == "__main__":
    import fmt as B; W = load(); A = np.load(f"{ROOT}/work/arch1/acts.npz"); bad = n = 0
    for k in ("0.qkv", "13.o", "13.gu", "27.down", "5.down"):
        w = W[k][:, :1024]; x = A[k].astype(F)[::3]; sc, S = scales(w); st = rng_of(sc, S)
        for q in (4, 27, 33):
            f = "i4" if q == 4 else "a5"; c = plain(w, st, f); xi = np.rint(round9(x) / (np.abs(x).max(1, keepdims=True) / F(255))).astype(np.int64); dep, y = B.oracle(c.T.astype(np.int64) + (128 if f == "a5" else 0), sc.T, xi, q); u = S / (7 * 16) if f == "i4" else S / 256
            if f == "i4": yh = round9(x) @ dec(c, st, "i4"); pl = (xi != 0) * 2
            else: xh, pl = choose(x, q); yh = sum((xh * (pl == i)) @ dec(c, st, "a5", 2 * i) for i in (1, 2, 3, 4))
            yr = y * u[None] * (np.abs(x).max(1, keepdims=True) / 255); e = float(np.abs(yh - yr).max() / np.abs(yr).max()); ok = np.array_equal(dep, pl) and e < 2e-5; n += 1; bad += not ok; print(f"{k:8s} q {q:2d}  depths equal {np.array_equal(dep, pl)}  bits per weight {2 * dep.mean():.3f}  largest y difference {e:.1e} of max |y|  {'ok' if ok else 'BAD'}")
    print(f"{n - bad} of {n} agree with kv260_r4/sim/fmt.py")
