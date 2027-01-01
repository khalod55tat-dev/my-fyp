"""What the read controls show: cycles and bytes per job, real matrices of cases.py, mode 7, latency 30. usage: python3 modes.py <cases> <obj dir> -> modes.json, modes.txt"""
import collections, json, os, subprocess, sys
from pathlib import Path
import numpy as np
W, B = sys.argv[1], sys.argv[2] + "/bench"; H = Path(__file__).resolve().parent; D = collections.defaultdict(list); names = [n + ":reuse" for n in open(W + "/real.list").read().split()]
for c in (0, 1, 2):
    o = subprocess.run([B, W, *names], env=dict(os.environ, LAT="30", BLAT="30", MODE="7", CTL=str(c), REUSE="8"), capture_output=True, text=True, check=True).stdout
    for l in o.splitlines(): r = l.split(","); D[r[1], c].append((int(r[4]), int(r[5]), int(r[12])))
g = lambda v: float(np.exp(np.mean(np.log(v)))); out = {}; txt = []
S = (("INT4, everything read", 4, 2), ("INT4, zeros skipped", 4, 0), ("2.7, all planes of used columns", 27, 1), ("2.7 steered", 27, 0), ("3.3, all planes of used columns", 33, 1), ("3.3 steered", 33, 0))
for when, f in (("first job", lambda v, k: v[0][k]), ("repeated (median of jobs 4-9)", lambda v, k: float(np.median([x[k] for x in v[3:]])))):
    for m in ("down", "qkv", "o"):
        t = {n: [g([f(D[f"{m}{i}_{q}", c], k) for i in range(3)]) for k in (0, 1)] for n, q, c in S}; out[f"{m}|{when}"] = t; txt.append(f"{m}, {when}")
        for n, v in t.items(): txt.append(f"  {n:32s} {v[0]:7.0f} cycles {v[1] / 1024:7.0f} KiB  2.7 is {v[0] / t['2.7 steered'][0]:.2f}x, 3.3 is {v[0] / t['3.3 steered'][0]:.2f}x faster  port use {100 * v[1] / 64 / v[0]:.0f} %")
json.dump(out, open(H / "modes.json", "w"), indent=1); (H / "modes.txt").write_text("\n".join(txt) + "\n"); print("\n".join(txt))
