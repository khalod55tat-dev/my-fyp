"""Speed model (../2026-12-29_arch1_energy_basis/speed.py) against the RTL on the real Qwen3-0.6B cases: same planes per column, RTL cycles
without the x load (d_in / 4 cycles, which overlaps the vector unit). Bench memory: 4 ports, 60-90 cycles latency, always ready -> model_vs_rtl.txt"""
import os, re, subprocess, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../.."); sys.path.insert(0, f"{ROOT}/sim/2026-12-29_arch1_energy_basis"); sys.path.insert(0, f"{ROOT}/model/golden")
import speed as P, bitsieve_sf as S
V = f"{ROOT}/work/arch1/vec"; out = []
for c in sorted(os.listdir(V)):
    cfg = [int(l, 16) for l in open(f"{V}/{c}/cfg.hex").read().split()]; d, nt, hs, bud = cfg[:4]; x = np.zeros((4, d), np.int64)
    for j, l in enumerate(open(f"{V}/{c}/x.hex").read().split()):
        w = int(l, 16)
        for i in range(4):
            for k in range(4): v = (w >> (9 * (4 * i + k))) & 511; x[k, 4 * j + i] = v - 512 if v > 255 else v
    pl = S.front_end(x, bud)["planes"]; m = P.NC.sim_matrix_h(P.reads(2 * pl, 1024 >> hs, "plane"), d, nt, 1024 >> hs, dict(P.CFG, ord=1))["t_done"]
    o = subprocess.run([f"{HERE}/sv/obj_k4/tb", f"+CASE={V}/{c}"], capture_output=True, text=True).stdout; r = int(re.search(r": (\d+) cycles", o)[1]) - d // 4
    out.append(f"{c:20s} RTL {r:6d}  model {m:8.0f}  model / RTL {m / r:.3f}")
open(f"{HERE}/model_vs_rtl.txt", "w").write("\n".join(out) + "\n"); print("\n".join(out))
