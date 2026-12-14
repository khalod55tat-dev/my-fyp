"""Run 23: collect the Astra-port results -> analysis.json, tables.md.
Inputs: pre_results.txt (new tests on the Run-22 RTL), post_results.txt / post_cycles.csv (after the port),
../2026-12-14_run22_agu_prefetch/core_cycles.csv (Run-22 real runs, same seed / BFM profile), synth/*_stat.txt (Yosys).
usage: python3 sim/2026-12-14_run23_astra_port/analyse.py"""
import os, re, json, csv, glob, statistics as st
H = os.path.dirname(os.path.abspath(__file__))
def verdict(line):
    m = re.search(r"(\d+) (?:mismatches|errors) -> (PASS|FAIL)", line)
    if m: return m.group(2)
    return "FAIL (killed)" if "killed" in line else "FAIL"
pre = {}
for l in open(f"{H}/pre_results.txt"):
    if not l.startswith("PRE "): continue
    tag = l[4:l.index(":")]; v = verdict(l)
    why = "TIMEOUT (hang)" if "TIMEOUT" in l else ("error flag not set" if "NOT set" in l else ("wrong / missing y" if ("written" in l or "y[" in l) else ("reads / beats differ" if "exp" in l else "")))
    pre[tag] = dict(verdict=v, why=why if v != "PASS" else "")
post, real, base = {}, [], []
for l in open(f"{H}/post_results.txt"):
    if not l.startswith("POST "): continue
    tag = l[5:l.index(":")]; v = verdict(l)
    if tag == "real": real.append(v); continue
    if tag.startswith("base") or tag == "stream": base.append((tag, v)); continue
    if tag == "hold": post.setdefault("3 planner hold (Run-8 cases x HOLD 0/1/100)", []).append(v); continue
    post[tag] = v
post = {k: (("PASS" if all(x == "PASS" for x in v) else "FAIL") + f" ({len(v)} runs)" if isinstance(v, list) else v) for k, v in post.items()}
hold_pre = {}
if os.path.exists(f"{H}/hold_pre.txt"):
    for l in open(f"{H}/hold_pre.txt"): hold_pre[l.split(":")[0]] = l.strip()
# real cycle comparison: Run 22 vs Run 23 (same seed 7, nominal BFM)
r22 = {}
for r in csv.reader(open(f"{H}/../2026-12-14_run22_agu_prefetch/core_cycles.csv")):
    if len(r) == 19 and r[4] == "7" and r[7] == "1": r22[os.path.basename(r[0])] = int(r[8])
cmp_, ybp = [], []
for r in csv.reader(open(f"{H}/post_cycles.csv")):
    if len(r) != 22 or r[7] != "7": continue
    n = os.path.basename(r[0]); cyc = int(r[11])
    if r[1] == "0" and n in r22: cmp_.append((n, r22[n], cyc))
    if r[1] == "30": ybp.append((n, cyc))
y0 = {n: c for n, _, c in cmp_}
ys = [(n, y0[n], c) for n, c in ybp if n in y0]
def stat(path):
    d = {}
    if not os.path.exists(path): return d
    for l in open(path):
        m = re.match(r"\s+(\S+)\s+(\d+)$", l)
        if m: d[m.group(1)] = int(m.group(2))
    d["LUT"] = sum(v for k, v in d.items() if re.fullmatch(r"LUT[1-6]", k)); d["FF"] = sum(v for k, v in d.items() if k.startswith("FD"))
    return d
def depth(path):
    if not os.path.exists(path): return None
    m = re.search(r"length=(\d+)", open(path).read()); return int(m.group(1)) if m else None
syn = {}
for t, a, b in [("bs_replay", "_pre5", "_post5"), ("bs_reduce", "_run22", ""), ("bs_planner", "_run22", ""), ("bs_ctrl", "_run22", "")]:
    syn[t] = dict(before=stat(f"{H}/synth/{t}{a}_stat.txt"), after=stat(f"{H}/synth/{t}{b}_stat.txt"),
                  depth_before=depth(f"{H}/synth/{t}{a}_depth.txt"), depth_after=depth(f"{H}/synth/{t}{b}_depth.txt"))
deltas = [c - o for _, o, c in cmp_]
A = dict(pre=pre, post=post, base=dict(n=len(base), passed=sum(v == "PASS" for _, v in base)),
         real=dict(n=len(real), passed=sum(v == "PASS" for v in real)),
         real_cmp=dict(n=len(cmp_), delta_mean=st.mean(deltas) if deltas else None, delta_min=min(deltas) if deltas else None,
                       delta_max=max(deltas) if deltas else None, rel_mean=st.mean([(c - o) / o for _, o, c in cmp_]) if cmp_ else None,
                       rows=cmp_),
         ybp30=dict(n=len(ys), slow_mean=st.mean([c / o - 1 for _, o, c in ys]) if ys else None,
                    slow_max=max([c / o - 1 for _, o, c in ys]) if ys else None, rows=ys),
         synth=syn)
json.dump(A, open(f"{H}/analysis.json", "w"), indent=1)
with open(f"{H}/tables.md", "w") as f:
    f.write("# Run 23 tables\n\n## Failing-test-first: Run-22 RTL vs Run-23 RTL [sim]\n\n| test | Run-22 RTL | why | Run-23 RTL |\n|---|---|---|---|\n")
    for k in sorted(set(pre) | set(post)):
        f.write(f"| {k} | {pre.get(k, {}).get('verdict', '-')} | {pre.get(k, {}).get('why', '')} | {post.get(k) or post.get(k + ' id 5', '-')} |\n")
    f.write(f"\nBase regression (Run-8 + relocated, 2-descriptor chains, scratchpad ready 100 % / 70 %, 3 STREAM): {A['base']['passed']} / {A['base']['n']} PASS.  ")
    f.write(f"Real Qwen3-0.6B: {A['real']['passed']} / {A['real']['n']} PASS.\n\n")
    rc = A["real_cmp"]
    if rc["n"]: f.write(f"Cycles vs Run 22 on {rc['n']} real runs (same seed 7, nominal BFM): mean {rc['delta_mean']:+.1f} cycles ({100*rc['rel_mean']:+.4f} %), range {rc['delta_min']:+d} … {rc['delta_max']:+d}.\n\n")
    if A["ybp30"]["n"]: f.write(f"Scratchpad ready 70 % (YBP 30) on {A['ybp30']['n']} layer-13 runs: {100*A['ybp30']['slow_mean']:+.2f} % cycles mean, {100*A['ybp30']['slow_max']:+.2f} % max.\n\n")
    f.write("## Yosys 0.33 synth_xilinx xcup [est, not Vivado]\n\n| block | LUT before | LUT after | FF before | FF after | LUTRAM prims before → after | RAMB18 before → after | LUT levels before → after |\n|---|---|---|---|---|---|---|---|\n")
    for t, d in syn.items():
        b, a = d["before"], d["after"]
        lr = lambda x: x.get("RAM64M8", 0) + x.get("RAM32M16", 0) + x.get("RAM32M", 0)
        f.write(f"| {t} | {b.get('LUT','-')} | {a.get('LUT','-')} | {b.get('FF','-')} | {a.get('FF','-')} | {lr(b)} → {lr(a)} | {b.get('RAMB18E2',0)} → {a.get('RAMB18E2',0)} | {d['depth_before']} → {d['depth_after']} |\n")
print(json.dumps({k: A[k] for k in ("pre", "post", "base", "real")}, indent=0)[:3000])
