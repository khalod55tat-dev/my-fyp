"""Prompt reading speed and time to the first word when the budget depends on the layer and late layers only store K and V
[sim: Run-39 engine model + Run-11 token model, real x codes of 3 x 8 tokens, same rules as speed.py of the A5 study; context 512, 4 tokens per pass].
A prompt of 512 tokens = 128 passes: the first one (and the passes of the tail) in full at 3.4 b/w, the others as the variant says.
A layer that only stores K and V: RMSNorm and quantise x, the 2 048 K and V rows of qkv, K norm, RoPE, quantise, append. With "ridge" also a 1 024 x 1 024 map at 3.4 b/w.
usage: python3 speed51.py <name@budget@S@fill@tail> ... (as prompt51.py)  -> speed51.json"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ARG = sys.argv[1:]; sys.argv = sys.argv[:1]; sys.path.insert(0, f"{HERE}/../2026-12-30_run48_cluster_head")
from speed48 import *
HERE = os.path.dirname(os.path.abspath(__file__)); VU, T39, E39, A4, CFG, FC, M6 = P.VU, P.T39, P.E39, P.A4, P.CFG, P.FCLK, P.M6; memo = {}; TOK = (0, 8, 16)
def eng(A, t, l, g, B, N, rows=None):
    k = (t, l, g, round(B, 3), N, rows)
    if k not in memo:
        d_out, d_in = P.SH[g]; ntu, h = E39.split(rows or d_out, N, "row"); pg = P.reads(P.plan_bits(A[f"{l}.{g}"][t:t + 8], B, 4), h, "plane"); r = NC.sim_matrix_h(pg, d_in, ntu, h, CFG); memo[k] = (dict(total=r["t_done"], red_end=r["red_end"]), ntu * NC.unit_bytes(pg) * N)
    return memo[k]
def pass_(A, t, BL_, S, ridge, N, K=4, ctx=512):
    """cycles of one prompt pass, bytes of weights, bytes per layer"""
    lay, by = [], []
    for l in range(S): r = {g: eng(A, t, l, g, BL_[l], N) for g in P.SH}; lay.append({g: v[0] for g, v in r.items()}); by.append(sum(v[1] for v in r.values()))
    E = 16; v = dict(T39.FIX, ctx=ctx, E=E / K, p2_K=0); m0 = dict(M6, layers=S); T, br = VU.token_time(lay, v, m0); va = dict(v, E=E, M=v["M"] * K); a0 = VU.attention(v, M6); a1 = VU.attention(va, dict(M6, nkv=M6["nkv"] / N, nq=M6["nq"] * K / N)); T += S * (a1["qk"] + a1["av"] - a0["qk"] - a0["av"]); cm = 8; kd = 1024; ps = VU.passes; rate, _ = VU.kv_rate(v); rq = 0
    for l in range(S, NL):
        e, b = eng(A, t, l, "qkv", BL_[l], N, 2048); T += e["total"] + cm + ps(1024, 2, v, red=True) + ps(1024, 1, v) + ps(2 * kd, 1, v) + ps(kd, 2, v, red=True) + ps(kd, 1, v) + ps(2 * kd, 1, v) + np.ceil(2 * kd / rate) + 8; rq += 1
        if ridge and l > S: j = eng(A, t, S, "qkv", 3.4, N, 1024); T += j[0]["total"] + cm + ps(1024, 2, v); b += j[1]; rq += 1
        by.append(b)
    if N > 1:                                            # packets of A4 P3: full layers as before, K/V-only layers need x and one round trip (K and V stay in the unit)
        lk = A4.link("Qwen3-0.6B", "N3.0", N, "P3"); bps = 16.2e9 / FC; head = lk["parts"]["head"] * 1e6; body = (lk["MB"] * 1e6 - head) / NL * S + (NL - S) * (32 * N + 1028) + (1024 * 2 + 1028 if ridge else 0) * max(0, NL - S - 1); T += (body + head) * K / bps + ((lk["rtts"] - 1) / NL * S + rq + 1) * 100e-9 * FC
    return T, sum(by), by
def blist(s): b = [float(c) for c in s.replace("/", "-").split("-")]; return np.linspace(b[0], b[1], NL) if "-" in s and len(b) == 2 else np.repeat(b, NL // len(b))
if __name__ == "__main__":
    A = np.load(f"{WK}/acts.npz"); A = {k: A[k] for k in A.files}; out = {}; tod = json.load(open(f"{ROOT}/sim/2026-12-29_arch1_energy_basis/speed.json")); first = None
    for N in (1, 8):
        for s in ARG:
            p = s.split("@"); p += ["28", "id", "0"][len(p) - 2:]; B = blist(p[1]); S = int(p[2]); rg = p[3].startswith("ridge"); tail = int(p[4]); nf = 1 + tail // 4; full = np.maximum(B, 3.4); f = np.mean([pass_(A, t, full, 28 if S == 28 else 27, False, N)[0] for t in TOK]); r = [pass_(A, t, B, S, rg, N) for t in TOK]; m = np.mean([q[0] for q in r]); tot = (nf * f + (128 - nf) * m) / FC; mb = np.mean([q[1] for q in r]) / 1e6
            k = f"{N}|{p[0]}"; out[k] = dict(spec=s, tok_s=512 / tot, pass_ms=m / FC * 1e3, s_512=tot, MB_per_token=mb / 4, MB_by_layer=[float(np.mean([q[2][l] for q in r]) / 1e6) for l in range(NL)]); base = out[f"{N}|{ARG[0].split('@')[0]}"]["tok_s"]; print(f"N {N} {s:28s} prompt {512 / tot:7.1f} tok/s ({512 / tot / base - 1:+.1%})  512 tokens in {tot:.2f} s  pass {m / FC * 1e3:.2f} ms  weights {mb / 4:.1f} MB per token", flush=True)
    json.dump(out, open(f"{HERE}/speed51.json", "w"), indent=0)
