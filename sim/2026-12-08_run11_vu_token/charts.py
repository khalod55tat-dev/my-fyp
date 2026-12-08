"""Run 11 charts: R11_2 fix ladder (hatched bars), R11_3 context sweep, R11_4 token-time breakdown, R11_5 VU sizing heat maps,
R11_6 real |x| log-bin histogram with the N3.0 scan boundaries (for the S4 v2 redraw).
usage: cd sim/2026-12-08_run11_vu_token && python3 charts.py   (needs results.json and work/run9/acts.npz)"""
import os, sys, json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 10})
TEAL, ORG, MAR, GR = "#1b8db6", "#f2603d", "#a0526e", "#888888"
R = json.load(open("results.json"))
# R11_2 ladder
E2 = R["E2"]; steps = [r["step"] for r in E2["N3.0+2P"]]
short = ["A3.1 as\nspecified", "+ desc.\nprefetch", "+ fused\nhistogram", "+ tile-streamed\nVU", "+ VU command\nqueue", "+ KV via\n4 HP ports"]
fig, ax = plt.subplots(figsize=(10, 3.9)); x = np.arange(len(steps)); w = 0.27
for i, (c, col, h, lab) in enumerate((("D4+INT8", MAR, "xx", "dense INT4 + INT8 head"), ("D4+INT4", TEAL, "//", "dense INT4 + INT4 head"),
                                      ("N3.0+2P", ORG, "\\\\", "BitSieve N3.0 + two-pass head"))):
    v = [r["tok_s"] for r in E2[c]]; ax.bar(x + (i - 1) * w, v, w, color="white", edgecolor=col, hatch=h, label=lab)
    for xi, vi in zip(x, v): ax.text(xi + (i - 1) * w, vi + 0.6, f"{vi:.1f}", ha="center", fontsize=7.5)
ax.set_xticks(x); ax.set_xticklabels(short, fontsize=9); ax.set_ylabel("tok/s, full token [sim]"); ax.set_ylim(0, 68)
ax.set_title("Qwen3-0.6B on KV260, context 512: cumulative fixes (engine cycle model + op-level VU)"); ax.legend(fontsize=8, loc="upper left")
plt.tight_layout(); plt.savefig("R11_2_ladder.png", dpi=170); plt.close()
# R11_3 context sweep
E3 = R["E3"]; CTX = E3["ctx"]
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
for c, col, mk, lab in (("D4+INT8", MAR, "s", "dense INT4 + INT8 head"), ("D4+INT4", TEAL, "^", "dense INT4 + INT4 head"),
                        ("N3.0+2P", ORG, "o", "N3.0 + two-pass head"), ("S2.5+2P", GR, "d", "S2.5 + two-pass head")):
    ax[0].plot(CTX, E3["4HP"][c], color=col, marker=mk, label=lab); ax[0].plot(CTX, E3["HPC0"][c], color=col, marker=mk, ls="--", alpha=.6)
for c, col, mk in (("D4+INT8", MAR, "s"), ("D4+INT4", TEAL, "^")):
    ax[1].plot(CTX, np.array(E3["4HP"]["N3.0+2P"]) / np.array(E3["4HP"][c]), color=col, marker=mk, label=f"N3.0+2P / {c.replace('D4', 'dense')}, KV via 4 HP")
    ax[1].plot(CTX, np.array(E3["HPC0"]["N3.0+2P"]) / np.array(E3["HPC0"][c]), color=col, marker=mk, ls="--", alpha=.6, label="same, KV via HPC0")
for a in ax: a.set_xscale("log", base=2); a.set_xticks(CTX); a.set_xticklabels(CTX); a.set_xlabel("context length (tokens)"); a.grid(alpha=.3)
ax[0].set_ylabel("tok/s [sim]"); ax[0].set_title("solid: KV via 4 HP ports, dashed: via HPC0 (A3.1)"); ax[0].legend(fontsize=7.5)
ax[1].set_ylabel("speed-up of BitSieve point"); ax[1].set_title("speed-up falls with context (KV bytes not reduced)"); ax[1].legend(fontsize=7)
plt.tight_layout(); plt.savefig("R11_3_context.png", dpi=170); plt.close()
# R11_4 breakdown
E1 = R["E1"]; cats = [("engine", "engine (layers)", TEAL, "//"), ("head", "LM head", MAR, "xx"), ("attention", "attention (KV stream)", ORG, "\\\\"),
                      ("vu_elem", "VU element-wise", GR, ".."), ("fw", "firmware", "#000000", "")]
bars = [("dense+INT8\nA3.1", E1["D4+INT8"]["a31"]), ("dense+INT8\nfixed", E1["D4+INT8"]["fixed"]),
        ("N3.0+2P\nA3.1", E1["N3.0+2P"]["a31"]), ("N3.0+2P\nfixed", E1["N3.0+2P"]["fixed"])]
fig, ax = plt.subplots(figsize=(10, 3.6)); y = np.arange(len(bars))
for j, (lab, d) in enumerate(bars):
    left = 0
    for k, cl, col, h in cats:
        v = d["br_ms"][k]; ax.barh(j, v, left=left, color="white", edgecolor=col, hatch=h, label=cl if j == 0 else None); left += v
    ax.text(left + 0.2, j, f"{left:.1f} ms = {1e3 / left:.1f} tok/s", va="center", fontsize=8.5)
ax.set_yticks(y); ax.set_yticklabels([b[0] for b in bars], fontsize=9); ax.set_xlabel("ms per token, context 512 [sim]"); ax.set_xlim(0, 40)
ax.legend(fontsize=8, ncol=5, loc="upper center", bbox_to_anchor=(0.5, 1.18)); ax.invert_yaxis()
plt.tight_layout(); plt.savefig("R11_4_breakdown.png", dpi=170); plt.close()
# R11_5 sizing heat maps
E4 = R["E4"]; Es, Ms = (4, 8, 16, 32, 64), (32, 64, 128, 256)
fig, ax = plt.subplots(1, 2, figsize=(10, 3.4))
for k, L in enumerate(("512", "2048")):
    m = np.array([[E4[L][f"E{E}_M{Mm}"] for Mm in Ms] for E in Es]); im = ax[k].imshow(m, cmap="Blues", aspect="auto")
    for i in range(len(Es)):
        for j in range(len(Ms)): ax[k].text(j, i, f"{m[i, j]:.1f}", ha="center", va="center", fontsize=8, color="white" if m[i, j] > m.max() * .8 else "black")
    ax[k].set_xticks(range(len(Ms))); ax[k].set_xticklabels(Ms); ax[k].set_yticks(range(len(Es))); ax[k].set_yticklabels(Es)
    ax[k].set_xlabel("VU INT8 MAC/cycle (M)"); ax[k].set_ylabel("VU element lanes (E)"); ax[k].set_title(f"N3.0 + two-pass, tok/s, context {L} [sim]")
plt.tight_layout(); plt.savefig("R11_5_vu_sizing.png", dpi=170); plt.close()
# R11_6 real histogram for S4
ROOT = os.path.abspath("../.."); sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
a = np.load(f"{ROOT}/work/run9/acts.npz"); x = a["14.gu"][0].astype(np.float64)
xi = np.clip(np.round(x / (np.abs(x).max() / 127)), -127, 127).astype(np.int64)
Nh, Na = A.budgets(A.M1, 3.0, 0.05, 1024); fe = A.front_end(xi, Nh, Na, A.M1)
bins = np.array([A.lod_bin(int(abs(v))) for v in xi]); h = np.bincount(bins, minlength=15)
t = fe["tiers"]; edges = [0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128]
fig, ax = plt.subplots(figsize=(6.4, 3.4)); cols = []
for b in range(15):
    s = t[bins == b]; n2, n1, n0 = (s == 2).sum(), (s == 1).sum(), (s == 0).sum()
    ax.bar(b, n0, color="white", edgecolor=GR, hatch="..", label="skip" if b == 0 else None)
    ax.bar(b, n1, bottom=n0, color="white", edgecolor=TEAL, hatch="//", label="base 4-bit (N0)" if b == 0 else None)
    ax.bar(b, n2, bottom=n0 + n1, color="white", edgecolor=ORG, hatch="\\\\", label="refine 8-bit (N0+N1)" if b == 0 else None)
ax.set_xticks(range(15)); ax.set_xticklabels(["0"] + [f"≥{e}" for e in edges[1:]], fontsize=7.5, rotation=45); ax.set_yscale("symlog", linthresh=10); ax.set_ylim(0, 600)
ax.set_xlabel("|x| log-bin (INT8)"); ax.set_ylabel("columns"); ax.legend(fontsize=8)
ax.set_title(f"real Qwen3-0.6B, layer 14 gate;up input, N3.0: N_hi={Nh}, N_any={Na} of 1024 [meas]", fontsize=9)
plt.tight_layout(); plt.savefig("R11_6_histogram.png", dpi=170); plt.close()
json.dump(dict(layer="14.gu", token=0, Nh=int(Nh), Na=int(Na), hist=h.tolist(), hi=int((t == 2).sum()), lo=int((t == 1).sum()), skip=int((t == 0).sum())), open("hist_example.json", "w"))
print("ok", h.tolist(), Nh, Na)
