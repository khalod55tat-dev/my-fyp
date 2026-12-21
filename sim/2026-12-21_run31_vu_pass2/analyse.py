"""Run 31: summarise the tb_refine regressions (cycles.csv, sv_results.txt), vector summaries and the S-subnormal check
-> analysis.json + tables.md. usage (repo root or here): python3 analyse.py"""
import os, json, csv, re, collections
HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(f"{HERE}/cycles.csv")))
txt = open(f"{HERE}/sv_results.txt").read().splitlines()
syn = json.load(open(f"{HERE}/vectors/syn_summary.json")); real = json.load(open(f"{HERE}/vectors/real_summary.json"))
ssub = json.load(open(f"{HERE}/s_subnormal.json"))
F = 250e6
def nm(c): return os.path.basename(c.rstrip("/"))
o4done = {(m.group(1), m.group(2)) for m in (re.search(r"tb_refine OUT4 \S*/(\S+) .*done (\d+) cycles", l) for l in txt) if m}
for r in rows:                                     # the OUT = 4 runs (DUT + BFM limit 4) are tagged in the CSV here
    if (nm(r["case"]), r["done"]) in o4done and r["seed"] == "1" and r["rlp"] == "1" and r["par"] == "70": r["out4"] = 1
pos = [r for r in rows if r["fault"] == "0"]
neg = [r for r in rows if r["fault"] != "0"]
A = dict(n_pos=len(pos), n_pos_pass=sum(r["result"] == "PASS" for r in pos))
fm = collections.OrderedDict()
for r in neg: fm.setdefault(r["fault"], {})[nm(r["case"])] = r["result"]
A["faults"] = fm; A["faults_caught"] = sum(any(v == "FAIL" for v in d.values()) for d in fm.values()); A["n_faults"] = len(fm)
A["rerr"] = [l for l in txt if "RERR" in l]
def pick(case, **kw):
    out = []
    for r in pos:
        if nm(r["case"]) != case: continue
        if all(str(r[k]) == str(v) for k, v in kw.items()) and not r.get("out4"): out.append(r)
    return out
perf = {}
for c in ["syn_k512", "syn_g128"]:
    K = int(syn[c]["K"]); p = {}
    i = pick(c, seed=1, par=100); p["ideal"] = int(i[0]["done"])
    p["nominal"] = int(pick(c, seed=1, par=70, rlp=1)[0]["done"])
    p["rlp"] = {int(r["rlp"]): int(r["done"]) for r in pos if nm(r["case"]) == c and r["seed"] == "1" and r["par"] == "70" and r["lmin"] == "40" and not r.get("out4")}
    p["harsh"] = int(pick(c, seed=7)[0]["done"])
    o4 = [l for l in txt if l.startswith("tb_refine OUT4") and f"/{c} " in l]
    p["out4"] = int(re.search(r"done (\d+)", o4[0]).group(1)) if o4 else None
    p["K"] = K; p["cyc_per_row_ideal"] = p["ideal"] / K; p["cyc_per_row_nominal"] = p["nominal"] / K
    p["us_nominal"] = p["nominal"] / F * 1e6; p["us_harsh"] = p["harsh"] / F * 1e6
    perf[c] = p
A["perf"] = perf
rr = {}
for r in pos:
    if not nm(r["case"]).startswith("real_"): continue
    rr.setdefault(nm(r["case"]), []).append(dict(seed=int(r["seed"]), done=int(r["done"]), pick=int(r["pick"]), result=r["result"]))
A["real"] = {k: dict(runs=v, pick=real[k]["pick_row"], two_pass_eq_full=real[k]["two_pass_eq_full"], K=real[k]["K"],
                     gumbel=real[k]["gumbel_en"], T=real[k]["T"], y2_bits=real[k]["y2_bits"]) for k, v in sorted(rr.items())}
A["real_all_pass"] = all(x["result"] == "PASS" for v in rr.values() for x in v)
A["real_eq_full"] = sum(v["two_pass_eq_full"] for v in real.values()); A["n_real"] = len(real)
A["syn_cases"] = {k: dict(K=v["K"], gumbel=v["gumbel_en"], y2_bits=v["y2_bits"], ties=v["ties"], pick=v["pick_row"]) for k, v in syn.items()}
A["s_subnormal"] = ssub
# context: pass 1 (Run 29/30 RTL, 3.17 ms) and the token (Run 17 model 62.2 tok/s at ctx 512)
A["context"] = dict(pass1_ms=3.17, token_ms=1000 / 62.2, sorted_output_cycles_K512=5300,
                    pass2_K512_share_of_head=perf["syn_k512"]["us_nominal"] / 1000 / (3.17 + perf["syn_k512"]["us_nominal"] / 1000),
                    pass2_K512_share_of_token=perf["syn_k512"]["us_nominal"] / 1000 / (1000 / 62.2),
                    bytes_K512=512 * 1040, bytes_K128=128 * 1040)
synth = open(f"{HERE}/synth/synth_summary.txt").read().strip() if os.path.exists(f"{HERE}/synth/synth_summary.txt") else ""
A["synth"] = synth
json.dump(A, open(f"{HERE}/analysis.json", "w"), indent=1)
with open(f"{HERE}/tables.md", "w") as f:
    f.write("# Run 31 tables (rtl/bs_refine.sv, LM-head pass 2)\n\n")
    f.write(f"Positive runs: {A['n_pos_pass']} / {A['n_pos']} PASS [sim]. Planted faults caught: {A['faults_caught']} / {A['n_faults']}.\n\n")
    f.write("| case | K | mode | ideal cyc | nominal cyc | harsh cyc | OUT 4 cyc | cyc/row ideal | µs nominal @250 MHz |\n|---|---|---|---|---|---|---|---|---|\n")
    for c, p in perf.items():
        f.write(f"| {c} | {p['K']} | {'Gumbel' if 'g' in c[4] else 'greedy'} | {p['ideal']} | {p['nominal']} | {p['harsh']} | {p['out4']} | {p['cyc_per_row_ideal']:.2f} | {p['us_nominal']:.1f} |\n")
    f.write("\nList period sweep (nominal BFM): " + "; ".join(f"{c}: " + ", ".join(f"{k}→{v}" for k, v in sorted(p['rlp'].items())) for c, p in perf.items()) + "\n\n")
    f.write("| real case | K | mode | pick | = full INT8 head | done (seed 1 / harsh) | result |\n|---|---|---|---|---|---|---|\n")
    for k, v in A["real"].items():
        d = {x["seed"]: x["done"] for x in v["runs"]}
        f.write(f"| {k} | {v['K']} | {'Gumbel T ' + str(v['T']) if v['gumbel'] else 'greedy'} | {v['pick']} | {v['two_pass_eq_full']} | {d.get(1)} / {d.get(7)} | {'PASS' if all(x['result']=='PASS' for x in v['runs']) else 'FAIL'} |\n")
    f.write("\n| matrix (16 384 sampled rows; layers all rows) | S_i fp16 subnormal | weight-error energy change with S·2^10 stored |\n|---|---|---|\n")
    for k, v in ssub.items(): f.write(f"| {k} | {100*v['subnormal_frac']:.1f} % | {100*v['rel_change']:+.3f} % |\n")
    f.write("\nFault matrix (FAIL = caught):\n\n| fault | " + " | ".join(next(iter(fm.values())).keys()) + " |\n|---|" + "---|" * len(next(iter(fm.values()))) + "\n")
    for k, d in fm.items(): f.write(f"| {k} | " + " | ".join(d.values()) + " |\n")
    if synth: f.write(f"\nYosys [est, not Vivado]: {synth}\n")
print(json.dumps({k: A[k] for k in ["n_pos", "n_pos_pass", "faults_caught", "n_faults", "real_all_pass", "real_eq_full", "n_real"]}), json.dumps(perf, indent=0)[:900])
