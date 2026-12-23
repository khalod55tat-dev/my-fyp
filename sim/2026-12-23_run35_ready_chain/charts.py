"""charts.py: Run-35 charts from analysis.json (Liberation Serif, teal / orange / maroon, hatched bars).
R35_2_ready_chain_results.png: (a) cycle change Run-35 vs Run-34 RTL per testbench [sim], (b) chain testbench input stalls
vs tracker result ready [sim], (c) real Qwen3-0.6B heads: Run-35 RTL vs Run 32 [sim, real weights].
R35_3_ready_chain_synth.png: (a) largest clock-enable net in bs_gumbel, (b) LUT / FF per block, (c) LUT levels [est, Yosys]."""
import json, os
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(os.path.join(H, "analysis.json")))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TE, OR, MA = "#1b8db6", "#f2603d", "#a0526e"
fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
b = A["by_tb"]; tbs = [t for t in b if b[t]["mean"] is not None]
x = range(len(tbs))
ax[0].bar([i - 0.25 for i in x], [b[t]["min"] or 0 for t in tbs], 0.25, color="white", edgecolor=TE, hatch="//", label="min")
ax[0].bar(list(x), [b[t]["mean"] or 0 for t in tbs], 0.25, color=TE, label="mean")
ax[0].bar([i + 0.25 for i in x], [b[t]["max"] or 0 for t in tbs], 0.25, color="white", edgecolor=MA, hatch="\\\\", label="max")
ax[0].set_xticks(list(x)); ax[0].set_xticklabels([f"{t}\n{b[t]['pass_new']}/{b[t]['n']} PASS" for t in tbs], fontsize=9)
ax[0].axhline(0, color="k", lw=0.8); ax[0].set_ylabel("Δ cycles (Run 35 − Run 34 RTL)"); ax[0].legend(fontsize=9)
ax[0].set_title("(a) same runs, before vs after [sim]")
tg = A["tgc"]; cases = sorted({r["case"] for r in tg})
lab, o_, n_ = [], [], []
for c in cases:
    o = [r for r in tg if r["case"] == c and r["tag"] == "old"]; n = [r for r in tg if r["case"] == c and r["tag"] == "new"]
    if o and n: lab.append(c.replace("g_", "").replace("_o", " r").replace("_g", " gap")); o_.append(o[0].get("cyc", 0)); n_.append(n[0].get("cyc", 0))
xx = range(len(lab))
dd = [n - o for o, n in zip(o_, n_)]
ax[1].bar(list(xx), dd, 0.6, color=[TE if v <= 0 else OR for v in dd], edgecolor="k", hatch="//")
for i, v in enumerate(dd): ax[1].text(i, v + (2 if v >= 0 else -8), f"{v:+d}", ha="center", fontsize=8)
ax[1].axhline(0, color="k", lw=0.8)
ax[1].set_xticks(list(xx)); ax[1].set_xticklabels(lab, rotation=35, fontsize=8, ha="right"); ax[1].set_ylabel("Δ cycles to done (Run 35 − Run 34)")
ax[1].set_title("(b) chain tb: tracker ready r %, input gap % [sim]")
re_ = [r for r in A["real"] if r.get("cycles")]
if re_:
    names = ["greedy K 512" if "K512" in r["case"] else "Gumbel K 128 T 0.7" for r in re_]
    xr = range(len(re_))
    ax[2].bar([i - 0.2 for i in xr], [r.get("run32_cycles", 0) / 1e3 for r in re_], 0.4, color="white", edgecolor=MA, hatch="//", label="Run 32 (bs_core tb)")
    ax[2].bar([i + 0.2 for i in xr], [r["cycles"] / 1e3 for r in re_], 0.4, color=TE, label="Run 35 RTL")
    for i, r in enumerate(re_):
        ax[2].text(i + 0.2, r["cycles"] / 1e3 + 5, f"{r['verdict']}\nΔ {r.get('delta_vs_run32', 0):+d}", ha="center", fontsize=9)
    ax[2].set_xticks(list(xr)); ax[2].set_xticklabels(names); ax[2].set_ylim(0, 950); ax[2].set_ylabel("k cycles, bs.run → token (250 MHz)")
    ax[2].legend(fontsize=9, loc="lower right")
ax[2].set_title("(c) real Qwen3-0.6B head, 'en' p37 [sim, real]")
fig.tight_layout(); fig.savefig(os.path.join(H, "R35_2_ready_chain_results.png"), dpi=150); plt.close(fig)
S = A["synth"]; fig, ax = plt.subplots(1, 3, figsize=(16, 4.4))
f34, f35 = S["run34"]["fanout"] or {}, S["run35"]["fanout"] or {}
ax[0].bar([0], [f34.get("max_enable_fanout", 0)], 0.5, color="white", edgecolor=OR, hatch="//"); ax[0].bar([1], [f35.get("max_enable_fanout", 0)], 0.5, color=TE)
ax[0].set_yscale("log"); ax[0].set_xticks([0, 1]); ax[0].set_xticklabels(["Run 34: adv\n(stall from the tracker)", "Run 35: key-schedule\nenable (static in a head)"])
for i, v in enumerate([f34.get("max_enable_fanout", 0), f35.get("max_enable_fanout", 0)]): ax[0].text(i, v * 1.15, f"{v:,}", ha="center")
ax[0].set_ylabel("FF bits on the largest enable net"); ax[0].set_title("(a) bs_gumbel enable fanout [est, generic cells]")
bl = [("bs_reduce", "LUT"), ("bs_reduce", "FF"), ("bs_gumbel", "LUT"), ("bs_gumbel", "FF")]
xb = range(len(bl))
ax[1].bar([i - 0.2 for i in xb], [S["run34"][m][k] for m, k in bl], 0.4, color="white", edgecolor=OR, hatch="//", label="Run 34")
ax[1].bar([i + 0.2 for i in xb], [S["run35"][m][k] for m, k in bl], 0.4, color=TE, label="Run 35")
ax[1].set_xticks(list(xb)); ax[1].set_xticklabels([f"{m}\n{k}" for m, k in bl]); ax[1].set_yscale("log"); ax[1].legend(fontsize=9)
ax[1].set_title("(b) Yosys synth_xilinx xcup [est]")
lv = [("bs_reduce", S["run34"]["bs_reduce"]["levels"], S["run35"]["bs_reduce"]["levels"]), ("bs_gumbel", S["run34"]["bs_gumbel"]["levels"], S["run35"]["bs_gumbel"]["levels"]),
      ("reduce→gumbel→topk", S["run34"]["chain_levels"], S["run35"]["chain_levels"])]
xl = range(len(lv))
ax[2].bar([i - 0.2 for i in xl], [a for _, a, _ in lv], 0.4, color="white", edgecolor=OR, hatch="//", label="Run 34")
ax[2].bar([i + 0.2 for i in xl], [c for _, _, c in lv], 0.4, color=TE, label="Run 35")
ax[2].set_xticks(list(xl)); ax[2].set_xticklabels([n for n, _, _ in lv]); ax[2].set_ylabel("LUT6 levels (abc -lut 6, ltp)"); ax[2].legend(fontsize=9)
ax[2].set_title("(c) longest path [est; fanout not modelled]")
fig.tight_layout(); fig.savefig(os.path.join(H, "R35_3_ready_chain_synth.png"), dpi=150); plt.close(fig); print("charts ok")
