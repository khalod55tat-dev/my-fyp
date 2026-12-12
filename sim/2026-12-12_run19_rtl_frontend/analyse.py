"""Run 19 step 4: analysis of the RTL regression (cycle counts from tb_fe_plan +CSV, Plan RAM contents, Yosys reports).
Inputs: cycles_*.csv (sv/run_sv.sh), vectors (gen_vectors.py), synth/*_stat.txt + *_depth.txt (synth/synth.sh), synth/history.json.
Outputs: analysis.json, tables.md.   usage (repo root): python3 sim/2026-12-12_run19_rtl_frontend/analyse.py
Labels: cycle counts = simulated (Icarus, RTL, cycle-exact for these blocks, ideal 1-cycle scratchpad);
        LUT/FF/depth = estimated (Yosys 0.33 generic Xilinx mapping, no place-and-route, not Vivado);
        token-level ms = simulated cycles x 4 ns (250 MHz), with the Run-9/11 engine time [sim] as the reference."""
import os, json, re, csv, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
REAL = f"{ROOT}/work/run19/vectors_real"
def rows(fn):
    return [dict((k, int(v)) for k, v in r.items()) for r in csv.DictReader(open(fn))] if os.path.exists(fn) else []
out = {}
real = rows(f"{HERE}/cycles_real_bp0.csv"); src = "real"
if not real: real = rows(f"{HERE}/cycles_real_mini_bp0.csv"); src = "real_mini"
meta = json.load(open(f"{REAL if src == 'real' else HERE + '/vectors/real_mini'}/cases.json"))
assert len(meta) == len(real)
for r, m in zip(real, meta): r["name"] = m["name"]
out["source"] = src; out["n_cases"] = len(real)
# 1. per-case cycle structure
def fit(key):
    d = np.array([r["d_in"] for r in real]); y = np.array([r[key] for r in real]); res = y - d // 4
    return dict(min_minus_d4=int(res.min()), max_minus_d4=int(res.max()), mean_minus_d4=float(res.mean()))
out["scan_valid"] = fit("scan"); out["first_entry"] = fit("first")
for r in real:
    r["fe_extra"] = r["fe_done"] - 2 * (r["d_in"] // 4)          # pass 1 + pass 2 = d/2 cycles at 4 col/cycle
    r["tail"] = r["pl_done"] - r["fe_done"]
out["fe_done_minus_d2"] = dict(min=min(r["fe_extra"] for r in real), max=max(r["fe_extra"] for r in real))
out["planner_tail"] = dict(min=min(r["tail"] for r in real), max=max(r["tail"] for r in real), mean=float(np.mean([r["tail"] for r in real])))
# 2. token-level exposed front-end (start -> first plan entry; replay of group 0 can start then), per point and prompt
tok = {}
for r in real:
    p, layer, grp, t, pt = r["name"].split(".", 4)[0], *r["name"].split(".")[1:3], r["name"].split(".")[3], r["name"].split(".", 4)[4]
    k = f"{pt}|{p}|{t}"; tok.setdefault(k, dict(first=0, scan=0, fe=0, n=0))
    tok[k]["first"] += r["first"]; tok[k]["scan"] += r["scan"]; tok[k]["fe"] += r["fe_done"]; tok[k]["n"] += 1
ENGINE_MS = {"N3.0": 11.59, "N3.5": 13.29, "D4": 14.59}           # Run 9 [sim, nominal]: 28 layers, engine only
per_point = {}
for k, v in tok.items():
    pt = k.split("|")[0]; per_point.setdefault(pt, []).append(v)
out["token"] = {}
for pt, vs in per_point.items():
    f = np.mean([v["first"] for v in vs]) * 4e-6; s = np.mean([v["scan"] for v in vs]) * 4e-6
    e = dict(tokens=len(vs), matrices=vs[0]["n"], exposed_ms=round(f, 4), scan_ms=round(s, 4))
    if pt in ENGINE_MS: e["engine_ms_run9"] = ENGINE_MS[pt]; e["exposed_pct"] = round(100 * f / ENGINE_MS[pt], 2)
    out["token"][pt] = e
# 3. entries per scale group (planner rate): search needs entries + 3 (M0/M3) or + 4 (M1) cycles per group;
#    pass 2 delivers a group every 32 cycles; 4 slices consume a group every >= 64 cycles on average (max(beats,256)/4)
if src == "real":
    cases = [l.split("//")[0].strip() for l in open(f"{REAL}/cases.hex")][1:]
    plan = [int(l, 16) for l in open(f"{REAL}/plan.hex").read().split("\n")[1:] if l.strip()]
    per = {}
    for c, m in zip(cases, meta):
        w = int(c, 16); n, off = w >> 128, (w >> 96) & 0xFFFFFFFF; pt = m["name"].split(".", 4)[4]
        cnt = 0; grp = []
        for x in plan[off:off + n]:
            cnt += 1
            if (x >> 7) & 1: grp.append(cnt); cnt = 0
        per.setdefault(pt, []).extend(grp)
    out["entries_per_group"] = {pt: dict(groups=len(v), mean=round(float(np.mean(v)), 2), p99=int(np.percentile(v, 99)), max=int(max(v)),
                                         frac_over_28=round(float(np.mean(np.array(v) > 28)), 4), frac_over_60=round(float(np.mean(np.array(v) > 60)), 4))
                                for pt, v in per.items()}
    json.dump({pt: np.bincount(v, minlength=130).tolist() for pt, v in per.items()}, open(f"{HERE}/entries_hist.json", "w"))
# 4. synthesis
syn = {}
for t in ("bs_frontend", "bs_planner"):
    txt = open(f"{HERE}/synth/{t}_stat.txt").read()
    lut = sum(int(n) for n in re.findall(r"LUT\d\s+(\d+)", txt)); ff = sum(int(n) for n in re.findall(r"FD\w+\s+(\d+)", txt))
    car = sum(int(n) for n in re.findall(r"CARRY\d\s+(\d+)", txt)); dep = int(re.search(r"length=(\d+)", open(f"{HERE}/synth/{t}_depth.txt").read()).group(1))
    syn[t] = dict(LUT=lut, FF=ff, CARRY=car, lut_levels=dep, LUT_pct_XCK26=round(100 * lut / 117120, 2), FF_pct_XCK26=round(100 * ff / 234240, 2))
out["synth_final"] = syn; out["synth_history"] = json.load(open(f"{HERE}/synth/history.json"))
# 5. regression summary
out["sv_results"] = [l.strip() for l in open(f"{HERE}/sv_results.txt") if l.startswith(("POS", "NEG"))]
json.dump(out, open(f"{HERE}/analysis.json", "w"), indent=1)
T = ["# Run 19 tables (generated by analyse.py)", "", f"Source of cycle counts: {src} ({len(real)} cases) [sim]", "",
     "| point | tokens | matrices/token | exposed front-end ms/token | scan-only ms | engine ms (Run 9) | exposed % |", "|---|---|---|---|---|---|---|"]
for pt, e in out["token"].items():
    T.append(f"| {pt} | {e['tokens']} | {e['matrices']} | {e['exposed_ms']} | {e['scan_ms']} | {e.get('engine_ms_run9', '–')} | {e.get('exposed_pct', '–')} |")
if "entries_per_group" in out:
    T += ["", "| point | groups | mean entries | p99 | max | > 28 (planner slower than pass 2) | > 60 (slower than 4 slices) |", "|---|---|---|---|---|---|---|"]
    for pt, e in out["entries_per_group"].items():
        T.append(f"| {pt} | {e['groups']} | {e['mean']} | {e['p99']} | {e['max']} | {100*e['frac_over_28']:.2f} % | {100*e['frac_over_60']:.2f} % |")
T += ["", "| block | LUT | FF | CARRY4 | LUT levels | LUT % XCK26 | FF % XCK26 |", "|---|---|---|---|---|---|---|"]
for t, e in syn.items(): T.append(f"| {t} | {e['LUT']} | {e['FF']} | {e['CARRY']} | {e['lut_levels']} | {e['LUT_pct_XCK26']} | {e['FF_pct_XCK26']} |")
T += ["", "Synthesis history (Yosys estimate):", ""] + [f"- {h['version']}: {h['block']} LUT {h['LUT']}, FF {h['FF']}, LUT levels {h['lut_levels']} ({h['note']})" for h in out["synth_history"]]
T += ["", "Per-case: scan_valid − d/4 = " + f"{out['scan_valid']['min_minus_d4']}…{out['scan_valid']['max_minus_d4']}; first entry − d/4 = {out['first_entry']['min_minus_d4']}…{out['first_entry']['max_minus_d4']}; "
      f"front-end done − d/2 = {out['fe_done_minus_d2']['min']}…{out['fe_done_minus_d2']['max']}; planner tail after the front-end {out['planner_tail']['min']}…{out['planner_tail']['max']} cycles."]
open(f"{HERE}/tables.md", "w").write("\n".join(T) + "\n"); print("\n".join(T))
