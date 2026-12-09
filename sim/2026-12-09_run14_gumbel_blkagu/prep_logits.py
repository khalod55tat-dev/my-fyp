"""Run 14 step 1: real LM-head inputs for the Gumbel-noise-unit study and the vectors (Qwen3-0.6B, tied head).
From the Run-13 capture (h at 768 positions, FP layers) take every 3rd position -> 256 positions and compute, exactly as
A3 §6.6 after Runs 12-13:
  y_int : the pass-1 N3.0 screen (golden front-end tiers, uniform-super-scale planes Su * s8u) = reduce output, int64
  z8    : the refined INT8 logits of every row (row-major copy, per-row S_i) = what pass 2 returns for the K rows, fp32
  c     : logit per y LSB = s_x * Su / 16 (firmware value for the GSCALE CSR)
Also saves the uniform-S head planes t, r (int8) and s8u for the block-refine vectors.
usage (repo root): python3 sim/2026-12-09_run13_head_sampling/capture.py FP ; python3 <this>  -> work/run14/*.npz (~6 min)"""
import sys, os, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run10_lm_head"); import headlib as HL
t0 = time.time(); V, D, NG = 151936, 1024, 8; os.makedirs(f"{ROOT}/work/run14", exist_ok=True)
W = HL.load_embed()
s8, S, s_hw = A.hw_scales(W)
Q8 = np.empty(W.shape, np.float32)
for a in range(0, V, 8192):
    tt, rr = A.quantise(W[a:a + 8192], s_hw[a:a + 8192]); Q8[a:a + 8192] = 16 * tt.astype(np.float32) + rr
del s_hw
sg = np.abs(W.reshape(V, NG, 128)).max(2) / 7.0
Su = np.float16(sg.max() / 255.0); s8u = np.clip(np.ceil(sg / np.float64(Su) - 1e-9), 1, 255).astype(np.uint8); del sg
tU = np.empty(W.shape, np.int8); rU = np.empty(W.shape, np.int8)
for a in range(0, V, 8192):
    tt, rr = A.quantise(W[a:a + 8192], np.float64(Su) * s8u[a:a + 8192]); tU[a:a + 8192] = tt; rU[a:a + 8192] = rr
del W
np.savez(f"{ROOT}/work/run14/head_planes.npz", t=tU, r=rU, s8u=s8u, Su=np.array([Su]))
print("planes", round(time.time() - t0), flush=True)
T16 = tU.astype(np.float32) * 16; R1 = rU.astype(np.float32); del tU, rU
d = np.load(f"{ROOT}/work/run13/h_FP.npz"); H = d["h"][::3][:256]
Nh, Na = A.budgets(A.M1, 3.0, 0.05, D)
Y = np.zeros((len(H), V), np.int64); Z = np.zeros((len(H), V), np.float32); C = np.zeros(len(H))
def gsum(Mx, xin, sc):
    y = np.zeros((V, xin.shape[1]), np.int64)
    for g in range(NG):
        c = slice(128 * g, 128 * g + 128)
        y += sc[:, g:g + 1].astype(np.int64) * np.rint(Mx[:, c] @ xin[c].astype(np.float32)).astype(np.int64)
    return y
for a in range(0, len(H), 16):
    hb = H[a:a + 16]; sx = np.abs(hb).max(1) / 127.0
    xi = np.clip(np.rint(hb / sx[:, None]), -127, 127).astype(np.int64)
    use = np.zeros_like(xi); hi = np.zeros_like(xi)
    for k in range(len(hb)):
        tr = A.front_end(xi[k].astype(np.int8), Nh, Na, A.M1)["tiers"]; use[k] = (tr > 0) * xi[k]; hi[k] = (tr == 2) * xi[k]
    ys = np.zeros((V, len(hb)), np.int64)
    for g in range(NG):
        c = slice(128 * g, 128 * g + 128)
        ys += s8u[:, g:g + 1].astype(np.int64) * np.rint(T16[:, c] @ use[:, c].T.astype(np.float32) + R1[:, c] @ hi[:, c].T.astype(np.float32)).astype(np.int64)
    y8 = gsum(Q8, xi.T, s8)
    Y[a:a + 16] = ys.T; Z[a:a + 16] = (sx[None, :] * S.astype(np.float64)[:, None] * y8 / 16.0).T.astype(np.float32)
    C[a:a + 16] = sx * float(Su) / 16.0
    print(a, round(time.time() - t0), flush=True)
np.savez(f"{ROOT}/work/run14/logits.npz", y=Y, z8=Z, c=C, pos=np.arange(0, 768, 3)[:256], src=d["src"][::3][:256])
print("done", round(time.time() - t0), "max|y|", int(np.abs(Y).max()))
