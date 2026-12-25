"""Run 39 charts: R39_2 (tok/s vs units, models, BitSieve vs dense; breakdown), R39_3 (row vs tile policy, shared host
link sweep, Ramulator efficiency vs rows per tile). usage (repo root): python3 sim/2026-12-25_run39_nm2_ranks/charts.py"""
import os, json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{HERE}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 10, "hatch.linewidth": 0.6})
TEAL, ORG, MAR = "#1b8db6", "#f2603d", "#a0526e"; MODELS = ["Qwen3-0.6B", "Qwen3-4B", "Qwen3-8B"]; NS = [1, 2, 4, 8]

fig, ax = plt.subplots(1, 3, figsize=(13, 3.9))
for i, m in enumerate(MODELS):
    a = ax[i]; b, d = A[f"tok|{m}|N3.0"], A[f"tok|{m}|D4"]; x = np.arange(5); w = 0.38
    vb = [b["host"]] + b["nm"]; vd = [d["host"]] + d["nm"]
    a.bar(x - w / 2, vb, w, color="white", edgecolor=TEAL, hatch="///", label="BitSieve N3.0")
    a.bar(x + w / 2, vd, w, color="white", edgecolor=ORG, hatch="\\\\\\", label="dense INT4 (D4)")
    for k in range(5): a.text(x[k] - w / 2, vb[k], f"{vb[k]:.0f}" if vb[k] >= 10 else f"{vb[k]:.1f}", ha="center", va="bottom", fontsize=7.5)
    a.set_xticks(x); a.set_xticklabels(["HOST\n(1 engine)", "N=1", "N=2", "N=4", "N=8"]); a.set_title(f"({'abc'[i]}) {m}, ctx 512")
    a.set_ylabel("tokens / s"); a.grid(axis="y", ls=":", lw=0.5)
    g = A[f"gain|{m}"]; a.text(0.02, 0.97, "N3.0 / D4: " + " ".join(f"{v:.2f}" for v in g), transform=a.transAxes, va="top", fontsize=8, color=MAR)
    if i == 0: a.legend(loc="center left", fontsize=8, frameon=False)
fig.suptitle("Figure R39.2  NM2: N BitSieve units (one per rank / DIMM) behind the shared DDR4 channel  [sim, cycle-level engine, real Qwen3-0.6B plans; 4B / 8B proxy activations]", fontsize=9.5)
fig.tight_layout(); fig.savefig(f"{HERE}/R39_2_units_tok_s.png", dpi=170); plt.close(fig)

fig, ax = plt.subplots(1, 3, figsize=(13, 3.9))
a = ax[0]; x = np.arange(3); w = 0.25
for j, N in enumerate((2, 4, 8)):
    row = [A[f"pol|{m}|{N}"]["row"] for m in MODELS]; tile = [A[f"pol|{m}|{N}"]["tile"] for m in MODELS]
    a.bar(x + (j - 1) * w, [t / r for t, r in zip(tile, row)], w, color="white", edgecolor=[TEAL, ORG, MAR][j], hatch=["///", "\\\\\\", "xxx"][j], label=f"N={N}")
a.axhline(1, color="k", lw=0.6); a.set_xticks(x); a.set_xticklabels(MODELS); a.set_ylim(0, 1.15)
a.set_ylabel("tok/s, whole tiles / row slices"); a.set_title("(a) whole 1 024-row tiles vs row slices"); a.legend(fontsize=8, frameon=False); a.grid(axis="y", ls=":", lw=0.5)
a = ax[1]; rates = [2, 4, 8, 16.2, 32, 64]
for m, c, mk in (("Qwen3-0.6B", TEAL, "o"), ("Qwen3-8B", ORG, "s")):
    base = A[f"tok|{m}|N3.0"]["nolink8"]
    a.plot(rates, [A[f"sweep|{m}|{r}"][0] / base for r in rates], color=c, marker=mk, label=f"{m}, y 64-b")
    a.plot(rates, [A[f"sweep|{m}|{r}"][2] / base for r in rates], color=c, marker=mk, ls="--", mfc="white", label=f"{m}, y fp16")
    a.plot(rates, [A[f"sweep|{m}|{r}"][3] / base for r in rates], color=c, marker=mk, ls=":", mfc="white", label=f"{m}, x unicast")
a.set_xscale("log"); a.minorticks_off(); a.set_xticks(rates); a.set_xticklabels([str(r) for r in rates]); a.axvline(16.2, color="grey", lw=0.6, ls="-.")
a.set_xlabel("shared host link, GB/s (RTT 100 ns)"); a.set_ylabel("tok/s relative to no link"); a.set_title("(b) N=8, N3.0: cost of the shared link")
a.legend(fontsize=6.8, frameon=False, loc="lower right"); a.grid(ls=":", lw=0.5)
a = ax[2]; hs = [1024, 512, 256, 128]; x = np.arange(4); w = 0.2
for j, (p, c) in enumerate((("N3.0", TEAL), ("D4", ORG))):
    a.bar(x + (2 * j - 1.5) * w, [100 * A["ram"][f"{p}|{h}"]["ram_eff"] for h in hs], w, color="white", edgecolor=c, hatch="///", label=f"{p} Ramulator 2.1")
    a.bar(x + (2 * j - 0.5) * w, [100 * A["ram"][f"{p}|{h}"]["model_eff"] for h in hs], w, color=c, alpha=0.35, edgecolor=c, label=f"{p} Run-9 rule")
a.set_xticks(x); a.set_xticklabels([str(h) for h in hs]); a.set_xlabel("rows per tile held by one unit (h)"); a.set_ylim(50, 108)
a.set_ylabel("% of 19.2 GB/s"); a.set_title("(c) one unit's DDR4 stream vs row-slice height"); a.legend(fontsize=7, frameon=False, loc="upper center", ncol=2); a.grid(axis="y", ls=":", lw=0.5)
fig.suptitle("Figure R39.3  Row policy, shared host link and DRAM efficiency of short row slices  [sim]", fontsize=9.5)
fig.tight_layout(); fig.savefig(f"{HERE}/R39_3_policy_link_dram.png", dpi=170); plt.close(fig)
print("ok")
