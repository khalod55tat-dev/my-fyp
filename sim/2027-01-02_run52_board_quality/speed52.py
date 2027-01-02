"""QS=30 with a copy of the RTL whose 3.3-bit budget is changed to 3.0 (work/run52/rtl30, not a board option) gives speed52_plain30.json.
Cycles of the board core (kv260_r4 RTL, mode 7, latency 30) on all four matrix types in 5 layers, board shapes, 3 real tokens (wiki, code, notes), plain and tuned codes.
A layer = qkv 2 jobs of 2 048 rows + o 1 + gate/up 3 + down 1.   usage: python3 speed52.py <obj dir> [plain|tuned]   -> speed52_<codes>.json   (build first: kv260_r4/sim/build.sh r3 1 <obj dir>)"""
import sys, os, subprocess, collections; OBJ, CO = sys.argv[1], sys.argv[2]
from board52 import *
QS = tuple(int(v) for v in os.environ.get("QS", "4,27,33").split(",")); OUT = f"{W52}/cases_{CO}"; sys.argv = ["cases", OUT]; import cases as CS
SL = dict(qkv=2, o=1, gu=3, down=1); RW = dict(qkv=2048, o=1024, gu=2048, down=1024); LY = (0, 7, 13, 20, 27); W = load(); A = np.load(f"{ROOT}/work/arch1/acts.npz"); names = []
for l in LY:
    for g in SL:
        k = f"{l}.{g}"; R_ = RW[g]; w = W[k][:, :R_]; x = A[k][[0, 8, 16]].astype(F); xi = np.rint(round9(x) / (np.abs(x).max(1, keepdims=True) / F(255))).astype(int)
        if CO == "tuned": z = np.load(f"{W52}/u_{k}.npz"); q4, q5 = z["q4"][:, :R_], z["q5"][:, :R_]
        else: sc, S = scales(w); st = rng_of(sc, S); q4, q5 = plain(w, st, "i4"), plain(w, st, "a5")
        for q in QS:
            if CO == "tuned": sc = z["sc4" if q == 4 else "sc5"][:, :R_]
            for i in range(3): n = f"{l}_{g}{i}_{q}"; CS.write("real", n, q, (q4 if q == 4 else q5.astype(int) + 128).T, np.asarray(sc).T, xi[i:i + 1]); names.append(n)
C_ = collections.defaultdict(dict); ok = tot = 0
for j in range(0, len(names), 30):
    o = subprocess.run([f"{OBJ}/bench", OUT, *[n + ":reuse" for n in names[j:j + 30]]], env=dict(os.environ, LAT="30", BLAT="30", MODE="7", CTL="0", REUSE="4"), capture_output=True, text=True, check=True).stdout
    for ln in o.splitlines():
        r = ln.split(",")
        if len(r) > 5 and r[-1] in ("PASS", "FAIL"): tot += 1; ok += r[-1] == "PASS"; C_[r[1]].setdefault("cycles", []).append(int(r[4])); C_[r[1]].setdefault("bytes", []).append(int(r[5]))
res = dict(runs=tot, passed=ok, layers={}, by={}); print(ok, "of", tot, "runs bit-exact")
med = lambda l, g, q, key: np.mean([np.median(C_[f"{l}_{g}{i}_{q}"][key][1:]) for i in range(3)])
for g in SL: res["by"][g] = {q: [float(np.mean([med(l, g, q, k) for l in LY])) for k in ("cycles", "bytes")] for q in QS}
for l in LY: res["layers"][l] = {q: [float(sum(SL[g] * med(l, g, q, k) for g in SL)) for k in ("cycles", "bytes")] for q in QS}
res["layer_mean"] = {q: [float(np.mean([res["layers"][l][q][i] for l in LY])) for i in (0, 1)] for q in QS}; res["raw"] = {n: v for n, v in C_.items()}
for n, v in [*res["by"].items(), *(("layer %d" % l, v) for l, v in res["layers"].items()), ("mean layer", res["layer_mean"])]: print(f"{n:11s} " + "  ".join(f"q{q} {v[q][0]:8.0f} cyc {v[q][1] / 1024:6.0f} KiB" for q in v) + f"")
json.dump(res, open(f"{HERE}/speed52_{CO}{"30" if QS == (30,) else ""}.json", "w"))
