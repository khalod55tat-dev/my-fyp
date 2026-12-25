"""Run 39: tables and headline numbers from nm2_engine.json, nm2_token.json, ram_check.json -> analysis.json, tables.md
usage (repo root): python3 sim/2026-12-25_run39_nm2_ranks/analyse.py"""
import os, json
HERE = os.path.dirname(os.path.abspath(__file__))
E = json.load(open(f"{HERE}/nm2_engine.json")); T = json.load(open(f"{HERE}/nm2_token.json")); RC = json.load(open(f"{HERE}/ram_check.json"))
R = T["rows"]
def f(**k): return [r for r in R if all(r.get(a) == b for a, b in k.items())]
def one(**k):
    x = f(**k); assert len(x) == 1, (k, len(x)); return x[0]
A = {}; md = ["# Run 39 tables (NM2, one BitSieve unit per rank / DIMM)", ""]
# 1. tok/s vs N
md += ["## 1. Tokens per second, ctx 512, shared DDR4-channel link (16.2 GB/s, RTT 100 ns, x broadcast, y 64-b, serial) [sim]", "",
       "| model | point | HOST (1 engine on the channel) | NM N=1 | N=2 | N=4 | N=8 | N=8 / HOST | N=8 no link |", "|---|---|---|---|---|---|---|---|---|"]
for m in E["models"]:
    for p in E["points"]:
        h = one(model=m, point=p, dram="run9", ctx=512, place="HOST")["tok_s"]
        nm = [one(model=m, point=p, dram="run9", ctx=512, place="NM-serial", N=N, policy="row")["tok_s"] for N in E["Ns"]]
        nl = one(model=m, point=p, dram="run9", ctx=512, place="NM-nolink", N=8, policy="row")["tok_s"]
        A[f"tok|{m}|{p}"] = dict(host=h, nm=nm, nolink8=nl)
        md.append(f"| {m} | {p} | {h:.1f} | " + " | ".join(f"{x:.1f}" for x in nm) + f" | {nm[-1] / h:.2f}x | {nl:.1f} |")
md += ["", "BitSieve (N3.0) over dense INT4 (D4) at equal N [sim]:", "", "| model | N=1 | N=2 | N=4 | N=8 |", "|---|---|---|---|---|"]
for m in E["models"]:
    rat = [A[f"tok|{m}|N3.0"]["nm"][i] / A[f"tok|{m}|D4"]["nm"][i] for i in range(4)]
    A[f"gain|{m}"] = rat; md.append(f"| {m} | " + " | ".join(f"{x:.2f}x" for x in rat) + " |")
# 2. policies + dram rules
md += ["", "## 2. Row policy and DRAM rule, N3.0, ctx 512 (tok/s; idle share of unit-time in the matrices) [sim]", "",
       "| model | N | row, Run-9 rule | row, flat (Ramulator) | tile, Run-9 rule | tile idle share |", "|---|---|---|---|---|---|"]
for m in E["models"]:
    for N in (2, 4, 8):
        a = one(model=m, point="N3.0", dram="run9", ctx=512, place="NM-serial", N=N, policy="row")
        b = one(model=m, point="N3.0", dram="flat", ctx=512, place="NM-serial", N=N, policy="row")
        c = one(model=m, point="N3.0", dram="run9", ctx=512, place="NM-serial", N=N, policy="tile")
        A[f"pol|{m}|{N}"] = dict(row=a["tok_s"], flat=b["tok_s"], tile=c["tok_s"], tile_imb=c["imb"])
        md.append(f"| {m} | {N} | {a['tok_s']:.1f} | {b['tok_s']:.1f} | {c['tok_s']:.1f} | {100 * c['imb']:.0f} % |")
# 3. breakdown
md += ["", "## 3. Token breakdown, N3.0 row, ctx 512, serial link (ms) [sim]", "",
       "| model | N | matrices | attention | head (p1 + p2) | host VU | link | total |", "|---|---|---|---|---|---|---|---|"]
for m in E["models"]:
    for N in E["Ns"]:
        r = one(model=m, point="N3.0", dram="run9", ctx=512, place="NM-serial", N=N, policy="row"); b = r["br"]
        A[f"br|{m}|{N}"] = b
        md.append(f"| {m} | {N} | {b['engine']:.2f} | {b['attention']:.2f} | {b['head']:.2f} | {b['vu_elem'] + b['fw']:.2f} | {b['link']:.2f} | {r['ms']:.2f} |")
# 4. ctx 4096
md += ["", "## 4. ctx 4096, N3.0 row (tok/s) [sim]", "", "| model | HOST | N=1 | N=2 | N=4 | N=8 |", "|---|---|---|---|---|---|"]
for m in E["models"]:
    h = one(model=m, point="N3.0", dram="run9", ctx=4096, place="HOST")["tok_s"]
    nm = [one(model=m, point="N3.0", dram="run9", ctx=4096, place="NM-serial", N=N, policy="row")["tok_s"] for N in E["Ns"]]
    A[f"ctx4096|{m}"] = dict(host=h, nm=nm); md.append(f"| {m} | {h:.1f} | " + " | ".join(f"{x:.1f}" for x in nm) + " |")
# 5. link sweep
md += ["", "## 5. Shared host link, Qwen3-0.6B / Qwen3-8B, N=8, N3.0 row, ctx 512 (tok/s) [sim]", "",
       "| model | link GB/s | RTT 100 ns | RTT 1 us | y as fp16 (RTT 100) | x unicast (RTT 100) | overlap (RTT 100) |", "|---|---|---|---|---|---|---|"]
for m in ("Qwen3-0.6B", "Qwen3-8B"):
    for rate in T["rates"]:
        g = lambda **k: one(model=m, place="sweep", N=8, rate=rate, **k)["tok_s"]
        row = [g(rtt=100, bcast=True, ybytes=8, mode="serial"), g(rtt=1000, bcast=True, ybytes=8, mode="serial"),
               g(rtt=100, bcast=True, ybytes=2, mode="serial"), g(rtt=100, bcast=False, ybytes=8, mode="serial"),
               g(rtt=100, bcast=True, ybytes=8, mode="overlap")]
        A[f"sweep|{m}|{rate}"] = row; md.append(f"| {m} | {rate} | " + " | ".join(f"{x:.1f}" for x in row) + " |")
# link bytes
for m in E["models"]:
    A[f"linkMB|{m}"] = {N: one(model=m, point="N3.0", dram="run9", ctx=512, place="NM-serial", N=N, policy="row")["link_MB"] for N in E["Ns"]}
md += ["", "Link bytes per token (N3.0, x broadcast, y 64-b): " + "; ".join(
    f"{m} " + " / ".join(f"{v:.1f}" for v in A[f'linkMB|{m}'].values()) + " MB (N 1/2/4/8)" for m in E["models"])]
# 6. p2split
md += ["", "## 6. Head pass 2: local top-K per unit vs merged top-K split (est., + 2 RTT), N3.0 row (tok/s)", "", "| model | N | local K per unit | split K/N |", "|---|---|---|---|"]
for m in ("Qwen3-0.6B", "Qwen3-8B"):
    for N in E["Ns"]:
        a = one(model=m, N=N, place="p2split=False")["tok_s"]; b = one(model=m, N=N, place="p2split=True")["tok_s"]
        A[f"p2|{m}|{N}"] = [a, b]; md.append(f"| {m} | {N} | {a:.1f} | {b:.1f} |")
# 7. plan broadcast vs x
md += ["", "## 7. Plan made at the host vs in every unit (Qwen3-0.6B N3.0, N=1 plans, per token) [meas, golden plans]", ""]
r = E["results"]["Qwen3-0.6B|N3.0|1|row|run9"]; xb = pb = 0
sh = {"qkv": 1024, "o": 2048, "gu": 1024, "down": 3072}
for l in r["layers"]:
    for g, v in l.items(): xb += sh[g] + 4; pb += 4 * v["plan_entries"]
A["plan_vs_x"] = dict(x_bytes=xb, plan_bytes=pb)
md += [f"x (INT8 + s_x) {xb / 1e3:.1f} KB vs Plan RAM words {pb / 1e3:.1f} KB per token ({pb / xb:.2f}x): sending the plan instead of x "
       "does not remove x (the lanes need it), so the plan is made in every unit (replicated front-end + planner, ≈ 4.4 k LUT [est, Run 19]) "
       "unless a unit has no room for it."]
# 8. Ramulator
md += ["", "## 8. Ramulator 2.1 check of one unit's read stream (layers 0 / 13 / 27, token 0, one tile each) [sim]", "",
       "| point | h (rows per tile) | bytes | contiguous runs | B per run | Ramulator eff. (of 19.2 GB/s) | Run-9 rule eff. | row hits |", "|---|---|---|---|---|---|---|---|"]
for k, v in RC.items():
    p, h = k.split("|"); hits = v["row_hits"] / max(1, v["row_hits"] + v["row_misses"] + v["row_conflicts"])
    md.append(f"| {p} | {h} | {v['bytes'] / 1e6:.2f} MB | {v['runs']} | {v['bytes_per_run']:.0f} | {100 * v['ram_eff']:.1f} % | {100 * v['model_eff']:.1f} % | {100 * hits:.1f} % |")
A["ram"] = RC
open(f"{HERE}/tables.md", "w").write("\n".join(md) + "\n"); json.dump(A, open(f"{HERE}/analysis.json", "w"), indent=1)
print("\n".join(md))
