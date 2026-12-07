"""Run 10 tables -> tables.md (from results.json + cycle_results.json)."""
import os, json
HERE = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(f"{HERE}/results.json"))["results"]; C = json.load(open(f"{HERE}/cycle_results.json"))
hm, hp = C["head"]["nominal"], C["head"]["pessimistic"]; p2 = {int(k): v for k, v in C["p2_est_ms"]["nominal"].items()}
def t(v, H=hm):
    if v.startswith("2P:"):
        s, K = v[3:].split("+"); return H[s]["ms"] + p2[int(K)], H[s]["MB"] + int(K) * 1034 / 1e6
    return H[v]["ms"], H[v]["MB"]
L = ["# Run 10 tables (LM head, Qwen3-0.6B)", "",
     "KL = mean KL(P_FP-model ‖ P_variant) in nats [meas]; top-1 = agreement with the FP-model argmax; head ms = KV260 cycle model, nominal DRAM [sim] (pass 2 of two-pass heads [est]).", ""]
L += ["## T1. Head-only (FP layers): every head variant", "",
      "| Head | MB/token | ms nom (pess) | KL wiki | top-1 wiki | PPL wiki | KL code | top-1 code | recall wiki / code |", "|---|---|---|---|---|---|---|---|---|"]
names = [k.split("|")[1] for k in R if k.startswith("FP|") and k.endswith("|wiki")]
for n in names:
    w, c = R[f"FP|{n}|wiki"], R[f"FP|{n}|code"]
    if n in ("FP", "A8"): ms, mb, pm = "–", "–", ""
    else:
        a, b = t(n); ms, mb = f"{a:.2f}", f"{b:.1f}"; pm = f" ({t(n, hp)[0]:.2f})"
    rec = f"{100*w['recall']:.1f} / {100*c['recall']:.1f}" if "recall" in w else ""
    L.append(f"| {n} | {mb} | {ms}{pm} | {w['kl']:.4f} | {w['top1']:.3f} | {w['ppl']:.2f} | {c['kl']:.4f} | {c['top1']:.3f} | {rec} |")
L += ["", "## T2. End to end: layers × head (KL to the FP model) and tok/s", "",
      "| Layers | Head | KL wiki | KL code | PPL wiki | top-1 wiki | tok/s nom [sim] |", "|---|---|---|---|---|---|---|"]
for cfg in ("D4", "N3.0"):
    for n in [k.split("|")[1] for k in R if k.startswith(f"{cfg}|") and k.endswith("|wiki")]:
        w, c = R[f"{cfg}|{n}|wiki"], R[f"{cfg}|{n}|code"]
        ts = C["tok_s_nominal"].get(f"{cfg}|{n}")
        L.append(f"| {cfg} | {n} | {w['kl']:.4f} | {c['kl']:.4f} | {w['ppl']:.2f} | {w['top1']:.3f} | {'' if ts is None else f'{ts:.1f}'} |")
open(f"{HERE}/tables.md", "w").write("\n".join(L) + "\n"); print("tables ok", len(L))
