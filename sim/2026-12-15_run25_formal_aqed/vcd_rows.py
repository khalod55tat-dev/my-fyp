"""vcd_rows.py <trace.vcd> <out.json> sig1 sig2 ... : per-cycle values (sampled at each rising clk edge timestamp) of
top-level 1-bit signals of a counterexample VCD -> json {sig: [0/1,...]}. Used for the before/after grids of R25.1."""
import sys, json
vcd, out, sigs = sys.argv[1], sys.argv[2], sys.argv[3:]
ids, scope, cur, rows, t = {}, [], {}, {s: [] for s in sigs}, None
times = []; vals_at = []
for line in open(vcd):
    p = line.split()
    if not p: continue
    if p[0] == "$scope": scope.append(p[2])
    elif p[0] == "$upscope": scope.pop()
    elif p[0] == "$var" and len(scope) == 1 and p[4] in sigs: ids[p[3]] = p[4]
    elif p[0].startswith("#"):
        if t is not None: vals_at.append(dict(cur))
        t = int(p[0][1:])
    elif p[0][0] in "01xz" and len(p) == 1 and p[0][1:] in ids: cur[ids[p[0][1:]]] = 1 if p[0][0] == "1" else 0
    elif p[0][0] == "b" and len(p) == 2 and p[1] in ids: cur[ids[p[1]]] = 1 if "1" in p[0] else 0
vals_at.append(dict(cur))
# yosys sim writes one timestamp per half cycle (clk edges); keep the values after each rising edge
step = [v for i, v in enumerate(vals_at) if i % 2 == 0]
json.dump({s: [v.get(s, 0) for v in step] for s in sigs}, open(out, "w")); print({s: "".join(str(v.get(s, 0)) for v in step) for s in sigs})
