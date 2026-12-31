"""Cycle counts and times of the board core (R2) and R3, with a DDR latency fitted to the board.

usage: python3 predict.py <case dir> <obj prefix> <board capture dir>
1. fit: read latency (cycles) that makes the simulated R2 match the measured medians at 50 and 100 MHz
2. latency(f) = fixed PL cycles + DDR time * f, used for every other clock
3. R3 at each clock, with the shared DDR held to 70 % of 19.2 GB/s
[meas] = from the board capture, [sim] = this bench, clocks above 100 MHz are a projection until Vivado closes them.
"""
import csv, json, os, subprocess, sys
from collections import defaultdict
from statistics import median, geometric_mean as gm
C, OBJ, CAP = sys.argv[1:4]
names = open(f"{C}/board.list").read().split()


def run(binary, **env):
    out = subprocess.run([binary, C, *names], env={**os.environ, **{k: str(v) for k, v in env.items()}},
                         capture_output=True, text=True, check=True).stdout
    return {r[1]: int(r[4]) for r in (l.split(",") for l in out.splitlines()) if r[0] == "JOB"}


def board(path):
    g = defaultdict(list)
    for r in csv.DictReader(open(path)):
        c, lay = r["case"].split("_"); g[f"{c}_x{r['x']}_{lay}"].append(int(r["cycles"]))
    return {k: median(v) for k, v in g.items()}


meas = {50: board(f"{CAP}/fast50/timing.csv"), 100: board(f"{CAP}/bs37_100_20261231_123340/timing.csv")}
fit = {}
for f, m in meas.items():
    err = {L: max(abs(s[n] / m[n] - 1) for n in names) for L in range(15, 36) for s in [run(OBJ.replace("r3", "r2") + "k1/bench", LAT=L, BLAT=L)]}
    fit[f] = min(err, key=err.get); print(f"{f} MHz: read latency {fit[f]} cycles, worst error of the 9 cases {err[fit[f]]:.1%}")
t_ddr = (fit[100] - fit[50]) / 50; fixed = fit[50] - 50 * t_ddr
print(f"latency(f) = {fixed:.0f} cycles + {t_ddr*1000:.0f} ns")
res = {"fit": fit, "r2_board": meas, "r3": {}}
for f in (50, 100, 150, 200, 250):
    L = round(fixed + t_ddr * f); D = 0.7 * 19.2e9 / 16 / (f * 1e6)
    for dyn in (0, 1):
        s = run(OBJ + "k1/bench", LAT=L, BLAT=L, DDR=D, DYN=dyn); res["r3"][f"{f}_{dyn}"] = s
        print(f"R3 {f:3d} MHz {'dynamic' if dyn else 'fixed  '} latency {L:2d}: geomean {gm(s.values()):6.0f} cycles = {gm(s.values())/f:6.1f} us   " + " ".join(f"{s[n]/f:.1f}" for n in names))
for f in (50, 100):
    print(f"R2 {f:3d} MHz board [meas]: geomean {gm(meas[f][n] for n in names):6.0f} cycles = {gm(meas[f][n] for n in names)/f:6.1f} us")
json.dump(res, open("predict.json", "w"), indent=1)
