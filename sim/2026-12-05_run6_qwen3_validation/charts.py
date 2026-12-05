"""Run 6 charts from results_run6.json (measured KL, real Qwen3-0.6B weights, simulated datapath).
GPT-2 reference numbers are copied from the Day-2 / Run-4 logs (measured there, same simulator rules)."""
import json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11, "hatch.linewidth": 0.8})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#8a8a8a"
R = json.load(open("results_run6.json"))
def kl(k, s="wiki"): return R[k][f"kl_{s}"]
GPT2 = {"S": {2.0: 1.2757, 2.5: 0.4177, 3.0: 0.186, 3.5: 0.124}, "N": {3.0: 0.1316, 3.5: 0.0624, 4.0: 0.037}, "I4": 0.115}
# ---- R6.2 uniform formats vs fetched bits ----
fig, ax = plt.subplots(1, 2, figsize=(10, 4), dpi=200)
for a, (dom, title) in zip(ax, (("wiki", "(a) Qwen3-0.6B: WikiText-2 windows"), ("code", "(b) Qwen3-0.6B: numpy source (domain shift)"))):
    Sb = [b for b in (2.0, 2.5, 3.0, 3.5) if f"U|S{b}" in R]; Nb = [b for b in (3.0, 3.5, 4.0) if f"U|N{b}" in R]
    a.plot(Sb, [kl(f"U|S{b}", dom) for b in Sb], "-o", color=TEAL, label="{4,skip} (M0)")
    a.plot(Nb, [kl(f"U|N{b}", dom) for b in Nb], "-s", color=ORANGE, label="nested {8,4,skip} (M1)")
    a.plot([4.0], [kl("U|I4", dom)], "D", color=MAROON, ms=8, label="dense INT4")
    if "U|T42_3.0" in R: a.plot([3.0], [kl("U|T42_3.0", dom)], "x", color="k", ms=8, label="{4,2,skip} r=0.5")
    if dom == "wiki":
        a.plot(list(GPT2["S"]), list(GPT2["S"].values()), "--o", color=TEAL, alpha=.35, mfc="none", label="GPT-2 {4,skip}")
        a.plot(list(GPT2["N"]), list(GPT2["N"].values()), "--s", color=ORANGE, alpha=.35, mfc="none", label="GPT-2 nested")
        a.plot([4.0], [GPT2["I4"]], "D", color=MAROON, alpha=.35, mfc="none", ms=8, label="GPT-2 INT4")
    a.set_yscale("log"); a.set_xlabel("fetched bits per weight (layers)"); a.set_ylabel("KL to FP (nats/token)"); a.set_title(title, fontsize=11)
    a.grid(alpha=.3, which="both"); a.legend(fontsize=8)
plt.tight_layout(); plt.savefig("R6_2_uniform_formats.png"); plt.close()
# ---- R6.3 isolated menu heat map (group x option) ----
G = ["qkv", "o", "gu", "down"]; O = ["S2.0", "S3.0", "N3.0", "I4", "N4.0"]
M = np.array([[R.get(f"A|{g}|{o}", {}).get("kl_wiki", np.nan) for o in O] for g in G])
fig, a = plt.subplots(figsize=(5.2, 3.4), dpi=200)
im = a.imshow(np.log10(M), cmap="Reds", aspect="auto")
for i in range(len(G)):
    for j in range(len(O)):
        if np.isfinite(M[i, j]): a.text(j, i, f"{M[i, j]:.3f}", ha="center", va="center", fontsize=9, color="k" if M[i, j] < np.nanmax(M) / 3 else "w")
a.set_xticks(range(len(O))); a.set_xticklabels(["{4,skip}\n2.0 b", "{4,skip}\n3.0 b", "nested\n3.0 b", "INT4\n4.0 b", "nested\n4.0 b"], fontsize=9)
a.set_yticks(range(len(G))); a.set_yticklabels(["qkv", "o", "gate;up", "down"])
a.set_title("KL when ONE group type (all 28 layers) is quantised", fontsize=10)
plt.colorbar(im, label="log10 KL"); plt.tight_layout(); plt.savefig("R6_3_isolated_heatmap.png"); plt.close()
# ---- R6.4 allocation: best uniform vs per-type plan (held-out H1, code) ----
J = {k: v for k, v in R.items() if k.startswith("J|")}
if J:
    rows = []
    for k, v in sorted(J.items(), key=lambda kv: (kv[1]["b"], -kv[1]["store"])):
        B = float(k.split("|")[3][1:]); cap = float(k.split("|")[4][3:])
        unis = [u for u in R if u.startswith("U|") and u[2:] in ("S2.0", "S2.5", "S3.0", "S3.5", "N3.0", "N3.5", "N4.0", "I4")
                and R[u]["b"] <= B + 1e-9 and R[u].get("store", 4) <= cap]
        bu = min(unis, key=lambda u: R[u]["kl_h0"])           # best uniform chosen on the fit half, like the plan
        rows.append((f"B={B}" + ("" if cap >= 8 else f"\ncap {cap:g}"), R[bu], v, bu[2:]))
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.8), dpi=200)
    for a, s, t in zip(ax, ("h1", "code"), ("(a) held-out wiki half H1", "(b) domain shift: numpy source")):
        x = np.arange(len(rows)); w = .38
        a.bar(x - w / 2, [r[1][f"kl_{s}"] for r in rows], w, color="white", edgecolor=TEAL, hatch="//", label="best uniform (fit on H0)")
        a.bar(x + w / 2, [r[2][f"kl_{s}"] for r in rows], w, color="white", edgecolor=ORANGE, hatch="xx", label="per-type plan (fit on H0)")
        for i, r in enumerate(rows):
            a.text(i - w / 2, r[1][f"kl_{s}"], r[3], ha="center", va="bottom", fontsize=7)
            d = 100 * (r[2][f"kl_{s}"] / r[1][f"kl_{s}"] - 1); a.text(i + w / 2, r[2][f"kl_{s}"], f"{d:+.0f}%", ha="center", va="bottom", fontsize=8)
        a.axhline(R["U|I4"][f"kl_{s}"], color=MAROON, ls="--", lw=1, label="dense INT4 (4 b)")
        a.set_xticks(x); a.set_xticklabels([r[0] for r in rows], fontsize=9); a.set_ylabel("KL to FP"); a.set_title(t, fontsize=11)
        a.legend(fontsize=8); a.grid(axis="y", alpha=.3)
    plt.tight_layout(); plt.savefig("R6_4_allocation.png"); plt.close()
# ---- R6.5 selectors at 2.0 b ----
sel = [("U|S2.0", "HW log-bin scan"), ("U|TOPK2.0", "exact top-k |x|"), ("U|WINA2.0", "WINA |x|·‖W_j‖")]
sel = [s for s in sel if s[0] in R]
if len(sel) > 1:
    fig, a = plt.subplots(figsize=(5.2, 3.2), dpi=200)
    for i, (k, n) in enumerate(sel):
        a.bar(i - .2, R[k]["kl_wiki"], .38, color="white", edgecolor=TEAL, hatch="//", label="wiki" if i == 0 else None)
        a.bar(i + .2, R[k]["kl_code"], .38, color="white", edgecolor=ORANGE, hatch="xx", label="code" if i == 0 else None)
    a.set_xticks(range(len(sel))); a.set_xticklabels([n for _, n in sel], fontsize=9); a.set_ylabel("KL to FP")
    a.set_title("Column selector at {4,skip} 2.0 b/w (Qwen3-0.6B)", fontsize=10); a.legend(fontsize=8); a.grid(axis="y", alpha=.3)
    plt.tight_layout(); plt.savefig("R6_5_selectors.png"); plt.close()
print("charts ok")
