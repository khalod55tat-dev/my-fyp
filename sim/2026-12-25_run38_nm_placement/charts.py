"""Run 38 charts: R38_2 (token tok/s vs host-link rate, three placements, ctx 512 / 4096) and R38_3 (RTL per-matrix
slow-down vs link rate + link bytes per token). Reads analysis.json, token_place.json.
usage (repo root): python3 sim/2026-12-25_run38_nm_placement/charts.py"""
import json, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11, "hatch.linewidth": 0.6})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#9a9a9a"
A = json.load(open(f"{H}/analysis.json")); T = json.load(open(f"{H}/token_place.json"))
S = A["token"]["summary"]; RT = T["rates_GBps"]; DDR = T["ddr_GBps"]
COL = {"HOST": ORANGE, "MEM-A": MAROON, "MEM-B": TEAL}
LAB = {"HOST": "host side (weights + KV cross the link)", "MEM-A": "memory side, attention at host (x, y, KV cross)",
       "MEM-B": "memory side incl. KV stream (x, y, q, attn out cross)"}

# ---------------------------------------------------------------- R38_2
fig, ax = plt.subplots(1, 2, figsize=(13, 5.2), sharey=False)
for i, ctx in enumerate((512, 4096)):
    a = ax[i]
    for pl in ("HOST", "MEM-A", "MEM-B"):
        a.plot(RT, S[f"N3.0|{ctx}|0"][pl], "-o", color=COL[pl], ms=4, lw=1.6, label=LAB[pl] + ", RTT 0")
        a.plot(RT, S[f"N3.0|{ctx}|1000"][pl], "--", color=COL[pl], lw=1.2, label="same, link RTT 1 µs")
    loc = S[f"N3.0|{ctx}|0"]["local"]
    a.axhline(loc, color="k", lw=0.8, ls=":"); a.text(40, loc * 1.02, f"no link (A3 KV260 build) {loc:.1f} tok/s", fontsize=9.5)
    a.axvline(DDR, color=GREY, lw=0.8); a.text(DDR * 0.93, loc * 0.04,  f"DDR4 sustained\n{DDR:.1f} GB/s", fontsize=9.5, color="#555", ha="right")
    a.set_xscale("log", base=2); a.set_xticks(RT); a.set_xticklabels([str(r) for r in RT], fontsize=9)
    a.set_xlabel("host-link rate, GB/s per direction (log scale)"); a.set_ylabel("tok/s [sim]"); a.set_ylim(0, loc * 1.15)
    a.set_title(f"({'ab'[i]}) Qwen3-0.6B, N3.0 + S2.0/K512 head, context {ctx}", fontsize=12)
    a.spines[["top", "right"]].set_visible(False)
h_, l_ = ax[0].get_legend_handles_labels(); fig.legend(h_, l_, fontsize=9, loc="lower center", ncol=3, frameon=False)
plt.tight_layout(rect=(0, 0.1, 1, 1)); plt.savefig(f"{H}/R38_2_token_placement.png", dpi=170); plt.close()

# ---------------------------------------------------------------- R38_3
fig, ax = plt.subplots(1, 2, figsize=(13, 4.4), gridspec_kw=dict(width_ratios=[1.2, 1]))
a = ax[0]; rates = A["rates_Bpc"]
mk = {"real_L0_qkv_N30": "o", "real_L13_o_N35": "s", "real_L27_down_S25": "^"}
for c, m in mk.items():
    cs = A["cases"][c]; loc = cs["local_cyc"]
    a.plot(np.array(rates) / 4, [cs["host"][f"{b}|0"] / loc for b in rates], "-" + m, color=ORANGE, ms=4.5, lw=1.3, label=f"host side, {c[5:]}")
    a.plot(np.array(rates) / 4, [cs["mem"][f"{b}|0"] / loc for b in rates], "-" + m, color=TEAL, ms=4.5, lw=1.3, mfc="white", label=f"memory side, {c[5:]}")
cs = A["cases"]["real_L0_qkv_N30"]; loc = cs["local_cyc"]
a.plot(np.array(rates) / 4, [cs["host"][f"{b}|500"] / loc for b in rates], ":", color=ORANGE, lw=1.4, label="host side, L0 qkv, +2 µs link latency")
a.axvline(54 / 4, color=GREY, lw=0.8); a.text(54 / 4 * 1.04, 4.2, "bench DDR model\n13.5 GB/s", fontsize=9.5, color="#555")
a.set_xscale("log", base=2); a.set_yscale("log", base=2); a.set_xticks([1, 2, 4, 8, 16, 24]); a.set_xticklabels(["1", "2", "4", "8", "16", "24"])
a.set_yticks([1, 1.5, 2, 4, 8]); a.set_yticklabels(["1", "1.5", "2", "4", "8"])
a.set_xlabel("host-link rate, GB/s"); a.set_ylabel("cycles / cycles with no link [sim, RTL]")
a.set_title("(a) bs_core in Verilator: real Qwen3-0.6B matrices, link on the R channel", fontsize=12)
a.legend(fontsize=8, frameon=False, ncol=1, loc="upper right"); a.spines[["top", "right"]].set_visible(False)
b = ax[1]; lm = A["token"]["link_MB"]; dd = A["token"]["ddr_MB"]
grp = [("N3.0", 512), ("N3.0", 4096), ("D4", 512)]
x = np.arange(len(grp)); w = 0.2
for k, (nm, col, h) in enumerate([("DDR", GREY, ""), ("HOST", ORANGE, "//"), ("MEM-A", MAROON, "xx"), ("MEM-B", TEAL, "\\\\")]):
    v = [dd[f"{p}|{c}"] if nm == "DDR" else lm[f"{p}|{c}|{nm}"] for p, c in grp]
    b.bar(x + (k - 1.5) * w, v, w, color="white", edgecolor=col, hatch=h, lw=1.4, label="DDR bytes (all placements)" if nm == "DDR" else nm)
    for xi, vi in zip(x + (k - 1.5) * w, v): b.text(xi, vi * 1.15, f"{vi:.0f}" if vi >= 10 else f"{vi:.1f}", ha="center", fontsize=8.5)
b.set_yscale("log"); b.set_ylim(1, 3000); b.set_xticks(x); b.set_xticklabels([f"{p}, ctx {c}" for p, c in grp])
b.set_ylabel("MB per token (log)"); b.set_title("(b) bytes per token: DDR vs host link [sim]", fontsize=12)
b.legend(fontsize=8.5, frameon=False, ncol=2, loc="upper left"); b.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(f"{H}/R38_3_rtl_link_bytes.png", dpi=170); plt.close()
print("ok")
