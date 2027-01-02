"""Test cases for rtl/sf from the golden model (model/golden/bitsieve_sf.py): cfg.hex, x.hex, ddr.hex, plan.hex, y.hex per case.
usage: python3 gen_vectors.py small            synthetic corner cases -> vectors/ (committed, a few KB each)
       python3 gen_vectors.py real             Qwen3-0.6B matrices and activations -> ../../work/arch1/vec (needs weights and work/arch1/acts.npz)"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../.."); sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_sf as S
def write(out, u, s8, x, K, XB, budget, hs, sh=None, dense=False, near=False):
    """x (k <= K, d): unused tokens are zero. sh: shift of each token in the joint score (Run 50), 13th word of cfg.hex. dense: all columns at 4 bits (Run 53), 14th word"""
    os.makedirs(out, exist_ok=True); d_out, d = u.shape; X = np.zeros((K, d), np.int64); X[:len(x)] = x; img, lay = S.pack_image(u, s8, hs); fe = S.front_end(X, budget, 2 * (XB + int(np.log2(K))), sh, S.NEAR if near else S.STEP); ent = S.plan(fe["planes"]); y = S.y_int(u, s8, X, fe["planes"])
    if near: sh = sh or [0] * K
    if dense: fe = dict(cut=0, left=0, planes=np.full(d, 2)); ent = S.plan_dense(d); assert ent == S.plan(fe["planes"]); y = S.y_int(u, s8, X, fe["planes"]); sh = sh or [0]
    h = lambda v, n: f"{int(v) & ((1 << 4 * n) - 1):0{n}x}"; rd = S.reads(ent, lay)
    open(f"{out}/cfg.hex", "w").write("\n".join(h(v, 8) for v in (d, lay["n_tiles"], hs, budget, lay["N0_base"], lay["N1_base"], lay["SC_base"], len(ent), sum(n for _, n in rd), len(rd), fe["cut"], fe["left"], *([sum(v << 2 * k for k, v in enumerate(sh))] if sh else []), *([dense + 2 * near] if dense or near else []))) + "\n")
    nw = (4 * K * XB + 3) // 4; ws = []
    for j in range(0, d, 4):
        w = 0
        for c in range(4):
            for k in range(K): w |= (int(X[k, j + c]) & ((1 << XB) - 1)) << (XB * (K * c + k))
        ws.append(h(w, nw))
    open(f"{out}/x.hex", "w").write("\n".join(ws) + "\n"); open(f"{out}/plan.hex", "w").write("\n".join(h(S.plan_word(e), 8) for e in ent) + "\n")
    b = np.concatenate([img, np.zeros(-len(img) % 16, np.uint8)]).reshape(-1, 16)[:, ::-1]; open(f"{out}/ddr.hex", "w").write("\n".join(r.tobytes().hex() for r in b) + "\n")
    open(f"{out}/y.hex", "w").write("\n".join(h(v, 9) for v in y.T.reshape(-1)) + "\n")          # row by row, token 0 first
    return dict(entries=len(ent), beats=sum(n for _, n in rd), cut=fe["cut"], left=fe["left"], columns=int((fe["planes"] > 0).sum()), planes=int(fe["planes"].sum()))
def small():
    r = np.random.default_rng(5); out = {}
    def mat(d_out, d): w = r.standard_t(4, (d_out, d)); s8, _, st = S.hw_scales(w); return S.quantise(w, st), s8
    def act(k, d, XB, spread=1.0): x = r.standard_normal((k, d)) * np.exp(spread * r.standard_normal(d)); m = 2 ** (XB - 1) - 1; return np.clip(np.round(x / np.abs(x).max(1, keepdims=True) * m), -m, m).astype(np.int64)
    for nm, K, k, d, d_out, hs, bw, sp, *sh in (("k4_d256", 4, 4, 256, 1024, 0, 3.5, 1), ("k4_d512_2t_h256", 4, 4, 512, 512, 2, 3.5, 1), ("k4_only1", 4, 1, 256, 1024, 0, 2.6, 1), ("k4_h128_3t", 4, 3, 256, 384, 3, 3.0, 1.5),
                                           ("k1_d256", 1, 1, 256, 1024, 0, 2.6, 1), ("k2_d384_h512", 2, 2, 384, 1024, 1, 3.1, 1), ("k4_dense8", 4, 4, 128, 256, 2, 8.0, .3), ("k4_zero", 4, 4, 256, 256, 2, 0.0, 1), ("k4_sparse", 4, 4, 512, 256, 2, .25, 2), ("k1_steps", 1, 1, 384, 256, 2, 4.0, 0),
                                           ("k4_guess", 4, 4, 512, 256, 2, 3.0, 1.5, 0, 1, 2, 3), ("k4_guess1", 4, 4, 512, 512, 1, 3.2, 1, 0, 1, 1, 1), ("k2_guess", 2, 2, 384, 256, 2, 2.8, 1, 0, 2)):
        u, s8 = mat(d_out, d); x = act(k, d, 9, sp)
        if nm == "k4_dense8": u[:64] = 255; s8[:64] = 255; x[0] = 255; x[1] = -255                     # largest accumulator values
        if nm == "k1_steps": x[0] = np.array([255, 32, 11, 4, 1, 0, 0, 181][:8] * (d // 8)); x[0, 1::2] *= -1   # many equal bins: the left-over rule decides
        out[nm] = write(f"{HERE}/vectors/{nm}", u, s8, x, K, 9, int(bw * d) // 2, hs, sh or None); print(nm, out[nm])
    for nm, K, k, d, d_out, hs in (("k4_int4", 4, 4, 384, 512, 1), ("k4_int4_h128", 4, 3, 256, 384, 3), ("k1_int4", 1, 1, 256, 1024, 0), ("k2_int4", 2, 2, 512, 256, 2)):       # dense 4-bit read (Run 53)
        u, s8 = mat(d_out, d); out[nm] = write(f"{HERE}/vectors/{nm}", u, s8, act(k, d, 9, 1), K, 9, 0, hs, None, True); print(nm, out[nm])
    for nm, K, d, d_out, hs, bw in (("k4_near", 4, 512, 256, 2, 3.7), ("k4_near34", 4, 384, 256, 2, 3.4), ("k2_near", 2, 384, 256, 2, 3.4)):                                          # 4-bit step one bin lower (Run 53)
        u, s8 = mat(d_out, d); out[nm] = write(f"{HERE}/vectors/{nm}", u, s8, act(K, d, 9, 1), K, 9, int(bw * d) // 2, hs, None, False, True); print(nm, out[nm])
def real():
    sys.path.insert(0, f"{ROOT}/sim/2026-12-29_arch1_energy_basis"); import ebasis as E; E.Q.load(f"{ROOT}/models/qwen3-0.6b"); A = np.load(f"{ROOT}/work/arch1/acts.npz")
    for l, g, rows, hs in ((13, "qkv", 4096, 0), (13, "gu", 6144, 0), (5, "down", 1024, 0), (20, "o", 1024, 0), (13, "qkv", 512, 1), (13, "down", 128, 3)):
        w = E.Q.W[f"{l}.{g}"].T[:rows].astype(np.float64); s8, _, st = S.hw_scales(w); u = S.quantise(w, st); d = w.shape[1]
        for k, bw, *sh in ((4, 3.5), (1, 2.6), (4, 3.0, 0, 1, 1, 1)):
            x = np.round(A[f"{l}.{g}"][8:8 + k].astype(np.float64) * 255 / 511).astype(np.int64); nm = f"l{l}_{g}_{rows}_k{k}" + "_guess" * bool(sh); print(nm, write(f"{ROOT}/work/arch1/vec/{nm}", u, s8, x, 4, 9, int(bw * d) // 2, hs, sh or None), flush=True)
if __name__ == "__main__": {"small": small, "real": real}[sys.argv[1]]()
