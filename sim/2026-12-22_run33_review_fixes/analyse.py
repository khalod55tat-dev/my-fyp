"""Run 33: collect the results of the review follow-ups into analysis.json + tables.md.
Inputs (this folder): bounds_results.txt (run_bounds.sh), lane_results.txt + fuzz_results.txt (run_lane.sh),
lane_equiv.json (lane_equiv.py), synth/*_stat.txt + *_depth.txt (synth/synth.sh), ci_local.txt (local CI part times),
gh_runs_before.tsv / gh_runs_after.tsv (GitHub Actions run list via gh api).
usage: python3 analyse.py"""
import os, re, json, datetime as dt
H = os.path.dirname(os.path.abspath(__file__)); J = lambda *p: os.path.join(H, *p)
A = {}
# ---- bounds check (failing test first)
b = []
for l in open(J("bounds_results.txt")):
    m = re.match(r"^(\S+(?: \S+)*?) BAD (\d+)(?: \(.*?\))?: tb_core23 .* jobs (\d+): (\d+) cycles.*-> (PASS|FAIL)", l)
    if m: b.append(dict(rtl=m.group(1), bad=int(m.group(2)), cycles=int(m.group(4)), verdict=m.group(5)))
    m = re.match(r"^(post8k|post) qkv (.*?): tb_core23 .* jobs (\d+): (\d+) cycles.*-> (PASS|FAIL)", l)
    if m: b.append(dict(rtl=m.group(1), bad=0, case="qkv " + m.group(2), cycles=int(m.group(4)), verdict=m.group(5)))
A["bounds"] = b
# ---- lane regression
def parse_lane(path):
    out = []
    for l in open(path):
        m = re.match(r"^(base|perf|fault\d) (old|new)(?: (\w+))? tb_engine (\S+).* (\d+) cycles.* (\d+) mismatches -> (PASS|FAIL)", l)
        if m: out.append(dict(set=m.group(1), rtl=m.group(2), prof=m.group(3) or "nominal", case=("shift/" if "/shift/" in m.group(4) else "") + os.path.basename(m.group(4)),
                              cycles=int(m.group(5)), mism=int(m.group(6)), verdict=m.group(7), tb="engine")); continue
        m = re.match(r"^core (old|new) tb_core23 (\S+) .* jobs (\d+): (\d+) cycles.* (\d+) mismatches -> (PASS|FAIL)", l)
        if m: out.append(dict(set="core", rtl=m.group(1), prof="nominal+YBP20+chain", case=os.path.basename(m.group(2)),
                              cycles=int(m.group(4)), mism=int(m.group(5)), verdict=m.group(6), tb="core"))
    return out
L = parse_lane(J("lane_results.txt")) if os.path.exists(J("lane_results.txt")) else []
A["lane_runs"] = L
pairs = []
for r in L:
    if r["rtl"] != "new" or r["set"].startswith("fault"): continue
    o = [q for q in L if q["rtl"] == "old" and q["set"] == r["set"] and q["prof"] == r["prof"] and q["case"] == r["case"]]
    if o: pairs.append(dict(set=r["set"], prof=r["prof"], case=r["case"], old=o[0]["cycles"], new=r["cycles"], d=r["cycles"] - o[0]["cycles"],
                            pct=100.0 * (r["cycles"] - o[0]["cycles"]) / o[0]["cycles"], old_v=o[0]["verdict"], new_v=r["verdict"]))
A["lane_pairs"] = pairs
A["lane_pos"] = dict(new_pass=sum(1 for r in L if r["rtl"] == "new" and not r["set"].startswith("fault") and r["verdict"] == "PASS"),
                     new_n=sum(1 for r in L if r["rtl"] == "new" and not r["set"].startswith("fault")),
                     old_pass=sum(1 for r in L if r["rtl"] == "old" and r["verdict"] == "PASS"),
                     old_n=sum(1 for r in L if r["rtl"] == "old"))
fl = {}
for r in L:
    if r["set"].startswith("fault"): fl.setdefault(r["set"], []).append(r["verdict"])
A["lane_faults"] = {k: ("caught" if "FAIL" in v else "missed") for k, v in fl.items()}
fz = [l for l in open(J("fuzz_results.txt"))] if os.path.exists(J("fuzz_results.txt")) else []
A["fuzz"] = dict(n=len(fz), passed=sum(1 for l in fz if l.rstrip().endswith("PASS")))
A["lane_equiv"] = json.load(open(J("lane_equiv.json")))
# ---- Yosys
def stat(tag):
    p = J("synth", f"{tag}_stat.txt"); d = J("synth", f"{tag}_depth.txt")
    if not os.path.exists(p): return None
    s = open(p).read(); g = lambda k: sum(int(x) for x in re.findall(rf"^\s+{k}\s+(\d+)", s, re.M))
    lut = sum(int(x) for x in re.findall(r"^\s+LUT[1-6]\s+(\d+)", s, re.M))
    ff = sum(int(x) for x in re.findall(r"^\s+FD[A-Z]{2}\s+(\d+)", s, re.M))
    lr = sum(int(x) for x in re.findall(r"^\s+RAM(?:32|64)\w*\s+(\d+)", s, re.M))
    dep = re.findall(r"length=(\d+)", open(d).read()) if os.path.exists(d) else []
    return dict(lut=lut, ff=ff, lutram_prims=lr, ramb=g("RAMB18E2") + g("RAMB36E2"), dsp=g("DSP48E2"), levels=int(dep[0]) if dep else None)
A["yosys"] = {t: stat(t) for t in ["bs_lanes_run32", "bs_lanes_run33", "bs_ctrl_run32", "bs_ctrl_run33"]}
# ---- CI
ci = {}
if os.path.exists(J("ci_local.txt")):
    for l in open(J("ci_local.txt")):
        m = re.match(r"CI part (\d) \((\d+) s\): (\d+) positive, (\d+) negative checks, (\d+) unexpected", l)
        if m: ci[m.group(1)] = dict(s=int(m.group(2)), pos=int(m.group(3)), neg=int(m.group(4)), bad=int(m.group(5)))
A["ci_local"] = ci
def runs(p):
    out = []
    if not os.path.exists(p): return out
    for l in open(p):
        f = l.rstrip("\n").split("\t")
        if len(f) < 4 or not f[2] or not f[3]: continue
        t0 = dt.datetime.fromisoformat(f[2].replace("Z", "+00:00")); t1 = dt.datetime.fromisoformat(f[3].replace("Z", "+00:00"))
        out.append(dict(sha=f[0], conclusion=f[1], minutes=round((t1 - t0).total_seconds() / 60, 1), name=f[4] if len(f) > 4 else ""))
    return out
A["gh_before"] = runs(J("gh_runs_before.tsv")); A["gh_after"] = runs(J("gh_runs_after.tsv"))
json.dump(A, open(J("analysis.json"), "w"), indent=1)
# ---- tables.md
T = ["# Run 33 tables (generated by analyse.py)", "", "## Scratchpad bounds check (tb_core23, syn_m1_d256 unless noted) [sim]", "",
     "| RTL | BAD | cycles | verdict |", "|---|---|---|---|"]
T += [f"| {r['rtl']} | {r['bad'] or r.get('case', '')} | {r['cycles']} | {r['verdict']} |" for r in b]
T += ["", "## Lane regression, Run-32 vs Run-33 lane (cycles) [sim]", "", "| set | profile | case | Run 32 | Run 33 | Δ | Run 33 verdict |", "|---|---|---|---|---|---|---|"]
T += [f"| {p['set']} | {p['prof']} | {p['case']} | {p['old']} | {p['new']} | {p['d']:+d} | {p['new_v']} |" for p in pairs]
T += ["", f"Lane faults: {A['lane_faults']}; fuzz {A['fuzz']['passed']} / {A['fuzz']['n']} PASS; exhaustive lane-update equivalence "
      f"{A['lane_equiv']['cases']:,} cases, {A['lane_equiv']['mismatches']} mismatches.", "",
      "## Yosys 0.33 (synth_xilinx -family xcup -flatten; not Vivado) [est]", "", "| block | LUT | FF | LUTRAM prims | RAMB | DSP | LUT levels |", "|---|---|---|---|---|---|---|"]
for k, v in A["yosys"].items():
    if v: T.append(f"| {k} | {v['lut']} | {v['ff']} | {v['lutram_prims']} | {v['ramb']} | {v['dsp']} | {v['levels']} |")
T += ["", "## CI parts (local, 2 CPUs, parts run two at a time) [meas]", "", "| part | s | positive | negative | unexpected |", "|---|---|---|---|---|"]
T += [f"| {k} | {v['s']} | {v['pos']} | {v['neg']} | {v['bad']} |" for k, v in sorted(ci.items())]
T += ["", "## GitHub Actions sv-regression (wall time from the API) [meas]", "", "| commit | conclusion | minutes | job |", "|---|---|---|---|"]
T += [f"| {r['sha']} | {r['conclusion']} | {r['minutes']} | {r['name']} |" for r in A["gh_before"][:6] + A["gh_after"]]
open(J("tables.md"), "w").write("\n".join(T) + "\n"); print("ok", len(L), "lane runs,", len(pairs), "pairs")
