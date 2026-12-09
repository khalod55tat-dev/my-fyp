"""Run 14 E2: how wide must the Gumbel noise unit be? Real Qwen3-0.6B head (work/run14/logits.npz, 256 positions, FP layers).
Coupling (common random numbers): one continuous uniform U per row and draw (float64). Reference = the exact Gumbel-max
sample of the full INT8 head, argmax_i(z8_i/T + G(U_i)), G = -ln(-ln U) in float64 (= an exact draw from softmax(z8/T)).
Hardware paths built from the SAME U (idx = floor(U * 2^ubits)):
  LUT    argmax(z8/T + lut[idx] * 2^-F) over the full vocabulary (isolates the LUT width / fraction bits)
  HW     the whole unit (A3 §6.6 Gumbel mode, golden functions of Run 14): n = gn_noise(lut[idx], GSCALE, GSH) with the
         firmware CSR from (T, c); key = sat36(y_int + n) on the N3.0 SCREEN y_int; top-K of the key (tracker); VU pick
         vu_gumbel_pick(fp32 z8 of the K rows, g_q) -> token
Run-14 segmented ROMs seg6 / seg8 (index = leading ones of v = floor(U*2^32) + b bits) are coupled the same way.
Metric: P(token != reference) over all draws = an upper bound on the total-variation distance between the hardware
sampler and the exact softmax(z8/T) sampler [meas]. Also P(HW != LUT) = the part caused by the screen + tracker.
usage (repo root): NDRAW=24 python3 sim/2026-12-09_run14_gumbel_blkagu/gnu_quality.py -> gnu_quality.json (~8 min)"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
ND = int(os.environ.get("NDRAW", "24")); t0 = time.time()
d = np.load(f"{ROOT}/work/run14/logits.npz"); Y, Z, C = d["y"], d["z8"], d["c"]
LUTC = [(8, 11), (10, 11), (12, 11), (14, 11), (16, 11), (16, 8), (16, 6), (20, 11)]
HWC = [(12, 11, 32), (16, 11, 32), (16, 11, 128), (16, 8, 32), (16, 6, 32)]
SEGB = (6, 8); SEGR = {b: A.gn_lut_seg(b, 11)[0] for b in SEGB}          # Run-14 segmented ROMs (index from a 32-b uniform)
LUTS = {(u, f): A.gn_lut(u, f).astype(np.float64) * 2.0 ** -f for (u, f) in set(LUTC)}
LUTI = {(u, f): A.gn_lut(u, f) for (u, f, _) in HWC}
rng = np.random.default_rng(1414)
cnt = {}; n = {}
def add(k, v): cnt[k] = cnt.get(k, 0) + int(v); n[k] = n.get(k, 0) + 1
csr = {}
for p in range(len(Y)):
    y = Y[p]; z = Z[p].astype(np.float64); zf = Z[p]
    for T in (1.0, 0.7):
        gs, gsh = A.gn_scale_csr(T, C[p]); csr.setdefault(str(T), []).append((gs, gsh))
        zt = z / T
        for _ in range(ND):
            U = rng.random(len(y)); U = np.where(U == 0, 0.5 / 2 ** 53, U)
            ref = int(np.argmax(zt - np.log(-np.log(U))))
            lt = {}
            for (u, f) in LUTC:
                idx = (U * (1 << u)).astype(np.int64); tok = int(np.argmax(zt + LUTS[(u, f)][idx]))
                lt[(u, f)] = tok; add(f"T{T}|LUT u{u} F{f}", tok != ref)
            v32 = np.minimum((U * 2.0 ** 32).astype(np.uint64), np.uint64(2 ** 32 - 1))
            for b in SEGB:
                g = SEGR[b][A.gn_seg_index(v32, b)].astype(np.int64)
                tl = int(np.argmax(zt + g * 2.0 ** -11)); add(f"T{T}|LUT seg{b}", tl != ref)
                if b == 8:
                    gs_, gsh_ = A.gn_scale_csr(T, C[p]); key = A.gn_key(y, A.gn_noise(g, gs_, gsh_)); rows = np.argpartition(-key, 32)[:32]
                    tok, _ = A.vu_gumbel_pick(zf[rows], rows, g[rows], np.float32(1.0 / T))
                    add(f"T{T}|HW seg8 K32", tok != ref); add(f"T{T}|HW-vs-LUT seg8 K32", tok != tl)
            for (u, f, K) in HWC:
                idx = (U * (1 << u)).astype(np.int64); g = LUTI[(u, f)][idx].astype(np.int64)
                gs_, gsh_ = A.gn_scale_csr(T, C[p], f)
                key = A.gn_key(y, A.gn_noise(g, gs_, gsh_))
                rows = np.argpartition(-key, K)[:K]
                tok, _ = A.vu_gumbel_pick(zf[rows], rows, g[rows], np.float32(1.0 / T), f)
                add(f"T{T}|HW u{u} F{f} K{K}", tok != ref); add(f"T{T}|HW-vs-LUT u{u} F{f} K{K}", tok != lt.get((u, f), tok))
    if p % 32 == 0: print(p, round(time.time() - t0), flush=True)
res = {k: dict(mismatch=cnt[k] / n[k], n=n[k], count=cnt[k]) for k in sorted(cnt)}
out = dict(draws_per_T=len(Y) * ND, positions=len(Y), results=res,
           csr={T: dict(gs_min=min(a for a, b in v), gs_max=max(a for a, b in v), gsh=sorted(set(b for a, b in v))) for T, v in csr.items()},
           c_range=[float(C.min()), float(C.max())], max_abs_y=int(np.abs(Y).max()))
json.dump(out, open(f"{HERE}/gnu_quality.json", "w"), indent=1)
for k, v in res.items(): print(k, f"{v['mismatch']:.5f}", v["count"], "/", v["n"])
print("done", round(time.time() - t0))
