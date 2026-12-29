"""R47_2 chart from the json files of this folder.   usage: python3 charts.py"""
import json, os, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 13}); T, O, M = "#1b8db6", "#f2603d", "#a0526e"
J = lambda f: json.load(open(f"{H}/{f}")); kc, ko, sp, sc = J("kl_code.json"), J("kl_order.json"), J("speed47.json"), J("speed_code.json")
def kl(r): return [np.mean([r[f"wiki{i}"]["kl"] for i in range(3)]), r["code0"]["kl"], r["tech0"]["kl"]]
f, ax = plt.subplots(1, 3, figsize=(15.5, 4.7))
k = [x for x in ("heat", "oracle")]; lab = ["1 channel\nK = 1", "1 channel\nK = 4", "8 units\nK = 1", "8 units\nK = 4"]
for i, (o, c, n, h) in enumerate(((("heat"), T, "order by calibration heat", "//"), ("oracle", M, "perfect order for each read (bound)", "xx"))):
    v = [100 * (sp[f"{N}|{K}|raw"]["ms"] / sp[f"{N}|{K}|{o}"]["ms"] - 1) for N in (1, 8) for K in (1, 4)]; b = ax[0].bar(np.arange(4) + .38 * i - .19, v, .36, facecolor="white", edgecolor=c, hatch=h, label=n)
    for r, x in zip(b, v): ax[0].text(r.get_x() + .18, x + .2, f"{x:.1f}", ha="center", fontsize=11)
ax[0].set_xticks(range(4), lab); ax[0].set_ylabel("tok/s gained (%)"); ax[0].set_title("(a) Reordering columns: dropped [sim]"); ax[0].legend(frameon=False, fontsize=11); ax[0].set_ylim(0, 19)
pts = sorted(float(v.split(":")[1]) for v in kc if v.startswith("code:") and v.endswith(":4"))
for i, (n, ls) in enumerate((("wiki", "-"), ("code", "--"), ("notes", ":"))):
    ax[1].plot(pts, [kl(kc[f"code:{b}:4"])[i] for b in pts], ls, color=O, marker="o", label=f"read-aware codes, {n}")
    ax[1].plot([3.5], [kl(ko["raw:3.5:4"])[i]], color=T, marker="sD^"[i], ls="", ms=8, label=f"A5 codes, {n}")
ax[1].set_xlabel("bits read per weight, shared by 4 tokens"); ax[1].set_ylabel("KL to full precision"); ax[1].set_title("(b) Quality, 5 of the 13 windows [meas]"); ax[1].legend(frameon=False, fontsize=10.5)
g = [("Prompt", "prefill"), ("Four users", "users"), ("One user", "one")]
for i, (nm, c, n, h) in enumerate((("A5", T, "A5 codes", "//"), ("codes", O, "read-aware codes", "\\\\"))):
    d = sc[f"1|{nm}"]; v = [d["passes"]["4"]["prefill"], d["users"], d["one"]]; b = ax[2].bar(np.arange(3) + .38 * i - .19, v, .36, facecolor="white", edgecolor=c, hatch=h, label=n)
    for r, x in zip(b, v): ax[2].text(r.get_x() + .18, x + 4, f"{x:.0f}", ha="center", fontsize=11)
ax[2].set_xticks(range(3), [a for a, _ in g]); ax[2].set_ylabel("tok/s, one DDR4 channel"); ax[2].set_title("(c) Speed at equal quality [sim]"); ax[2].legend(frameon=False, fontsize=11)
for a in ax: a.spines[["top", "right"]].set_visible(False); a.grid(axis="y", color="#e5e5e5"); a.set_axisbelow(True)
plt.tight_layout(); plt.savefig(f"{H}/R47_2_order_and_codes.png", dpi=170)
