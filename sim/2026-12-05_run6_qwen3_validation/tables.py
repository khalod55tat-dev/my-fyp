"""Run 6: markdown tables from results_run6.json (pasted into the report)."""
import json; R = json.load(open("results_run6.json"))
f = lambda v: f"{v:.3f}" if v < 10 else f"{v:.1f}"
print("| Config | fetched b/w | stored b/w | KL wiki | KL H0 | KL H1 | KL code | top-1 wiki | PPL wiki | PPL code |\n|---|---|---|---|---|---|---|---|---|---|")
print(f"| FP (BF16 weights, FP activations) | 16 | 16 | 0 | 0 | 0 | 0 | 100 % | {R['FP']['ppl_wiki']:.2f} | {R['FP']['ppl_code']:.2f} |")
for k in ["U|A8", "U|I4", "U|S2.0", "U|S2.5", "U|S3.0", "U|S3.5", "U|N3.0", "U|N3.5", "U|N4.0", "U|T42_3.0", "U|TOPK2.0", "U|WINA2.0"]:
    v = R[k]; b = v["b"] if v["b"] < 16 else 16
    print(f"| {k[2:]} | {b:g} | {v['store']} | {f(v['kl_wiki'])} | {f(v['kl_h0'])} | {f(v['kl_h1'])} | {f(v['kl_code'])} | {100*v['top1_wiki']:.1f} % | {v['ppl_wiki']:.2f} | {v['ppl_code']:.2f} |")
print("\n| Group (all 28 layers) | S2.0 | S3.0 | N3.0 | I4 | N4.0 |\n|---|---|---|---|---|---|")
for g, n in (("qkv", "qkv"), ("o", "o"), ("gu", "gate;up"), ("down", "down")):
    print(f"| {n} | " + " | ".join(f(R[f'A|{g}|{o}']['kl_wiki']) for o in ("S2.0", "S3.0", "N3.0", "I4", "N4.0")) + " |")
J = {k: v for k, v in R.items() if k.startswith("J|")}
if J:
    print("\n| Budget | Plan (qkv, o, gate;up, down) | fetched | stored | predicted KL (H0) | KL H0 | KL H1 (held-out) | KL code (shift) |\n|---|---|---|---|---|---|---|---|")
    for k, v in J.items():
        p = k.split("|"); a = v["assign"]
        print(f"| B ≤ {p[3][1:]}, cap {p[4][3:]} | {a['qkv']}, {a['o']}, {a['gu']}, {a['down']} | {v['b']:.2f} | {v['store']:.2f} | {v['pred']:.3f} | {v['kl_h0']:.3f} | {v['kl_h1']:.3f} | {v['kl_code']:.3f} |")
