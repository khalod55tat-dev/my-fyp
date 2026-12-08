"""Run 12 step 2: the LM-head top-K tracker on real data (A3 §6.6).
Question: what does the tracker compare? The reduce output y_int (36 b) is NOT the logit: logit_i = s_x * S_i * y_int_i / 16
with a per-row FP16 super-scale S_i (A3 §2, §4). Ranking by y_int alone is wrong unless S_i is the same for every row.
Variants of the pass-1 ranking (screen = N3.0, hardware scale format, golden front-end on the real INT8 x):
  E  exact:  rank by S_i * y_int in float64 (reference)
  F  fp32 tracker key (Run 12 spec): fp32(fp32(y_int) * fp32(S_i)), ties -> lower row (golden topk_reference)
  N  no S_i: rank by y_int (what A3 §6.6 literally says)
  U  uniform super-scale: head quantised with one S for the whole matrix (s8 carries all row variation), rank by y_int
Pass 2 = INT8 recomputation of the K selected rows from the standard (per-row S) quantisation, all columns (A3 §6.6).
Metrics [meas, real Qwen3-0.6B head + real h, FP layers]: KL(FP || merged), top-1 = FP argmax, FP-argmax recall in the set,
set overlap with E. Tracker timing [sim, behavioural model]: candidates / inserts / FIFO depth / stalls per token.
usage (repo root): python3 sim/2026-12-08_run12_verif_kit/head_tracker.py  -> head_results.json (+ work/run12/screen16.npz)"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run10_lm_head"); import headlib as HL
t0 = time.time(); V, D, NG = 151936, 1024, 8
W = HL.load_embed()                                                 # (V, 1024) fp32
s8, S, s_hw = A.hw_scales(W); t, r = A.quantise(W, s_hw)
# uniform super-scale variant
sg = np.abs(W.reshape(V, NG, 128)).max(2) / 7.0
Su = np.float16(sg.max() / 255.0); s8u = np.clip(np.ceil(sg / np.float64(Su) - 1e-9), 1, 255).astype(np.uint8)
tu, ru = A.quantise(W, np.float64(Su) * s8u)
werr = lambda tt, rr, ss: float(((ss.repeat(128, 1) * (tt + rr / 16.0) - W) ** 2).sum() / (W ** 2).sum())
qinfo = dict(werr_rowS=werr(t, r, s_hw), werr_uniformS=werr(tu, ru, np.float64(Su) * s8u),
             s8u_at_1=float((s8u == 1).mean()), s8u_below_16=float((s8u < 16).mean()),
             S_row_min=float(S.astype(np.float64).min()), S_row_max=float(S.astype(np.float64).max()),
             S_ratio_p99_p1=float(np.percentile(S.astype(np.float64), 99) / np.percentile(S.astype(np.float64), 1)))
print("quant", qinfo, round(time.time() - t0), flush=True)
T16 = (16 * t).astype(np.float32); R32 = r.astype(np.float32); T16u = (16 * tu).astype(np.float32); R32u = ru.astype(np.float32)
Q8 = (16 * t.astype(np.int32) + r)                                  # pass-2 row-major copy (q = 16t + r)
del sg
d = np.load(f"{ROOT}/work/run12/h.npz"); H = d["h"]; src = d["src"]; P = len(H)
Nh, Na = A.budgets(A.M1, 3.0, 0.05, D)
Ks = (32, 128); VAR = ("E", "F", "N", "U")
acc = {f"{v}{K}": dict(kl=[], top1=[], rec=[], ovl=[]) for v in VAR for K in Ks}
acc["screen_only_N3.0"] = dict(kl=[], top1=[]); acc["A8_full"] = dict(kl=[], top1=[])
tie_rows = []; save = {}

def screen(Tm, Rm, s8m, xi, use, hi):
    y = np.zeros((V, len(xi)), np.int64)
    for g in range(NG):
        c = slice(128 * g, 128 * g + 128)
        a = Tm[:, c] @ (xi[:, c] * use[:, c]).T.astype(np.float32) + Rm[:, c] @ (xi[:, c] * hi[:, c]).T.astype(np.float32)
        y += s8m[:, g:g + 1].astype(np.int64) * np.rint(a).astype(np.int64)
    return y

def lsm(z): z = z - z.max(-1, keepdims=True); return z - np.log(np.exp(z).sum(-1, keepdims=True))

BT = 32
for b0 in range(0, P, BT):
    h = H[b0:b0 + BT]; n = len(h)
    sx = np.abs(h).max(1) / 127.0; xi = np.clip(np.rint(h / sx[:, None]), -127, 127).astype(np.int64)
    use = np.zeros_like(xi); hi = np.zeros_like(xi)
    for i in range(n):
        fe = A.front_end(xi[i].astype(np.int8), Nh, Na, A.M1); use[i] = fe["tiers"] > 0; hi[i] = fe["tiers"] == 2
    y = screen(T16, R32, s8, xi, use, hi); yu = screen(T16u, R32u, s8u, xi, use, hi)
    fp = (h @ W.T).astype(np.float64); lfp = lsm(fp); pfp = np.exp(lfp); amax = fp.argmax(1)
    Sd = S.astype(np.float64)
    for i in range(n):
        scr = sx[i] * Sd * y[:, i] / 16.0
        sel = {"E": np.argsort(-(Sd * y[:, i]), kind="stable")}
        rows_f, _ = A.topk_reference(y[:, i], S, max(Ks)); sel["F"] = rows_f
        sel["N"] = np.argsort(-y[:, i], kind="stable"); sel["U"] = np.argsort(-yu[:, i], kind="stable")
        scr_u = sx[i] * float(Su) * yu[:, i] / 16.0
        def kl(z): return float((pfp[i] * (lfp[i] - lsm(z[None])[0])).sum())
        acc["screen_only_N3.0"]["kl"].append(kl(scr)); acc["screen_only_N3.0"]["top1"].append(int(scr.argmax() == amax[i]))
        for v in VAR:
            for K in Ks:
                rows = sel[v][:K]; base = scr_u if v == "U" else scr
                m = base.copy(); m[rows] = sx[i] * Sd[rows] * (Q8[rows].astype(np.int64).reshape(K, NG, 128) * xi[i].reshape(NG, 128)).sum(2).__mul__(s8[rows].astype(np.int64)).sum(1) / 16.0
                a = acc[f"{v}{K}"]; a["kl"].append(kl(m)); a["top1"].append(int(m.argmax() == amax[i]))
                a["rec"].append(int(amax[i] in set(rows.tolist()))); a["ovl"].append(len(set(rows.tolist()) & set(sel["E"][:K].tolist())) / K)
        if b0 + i < 64 and (b0 + i) % 4 == 0: save[f"y{b0 + i}"] = y[:, i]; save[f"yu{b0 + i}"] = yu[:, i]; save[f"sx{b0 + i}"] = sx[i]
        # ties in the fp32 key around the K-th place
        f, ok = A.topk_key(y[:, i], S); kth = np.sort(ok)[-128]; tie_rows.append(int((ok == kth).sum() - 1))
    print("batch", b0, round(time.time() - t0), flush=True)
# A8 full INT8 head (reference point, Run 10 'I8n' analogue) on 64 positions
for i in range(0, 64):
    h = H[i]; sx = np.abs(h).max() / 127.0; xi = np.clip(np.rint(h / sx), -127, 127).astype(np.int64)
    yy = ((Q8.reshape(V, NG, 128).astype(np.int32) * xi.reshape(NG, 128).astype(np.int32)).sum(2) * s8.astype(np.int64)).sum(1)
    z = sx * S.astype(np.float64) * yy / 16.0; fp = (W @ h).astype(np.float64); lf = lsm(fp[None])[0]
    acc["A8_full"]["kl"].append(float((np.exp(lf) * (lf - lsm(z[None])[0])).sum())); acc["A8_full"]["top1"].append(int(z.argmax() == fp.argmax()))
np.savez(f"{ROOT}/work/run12/screen16.npz", S=S, Su=np.float16(Su), **save)
res = dict(quant=qinfo, positions=int(P), budgets=dict(N_hi=Nh, N_any=Na), ties_at_kth_mean=float(np.mean(tie_rows)), ties_at_kth_max=int(max(tie_rows)))
for k, a in acc.items():
    res[k] = {m: float(np.mean(v)) for m, v in a.items()}
    if "kl" in a:
        kk = np.array(a["kl"]); res[k]["kl_wiki"] = float(kk[src[:len(kk)] == 0].mean()) if len(kk) == P else None
        res[k]["kl_code"] = float(kk[src[:len(kk)] == 1].mean()) if len(kk) == P else None
json.dump(res, open(f"{HERE}/head_results.json", "w"), indent=1); print(json.dumps(res, indent=1)); print("done", round(time.time() - t0))
