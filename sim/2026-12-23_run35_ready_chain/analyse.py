"""analyse.py: Run-35 results -> analysis.json + tables.md.
Inputs: cmp_results.txt (new / old RTL, same 46 runs), tgc_results.txt (chain tb, full lines), real_results.txt (real heads,
new RTL), fault_results.txt, synth/run34|run35 (Yosys 0.33 [est]), ci_local.txt. Labels: [sim] Icarus, [est] Yosys."""
import re, json, os, glob
H = os.path.dirname(os.path.abspath(__file__))
def rd(f): p = os.path.join(H, f); return open(p).read().splitlines() if os.path.exists(p) else []
def norm(s): return re.sub(r"/home/claude/(my-fyp|old34)/sim/[^ ]*?/vectors/", "", s).replace("../vectors/", "")
def cyc(s):
    m = re.search(r"done (\d+) cycles", s) or re.search(r": (\d+) cycles", s); return int(m.group(1)) if m else None
def verdict(s): return "PASS" if s.rstrip().endswith("PASS") else ("FAIL" if "FAIL" in s else "?")
runs = {}
for l in rd("cmp_results.txt"):
    if not l.strip(): continue
    tag, rest = l.split(" ", 1); tb = rest.split(" ", 1)[0].rstrip(":")
    if tb == "tb_gumbel_rtl": key = rest.strip().split()[1] if len(rest.split()) > 1 else rest
    else: key = norm(rest.split(":")[0])
    runs.setdefault(key, {"tb": tb})[tag] = {"cycles": cyc(rest), "verdict": verdict(rest), "line": norm(rest)[:260]}
pairs = []
for k, v in runs.items():
    if "new" in v and "old" in v:
        n, o = v["new"]["cycles"], v["old"]["cycles"]
        pairs.append({"run": k, "tb": v["tb"], "new": n, "old": o, "delta": (n - o) if (n is not None and o is not None) else None,
                      "new_v": v["new"]["verdict"], "old_v": v["old"]["verdict"]})
by_tb = {}
for p in pairs:
    b = by_tb.setdefault(p["tb"], {"n": 0, "pass_new": 0, "pass_old": 0, "deltas": []}); b["n"] += 1
    b["pass_new"] += p["new_v"] == "PASS"; b["pass_old"] += p["old_v"] == "PASS"
    if p["delta"] is not None: b["deltas"].append(p["delta"])
for b in by_tb.values():
    d = b["deltas"]; b.update({"min": min(d) if d else None, "max": max(d) if d else None, "mean": round(sum(d) / len(d), 1) if d else None})
# tgc full lines
tgc = []
for l in rd("tgc_results.txt"):
    if not l.strip(): continue
    tag, rest = l.split(" ", 1); f = dict(re.findall(r"(\w+)=(-?\d+)", rest)); w = rest.split()
    if len(w) < 2: continue
    tgc.append({"tag": tag, "case": w[1], "verdict": w[0], **{k: int(f[k]) for k in ("lat", "tstall", "ystall", "cyc", "exposed", "done", "ins") if k in f}})
# real heads (new RTL) vs Run 32 (bs_core tb, same seed) and Run 34 notes
REF = {"real_en_p37_S2_K512": {"run32_cycles": 798699, "run32_pass2": 10595}, "real_en_p37_S2G_K128_T0.7": {"run32_cycles": 790712, "run32_pass2": 2766}}
real = []
for l in rd("real_results.txt"):
    if "|" not in l: continue
    c, rest = [x.strip() for x in l.split("|", 1)]
    m2 = re.search(r"pass-2 cycles (\d+)", rest); pk = re.search(r"pick (\d+)", rest)
    r = {"case": c, "cycles": cyc(rest), "pass2": int(m2.group(1)) if m2 else None, "pick": int(pk.group(1)) if pk else None, "verdict": verdict(rest), "line": rest[:300]}
    if c in REF and r["cycles"]: r.update(REF[c]); r["delta_vs_run32"] = r["cycles"] - REF[c]["run32_cycles"]
    real.append(r)
faults = [{"case": l.split("|")[0].strip(), "verdict": verdict(l), "line": l[:200]} for l in rd("fault_results.txt") if "|" in l]
# synth
def stat(t, m):
    p = os.path.join(H, "synth", t, f"{m}_stat.txt"); s = open(p).read() if os.path.exists(p) else ""
    g = lambda r: sum(int(x) for x in re.findall(rf"^\s+{r}\s+(\d+)", s, re.M))
    return {"LUT": g(r"LUT[1-6]"), "FF": g(r"FD[CPRS]E"), "SRL": g(r"SRLC32E"), "RAM32M16": g(r"RAM32M16"), "RAMB36": g(r"RAMB36E2"), "DSP": g(r"DSP48E2")}
def depth(t, m):
    p = os.path.join(H, "synth", t, f"{m}_depth.txt"); s = open(p).read() if os.path.exists(p) else ""
    x = re.search(r"length=(\d+)", s); return int(x.group(1)) if x else None
synth = {t: {"bs_reduce": {**stat(t, "bs_reduce"), "levels": depth(t, "bs_reduce")},
             "bs_gumbel": {**stat(t, "bs_gumbel"), "levels": depth(t, "bs_gumbel")},
             "chain_levels": depth(t, "chain"),
             "fanout": json.load(open(os.path.join(H, "synth", t, "enable_fanout.json"))) if os.path.exists(os.path.join(H, "synth", t, "enable_fanout.json")) else None}
         for t in ("run34", "run35")}
ci = [l for l in rd("ci_local.txt") if l.startswith("CI part")]
for p in pairs:
    p["pct"] = round(100.0 * p["delta"] / p["old"], 3) if p["delta"] is not None else None
    p["deterministic_bfm"] = "LAT 40-40" in p["run"]
det = [p["delta"] for p in pairs if p["deterministic_bfm"]]
pct = [p["pct"] for p in pairs if p["pct"] is not None]
A = {"det_deltas": det, "pct_min": min(pct) if pct else None, "pct_max": max(pct) if pct else None, "pairs": pairs, "by_tb": by_tb, "tgc": tgc, "real": real, "faults": faults, "synth": synth, "ci": ci,
     "n_pairs": len(pairs), "n_new_pass": sum(p["new_v"] == "PASS" for p in pairs), "n_old_pass": sum(p["old_v"] == "PASS" for p in pairs)}
json.dump(A, open(os.path.join(H, "analysis.json"), "w"), indent=1)
T = ["# Run 35 tables", "", "## Before (Run-34 RTL, 3629fed) vs after (Run-35 RTL), same runs [sim]", "",
     "| testbench | runs | PASS old / new | Δ cycles min / mean / max |", "|---|---|---|---|"]
for k, b in by_tb.items(): T.append(f"| {k} | {b['n']} | {b['pass_old']} / {b['pass_new']} | {b['min']} / {b['mean']} / {b['max']} |")
T += ["", f"Deterministic BFM (ideal, latency 40 fixed): Δ = {det}; all runs: {A['pct_min']} … {A['pct_max']} % of the run's cycles."]
T += ["", "## Chain testbench (reduce stream → bs_gumbel → bs_topk) [sim]", "", "| RTL | case | verdict | latency | tracker stalls | input stalls | cycles | exposed |", "|---|---|---|---|---|---|---|---|"]
for r in tgc: T.append(f"| {r['tag']} | {r['case']} | {r['verdict']} | {r.get('lat')} | {r.get('tstall')} | {r.get('ystall')} | {r.get('cyc')} | {r.get('exposed')} |")
T += ["", "## Real Qwen3-0.6B heads, Run-35 RTL (tb_head2, seed 7) [sim, real weights]", "", "| case | verdict | cycles | Run 32 | Δ | pass 2 | pick |", "|---|---|---|---|---|---|---|"]
for r in real: T.append(f"| {r['case']} | {r['verdict']} | {r['cycles']} | {r.get('run32_cycles')} | {r.get('delta_vs_run32')} | {r['pass2']} | {r['pick']} |")
T += ["", "## Planted faults [sim]", "", "| case | verdict |", "|---|---|"] + [f"| {f['case']} | {f['verdict']} |" for f in faults]
T += ["", "## Yosys 0.33 [est, not Vivado]", "", "| block | RTL | LUT | FF | SRL | RAM32M16 | RAMB36 | DSP | LUT levels |", "|---|---|---|---|---|---|---|---|---|"]
for t in ("run34", "run35"):
    for m in ("bs_reduce", "bs_gumbel"):
        s = synth[t][m]; T.append(f"| {m} | {t} | {s['LUT']} | {s['FF']} | {s['SRL']} | {s['RAM32M16']} | {s['RAMB36']} | {s['DSP']} | {s['levels']} |")
for t in ("run34", "run35"):
    f = synth[t]["fanout"] or {}
    T.append(f"\n{t}: chain_top longest path {synth[t]['chain_levels']} LUT levels; bs_gumbel FF bits with an enable {f.get('ff_bits_with_enable')} of {f.get('ff_bits')}, largest enable net {f.get('top_enable_nets', [{}])[0].get('net')} = {f.get('max_enable_fanout')} loads (generic cells, before SRL packing)")
T += ["", "## CI (local, 2 CPUs) [meas]", ""] + ci
open(os.path.join(H, "tables.md"), "w").write("\n".join(T) + "\n"); print("\n".join(T))
