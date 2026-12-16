"""Run 27: summary of the RTL top-K tracker regression (sv_results.txt) -> cycles.csv, analysis.json, tables.md.
Labels: cycles / counters = simulated (Icarus 12, rtl/bs_topk.sv); per-token us = estimate (250 MHz, Run-17/18 token
times); golden counters = behavioural golden model (topk_tracker, rows in index order, FIFO 8, 8-cycle inserts).
Also: inserts per tile in the RTL reduce order for the real cases (exact replay of the heap rule in Python)."""
import os, re, json, glob, heapq, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{H}/../.."); W = f"{ROOT}/work/run27"
rows = {}
for ln in open(f"{H}/sv_results.txt"):
    m = re.match(r"(PASS|FAIL) (\S+) (.*)", ln.strip())
    if not m: continue
    d = dict(re.findall(r"(\w+)=(-?\d+)", m.group(3))); d = {k: int(v) for k, v in d.items()}; d["ok"] = m.group(1)
    if "TIMEOUT" in ln: d = dict(ok="FAIL", timeout=1)
    rows[m.group(2)] = d                                   # last line per tag wins
keys = ["K", "rows", "tiles", "period", "gap", "ordy", "fault", "cand", "ins", "stall", "cyc", "last_in", "fill_end", "heap_end", "done", "exposed", "errs"]
with open(f"{H}/cycles.csv", "w") as f:
    f.write("tag,ok," + ",".join(keys) + "\n")
    for t, d in rows.items(): f.write(f"{t},{d['ok']}," + ",".join(str(d.get(k, "")) for k in keys) + "\n")
func = {t: d for t, d in rows.items() if not t.startswith("F")}
faults = {t: d for t, d in rows.items() if t.startswith("F")}
A = dict(n_func=len(func), n_pass=sum(d["ok"] == "PASS" for d in func.values()),
         faults={f"F{i}": {t.split("_", 1)[1]: faults[t]["ok"] for t in faults if t.startswith(f"F{i}_")} for i in range(1, 8)})
A["faults_detected"] = sum(any(v == "FAIL" for v in A["faults"][f].values()) for f in A["faults"])
# insert cost from the ascending cases (every row after the fill is an insert)
for t in ("syn_asc128", "syn_asc512"):
    d = rows[t]; A[f"cyc_per_insert_{t}"] = round((d["last_in"] - d["heap_end"]) / d["ins"], 2)
# real cases
real = {}
for t, d in func.items():
    if not t.startswith("real_"): continue
    base = t[:-3] if t.endswith("_bb") else t
    cj = json.load(open(f"{W}/{base}/case.json")); g = cj["golden_tracker_fifo8_cins8"]
    nom = (d["tiles"] - 1) * d["period"] + 256 if d["period"] else None
    real[t] = dict(K=d["K"], period=d["period"], cand=d["cand"], ins=d["ins"], stall=d["stall"], fill=d["fill_end"],
                   heapify=d["heap_end"] - d["fill_end"], tail_delay=(d["last_in"] - nom) if nom else None, sort=d["exposed"],
                   g_ins=g["inserts"], g_cand=g["candidates"], g_stall=g["stall_cycles"], ok=d["ok"])
A["real"] = real
def agg(sel):
    v = [real[t] for t in real if sel(t)]
    return {k: [min(x[k] for x in v), round(float(np.mean([x[k] for x in v])), 1), max(x[k] for x in v)] for k in
            ("ins", "g_ins", "stall", "g_stall", "fill", "heapify", "sort", "tail_delay") if all(x[k] is not None for x in v)} | {"n": len(v)}
A["real_groups"] = {"S2.0 K=512 (normal)": agg(lambda t: t.endswith("S2_K512")), "S2.0 Gumbel K=128": agg(lambda t: t.endswith("S2G_K128")),
                    "N3.0 K=128": agg(lambda t: t.endswith("N3_K128")), "S2.0 K=512 back-to-back": agg(lambda t: t.endswith("_bb"))}
# per-token estimate: exposed sort at 250 MHz vs the Run-17/18 token times (62.2 / 62.3 tok/s at ctx 512)
for k, tps in (("S2.0 K=512 (normal)", 62.2), ("S2.0 Gumbel K=128", 62.3)):
    s = A["real_groups"][k]["sort"][1]; A["real_groups"][k]["sort_us"] = round(s / 250, 2); A["real_groups"][k]["sort_pct_token"] = round(100 * s / 250e6 * tps, 3)
# inserts per tile in reduce order (exact replay of the RTL rule: fill K rows, then a row enters iff it beats the minimum)
def per_tile(y, K):
    n = len(y); nt = (n + 1023) // 1024; ins = np.zeros(nt, int); heap = []
    for tau in range(nt):
        for a in range(256):
            for k in range(4):
                r = 1024 * tau + 64 * (a >> 4) + (a & 15) + 16 * k
                if r >= n: continue
                v = ((int(y[r]) + (1 << 35)) << 18) | (~r & 0x3FFFF)
                if len(heap) < K: heapq.heappush(heap, v)
                elif v > heap[0]: heapq.heapreplace(heap, v); ins[tau] += 1
    return ins
PT = {}
for t in sorted(real):
    if t.endswith("_bb") or not t.startswith("real_en_p37"): continue
    y = np.array([int(l, 16) for l in open(f"{W}/{t}/y.hex")], np.int64); y = np.where(y >= 1 << 47, y - (1 << 48), y)
    PT[t] = per_tile(y, real[t]["K"]).tolist()
    assert sum(PT[t]) == real[t]["ins"], (t, sum(PT[t]), real[t]["ins"])
A["per_tile_inserts"] = PT
json.dump(A, open(f"{H}/analysis.json", "w"), indent=1)
L = ["| case group | n | inserts RTL (min/mean/max) | golden | reduce stall cycles RTL | golden | fill | heapify | sort (exposed) | delay of the last tile |", "|---|---|---|---|---|---|---|---|---|---|"]
for k, v in A["real_groups"].items():
    f = lambda x: "/".join(str(i) for i in x)
    L.append(f"| {k} | {v['n']} | {f(v['ins'])} | {f(v['g_ins'])} | {f(v['stall'])} | {f(v['g_stall'])} | {v['fill'][1]} | {v['heapify'][1]} | {v['sort'][1]} | {f(v['tail_delay']) if 'tail_delay' in v else '—'} |")
L += ["", "| fault | " + " | ".join(sorted(next(iter(A['faults'].values())))) + " |", "|---|---|---|---|---|"]
for fz, v in A["faults"].items(): L.append(f"| {fz} | " + " | ".join(v[c] for c in sorted(v)) + " |")
L += ["", "| synthetic / earlier vectors | K | rows | inserts | stall | fill end | heapify end | sort | result |", "|---|---|---|---|---|---|---|---|---|"]
for t, d in func.items():
    if t.startswith("real_") or "_s" in t[-3:]: continue
    L.append(f"| {t} | {d['K']} | {d['rows']} | {d['ins']} | {d['stall']} | {d['fill_end']} | {d['heap_end']} | {d['exposed']} | {d['ok']} |")
open(f"{H}/tables.md", "w").write("\n".join(L) + "\n")
print(json.dumps({k: A[k] for k in ("n_func", "n_pass", "faults_detected", "cyc_per_insert_syn_asc128", "cyc_per_insert_syn_asc512")}), "\n", "\n".join(L))
