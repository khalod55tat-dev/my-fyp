"""Run 25: collect the formal results (formal/results.txt, one RESULT line per SymbiYosys job) into analysis.json and
tables.md, naming each failing assertion by its property group. usage: python3 analyse.py"""
import os, re, json
HERE = os.path.dirname(os.path.abspath(__file__)); F = os.path.join(HERE, "formal")
JOBS = {  # job -> (block, what, expected)
    "fv_planner_sac": ("planner", "SAC + completeness + RB, always ready (G = 8, 1-2 groups)", "PASS"),
    "fv_planner_sac16": ("planner", "SAC + completeness + RB, always ready (G = 16, 1 group)", "PASS"),
    "fv_planner_bp": ("planner", "handshake + per-word SAC under free back-pressure", "PASS"),
    "fv_planner_fc": ("planner", "functional consistency, 2 copies, independent back-pressure", "PASS"),
    "fv_planner_bp_pre": ("planner", "Run-22 snapshot (before the Astra port), back-pressure", "FAIL"),
    "fv_planner_f1": ("planner", "FAULT 1: theta merge applied to N1 runs", "FAIL"),
    "fv_planner_f2": ("planner", "FAULT 2: 'last' flag never set", "FAIL"),
    "fv_planner_f3": ("planner", "FAULT 3: SC entry for an empty group", "FAIL"),
    "fv_dispatch_main": ("dispatcher", "D1-D5 + RB (S = 4, MAXU = 32, 0-3 units, 1-3 tiles)", "PASS"),
    "fv_dispatch_pre": ("dispatcher", "Run-22 snapshot (no plan_empty input)", "FAIL"),
    "fv_dispatch_f5": ("dispatcher", "FAULT 5: N0/N1 tile offset d_in*256", "FAIL"),
    "fv_agu_main": ("AGU", "A1-A5 + RB (OUT = 16, PF = 0, 1-2 units of 1-2 entries)", "PASS"),
    "fv_agu_main20": ("AGU", "A1-A5, bases < 2^20 (faster solver, same logic)", "PASS"),
    "fv_agu_f1": ("AGU", "FAULT 1: no 4 KB split", "FAIL"),
    "fv_agu_f2": ("AGU", "FAULT 2: N1 entries use the N0 base", "FAIL"),
    "fv_agu_f3": ("AGU", "FAULT 3: unit_end tag on the entry's first read", "FAIL"),
}
DEPTH = {"fv_planner_sac": 44, "fv_planner_sac16": 56, "fv_planner_bp": 32, "fv_planner_fc": 28, "fv_dispatch_main": 48, "fv_agu_main": 60}
SRC = {f: open(os.path.join(F, f)).read().splitlines() for f in ("fv_planner.sv", "fv_dispatch.sv", "fv_agu.sv")}
def prop(ref, job=None):
    f, l = ref.split(":")
    js = os.path.join(F, job or "", "src", f)          # the copy SymbiYosys used for this job (line numbers match)
    lines = open(js).read().splitlines() if job and os.path.exists(js) else SRC[f]
    return lines[int(l) - 1].strip()
res = {}
for line in open(os.path.join(F, "results.txt")):
    p = line.split()
    if len(p) < 4 or p[0] != "RESULT": continue
    job, st, secs = p[1], p[2], int(p[3]); extra = p[4:]
    r = {"status": st, "seconds": secs}
    for e in extra:
        if e.startswith("steps="): r["cex_steps"] = int(e[6:])
        elif e.startswith("frames="): r["frames"] = int(e[7:])
        elif ".sv:" in e: r.setdefault("failed", []).append({"ref": e, "assert": prop(e, job)})
    if job in JOBS:
        r["block"], r["what"], r["expected"] = JOBS[job]
        r["as_expected"] = (st == r["expected"]) or (r["expected"] == "PASS" and st == "BOUNDED")
    res[job] = r
json.dump(res, open(os.path.join(HERE, "analysis.json"), "w"), indent=1)
rows = ["| job | block | check | expected | result | time (s) | depth / cex | failing assertion |", "|---|---|---|---|---|---|---|---|"]
for j in JOBS:
    if j not in res: rows.append(f"| {j} | {JOBS[j][0]} | {JOBS[j][1]} | {JOBS[j][2]} | not run | | | |"); continue
    r = res[j]; dep = f"cex {r['cex_steps']} cycles" if "cex_steps" in r else (f"no violation to depth {r['frames']} (timeout)" if "frames" in r else f"no violation to depth {DEPTH.get(j, '-')}")
    fa = "; ".join(f"`{x['ref']}` {x['assert'][:70]}" for x in r.get("failed", [])[:2])
    rows.append(f"| {j} | {r['block']} | {r['what']} | {r['expected']} | **{r['status']}** | {r['seconds']} | {dep} | {fa} |")
open(os.path.join(HERE, "tables.md"), "w").write("\n".join(rows) + "\n"); print("\n".join(rows))
