"""The new codes through the unchanged RTL (rtl/sf, K = 4 bench of sim/2026-12-29_arch1_rtl): image and expected outputs from the golden model.
Case names: <matrix>_<today|codes>_<bits>. usage: python3 rtl_check.py -> rtl_check.txt   (build the bench first: ../2026-12-29_arch1_rtl/sv/build.sh k4 -GK=4)"""
from common47 import *
import subprocess, re
sys.path.insert(0, f"{ROOT}/sim/2026-12-29_arch1_rtl"); sys.path.insert(0, f"{ROOT}/model/golden"); import gen_vectors as GV, bitsieve_sf as S
def split(st):
    """steps (ng, 1, rows) -> s8 (rows, ng), S (rows,) as stored in DRAM: the largest fp16 S of which every step of the row is a whole multiple"""
    s = st[:, 0].T.astype(np.float64); Sv = np.zeros(len(s)); grid = np.arange(1, 0x7c00, dtype=np.uint16).view(np.float16).astype(np.float64)
    for i, r in enumerate(s):
        a, b = np.searchsorted(grid, (r.max() / 255.5, r.max() / 200))
        for c in grid[a:b + 1][::-1]:
            q = r / c
            if np.abs(q - np.round(q)).max() < 2e-4: Sv[i] = c; break
        assert Sv[i] > 0
    return np.round(s / Sv[:, None]).astype(np.uint8), Sv
if __name__ == "__main__":
    B = float(sys.argv[1]); Q.load(f"{ROOT}/models/qwen3-0.6b"); A = np.load(f"{WK}/acts.npz"); out = []; H_ = "+PAR=40 +PRV=55 +LMIN=5 +LMAX=300 +PY=50".split()
    for l, g, rows, hs in ((13, "qkv", 4096, 0), (13, "gu", 6144, 0), (5, "down", 1024, 0), (20, "o", 1024, 0), (13, "qkv", 512, 1), (13, "down", 128, 3)):
        w = Q.W[f"{l}.{g}"][:, :rows]; x = np.round(A[f"{l}.{g}"][8:12].astype(np.float64) * 255 / 511).astype(np.int64); y = x.astype(np.float64) @ w; r = {}
        z = np.load(f"{W47}/code_{l}.{g}.npz"); s8n, Sn = split(z["s"]); s8o, So, st = S.hw_scales(w.T.astype(np.float64))
        for nm, u, s8, Sv, bw in (("today", S.quantise(w.T.astype(np.float64), st), s8o, So.astype(np.float64), 3.5), ("codes", (z["q"].T.astype(np.int64) + 128).astype(np.uint8), s8n, Sn, B)):
            u, s8, Sv = u[:rows], s8[:rows], Sv[:rows]; d = f"{W47}/vec/l{l}_{g}_{rows}_{nm}_{bw}"; bud = int(bw * w.shape[0]) // 2; GV.write(d, u, s8, x, 4, 9, bud, hs)
            yi = S.y_int(u, s8, x, S.front_end(x, bud, 22)["planes"]) * Sv[None] / 2; e = float((((yi - y) ** 2).sum(1) / (y * y).sum(1)).mean())
            for tag, extra in (("friendly", []), ("hostile", H_)):
                o = subprocess.run([f"{ROOT}/sim/2026-12-29_arch1_rtl/sv/obj_k4/tb", f"+CASE={d}", *extra], capture_output=True, text=True).stdout; ln = next(t for t in o.splitlines() if t.startswith("tb_sf")); c = int(re.search(r": (\d+) cycles", ln)[1]); ok = "PASS" in ln; r[nm, tag] = c
                out.append(f"l{l}_{g}_{rows:<5d} {nm:5s} {bw} b/w {tag:8s} {c:6d} cycles {'bit-exact' if ok else 'FAIL'}  output error {e:.4f}" + (f"  cycles {c / r['today', tag] - 1:+.1%}" if nm == "codes" else "")); print(out[-1], flush=True)
    open(f"{HERE}/rtl_check.txt", "w").write("\n".join(out) + "\n")
