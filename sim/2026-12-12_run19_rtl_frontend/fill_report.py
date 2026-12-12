"""Run 19 helper: fill the {{...}} placeholders of the report from analysis.json (numbers are never typed by hand).
usage (repo root): python3 sim/2026-12-12_run19_rtl_frontend/fill_report.py research/reports/2026-12-12_Run19_AM_report.md"""
import sys, os, json, re
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{HERE}/analysis.json"))
p = sys.argv[1]; s = open(p).read()
res = A["sv_results"]
def parse(l):
    m = re.match(r"(POS|NEG) (.*?) tb_fe_plan: (\d+) cases, (\d+) columns, (\d+) plan entries, BP (\d+)%, (\d+) mismatches -> (\w+)", l)
    return m.groups()
rows = [parse(l) for l in res]
sv = ["| Check | Set / fault | Cases | Columns | Plan entries | Plan-RAM back-pressure | Mismatches | Result |", "|---|---|---|---|---|---|---|---|"]
for k, name, nc, col, ent, bp, mm, r in rows:
    sv.append(f"| {'positive' if k == 'POS' else 'planted fault'} | {name} | {int(nc):,} | {int(col):,} | {int(ent):,} | {bp} % | {int(mm):,} | **{r}** |")
ncase = sum(int(r[2]) for r in rows if r[0] == "POS" and "BP0" in r[1] and r[1].split()[0].split("[")[0] in ("suite", "run8", "real"))
t = A["token"]
tok = ["Exposed front-end per token (start → first plan entry, summed over the 112 matrices of a token, mean of 4 real tokens) [sim]:", "",
       "| Point | exposed ms / token | scan-only ms | engine ms (Run 9, nominal) | exposed share |", "|---|---|---|---|---|"]
for pt in ("N3.0", "N3.5", "S2.5", "D4"):
    e = t[pt]; tok.append(f"| {pt} | {e['exposed_ms']:.3f} | {e['scan_ms']:.3f} | {e.get('engine_ms_run9', '–')} | {str(e.get('exposed_pct', '–')) + ' %' if 'exposed_pct' in e else '–'} |")
E = A["entries_per_group"]
ent = ["| Point | groups | mean entries / group | p99 | max | groups > 28 entries | groups > 60 entries |", "|---|---|---|---|---|---|---|"]
for pt in ("N3.0", "N3.5", "S2.5", "D4"):
    e = E[pt]; ent.append(f"| {pt} | {e['groups']:,} | {e['mean']} | {e['p99']} | {e['max']} | {100*e['frac_over_28']:.2f} % | {100*e['frac_over_60']:.2f} % |")
syn = ["| Version | Block | LUT | FF | LUT levels (flop to flop) | What changed |", "|---|---|---|---|---|---|"]
for h in A["synth_history"]:
    syn.append(f"| {h['version']} | {h['block']} | {h['LUT'] if h['LUT'] else '–'} | {h['FF'] if h['FF'] else '–'} | {h['lut_levels']} | {h['note']} |")
sf, sp = A["synth_final"]["bs_frontend"], A["synth_final"]["bs_planner"]
syn += ["", f"Final: front-end {sf['LUT']} LUT ({sf['LUT_pct_XCK26']} % of 117 120), {sf['FF']} FF ({sf['FF_pct_XCK26']} %), {sf['CARRY']} CARRY4; planner {sp['LUT']} LUT ({sp['LUT_pct_XCK26']} %), {sp['FF']} FF ({sp['FF_pct_XCK26']} %); no BRAM or DSP (the 4 096 × 32 b Plan RAM is outside these blocks: 4 BRAM36 [est])."]
worst = max(E[pt]["max"] for pt in E); ok = min(1 - E[pt]["frac_over_60"] for pt in E)
R = {"NCASE": f"{ncase:,}", "EXP_MS": f"{t['N3.0']['exposed_ms']:.3f}", "EXP_PCT": f"{t['N3.0']['exposed_pct']:.2f}",
     "EMAX": str(worst), "PLAN_OK": f"{100*ok:.2f} %", "SVTABLE": "\n".join(sv), "TOKTABLE": "\n".join(tok), "ENTTABLE": "\n".join(ent),
     "SYNTABLE": "\n".join(syn), "FE_EXTRA": f"{A['fe_done_minus_d2']['min']} … {A['fe_done_minus_d2']['max']}",
     "TAIL": f"{A['planner_tail']['min']} … {A['planner_tail']['max']} (mean {A['planner_tail']['mean']:.0f})"}
for k, v in R.items(): s = s.replace("{{" + k + "}}", v)
assert "{{" not in s, re.findall(r"\{\{\w+\}\}", s)
open(p, "w").write(s); print(json.dumps({k: v for k, v in R.items() if "TABLE" not in k}, indent=1))
