"""Run 7 tables (markdown) from results_run7.json -> tables.md. All numbers measured (real Qwen3-0.6B weights, simulated datapath)."""
import json
R = json.load(open("results_run7.json")); P = json.load(open("gptq_stats.json")); out = []
f = lambda v: f"{v:.3f}"
def row(k, name):
    v = R[k]; return (f"| {name} | {v['b']:.2f} | {v.get('store', 0):.2f} | {f(v['kl_h0'])} | {f(v['kl_h1'])} | {f(v['kl_code'])} | "
                      f"{v['top1_wiki']*100:.1f} % | {v['ppl_wiki']:.1f} | {v['ppl_code']:.2f} |")
H = "| Config | fetched b/w | stored b/w | KL H0 (fit) | KL H1 (held-out) | KL code | top-1 wiki | PPL wiki | PPL code |\n|---|---|---|---|---|---|---|---|---|"
fp = R["FP"]; out.append(f"FP reference: PPL wiki {fp['ppl_wiki']:.2f} (H0 {fp['ppl_h0']:.2f}, H1 {fp['ppl_h1']:.2f}), code {fp['ppl_code']:.2f}\n")
out.append("### Uniform, per-type and per-layer (RTN)\n" + H)
for k, n in (("U|I4", "dense INT4"), ("U|S2.5", "uniform {4,skip} 2.5"), ("T|B2.5|cap8.0", "per-type plan 2.5 (Run 6 plan)"),
             ("L|layer|B2.5|cap8.0", "**per-layer plan 2.5**"), ("U|S3.0", "uniform {4,skip} 3.0"), ("U|N3.0", "uniform nested N3.0"),
             ("L|layer|B3.0|cap8.0", "per-layer plan 3.0 (no floor)"), ("F1|famcorr|B3.0", "per-layer 3.0, family-corrected model (F1)"),
             ("F2|floor|B3.0", "per-layer 3.0 + low-bit floor (F2) = N3.0"), ("T|B3.0|cap5.0", "per-type plan 3.0, cap 5 (Run 6 plan)"),
             ("L|layer|B3.0|cap5.0", "per-layer plan 3.0, cap 5"), ("U|S3.5", "uniform {4,skip} 3.5"), ("U|N3.5", "uniform nested N3.5"),
             ("L|layer|B3.5|cap8.0", "per-layer plan 3.5 (no floor)"), ("F2|floor|B3.5", "**per-layer 3.5 + low-bit floor (F2)**"), ("U|N4.0", "uniform nested N4.0")):
    out.append(row(k, n))
out.append("\n### GPTQ-rounded t (calibration: 2048 WikiText-2 tokens)\n" + H)
for k, n in (("U|I4", "dense INT4, RTN"), ("G|I4", "dense INT4, GPTQ"), ("U|S3.0", "{4,skip} 3.0, RTN"), ("G|S3.0", "{4,skip} 3.0, GPTQ"),
             ("U|N3.0", "nested N3.0, RTN"), ("G|N3.0", "nested N3.0, GPTQ t + residual r"), ("G|L|layer|B3.0|cap8.0", "per-layer 3.0 plan, GPTQ")):
    out.append(row(k, n))
out.append("\n### GPTQ: share of weights whose t differs from RTN, and residual clip rate (r outside [-8, 7])\n| group | t changed | r clipped |\n|---|---|---|")
for g in ("qkv", "o", "gu", "down"):
    out.append(f"| {g} | {sum(P[f'{l}.{g}']['t_changed'] for l in range(28))/28*100:.1f} % | {sum(P[f'{l}.{g}']['r_clip'] for l in range(28))/28*100:.1f} % |")
out.append("\n### Additive KL model: predicted vs measured (H0)\n| Config | predicted | measured | ratio |\n|---|---|---|---|")
for k, v in R.items():
    if "pred" in v and not k.startswith("G|"): out.append(f"| {k} | {v['pred']:.3f} | {v['kl_h0']:.3f} | {v['kl_h0']/v['pred']:.2f} |")
d = lambda a, b, s: (R[a][f"kl_{s}"] / R[b][f"kl_{s}"] - 1) * 100
out.append("\n### Key deltas (KL, %)\n| comparison | H1 | code |\n|---|---|---|")
for a, b, n in (("L|layer|B2.5|cap8.0", "U|S2.5", "per-layer 2.5 vs uniform S2.5"), ("L|layer|B2.5|cap8.0", "T|B2.5|cap8.0", "per-layer 2.5 vs per-type 2.5"),
                ("L|layer|B3.0|cap8.0", "U|N3.0", "per-layer 3.0 (no floor) vs N3.0"), ("F1|famcorr|B3.0", "U|N3.0", "F1 3.0 vs N3.0"),
                ("L|layer|B3.5|cap8.0", "U|N3.5", "per-layer 3.5 (no floor) vs N3.5"), ("F2|floor|B3.5", "U|N3.5", "F2 3.5 vs N3.5"),
                ("L|layer|B3.0|cap5.0", "T|B3.0|cap5.0", "per-layer cap 5 vs per-type cap 5"), ("L|layer|B3.0|cap5.0", "U|S3.0", "per-layer cap 5 vs S3.0"),
                ("G|I4", "U|I4", "GPTQ vs RTN, dense INT4"), ("G|N3.0", "U|N3.0", "GPTQ vs RTN, nested N3.0"), ("U|N3.0", "G|I4", "RTN N3.0 vs GPTQ INT4")):
    out.append(f"| {n} | {d(a, b, 'h1'):+.1f} | {d(a, b, 'code'):+.1f} |")
open("tables.md", "w").write("\n".join(out) + "\n"); print("\n".join(out))
