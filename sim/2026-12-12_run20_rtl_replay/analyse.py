"""Run 20 step 4: summarise the RTL regression (sv_results.txt, cycles.csv), compare with the Run-12 behavioural read path
(forced golden slice assignment, sim/2026-12-08_run12_verif_kit/sv/sv_results.txt) and collect the Yosys estimate.
-> analysis.json, tables.md.   usage (repo root): python3 sim/2026-12-12_run20_rtl_replay/analyse.py"""
import os, re, json, csv, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
R12 = f"{ROOT}/sim/2026-12-08_run12_verif_kit/sv/sv_results.txt"
lines = [l.strip() for l in open(f"{HERE}/sv_results.txt") if l.startswith("tb_replay ") or l.startswith("fault ")]
runs = [l for l in lines if l.startswith("tb_replay ")]; faults = [l for l in lines if l.startswith("fault ")]
def short(c): return c.rstrip("/").split("/")[-1]
def setname(c):
    if "/work/run20/real_shift/" in c: return "real_shift"
    if "/work/run20/real/" in c: return "real"
    if "/vectors/shift/" in c: return "shift"
    if "stream_" in c: return "stream"
    return "run8"
rows = list(csv.DictReader(open(f"{HERE}/cycles.csv")))
for r in rows:
    for k in ("fault", "seed", "pw", "prr", "lmin", "lmax", "reads", "beats", "cycles", "first_ar", "plan_done", "pr_wait", "stall_scale", "b0", "b1", "b2", "b3"):
        r[k] = int(r[k])
    r["set"] = setname(r["case"]); r["name"] = short(r["case"])
def prof(r):
    if r["prr"] == 100 and r["lmin"] == 70: return "ideal"
    if r["prr"] == 70: return "harsh"
    if r["seed"] == 9 and r["prr"] == 95: return "OUT4"
    if r["prr"] == 95: return "nominal"
    return "other"
A = dict(n_runs=len(runs), n_pass=sum(l.endswith("PASS") for l in runs), n_fail=sum(l.endswith("FAIL") for l in runs))
by = collections.defaultdict(lambda: [0, 0])
for r in rows: by[r["set"]][0] += 1; by[r["set"]][1] += r["result"] == "PASS"
A["by_set"] = {k: dict(runs=v[0], pass_=v[1]) for k, v in by.items()}
A["faults"] = faults
A["fault_detected"] = sum("DETECTED" in f for f in faults)
# totals
A["reads_checked"] = sum(r["reads"] for r in rows); A["beats_checked"] = sum(r["beats"] for r in rows)
# utilisation, real matrix runs (nominal)
real = [r for r in rows if r["set"] == "real"]
def util(r): return r["beats"] / (4 * r["cycles"])
grp = collections.defaultdict(list)
for r in real:
    _, l, g, _, pt = r["name"].split(".", 4); grp[(g, pt)].append(util(r))
A["real_util"] = {f"{g}|{pt}": round(sum(v) / len(v), 3) for (g, pt), v in sorted(grp.items())}
if real:
    A["real_util_mean"] = round(sum(util(r) for r in real) / len(real), 3)
    A["real_first_ar"] = dict(min=min(r["first_ar"] for r in real), max=max(r["first_ar"] for r in real))
    A["real_pr_wait_max_frac"] = round(max(r["pr_wait"] / r["cycles"] for r in real), 4)
    A["real_slice_imbalance_max"] = round(max(max(r[f"b{s}"] for s in range(4)) / (r["beats"] / 4) for r in real), 3)
# perf: RTL vs Run-12 forced assignment
r12 = collections.defaultdict(list)
for l in open(R12):
    m = re.match(r"tb_engine_axi (\S+) seed (\d+) PAR (\d+) PRV (\d+) PRR (\d+) LAT (\d+)-(\d+) OUT (\d+) FAULT 0: \d+ reads, (\d+) beats, (\d+) cycles", l)
    if not m or not m.group(1).startswith("real"): continue
    c, seed, par, prv, prr, lmin, lmax, out, b, cy = m.groups()
    p = "ideal" if prr == "100" else "harsh" if prr == "70" else "OUT4" if out == "4" else "nominal"
    r12[(c, p)].append(int(b) / (4 * int(cy)))
perf = collections.defaultdict(list)
for r in rows:
    if r["set"] == "run8" and r["name"].startswith("real") and r["pw"] == 100: perf[(r["name"], prof(r))].append(util(r))
A["perf"] = [dict(case=c, profile=p, rtl=round(sum(v) / len(v), 3), run12=round(sum(r12[(c, p)]) / len(r12[(c, p)]), 3) if r12[(c, p)] else None)
             for (c, p), v in sorted(perf.items())]
# stream
st = [r for r in rows if r["set"] == "stream"]
A["stream"] = {n: round(sum(r["beats"] / 4 / r["cycles"] for r in st if r["name"] == n) / max(1, sum(r["name"] == n for r in st)), 3)
               for n in sorted({r["name"] for r in st})}
# overlap: first read vs plan written (run8 / real, PW 50)
ov = [r for r in rows if r["pw"] == 50 and r["set"] in ("run8", "real", "real_shift", "shift") and r["plan_done"] > 0]
A["overlap"] = dict(cases=len(ov), first_ar_before_plan_done=sum(r["first_ar"] < r["plan_done"] for r in ov))
# synthesis
def stat(p):
    t = open(p).read(); g = lambda k: sum(int(n) for n in re.findall(rf"\s{k}\s+(\d+)", t))
    lut = sum(int(n) for n in re.findall(r"\sLUT\d\s+(\d+)", t))
    ff = sum(int(n) for n in re.findall(r"\sFD[A-Z]{2}\s+(\d+)", t))
    return dict(LUT=lut, FF=ff, CARRY4=g("CARRY4"), RAM32M16=g("RAM32M16"))
def depth(p):
    m = re.search(r"length=(\d+)", open(p).read()); return int(m.group(1)) if m else None
syn = {}
for b in ("bs_agu", "bs_router", "bs_dispatch", "bs_stream_merge"):
    syn[b] = dict(stat(f"{HERE}/synth/{b}_stat.txt"), lut_levels=depth(f"{HERE}/synth/{b}_depth.txt"))
    if os.path.exists(f"{HERE}/synth/v1/{b}_stat.txt"):
        syn[b + "_v1"] = dict(stat(f"{HERE}/synth/v1/{b}_stat.txt"), lut_levels=depth(f"{HERE}/synth/v1/{b}_depth.txt"))
tot_lut = 4 * (syn["bs_agu"]["LUT"] + syn["bs_router"]["LUT"]) + syn["bs_dispatch"]["LUT"] + syn["bs_stream_merge"]["LUT"]
tot_ff = 4 * (syn["bs_agu"]["FF"] + syn["bs_router"]["FF"]) + syn["bs_dispatch"]["FF"] + syn["bs_stream_merge"]["FF"]
A["synth"] = syn
A["synth_total_4slices"] = dict(LUT=tot_lut, FF=tot_ff, LUT_pct_XCK26=round(100 * tot_lut / 117120, 1), plan_ram_bram36=4,
                                note="4 x (AGU + router) + dispatcher + stream merge; Plan RAM 4096 x 32 b = 4 RAMB36 (analytic; whole-top Yosys run did not finish)")
json.dump(A, open(f"{HERE}/analysis.json", "w"), indent=1)
# tables
T = ["# Run 20 tables (generated by analyse.py)", "", "## R20.1 Regression [sim, Icarus 12, RTL]", "", "| Set | Runs | PASS |", "|---|---|---|"]
for k, v in A["by_set"].items(): T.append(f"| {k} | {v['runs']} | {v['pass_']} |")
T += ["", f"Reads checked {A['reads_checked']:,}, beats checked {A['beats_checked']:,}. Planted faults: {A['fault_detected']} / {len(faults)} detected.", ""]
T += ["## R20.2 Port utilisation, RTL dynamic dispatch vs Run-12 forced golden assignment [sim]", "", "| Case | Profile | RTL | Run 12 |", "|---|---|---|---|"]
for p in A["perf"]: T.append(f"| {p['case']} | {p['profile']} | {p['rtl']:.3f} | {p['run12'] if p['run12'] is not None else '–'} |")
T += ["", "## R20.3 Real matrix runs (48 + 3 relocated), nominal profile, mean port utilisation [sim]", "", "| Group | N3.0 | N3.5 | S2.5 | D4 |", "|---|---|---|---|---|"]
for g in ("qkv", "o", "gu", "down"):
    T.append(f"| {g} | " + " | ".join(f"{A['real_util'].get(f'{g}|{p}', float('nan')):.3f}" for p in ("N3.0", "N3.5", "S2.5", "D4")) + " |")
T += ["", "## R20.4 Yosys 0.33 estimate per block [est, not Vivado]", "", "| Block | LUT | FF | CARRY4 | RAM32M16 | LUT levels |", "|---|---|---|---|---|---|"]
for b, v in syn.items(): T.append(f"| {b} | {v['LUT']} | {v['FF']} | {v['CARRY4']} | {v['RAM32M16']} | {v['lut_levels']} |")
T.append(f"\nTotal (4 slices + dispatcher + merge): {tot_lut} LUT, {tot_ff} FF ({A['synth_total_4slices']['LUT_pct_XCK26']} % of the XCK26 LUTs) + 4 RAMB36 Plan RAM.")
open(f"{HERE}/tables.md", "w").write("\n".join(T) + "\n")
print(json.dumps({k: A[k] for k in ("n_runs", "n_pass", "n_fail", "by_set", "fault_detected")}, indent=0))
