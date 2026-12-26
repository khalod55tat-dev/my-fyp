"""Run 40: tables from a4_packets.json, ynarrow.json, colsplit.json, ydiag.json -> analysis.json, tables.md
usage (repo root): python3 sim/2026-12-26_run40_nm3_a4/analyse.py"""
import os, json
HERE = os.path.dirname(os.path.abspath(__file__))
P = json.load(open(f"{HERE}/a4_packets.json")); Y = json.load(open(f"{HERE}/ynarrow.json"))
C = json.load(open(f"{HERE}/colsplit.json")); G = json.load(open(f"{HERE}/ydiag.json"))
rows = P["rows"]; V = P["vars"]
def pick(**kw): return [r for r in rows if all(r.get(k) == v for k, v in kw.items())]
A = {"main": {}, "sweep": {}, "opt": {}, "host": {}}
md = ["# Run 40 tables (NM3, architecture draft A4)", ""]
for ctx in (512, 4096):
    md += [f"## tok/s, N3.0 + S2.0/K512 head, ctx {ctx}, link 16.2 GB/s RTT 100 ns, serial [sim]", "",
           "| model | HOST | N | " + " | ".join(V) + " | no link | link MB/token " + "/".join(V) + " | round trips/token |",
           "|---|---|---|" + "---|" * len(V) + "---|---|---|"]
    for m in ("Qwen3-0.6B", "Qwen3-4B", "Qwen3-8B"):
        host = pick(kind="host", model=m, point="N3.0", ctx=ctx)[0]["tok_s"]; A["host"][f"{m}|{ctx}"] = host
        for N in (1, 2, 4, 8):
            rr = {v: pick(kind="main", model=m, point="N3.0", ctx=ctx, N=N, var=v, mode="serial")[0] for v in V}
            A["main"][f"{m}|{ctx}|{N}"] = {v: dict(tok_s=r["tok_s"], MB=r["link_MB"], rtts=r["rtts"], link_ms=r["link_ms"],
                                                    nolink=r["nolink_tok_s"]) for v, r in rr.items()}
            md.append(f"| {m} | {host:.1f} | {N} | " + " | ".join(f"{rr[v]['tok_s']:.1f}" for v in V) +
                      f" | {rr['P0']['nolink_tok_s']:.1f} | " + " / ".join(f"{rr[v]['link_MB']:.2f}" for v in V) +
                      " | " + " / ".join(str(rr[v]['rtts']) for v in V) + " |")
    md.append("")
md += ["## Link sweep, N = 8, N3.0, ctx 512, serial: tok/s P0 / P1 / P2 / P3 / P4 [sim]", "",
       "| model | rate GB/s | RTT 100 ns | RTT 500 ns | RTT 1 000 ns |", "|---|---|---|---|---|"]
for m in ("Qwen3-0.6B", "Qwen3-8B"):
    for rate in P["rates"]:
        cells = []
        for rtt in P["rtts"]:
            t = {v: pick(kind="sweep", model=m, N=8, var=v, rate=rate, rtt=rtt)[0]["tok_s"] for v in V}
            A["sweep"][f"{m}|{rate}|{rtt}"] = t; cells.append(" / ".join(f"{t[v]:.0f}" for v in V))
        md.append(f"| {m} | {rate} | " + " | ".join(cells) + " |")
md += ["", "## Options at N = 8, Qwen3-0.6B / Qwen3-8B, 16.2 GB/s: tok/s (link MB) [sim]", "",
       "| variant | bcast, plan in unit | bcast, plan from host | unicast, plan in unit | unicast, plan from host |", "|---|---|---|---|---|"]
for m in ("Qwen3-0.6B", "Qwen3-8B"):
    for v in V:
        c = []
        for bc in (True, False):
            for ph in (False, True):
                r = pick(kind="opt", model=m, N=8, var=v, bcast=bc, plan_host=ph)[0]; A["opt"][f"{m}|{v}|{bc}|{ph}"] = dict(tok_s=r["tok_s"], MB=r["link_MB"])
                c.append(f"{r['tok_s']:.1f} ({r['link_MB']:.2f})")
        md.append(f"| {m} {v} | " + " | ".join(c) + " |")
md += ["", "## E1: link formats on real Qwen3-0.6B (FP weights, INT8 x), positions 4..127 [meas]", "",
       "| variant | KL vs FP wiki | KL vs FP code | top-1 vs FP wiki / code | KL vs A8 wiki | KL vs A8 code | top-1 vs A8 wiki / code |", "|---|---|---|---|---|---|---|"]
for v in Y["variants"]:
    s = Y["summary"][v]; w, c = s["wiki"], s["code"]
    md.append(f"| {v} | {w['kl']:.4f} | {c['kl']:.4f} | {100*w['top1']:.1f} / {100*c['top1']:.1f} % | {w['kl_a8']:.4f} | {c['kl_a8']:.4f} | {100*w['top1_a8']:.1f} / {100*c['top1_a8']:.1f} % |")
md += ["", "## E1c: sensitivity check (2 wiki + 1 code window) [meas]", "", "| variant | mean KL (vs FP for FP-*, vs A8 for A8-*) | pos 4-15 | 16-63 | 64-127 |", "|---|---|---|---|---|"]
for k, v in G["mean"].items():
    b = G["by_position"][k]; md.append(f"| {k} | {v:.5f} | {b['4-15']:.5f} | {b['16-63']:.5f} | {b['64-127']:.5f} |")
md += ["", "## E1b: o / down split by input columns over 8 units (N3.0 weights) [meas]", "",
       "| variant | KL vs FP wiki | KL vs FP code | top-1 vs FP wiki / code | KL vs N3.0 wiki / code |", "|---|---|---|---|---|"]
for v in C["variants"]:
    s = C["summary"][v]; w, c = s["wiki"], s["code"]
    md.append(f"| {v} | {w['kl']:.4f} | {c['kl']:.4f} | {100*w['top1']:.1f} / {100*c['top1']:.1f} % | {w['kl_n3']:.4f} / {c['kl_n3']:.4f} |")
A["ynarrow"] = Y["summary"]; A["colsplit"] = C["summary"]; A["ydiag"] = G
json.dump(A, open(f"{HERE}/analysis.json", "w"), indent=1)
open(f"{HERE}/tables.md", "w").write("\n".join(md) + "\n"); print("\n".join(md))
