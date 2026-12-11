"""Run 17 E3b: what causes the first-token error — weights or the INT8 activation? (follow-up of boost.py)
boost.py found: position 0 with FP weights (FPW0, which also skips the engine's INT8 activation quantiser) is exact, but with
full INT8 weights (N8) it keeps most of the error. So the per-token INT8 activation (one scale s_x per token) of the first
token is the suspect (massive activations, Sun et al. 2024). Variants for position 0 only (positions >= 1 at spec N3.0):
  A8_FPW : FP weights, x quantised by the VU q8 (one scale per token)          -> isolates the activation quantiser
  A16_N3 : N3.0 weights (same tier map, from the 8-bit x), x at 16 bits = two INT8 engine passes (hi byte, lo byte),
           y = 256 * y_int(x_hi) + y_int(x_lo)  (engine linear in x for a fixed tier map)
  A16_N8 : the same with all columns hi (full INT8 weights)
KL / top-1 per position 0..63 on the boost.py texts [meas, real Qwen3-0.6B; VU §7.5 + K smoothing, FP head].
usage (repo root): python3 sim/2026-12-11_run17_head_screen/boost2.py (~8 min) -> boost2.json"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import boost as B
from boost import H, Q, V, A, S15
F32 = np.float32
VAR = ["A8_FPW", "A16_N3", "A16_N8"]; CUR = {"v": None}


def y_masks(xv, mh, ma, name):
    t, r, s8, S = H.hw(name); s8e = np.repeat(s8, A.G, 1).astype(np.float64)
    Aw = (16 * t.astype(np.float64) * s8e).T; Rw = (r.astype(np.float64) * s8e).T
    return (xv * ma) @ Aw + (xv * mh) @ Rw, S


def lin2(x, name, exact=False):
    y = H.lin_spec(x, name, exact); v = CUR["v"]
    if v is None or x.shape[0] < 2: return y
    y = y.copy(); x0 = np.asarray(x[:1], np.float64)
    if v == "A8_FPW":
        xq, sx = V.q8(x[:1]); y[0] = ((xq.astype(np.float64) * float(sx[0])) @ Q.W[name].astype(np.float64))[0]
        return y
    xq8, _ = V.q8(x[:1]); mh, ma = H.tiers(xq8, x.shape[1])                       # tier map of the normal 8-bit x
    if v == "A16_N8": mh = np.ones_like(mh); ma = np.ones_like(ma)
    s16 = np.abs(x0).max() / 32767.0; x16 = np.clip(np.rint(x0 / s16), -32767, 32767)
    hi = np.floor(x16 / 256.0); lo = x16 - 256 * hi                                   # two INT8-range passes (lo in 0..255)
    yh, S = y_masks(hi, mh, ma, name); yl, _ = y_masks(lo, mh, ma, name)
    y[0] = ((256 * yh + yl) * (s16 / 16.0) * S.astype(np.float64))[0]; return y


if __name__ == "__main__":
    t00 = time.time(); Q.load(f"{B.ROOT}/models/qwen3-0.6b"); S15.ksm(1.0)
    wt = json.load(open(f"{B.ROOT}/sim/2026-12-10_run16_whole_token/whole_token.json"))["prompts"]
    texts = [(k, np.array(p["prompt_ids"] + p["fp_tokens"])) for k, p in wt.items()] + [(n, ids[:B.NP]) for n, ids in S15.windows()]
    res = {}
    for name, ids in texts:
        hf = Q.hidden(ids[None])[0]; lf = Q.logsoftmax((hf[:-1] @ Q.W["embed"].T).astype(F32)).astype(np.float64); res[name] = {}
        for v in VAR:
            CUR["v"] = v; V.set_format("fp32", ksm=True)
            with np.errstate(all="ignore"): h, _ = H.hidden_spec(ids, lin2, BS=256)
            L = Q.logsoftmax((V.rmsnorm(h, Q.W["norm"])[:-1] @ Q.W["embed"].T).astype(F32)).astype(np.float64)
            kl = (np.exp(lf) * (lf - L)).sum(1); res[name][v] = dict(kl=kl.tolist(), top1=(L.argmax(1) == lf.argmax(1)).astype(int).tolist())
        CUR["v"] = None
        print(name, {v: [round(res[name][v]["kl"][0], 3), round(float(np.mean(res[name][v]["kl"][1:4])), 3), round(float(np.mean(res[name][v]["kl"][4:])), 3)] for v in VAR}, round(time.time() - t00), flush=True)
        json.dump(res, open(f"{HERE}/boost2.json", "w"), indent=1)
    print("done", round(time.time() - t00))
