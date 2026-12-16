#!/usr/bin/env python3
"""Run 26 analysis: dispatch order ORD 0 (plan order) vs ORD 1 (largest unit first) in the RTL engine (tb_engine, Icarus).
Inputs (this folder): cycles.csv, attrib.csv, sv_results.txt, tailmodel.json (run tailmodel.py first), synth/synth_summary.txt,
formal/results.txt.  Outputs: analysis.json, tables.md.
Labels: cycles / attribution simulated (RTL + Run-12 randomised AXI BFM, nominal profile, seed 7, not the KV260 PS);
inputs real (Qwen3-0.6B weights x Run-19 real_mini activations); per-token ms = estimate from these simulated cycles."""
import os, csv, json, re
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
CAT = ['beat', 'lane_stall', 'in_flight', 'entry_pipe', 'window', 'plan', 'claim', 'finished']


def name(p): return os.path.basename(p)


cyc = {}
for r in csv.reader(open(f"{H}/cycles.csv")):
    if "/work/run20/real/" not in r[0]: continue
    cyc[(name(r[0]), int(r[2]))] = dict(cyc=int(r[11]), last_beat=int(r[14]), plan_done=int(r[13]), beats=int(r[10]),
                                        sb=[int(x) for x in r[17:21]], ok=r[-1] == "PASS")
att = {}
for r in csv.reader(open(f"{H}/attrib.csv")):
    if "/work/run20/real/" not in r[0]: continue
    a = dict(zip(CAT, [int(x) for x in r[8:16]])); k = (name(r[0]), int(r[2]))
    c = cyc[k]; tail = min(a['finished'], 4 * (c['cyc'] - c['last_beat']))
    a['tail'] = tail; a['imbalance'] = a['finished'] - tail; a['tot'] = 4 * c['cyc']
    att[k] = a
pairs = sorted(c for (c, o) in cyc if o == 0 and (c, 1) in cyc)
out = dict(n_pairs=len(pairs), all_pass=all(v['ok'] for v in cyc.values()), n_runs=len(cyc), cases={})
for c in pairs:
    a0, a1 = att[(c, 0)], att[(c, 1)]
    out["cases"][c] = dict(cyc0=cyc[(c, 0)]['cyc'], cyc1=cyc[(c, 1)]['cyc'], d=cyc[(c, 1)]['cyc'] / cyc[(c, 0)]['cyc'] - 1,
                           imb0=a0['imbalance'] / a0['tot'], imb1=a1['imbalance'] / a1['tot'],
                           tail0=a0['tail'] / a0['tot'], tail1=a1['tail'] / a1['tot'],
                           util0=cyc[(c, 0)]['beats'] / (4 * cyc[(c, 0)]['cyc']), util1=cyc[(c, 1)]['beats'] / (4 * cyc[(c, 1)]['cyc']))
G = {"qkv": "qkv", "o": "o", "gu": "gate;up", "down": "down"}
by = {}
for c, v in out["cases"].items():
    g = c.split(".")[2]; by.setdefault(g, []).append(v)
out["by_group"] = {G[g]: dict(n=len(vs), d_mean=float(np.mean([v['d'] for v in vs])), d_min=float(np.min([v['d'] for v in vs])),
                              d_max=float(np.max([v['d'] for v in vs])), imb0=float(np.mean([v['imb0'] for v in vs])),
                              imb1=float(np.mean([v['imb1'] for v in vs])), tail0=float(np.mean([v['tail0'] for v in vs])),
                              util0=float(np.mean([v['util0'] for v in vs])), util1=float(np.mean([v['util1'] for v in vs])))
                   for g, vs in by.items()}
allv = list(out["cases"].values())
out["overall"] = dict(d_mean=float(np.mean([v['d'] for v in allv])), d_max_gain=float(np.min([v['d'] for v in allv])),
                      d_worst=float(np.max([v['d'] for v in allv])), imb0=float(np.mean([v['imb0'] for v in allv])),
                      imb1=float(np.mean([v['imb1'] for v in allv])), util0=float(np.mean([v['util0'] for v in allv])),
                      util1=float(np.mean([v['util1'] for v in allv])))
# per-token estimate at N3.0: mean over layers 0/13/27 per group, x 28 layers, 250 MHz
tok = {}
for fmt in ("N3.0", "N3.5", "S2.5"):
    c0 = c1 = 0.0
    for g in ("qkv", "o", "gu", "down"):
        ks = [c for c in pairs if c.split(".")[2] == g and c.endswith(fmt)]
        if not ks: continue
        c0 += np.mean([out["cases"][k]['cyc0'] for k in ks]); c1 += np.mean([out["cases"][k]['cyc1'] for k in ks])
    tok[fmt] = dict(layers_ms0=28 * c0 / 250e3, layers_ms1=28 * c1 / 250e3, saved_ms=28 * (c0 - c1) / 250e3,
                    saved_pct_layers=(c0 - c1) / c0)
out["token_est"] = tok
# the Run-17/18 thesis point (62.2 tok/s at ctx 512, Run-11 model) with the saved time subtracted -- indicative only
t17 = 1000 / 62.2
out["token_est"]["thesis_point_indicative"] = dict(ms_before=t17, ms_after=t17 - tok["N3.0"]["saved_ms"],
                                                   tok_s_after=1000 / (t17 - tok["N3.0"]["saved_ms"]))
if os.path.exists(f"{H}/tailmodel.json"):
    tm = json.load(open(f"{H}/tailmodel.json"))
    out["model"] = {k: tm[k] for k in ("fit", "fit_err_P0_vs_rtl0", "check_P1_vs_rtl1", "by_group")}
txt = open(f"{H}/sv_results.txt").read()
out["faults"] = re.findall(r"fault (\d+): (\d+) of (\d+) runs FAIL -> (\w+)", txt)
out["base"] = dict(runs=len(re.findall(r"^tb_engine .* ORD 1 .*-> (PASS|FAIL)", txt, re.M)) - sum(1 for k in cyc if k[1] == 1),
                   fail=txt.count("-> FAIL"))
for f in ("synth/synth_summary.txt", "formal/results.txt"):
    if os.path.exists(f"{H}/{f}"): out[f.split("/")[0]] = open(f"{H}/{f}").read().strip().splitlines()
json.dump(out, open(f"{H}/analysis.json", "w"), indent=1)
L = ["# Run 26 tables (simulated: Icarus Verilog 12, RTL engine + Run-12 AXI BFM, nominal, seed 7; real Qwen3-0.6B data)", "",
     "## T1 ORD 1 (largest unit first) vs ORD 0 (plan order), by matrix group", "",
     "| group | runs | cycles change mean | best | worst | imbalance ORD 0 → 1 (% slice-cycles) | fixed tail | port util ORD 0 → 1 |", "|---|---|---|---|---|---|---|---|"]
for g, v in out["by_group"].items():
    L.append(f"| {g} | {v['n']} | {100*v['d_mean']:+.2f} % | {100*v['d_min']:+.2f} % | {100*v['d_max']:+.2f} % | {100*v['imb0']:.2f} → {100*v['imb1']:.2f} | {100*v['tail0']:.2f} | {v['util0']:.3f} → {v['util1']:.3f} |")
o = out["overall"]
L.append(f"| all | {len(allv)} | {100*o['d_mean']:+.2f} % | {100*o['d_max_gain']:+.2f} % | {100*o['d_worst']:+.2f} % | {100*o['imb0']:.2f} → {100*o['imb1']:.2f} | | {o['util0']:.3f} → {o['util1']:.3f} |")
L += ["", "## T2 Per run", "", "| run | units × tiles | cycles ORD 0 | ORD 1 | change | imbalance 0 → 1 |", "|---|---|---|---|---|---|"]
tm = json.load(open(f"{H}/tailmodel.json")) if os.path.exists(f"{H}/tailmodel.json") else {"cases": {}}
for c, v in out["cases"].items():
    m = tm["cases"].get(c, {})
    L.append(f"| {c} | {m.get('nu','?')} × {m.get('nt','?')} | {v['cyc0']} | {v['cyc1']} | {100*v['d']:+.2f} % | {100*v['imb0']:.2f} → {100*v['imb1']:.2f} % |")
L += ["", "## T3 Per-token estimate (28 layers, mean of layers 0/13/27 per group, 250 MHz; engine only)", "",
      "| format | layers ms ORD 0 | ORD 1 | saved ms | saved % |", "|---|---|---|---|---|"]
for f, v in [(k, tok[k]) for k in ("N3.0", "N3.5", "S2.5")]:
    L.append(f"| {f} | {v['layers_ms0']:.3f} | {v['layers_ms1']:.3f} | {v['saved_ms']:.3f} | {100*v['saved_pct_layers']:.2f} % |")
ti = out["token_est"]["thesis_point_indicative"]
L.append(f"\nIndicative only: thesis point 62.2 tok/s (Run 17, ctx 512) with {tok['N3.0']['saved_ms']:.3f} ms less → {ti['tok_s_after']:.1f} tok/s.")
if "model" in out:
    mm = out["model"]
    L += ["", "## T4 Unit-level model (policies; fitted r, L to ORD 0; checked on ORD 1)", "",
          f"fit r = {mm['fit']['r']}, L = {mm['fit']['L']} cycles; P0 vs RTL ORD 0 MAE {100*mm['fit_err_P0_vs_rtl0']['mae']:.2f} % (max {100*mm['fit_err_P0_vs_rtl0']['max']:.2f} %); "
          f"P1 vs RTL ORD 1 (not fitted) MAE {100*mm['check_P1_vs_rtl1']['mae']:.2f} % (max {100*mm['check_P1_vs_rtl1']['max']:.2f} %)", "",
          "| group | P1 largest-first after plan (= ORD 1) | P2 oracle largest-first | P3 P1 + Stream-K tail split | perfect balance |", "|---|---|---|---|---|"]
    for g, v in mm["by_group"].items():
        L.append(f"| {G.get(g, g)} | {100*v['P1']:+.2f} % | {100*v['P2']:+.2f} % | {100*v['P3']:+.2f} % | {100*v['IDEAL']:+.2f} % |")
for k in ("synth", "formal"):
    if k in out: L += ["", f"## {k}", "", "```"] + out[k] + ["```"]
if out["faults"]: L += ["", "## Planted faults (ORD 1)", ""] + [f"- fault {a}: {b}/{c} runs FAIL → {d}" for a, b, c, d in out["faults"]]
open(f"{H}/tables.md", "w").write("\n".join(L) + "\n"); print("\n".join(L[:12]))
