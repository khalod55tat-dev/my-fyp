"""R2, R3P and R3 on the same jobs, and R3's read controls, at the DDR latency fitted to the board at 100 MHz.
usage: python3 compare.py <case dir> <R2 obj> <R3P obj> <R3 obj>   -> docs/compare.json
(the first two objects: build.sh r2 1 <rtl dir of BitSieve_KV260_R2 or BitSieve_R3P> <obj>)"""
import json, os, subprocess, sys
from pathlib import Path
from statistics import geometric_mean as gm
C, *OBJ = sys.argv[1:5]; H = Path(__file__).resolve().parent
names = open(f"{C}/board.list").read().split() + open(f"{C}/shapes.list").read().split()


def run(obj, **env):
    e = {**os.environ, "LAT": "30", "BLAT": "30", "DYN": "1", **{k: str(v) for k, v in env.items()}}
    r = [l.split(",") for l in subprocess.run([f"{obj}/bench", C, *names], env=e, capture_output=True, text=True, check=True).stdout.splitlines()]
    r = {x[1]: (int(x[4]), int(x[5])) for x in r if x[0] == "JOB" and x[-1] == "PASS"}; assert len(r) == len(names); return r


res = {n: run(o) for n, o in zip(("R2", "R3P", "R3"), OBJ)}
res["R3_all_planes"] = run(OBJ[2], CTL=1); res["R3_everything"] = run(OBJ[2], CTL=2)
(H.parent / "docs/compare.json").write_text(json.dumps(res, indent=1))
down, big = names[:9], names[9:]
for k, v in res.items():
    print(f"{k:14}", "down", round(gm(v[n][0] for n in down)), "QKV+O", round(gm(v[n][0] for n in big)), " ".join(f"{n}:{v[n][0]}/{v[n][1]}" for n in big))
for g, l in (("down", down), ("QKV+O", big)):
    for q in ("D4|_4", "27", "33"):
        s = [n for n in l if any(t in n for t in q.split("|"))]
        print(g, q, {k: (round(gm(res[k][n][0] for n in s)), round(gm(res[k][n][1] for n in s))) for k in ("R3", "R3_all_planes", "R3_everything")})
