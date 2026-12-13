"""Run 21 analysis: regression summary, utilisation vs Run 20 (behavioural lanes), exposed matrix tail, stalls,
Yosys estimate of the whole engine (blocks 1-6). Inputs: sv_results.txt, cycles.csv (this run), Run-20 cycles.csv,
Run-19/20 analysis.json, synth/*_stat.txt. Output: analysis.json, tables.md.  usage (repo root): python3 sim/2026-12-13_run21_rtl_lanes/analyse.py"""
import os, re, json, csv, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
R20 = os.path.join(ROOT, "sim", "2026-12-12_run20_rtl_replay"); R19 = os.path.join(ROOT, "sim", "2026-12-12_run19_rtl_frontend")
XCK26_LUT, XCK26_FF = 117120, 234240

def rows(path, cols):
    out = []
    for r in csv.reader(open(path)):
        if not r or r[0] == "case": continue
        out.append(dict(zip(cols, r)))
    return out
C21 = ["case", "fault", "seed", "pw", "lmin", "lmax", "out", "reads", "beats", "cycles", "first_ar", "plan_done", "last_beat", "last_y", "pr_wait", "stall", "b0", "b1", "b2", "b3", "result"]
C20 = ["case", "fault", "seed", "pw", "prr", "lmin", "lmax", "reads", "beats", "cycles", "first_ar", "plan_done", "pr_wait", "stall_scale", "b0", "b1", "b2", "b3", "result"]
r21 = rows(os.path.join(HERE, "cycles.csv"), C21); r20 = rows(os.path.join(R20, "cycles.csv"), C20)
res = open(os.path.join(HERE, "sv_results.txt")).read().splitlines()
runs = [l for l in res if l.startswith("tb_engine ")]
faults = [l for l in res if l.startswith("fault ")]

def setname(c):
    if "/vectors/stream" in c: return "stream"
    if "/work/run20/real_shift/" in c: return "real_shift"
    if "/work/run20/real/" in c: return "real"
    if "/vectors/shift/" in c: return "shift"
    return "run8"
def prof(r):
    return {"40-160": "nominal", "20-300": "harsh", "70-70": "ideal"}.get(f"{r['lmin']}-{r['lmax']}", "?") + ("_O4" if r["out"] == "4" else "")
A = {"n_runs": len(runs), "n_pass": sum(l.endswith("PASS") for l in runs), "n_fail": sum(l.endswith("FAIL") for l in runs)}
A["by_set"] = {}
for r in r21:
    k = setname(r["case"]); d = A["by_set"].setdefault(k, [0, 0]); d[0] += 1; d[1] += r["result"] == "PASS"
A["faults"] = faults; A["n_faults"] = len(faults); A["fault_detected"] = sum("DETECTED" in f for f in faults)
A["reads_checked"] = sum(int(r["reads"]) for r in r21); A["beats_checked"] = sum(int(r["beats"]) for r in r21)

def util(r): return int(r["beats"]) / (4 * int(r["cycles"]))
real = [r for r in r21 if setname(r["case"]) in ("real", "real_shift")]
A["real_runs"] = len(real)
if real:
    A["real_util_mean"] = round(st.mean(util(r) for r in real), 4)
    tails = [int(r["last_y"]) - int(r["last_beat"]) for r in real]
    A["tail"] = {"min": min(tails), "max": max(tails), "mean": round(st.mean(tails), 1),
                 "pct_mean": round(100 * st.mean((int(r["last_y"]) - int(r["last_beat"])) / int(r["cycles"]) for r in real), 2)}
    stalls = [int(r["stall"]) for r in real]
    A["stall_real_max"] = max(stalls); A["stall_real_runs"] = sum(s > 0 for s in stalls)
    A["stall_real_frac_max"] = round(max(int(r["stall"]) / (4 * int(r["cycles"])) for r in real), 5)   # summed over the 4 slices -> per slice-cycle
# match with Run 20 (behavioural lanes, random ready 95 %, tile reduced 256 cycles after its last unit)
key = lambda r: (r["case"], r["seed"], r["pw"], r["lmin"], r["lmax"])
m20 = {key(r): r for r in r20 if r["fault"] == "0"}
pairs = []
for r in r21:
    if r["fault"] != "0" or setname(r["case"]) == "stream": continue
    q = m20.get(key(r))
    if q is None or (r["out"] == "4") != ("OUT" in q.get("case", "") and False): pass
    if q is not None and r["out"] == "16":
        name = os.path.basename(r["case"]); grp = name.split(".")[2] if name.startswith("en.") else name
        pairs.append({"case": name, "set": setname(r["case"]), "profile": prof(r), "seed": r["seed"], "u21": round(util(r), 4), "u20": round(util(q), 4),
                      "cyc21": int(r["cycles"]), "cyc20": int(q["cycles"]), "tail21": int(r["last_y"]) - int(r["last_beat"])})
A["vs_run20"] = pairs
rp = [p for p in pairs if p["set"] in ("real", "real_shift")]
if rp:
    A["vs_run20_real"] = {"n": len(rp), "u21_mean": round(st.mean(p["u21"] for p in rp), 4), "u20_mean": round(st.mean(p["u20"] for p in rp), 4),
                          "cyc_ratio_mean": round(st.mean(p["cyc21"] / p["cyc20"] for p in rp), 4)}
A["perf"] = {}
for r in r21:
    if os.path.basename(r["case"]) in ("real_L0_qkv_N30", "real_L13_o_N35", "real_L27_down_S25") and r["pw"] == "100" and r["fault"] == "0":
        A["perf"].setdefault(os.path.basename(r["case"]), {}).setdefault(prof(r), []).append(round(util(r), 4))
A["perf_run20"] = {}
for r in r20:
    if os.path.basename(r["case"]) in ("real_L0_qkv_N30", "real_L13_o_N35", "real_L27_down_S25") and r["pw"] == "100" and r["fault"] == "0":
        p = {"40-160": "nominal", "20-300": "harsh", "70-70": "ideal"}.get(f"{r['lmin']}-{r['lmax']}", "?")
        if p == "nominal" and r["seed"] == "9": p = "nominal_O4"      # Run 20's OUT = 4 run (nominal latency, seed 9)
        A["perf_run20"].setdefault(os.path.basename(r["case"]), {}).setdefault(p, []).append(round(util(r), 4))
A["stream"] = {}
for r in r21:
    if setname(r["case"]) == "stream":
        A["stream"].setdefault(os.path.basename(r["case"]), r["result"])

# ---------------- Yosys
def stat(path):
    t = open(path).read(); g = lambda n: sum(int(x) for x in re.findall(rf"^\s+{n}\s+(\d+)$", t, re.M))
    lut = sum(g(f"LUT{i}") for i in range(1, 7)); ff = g("FDRE") + g("FDCE") + g("FDPE") + g("FDSE")
    return {"LUT": lut, "FF": ff, "CARRY4": g("CARRY4"), "RAM32M16": g("RAM32M16"), "LUTRAM_LUT": 8 * g("RAM32M16"), "RAMB18": g("RAMB18E2"), "DSP": g("DSP48E2")}
def depth(path):
    m = re.search(r"length=(\d+)", open(path).read()); return int(m.group(1)) if m else None
S = os.path.join(HERE, "synth"); syn = {}
for name, st_p, dp in [("bs_lanes (final v4)", "bs_lanes_stat.txt", "bs_lanes_depth.txt"), ("bs_lanes v1", "v1/bs_lanes_v1_stat.txt", "v1/bs_lanes_v1_depth.txt"),
                       ("bs_lanes v2", "v2/bs_lanes_v2_stat.txt", "v2/bs_lanes_v2_depth.txt"), ("bs_lanes v3 (experiment: no accumulate adder)", "v3/bs_lanes_v3_stat.txt", "v3/bs_lanes_v3_depth.txt"),
                       ("bs_reduce", "bs_reduce_stat.txt", "bs_reduce_depth.txt")]:
    p = os.path.join(S, st_p)
    if os.path.exists(p): syn[name] = dict(stat(p), lut_levels=depth(os.path.join(S, dp)))
A["synth"] = syn
a19 = json.load(open(os.path.join(R19, "analysis.json")))["synth_final"]; a20 = json.load(open(os.path.join(R20, "analysis.json")))["synth_total_4slices"]
L = syn["bs_lanes (final v4)"]; Rd = syn["bs_reduce"]
blocks = {"front-end (Run 19)": a19["bs_frontend"]["LUT"], "planner (Run 19)": a19["bs_planner"]["LUT"], "replay side: 4 x (AGU + router) + dispatcher + merge (Run 20)": a20["LUT"],
          "4 x lanes + drain (Run 21)": 4 * L["LUT"], "reduce (Run 21)": Rd["LUT"]}
tot = sum(blocks.values())
A["synth_engine"] = {"blocks_LUT": blocks, "total_LUT": tot, "total_pct": round(100 * tot / XCK26_LUT, 1),
                     "lanes_LUT": L["LUT"], "lanes_LUTRAM": L["LUTRAM_LUT"], "lanes_FF": L["FF"], "reduce_LUT": Rd["LUT"],
                     "lutram_total": 4 * L["LUTRAM_LUT"] + 8 * 160, "dsp_total": 4 * L["DSP"], "ramb18_lanes_total": 4 * L["RAMB18"],
                     "lanes_share": round(100 * 4 * L["LUT"] / tot, 1), "lanes_levels": L["lut_levels"], "reduce_levels": Rd["lut_levels"],
                     "lutram_v1_vs_v4": [syn["bs_lanes v1"]["LUTRAM_LUT"], L["LUTRAM_LUT"]]}
json.dump(A, open(os.path.join(HERE, "analysis.json"), "w"), indent=1)

# ---------------- tables.md
T = ["# Run 21 tables (generated by analyse.py)", "", f"Regression [sim]: {A['n_pass']} / {A['n_runs']} PASS; faults detected {A['fault_detected']} / {A['n_faults']}; "
     f"{A['reads_checked']} reads, {A['beats_checked']} beats.", "", "| set | runs | PASS |", "|---|---|---|"]
T += [f"| {k} | {v[0]} | {v[1]} |" for k, v in A["by_set"].items()]
T += ["", "| fault | result |", "|---|---|"] + [f"| {f.split(':')[0]} | {f.split(':', 1)[1].strip()} |" for f in faults]
if real:
    T += ["", f"Real matrices: util mean {A['real_util_mean']}, tail (last beat → last y) {A['tail']}, STALL_SCALE max {A['stall_real_max']} cycles ({A['stall_real_runs']} runs > 0)."]
if rp:
    T += [f"vs Run 20 (behavioural lanes) on the same {len(rp)} real runs: util {A['vs_run20_real']['u20_mean']} → {A['vs_run20_real']['u21_mean']}, cycles ×{A['vs_run20_real']['cyc_ratio_mean']}."]
T += ["", "| perf case | profile | Run 21 util | Run 20 util |", "|---|---|---|---|"]
for c, d in A["perf"].items():
    for p, v in d.items():
        T.append(f"| {c} | {p} | {', '.join(map(str, v))} | {', '.join(map(str, A['perf_run20'].get(c, {}).get(p, [])))} |")
T += ["", "| Yosys block | LUT | LUTRAM LUT | FF | CARRY4 | RAMB18 | DSP | LUT levels |", "|---|---|---|---|---|---|---|---|"]
T += [f"| {k} | {v['LUT']} | {v['LUTRAM_LUT']} | {v['FF']} | {v['CARRY4']} | {v['RAMB18']} | {v['DSP']} | {v['lut_levels']} |" for k, v in syn.items()]
T += ["", f"Engine blocks 1–6 [est]: {tot} LUT ({A['synth_engine']['total_pct']} % of the XCK26's {XCK26_LUT}); lanes {A['synth_engine']['lanes_share']} %."]
T += [f"- {k}: {v}" for k, v in blocks.items()]
open(os.path.join(HERE, "tables.md"), "w").write("\n".join(T) + "\n")
print(json.dumps({k: A[k] for k in ("n_runs", "n_pass", "fault_detected", "n_faults")}), A.get("tail"), A.get("vs_run20_real"), A["synth_engine"]["total_LUT"])
