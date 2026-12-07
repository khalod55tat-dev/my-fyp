"""Run 9 charts: R9_2 tok/s (hatched bars), R9_3 outstanding x latency heat map, R9_4 ablations, R9_5 slice timeline.
usage: cd sim/2026-12-07_run9_cycle_model && python3 charts.py   (needs results.json; the timeline re-simulates one matrix)"""
import json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, common as M
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 10})
TEAL, ORG, MAR = "#1b8db6", "#f2603d", "#a0526e"
R = json.load(open("results.json")); E1 = R["E1"]; P = ["D4", "N3.0", "N3.5", "P3.5", "S2.5"]
LBL = {"D4": "dense INT4", "N3.0": "N3.0", "N3.5": "N3.5", "P3.5": "per-layer 3.5", "S2.5": "S2.5"}
# R9_2
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
for k, head in enumerate(("int8", "int4")):
    w = 0.26; x = np.arange(len(P))
    for i, (dn, c, h) in enumerate((("optimistic", TEAL, "//"), ("nominal", ORG, "\\\\"), ("pessimistic", MAR, "xx"))):
        v = [E1[dn][p][f"tok_s_lm_{head}"] for p in P]
        ax[k].bar(x + (i - 1) * w, v, w, color="white", edgecolor=c, hatch=h, label=dn)
        if dn == "nominal":
            for xi, vi in zip(x, v): ax[k].text(xi, vi + 0.6, f"{vi:.1f}", ha="center", fontsize=8)
    ax[k].set_xticks(x); ax[k].set_xticklabels([LBL[p] for p in P], fontsize=9); ax[k].set_ylabel("tok/s (engine only) [sim]")
    ax[k].set_title(f"Qwen3-0.6B on KV260, {head.upper()} LM head"); ax[k].set_ylim(0, 75)
ax[0].legend(fontsize=8, title="DRAM model", title_fontsize=8)
plt.tight_layout(); plt.savefig("R9_2_toks.png", dpi=170); plt.close()
# R9_3
E2 = R["E2"]; Ls = (100, 200, 300, 500, 800); Os = (1, 2, 4, 8, 16, 32)
fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
for k, p in enumerate(("N3.0", "D4")):
    m = np.array([[E2[p][f"L{L}_O{O}"]["ideal_ms"] / E2[p][f"L{L}_O{O}"]["ms"] for O in Os] for L in Ls])
    im = ax[k].imshow(m, cmap="YlGnBu", vmin=0, vmax=1, aspect="auto")
    for i in range(len(Ls)):
        for j in range(len(Os)): ax[k].text(j, i, f"{m[i,j]:.2f}", ha="center", va="center", fontsize=8, color="white" if m[i, j] > 0.6 else "black")
    ax[k].set_xticks(range(len(Os))); ax[k].set_xticklabels(Os); ax[k].set_yticks(range(len(Ls))); ax[k].set_yticklabels([f"{L} ns" for L in Ls])
    ax[k].set_xlabel("outstanding 256-B reads per HP port (O)"); ax[k].set_ylabel("HP read latency L")
    ax[k].axvline(4.5, color=ORG, lw=2, ls="--"); ax[k].text(4.55, -0.35, "HP max 16", color=ORG, fontsize=8)
    ax[k].set_title(f"{LBL[p]}: efficiency vs ideal 16 GB/s [sim]")
plt.tight_layout(); plt.savefig("R9_3_outstanding.png", dpi=170); plt.close()
# R9_4 ablations
E3 = R["E3"]; names = list(E3); base = E3[names[0]]["ms"]
fig, ax = plt.subplots(figsize=(9, 3.8)); y = np.arange(len(names))
v = [100 * (E3[n]["ms"] / base - 1) for n in names]
ax.barh(y, v, color="white", edgecolor=[TEAL if a <= 0 else ORG for a in v], hatch="//")
for yi, vi in zip(y, v): ax.text(vi + (0.5 if vi >= 0 else -0.5), yi, f"{vi:+.1f} %", va="center", ha="left" if vi >= 0 else "right", fontsize=8)
ax.set_yticks(y); ax.set_yticklabels(names, fontsize=8); ax.invert_yaxis(); ax.axvline(0, color="k", lw=0.8)
ax.set_xlabel("layer time per token vs nominal, N3.0 [sim]"); ax.set_xlim(-12, 95)
plt.tight_layout(); plt.savefig("R9_4_ablations.png", dpi=170); plt.close()
# R9_5 timeline: layer 13 gate;up and o at N3.0, token 0
cfg = M.cfg(**R["dram"]["nominal"]); cfg["pen_ns"] = R["pen_ns"]; cfg["log"] = True
mats, _ = M.layer_mats("N3.0", 0)
fig, ax = plt.subplots(2, 1, figsize=(10, 4.4))
for k, lab in enumerate(("13.gu", "13.o")):
    pg, d, nt, _ = [m for m in mats if m[3] == lab][0]
    r = M.C.sim_matrix(pg, d, nt, cfg); us = 1e6 / cfg["f"]
    ax[k].barh(-1, (r["t_first_issue"]) * us, color="#f2d7d5", edgecolor="k", lw=0.5)
    ax[k].text(1, -1, "front-end", va="center", fontsize=7)
    cols = ["#dae8f5", "#fdf2c4"]
    for tau, s, ce, de, st, n in r["unit_log"]:
        ax[k].barh(s, (ce - st) * us, left=st * us, color=cols[tau % 2], edgecolor="k", lw=0.4)
        ax[k].barh(s, (de - ce) * us, left=ce * us, height=0.3, color=ORG)
    ax[k].axvline(r["t_cons"] * us, color=MAR, ls="--", lw=1); ax[k].axvline(r["t_done"] * us, color="k", lw=1)
    ax[k].set_yticks([-1, 0, 1, 2, 3]); ax[k].set_yticklabels(["FE", "slice 0", "slice 1", "slice 2", "slice 3"], fontsize=8)
    ax[k].set_title(f"layer {lab.split('.')[0]} {'gate;up (6 tiles × 8 groups)' if lab.endswith('gu') else 'o (1 tile × 16 groups)'}: "
                    f"{r['t_done']*us:.1f} µs, port util {r['port_util']:.2f} (units: blue/yellow = tile parity, orange = drain)", fontsize=9)
ax[1].set_xlabel("time (µs) [sim, N3.0, token 0, nominal DRAM]")
plt.tight_layout(); plt.savefig("R9_5_timeline.png", dpi=170); plt.close(); print("ok")
