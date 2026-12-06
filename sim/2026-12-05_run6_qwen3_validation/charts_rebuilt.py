"""Re-draws the two Run 6 result charts from results_run6.json (the original charts.py is in the Run 6 bundle).
R6_2_uniform_formats.png : KL vs fetched bits for the uniform formats (wiki H0+H1, and code)
R6_4_allocation.png      : per-type plans vs the uniform format at the same fetch budget (H0 fit / H1 held-out / code)
All numbers: measured, real Qwen3-0.6B weights, simulated BitSieve datapath.
usage: python3 charts_rebuilt.py"""
import json, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 10})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#666666"
R = json.load(open("results_run6.json"))

# ---- R6_2: uniform formats ----
fig, ax = plt.subplots(1, 2, figsize=(9.5, 3.6), sharey=True)
for a, key, title in ((ax[0], "kl_wiki", "WikiText-2 (8 windows)"), (ax[1], "kl_code", "numpy source (4 windows, domain shift)")):
    S = [(b, R[f"U|S{b}"][key]) for b in ("2.0", "2.5", "3.0", "3.5")]
    N = [(b, R[f"U|N{b}"][key]) for b in ("3.0", "3.5", "4.0")]
    a.plot([float(b) for b, _ in S], [v for _, v in S], "o-", color=ORANGE, label="{4,skip} (M0)")
    a.plot([float(b) for b, _ in N], [v for _, v in N], "s-", color=TEAL, label="nested {8,4,skip} (M1)")
    a.plot([4.0], [R["U|I4"][key]], "D", color=MAROON, ms=8, label="dense INT4")
    a.plot([3.0], [R["U|T42_3.0"][key]], "^", color=GREY, label="{4,2,skip} r=0.5")
    a.axhline(R["U|A8"][key], color=GREY, ls=":", lw=1, label="A8 (FP weights, INT8 x)")
    a.set_yscale("log"); a.set_xlabel("fetched bits per weight"); a.set_title(title, fontsize=10)
    a.set_xticks([2, 2.5, 3, 3.5, 4]); a.grid(alpha=.3, which="both", lw=.5)
ax[0].set_ylabel("KL to FP (nats/token, log)")
ax[1].legend(fontsize=8, loc="lower left", bbox_to_anchor=(0.0, 0.07))
fig.suptitle("R6.2  Qwen3-0.6B, uniform formats (measured, real weights)", fontsize=11)
fig.tight_layout(); fig.savefig("R6_2_uniform_formats.png", dpi=170); plt.close(fig)

# ---- R6_4: per-type plans vs uniform at equal fetch budget ----
plans = [("B 2.5", [k for k in R if k.startswith("J|type|h0|B2.5|cap8.0")][0], "U|S2.5"),
         ("B 3.0", [k for k in R if k.startswith("J|type|h0|B3.0|cap8.0")][0], "U|N3.0"),
         ("B 3.5", [k for k in R if k.startswith("J|type|h0|B3.5|cap8.0")][0], "U|N3.5"),
         ("B 3.0, cap 5", [k for k in R if k.startswith("J|type|h0|B3.0|cap5.0")][0], "U|S3.0")]
fig, ax = plt.subplots(1, 3, figsize=(10, 3.4), sharey=True)
for a, key, title in ((ax[0], "kl_h0", "wiki H0 (fit)"), (ax[1], "kl_h1", "wiki H1 (held-out)"), (ax[2], "kl_code", "code (shift)")):
    x = range(len(plans)); w = .38
    a.bar([i - w / 2 for i in x], [R[u][key] for _, _, u in plans], w, color="white", edgecolor=ORANGE, hatch="//", label="best uniform")
    a.bar([i + w / 2 for i in x], [R[p][key] for _, p, _ in plans], w, color=TEAL, edgecolor="black", lw=.5, label="per-type plan")
    a.axhline(R["U|I4"][key], color=MAROON, ls="--", lw=1, label="dense INT4 (4 b)")
    a.set_xticks(list(x)); a.set_xticklabels([n for n, _, _ in plans], fontsize=8); a.set_title(title, fontsize=10)
    a.grid(axis="y", alpha=.3, lw=.5)
ax[0].set_ylabel("KL to FP (nats/token)"); ax[2].legend(fontsize=8)
fig.suptitle("R6.4  Per-type allocation vs uniform (measured, real Qwen3-0.6B weights)", fontsize=11)
fig.tight_layout(); fig.savefig("R6_4_allocation.png", dpi=170); plt.close(fig)
print("wrote R6_2_uniform_formats.png, R6_4_allocation.png")
