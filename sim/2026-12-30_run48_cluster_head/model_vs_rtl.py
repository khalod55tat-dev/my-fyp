"""Speed model against the RTL for the word-cluster head: the six real cases in work/run48/vec, friendly memory of the test bench; the model has its usual DDR4 limits. -> model_vs_rtl.txt"""
import os, sys, re, numpy as np
from speed48 import *
R = f"{ROOT}/work/run48/vec"; S = open(f"{HERE48}/sv_results.txt").read(); cfg = dict(P.CFG, ord=1)
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_sf as SF
with open(f"{HERE48}/model_vs_rtl.txt", "w") as f:
    for c in sorted(os.listdir(R)):
        g = [int(v, 16) for v in open(f"{R}/{c}/cfg.hex").read().split()]; xs = [int(v, 16) for v in open(f"{R}/{c}/x.hex")]; x = np.array([[((w >> (9 * (4 * j + k))) & 511) for w in xs for j in range(4)] for k in range(4)]); x = np.where(x > 255, x - 512, x); t = 0
        for bud, nt, h in ((4096, g[5], 1024 >> g[6]), (g[11], g[18], 1024 >> g[10])): t += NC.sim_matrix_h(P.reads(SF.front_end(x, bud, 22)["planes"] * 2, h, "plane"), 1024, nt, h, cfg)["t_done"]
        r = int(re.search(rf"vec/{c}/: (\d+) cycles", S).group(1)); l = f"{c:10s} tiles read {g[18]:4d}  RTL {r:7d} cycles  model {t:9.0f}  model / RTL {t / r:.3f}"; print(l); print(l, file=f)
