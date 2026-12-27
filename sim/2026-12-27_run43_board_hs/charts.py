"""Run 43 chart R43_2: (a) real L13 o cycles by tile height through the board layer (three memory timings) and in the Run-41
Icarus bench; (b) FAULT 17 (drain always 256 addresses) cycles / reference per job and the 1.03 budget; (c) check summary.
usage: python3 sim/2026-12-27_run43_board_hs/charts.py   (after analyse.py)"""
import os, json
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
D = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(os.path.join(D, "analysis.json")))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
fig, ax = plt.subplots(1, 3, figsize=(16, 4.8), gridspec_kw={"width_ratios": [1.1, 1.5, 1.0]})
H = [1024, 512, 256, 128]
for t, c, m, hat in (("fast", TEAL, "o", "//"), ("nominal", ORANGE, "s", "\\\\"), ("harsh", MAROON, "^", "xx")):
    y = [A["jobs"][f"en.13.o.t1.N3.0.hs{i}|{t}"]["cycles"] for i in range(4)]
    ax[0].plot(range(4), y, marker=m, color=c, label=f"board layer, {t}")
ic = [A["icarus_L13o"][str(h)] for h in H]
ax[0].plot(range(4), ic, marker="D", color="black", ls="--", label="Run 41 Icarus, Run-12 BFM")
ax[0].set_xticks(range(4)); ax[0].set_xticklabels([str(h) for h in H]); ax[0].set_xlabel("tile height h (rows)")
ax[0].set_ylabel("cycles (one engine)"); ax[0].set_title("(a) real Qwen3-0.6B L13 o, N3.0 [sim]"); ax[0].legend(fontsize=9); ax[0].grid(alpha=.3)
# (b)
cases = [c for c in A["cases"] if "hs0" not in c]
xs = range(len(cases)); w = 0.27
for k, (t, c, hat) in enumerate((("fast", TEAL, "//"), ("nominal", ORANGE, "\\\\"), ("harsh", MAROON, "xx"))):
    r = [A["f17_ratio"][f"{cc}|{t}"] for cc in cases]
    ax[1].bar([x + (k - 1) * w for x in xs], [v - 1 for v in r], w, bottom=1, color="white", edgecolor=c, hatch=hat, label=t)
ax[1].axhline(1.03, color="black", ls="--", lw=1); ax[1].text(-0.5, 1.04, "budget 1.03", ha="left", fontsize=9)
ax[1].set_xticks(list(xs)); ax[1].set_xticklabels([c.replace("syn_", "").replace("en.", "").replace(".t1", "") for c in cases], rotation=70, fontsize=8)
ax[1].set_ylabel("FAULT 17 cycles / reference"); ax[1].set_ylim(0.95, 1.5)
ax[1].set_title(f"(b) performance fault: {A['f17_tol103']['over_hs']} / {A['n_hs_jobs']} jobs over 1.03, results bit-exact"); ax[1].legend(fontsize=9); ax[1].grid(axis="y", alpha=.3)
# (c)
ax[2].axis("off")
rows = [("Run-41 cases bit-exact", f"{A['n_pass']} / {A['n_jobs']} jobs"),
        ("h 1 024 cycles vs 24 Dec", f"{A['base_pass']} / {A['base_jobs']} identical"),
        ("bs_dcheck vs C++ ref", "20 M, 0 wrong"), ("  of them h < 1 024 accepted", "1.91 M"),
        ("dcheck with hs ignored", "FAIL (as planted)"), ("FAULT 16 (router)", f"{A['f16']['fail_hs']} / {A['n_hs_jobs']} wrong y"),
        ("shell fault 10", f"{A['inj10']} / 3 caught"), ("bus / host fault suite", "PASS"),
        ("Yosys bs_dcheck [est]", "754 → 778 LUT, 13 levels")]
for i, (a, b) in enumerate(rows):
    ax[2].text(0.0, 0.95 - i * 0.1, a, fontsize=11, transform=ax[2].transAxes)
    ax[2].text(0.62, 0.95 - i * 0.1, b, fontsize=11, transform=ax[2].transAxes, color=TEAL if "FAIL" not in b else ORANGE)
ax[2].set_title("(c) checks [sim / est]")
fig.tight_layout(); fig.savefig(os.path.join(D, "R43_2_board_hs.png"), dpi=170); print("ok")
