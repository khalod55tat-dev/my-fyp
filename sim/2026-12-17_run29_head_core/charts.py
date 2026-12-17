"""Run 29 charts: R29_2 (real LM-head pass 1 through bs_core: cycle timeline + pass-1 time vs the Run-17 model),
R29_3 (verification matrix: synthetic runs, rejected descriptors, planted faults). Reads analysis.json."""
import os, json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{HERE}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#9a9a9a"
real = A["real"]

fig, ax = plt.subplots(1, 2, figsize=(13, 4.4), gridspec_kw=dict(width_ratios=[1.75, 1]))
lab = {"real_en_p37_S2_K512": "en, S2.0, K 512", "real_en_p37_S2G_K128": "en, S2.0 + Gumbel, K 128",
       "real_code_p35_S2_K512": "code, S2.0, K 512", "real_en_p37_N3_K128": "en, N3.0, K 128"}
for i, r in enumerate(real):
    segs = [(0, r["first_plan"], GREY, None), (r["first_plan"], r["last_y"], TEAL, None),
            (r["last_y"], r["last_key"], MAROON, None), (r["last_key"], r["done"], ORANGE, "////")]
    for a, b, c, h in segs: ax[0].barh(i, (b - a) / 1e3, left=a / 1e3, color=c, hatch=h, edgecolor="black", lw=0.6)
    ax[0].text(r["done"] / 1e3 + 8, i, f"{r['pass1_ms']:.2f} ms · out {r['output_cycles']:,} cyc · ins {r['tk_ins']:,}", va="center", fontsize=9.5)
ax[0].set_yticks(range(len(real))); ax[0].set_yticklabels([lab.get(r["case"], r["case"]) for r in real])
ax[0].set_xlabel("cycles from bs.run (k, 250 MHz) [sim]"); ax[0].invert_yaxis()
ax[0].set_xlim(0, max(r["done"] for r in real) / 1e3 * 1.45)
from matplotlib.patches import Patch
ax[0].legend(handles=[Patch(color=GREY, label="descriptor + front-end"), Patch(color=TEAL, label="replay + lanes + reduce (149 tiles)"),
                      Patch(color=MAROON, label="noise unit (30)"), Patch(facecolor=ORANGE, hatch="////", label="tracker sorted output")],
             fontsize=8.5, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=4, frameon=False)
ax[0].set_title("(a) one LM-head pass 1 in RTL, real Qwen3-0.6B head, bit-exact top-K")
names, vals, cols, hat = [], [], [], []
for r in real:
    names.append(lab.get(r["case"], r["case"]).replace(" + Gumbel", "+G").replace(", K", "\nK").replace(", ", "\n", 1)); vals.append(r["pass1_ms"]); cols.append(TEAL); hat.append(None)
M = A["run17_model_ms"]
for k in ("S2.0 nominal", "S2.0 pessimistic", "N3.0 nominal"):
    names.append("model\n" + k.replace(" ", "\n")); vals.append(M[k]); cols.append(GREY); hat.append("\\\\")
ax[1].bar(range(len(vals)), vals, color=cols, hatch=hat, edgecolor="black", lw=0.6)
for i, v in enumerate(vals): ax[1].text(i, v + 0.05, f"{v:.2f}", ha="center", fontsize=9)
ax[1].set_xticks(range(len(vals))); ax[1].set_xticklabels(names, fontsize=7.5, rotation=0)
ax[1].set_ylabel("pass-1 time per token (ms)"); ax[1].set_title("(b) RTL [sim] vs Run-17 cycle model [sim]")
plt.tight_layout(); plt.savefig(f"{HERE}/R29_2_head_core_timeline.png", dpi=170); plt.close()

# R29_3 verification matrix
syn = A["syn"]; cases = sorted({r["case"] for r in syn})
conds = [("seed 3", lambda r: r["seed"] == 3), ("seed 5", lambda r: r["seed"] == 5),
         ("harsh BFM +\nport-B 40 %", lambda r: r["seed"] == 7), ("port-B 70 %\n+PREWAIT", lambda r: r["seed"] == 9)]
M = np.full((len(cases), len(conds)), np.nan)
for i, c in enumerate(cases):
    for j, (_, f) in enumerate(conds):
        rr = [r for r in syn if r["case"] == c and f(r)]
        if rr: M[i, j] = 1.0 if rr[-1]["result"] == "PASS" else 0.0
fig, ax = plt.subplots(1, 2, figsize=(13, 3.6), gridspec_kw=dict(width_ratios=[1, 1.35]))
ax[0].imshow(M, cmap=matplotlib.colors.ListedColormap([ORANGE, TEAL]), vmin=0, vmax=1, aspect="auto")
for i in range(len(cases)):
    for j in range(len(conds)):
        rr = [r for r in syn if r["case"] == cases[i] and conds[j][1](r)]
        if rr: ax[0].text(j, i, f"PASS\n{rr[-1]['done']:,} cyc" if rr[-1]["result"] == "PASS" else "FAIL", ha="center", va="center", fontsize=8.5, color="white")
ax[0].set_xticks(range(len(conds))); ax[0].set_xticklabels([c[0] for c in conds], fontsize=8.5)
ax[0].set_yticks(range(len(cases))); ax[0].set_yticklabels(cases, fontsize=9)
ax[0].set_title("(a) synthetic head descriptors through bs_core [sim]")
items = []
fd = {4: "no noise", 5: "n_pad ignored", 6: "RUN ends early", 7: "no rk_ok wait", 8: "result addr +1"}
for c, fl, res in A["neg"]: items.append((f"F{fl} {fd.get(fl, '')}\n{c}", res == "FAIL", "fault"))
bd = {1: "no GSEED", 2: "log2K 0", 3: "log2K 10", 4: "K > n_rows", 5: "n_pad 1024", 6: "blk_en", 7: "STREAM", 8: "gumbel w/o topk", 9: "n_tiles 257"}
for b, v in sorted(A["bad"].items(), key=lambda t: int(t[0])): items.append((f"B{b} {bd[int(b)]}", v["result"] == "PASS", "bad"))
y = np.arange(len(items))
ax[1].barh(y, [1] * len(items), color=[(("#8fcfe6" if k == "fault" else "#cfe9f3") if ok else ("#dddddd" if "F7" in n else ORANGE)) for n, ok, k in items],
           edgecolor="black", lw=0.5)
for i, (n, ok, k) in enumerate(items):
    t = n.replace("\n", "  ·  ") + ("  →  caught (FAIL)" if (k == "fault" and ok) else "  →  rejected (err + irq, no read / write)" if ok else
                                      "  →  masked: first y reaches the noise unit long after rk_ok" if "F7" in n else "  →  NOT caught")
    ax[1].text(0.02, i, t, va="center", fontsize=7.8, color="black")
ax[1].set_yticks([]); ax[1].set_xticks([]); ax[1].invert_yaxis()
ax[1].set_title("(b) planted faults F4-F8 and invalid head descriptors B1-B9 [sim]", fontsize=10)
plt.tight_layout(); plt.savefig(f"{HERE}/R29_3_head_core_verif.png", dpi=170); plt.close()
print("charts ok")
