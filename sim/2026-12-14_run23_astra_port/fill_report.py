"""Run 23: fill the {{...}} fields of the report (and the LOG entry draft) from analysis.json / tables.md.
usage: python3 sim/2026-12-14_run23_astra_port/fill_report.py <in.md> <out.md> [repo text]"""
import sys, os, json
H = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{H}/analysis.json"))
src, dst = sys.argv[1], sys.argv[2]; repo = sys.argv[3] if len(sys.argv) > 3 else ""
s = open(src).read()
npre = len(A["pre"]); nfail = sum(1 for v in A["pre"].values() if v["verdict"] != "PASS")
rc, yb = A["real_cmp"], A["ybp30"]
cmp_ = (f"cycles vs Run 22 on the same {rc['n']} runs (seed 7, nominal BFM) {rc['delta_mean']:+.1f} on average "
        f"({100*rc['rel_mean']:+.3f} %, range {rc['delta_min']:+d} … {rc['delta_max']:+d})") if rc["n"] else "cycle comparison pending"
ybp = (f"+{100*yb['slow_mean']:.2f} % cycles on average (max +{100*yb['slow_max']:.2f} %), every row once and exact") if yb["n"] else "(pending)"
tables = open(f"{H}/tables.md").read().replace("# Run 23 tables\n", "")
tables = tables.replace("## ", "### ")
nnew = sum(1 for k in A["post"]) 
rep = {"{{NFAIL}}": str(nfail), "{{NPRE}}": str(npre), "{{REAL}}": f"{A['real']['passed']} / {A['real']['n']}",
       "{{BASE}}": f"{A['base']['passed']} / {A['base']['n']}", "{{CMP}}": cmp_, "{{YBP}}": ybp, "{{TABLES}}": tables,
       "{{NNEW}}": str(nnew), "{{REPO}}": repo}
for k, v in rep.items(): s = s.replace(k, v)
open(dst, "w").write(s); print("filled", dst)
