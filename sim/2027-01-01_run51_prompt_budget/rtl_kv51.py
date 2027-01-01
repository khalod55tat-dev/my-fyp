"""Passes that only store K and V, on the unchanged RTL (rtl/sf, K = 4 bench of sim/2026-12-29_arch1_rtl): the same image as the full qkv matrix, 2 tiles instead of 4, base addresses moved to the K rows.
Checked: every plan word, every read address count, every K and V output of the 4 tokens, friendly and hostile memory. "ownq" = the full matrix for comparison. Also the lower budgets (a register value) on FFN matrices.
usage: python3 rtl_kv51.py  -> rtl_kv51.txt, rtl_kv51.json      (build first: ../2026-12-29_arch1_rtl/sv/build.sh k4 -GK=4)"""
import os, sys, json, re, subprocess, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, f"{HERE}/../2026-12-29_run47_column_order"); from rtl_check import split, GV, S
from common47 import *
HERE = os.path.dirname(os.path.abspath(__file__)); H_ = "+PAR=40 +PRV=55 +LMIN=5 +LMAX=300 +PY=50".split(); W51 = f"{ROOT}/work/run51"; sys.path.insert(0, HERE)
def case(out, u, s8, x, budget, t0, nt):
    """image of the whole matrix, job over tiles t0 .. t0 + nt - 1"""
    GV.write(out, u, s8, x, 4, 9, budget, 0); d = u.shape[1]; img, lay = S.pack_image(u, s8, 0); fe = S.front_end(x, budget, 22); ent = S.plan(fe["planes"]); cb = 256; sub = dict(lay, n_tiles=nt, N0_base=lay["N0_base"] + 2 * t0 * d * cb, N1_base=lay["N1_base"] + 2 * t0 * d * cb, SC_base=lay["SC_base"] + t0 * (d // G) * 1024); rd = S.reads(ent, sub); c = open(f"{out}/cfg.hex").read().split()
    for i, v in ((1, nt), (4, sub["N0_base"]), (5, sub["N1_base"]), (6, sub["SC_base"]), (8, sum(n for _, n in rd)), (9, len(rd))): c[i] = f"{v:08x}"
    open(f"{out}/cfg.hex", "w").write("\n".join(c) + "\n"); y = S.y_int(u[t0 * 1024:(t0 + nt) * 1024], s8[t0 * 1024:(t0 + nt) * 1024], x, fe["planes"]); open(f"{out}/y.hex", "w").write("\n".join(f"{int(v) & 0xfffffffff:09x}" for v in y.T.reshape(-1)) + "\n"); return sum(n for _, n in rd)
if __name__ == "__main__":
    A = np.load(f"{WK}/acts.npz"); res = []; txt = []
    import speed51 as SP
    acts = {k: A[k] for k in A.files}
    for l, g, B, t0, nt in ((27, "qkv", 3.4, 0, 4), (27, "qkv", 3.4, 2, 2), (27, "qkv", 2.0, 2, 2), (24, "qkv", 3.0, 2, 2), (21, "qkv", 2.6, 2, 2), (13, "qkv", 2.6, 2, 2), (24, "gu", 2.2, 0, 6), (26, "down", 2.0, 0, 1), (0, "qkv", 4.8, 0, 4), (0, "down", 4.8, 0, 1), (27, "map", 3.4, 0, 1)):
        if g == "map": q_, s_ = quant_prefix_hw(np.load(f"{W51}/ridge_21.npz")[f"A{l}"]); z = dict(q=q_, s=s_)                     # fill map, layer 21 to 27
        else: z = np.load(f"{W47}/code_{l}.{g}.npz")
        s8, _ = split(z["s"]); u = (z["q"].T.astype(np.int64) + 128).astype(np.uint8); d = u.shape[1]; x = np.round(A["21.qkv" if g == "map" else f"{l}.{g}"][8:12].astype(np.float64) * 255 / 511).astype(np.int64); out = f"{W51}/vec/l{l}_{g}_{B}_{t0}_{nt}"; beats = case(out, u, s8, x, int(B * d) // 2, t0, nt); md = SP.eng(acts, 8, *((21, "qkv") if g == "map" else (l, g)), B, 1, nt * 1024)[0]["total"]
        for tag, ex in (("friendly", []), ("hostile", H_)):
            o = subprocess.run([f"{ROOT}/sim/2026-12-29_arch1_rtl/sv/obj_k4/tb", f"+CASE={out}", "+TWICE", *ex], capture_output=True, text=True).stdout; ln = next(t for t in o.splitlines() if t.startswith("tb_sf")); c = int(re.search(r": (\d+) cycles", ln)[1]); ok = "PASS" in ln; res.append(dict(layer=l, g=g, B=B, tiles=[t0, nt], mem=tag, cycles=c, beats=beats, ok=ok, model=md)); txt.append(f"layer {l:2d} {g:4s} tiles {t0}..{t0 + nt - 1} {B} b/w {tag:8s} {c:6d} cycles {beats:6d} beats {'bit-exact' if ok else 'FAIL'}  model {md:.0f}"); print(txt[-1], flush=True)
    json.dump(res, open(f"{HERE}/rtl_kv51.json", "w"), indent=0); open(f"{HERE}/rtl_kv51.txt", "w").write("\n".join(txt) + f"\n{sum(r['ok'] for r in res)} / {len(res)} runs bit-exact (two jobs each)\n")
