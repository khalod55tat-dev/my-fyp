"""Run 37 charts: R37_2 (job cycles by phase, RMSNorm cycles per token) and R37_3 (verification matrix, sum-order
numerics, Yosys resources). Reads analysis.json, sv_results_*.txt, synth/synth_summary.txt.
usage (repo root): python3 sim/2026-12-24_run37_vu_rmsnorm/charts.py"""
import json, os, re
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11, "hatch.linewidth": 0.6})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#9a9a9a"
A = json.load(open(os.path.join(H, "analysis.json")))


def phases(nv, nb, total):
    sq = 8 * nb + 13; tr = 4 * (nv + 8); out = nv * nb + 9; return [sq, tr, total - sq - tr - out, out]


# ---------------------------------------------------------------- R37_2
fig, ax = plt.subplots(1, 2, figsize=(13, 4.2), gridspec_kw=dict(width_ratios=[1.15, 1]))
rj = A["real_job_cycles"]; mj = A["model_job_cycles"]
rows = [("1 × 1 024\n(input / post norm)", phases(1, 64, rj["d1024_one_vector"]), mj["d1024"]),
        ("8 × 128\n(8 q or k heads)", phases(8, 8, rj["d128_eight_heads"]), mj["heads24"] / 3)]
labs = ["SQ (h·h, lane sums)", "TREE (8-4-2-1)", "SCAL (rsqrt)", "OUT ((h·r)·g)"]
cols = [TEAL, MAROON, GREY, ORANGE]; hat = ["//", "", "xx", "\\\\"]
for i, (nm, ph, mod) in enumerate(rows):
    left = 0
    for k, v in enumerate(ph):
        ax[0].barh(i, v, left=left, color="white", edgecolor=cols[k], hatch=hat[k], lw=1.3, label=labs[k] if i == 0 else None)
        if v > 40: ax[0].text(left + v / 2, i, str(v), ha="center", va="center", fontsize=10)
        left += v
    ax[0].text(left + 8, i, f"{left} cycles [sim]", va="center", fontsize=10.5)
    ax[0].plot([mod, mod], [i - 0.38, i + 0.38], color="k", lw=1.5, ls="--")
    ax[0].text(mod, i + 0.45, f"Run-11 model {mod:.0f}", ha="center", fontsize=9.5)
ax[0].set_yticks([0, 1]); ax[0].set_yticklabels([r[0] for r in rows]); ax[0].set_xlim(0, 900); ax[0].invert_yaxis()
ax[0].set_xlabel("cycles at 250 MHz, start → done"); ax[0].set_title("(a) one RMSNorm job on bs_vu_norm, by phase", fontsize=12)
ax[0].legend(fontsize=9, loc="lower right", frameon=False)
T = A["token"]; names = [("model_run11", "Run-11 model"), ("rtl_standalone", "RTL as built"), ("rtl_fused_sq", "RTL, SQ fused\ninto producer [est]")]
v = [T[n]["per_token"] / 1e3 for n, _ in names]
b = ax[1].bar(range(3), v, color="white", edgecolor=[GREY, ORANGE, TEAL], hatch="//", lw=1.5)
for i, (n, _) in enumerate(names):
    ts = T[n].get("tok_s", 62.2)
    ax[1].text(i, v[i] + 1.2, f"{v[i]:.1f} k cycles\n{T[n]['ms']:.3f} ms\n{ts:.2f} tok/s", ha="center", fontsize=10)
ax[1].set_xticks(range(3)); ax[1].set_xticklabels([l for _, l in names]); ax[1].set_ylim(0, max(v) * 1.45)
ax[1].set_ylabel("RMSNorm cycles per token (k)"); ax[1].set_title("(b) all RMSNorms of one Qwen3-0.6B token (28 layers + final)", fontsize=12)
for a in ax: a.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(os.path.join(H, "R37_2_vu_norm_cycles.png"), dpi=170); plt.close()

# ---------------------------------------------------------------- R37_3
def faults(path):
    m = {}
    for l in open(path):
        r = re.match(r"(PASS|FAIL) vectors/(\S+):.* (\d+) errors \(FAULT (\d+)\)", l)
        if r: m[(r.group(2), int(r.group(4)))] = (r.group(1), int(r.group(3)))
    return m
fi, fv = faults(os.path.join(H, "sv_results_icarus.txt")), faults(os.path.join(H, "sv_results_verilator.txt"))
cases = ["syn_edge", "syn_rand1", "syn_rand2", "real"]
fig, ax = plt.subplots(1, 3, figsize=(14, 4.3), gridspec_kw=dict(width_ratios=[1.35, 0.9, 1]))
ok = 0
for i, c in enumerate(cases):
    for f in range(6):
        a, b = fi.get((c, f)), fv.get((c, f))
        good = a and b and a[0] == b[0] and ((f == 0 and a[0] == "PASS") or (f > 0 and a[0] == "FAIL"))
        ok += bool(good)
        ax[0].add_patch(plt.Rectangle((f, i), 0.94, 0.9, facecolor=("#e6f3e6" if good else "#f8d0c8"), edgecolor="k", lw=0.6))
        ax[0].text(f + 0.47, i + 0.45, ("PASS" if f == 0 else f"FAIL\n{a[1]}") if a else "?", ha="center", va="center", fontsize=9)
ax[0].set_xlim(0, 6); ax[0].set_ylim(4, 0); ax[0].set_xticks(np.arange(6) + 0.47)
ax[0].set_xticklabels(["F0 (real\nbuild)", "F1 tree\norder", "F2 no\nNewton", "F3 no\neps", "F4 stale\nacc", "F5 ROM\nodd bit"], fontsize=9)
ax[0].set_yticks(np.arange(4) + 0.45); ax[0].set_yticklabels(cases)
ax[0].set_title(f"(a) Icarus = Verilator verdicts, {ok} / 24 as expected\n(numbers = wrong y beats, Icarus)", fontsize=11.5)
O = A["order"]; gl = ["real d 1 024", "random d 1 024"]; ks = ["real_d1024", "random_d1024"]
x = np.arange(2)
ax[1].bar(x - 0.18, [O[k]["ss_rel_err_spec_max"] * 1e7 for k in ks], 0.34, color="white", edgecolor=TEAL, hatch="//", label="A3 lane order (16)")
ax[1].bar(x + 0.18, [O[k]["ss_rel_err_inter_max"] * 1e7 for k in ks], 0.34, color="white", edgecolor=ORANGE, hatch="\\\\", label="16 × 8 interleaved")
ax[1].set_xticks(x); ax[1].set_xticklabels(gl); ax[1].set_ylabel("max |ss / ss_f64 - 1|  (x 1e-7)")
ax[1].set_title("(b) sum order: both near fp32 precision\n[meas]; y differs ≤ %d ulp" % max(O[k]["y_ulp_spec_vs_inter_max"] for k in ks), fontsize=11.5)
ax[1].legend(fontsize=9, frameon=False)
ax[2].axis("off")
syn = open(os.path.join(H, "synth", "synth_summary.txt")).read() if os.path.exists(os.path.join(H, "synth", "synth_summary.txt")) else ""
def g(p):
    r = re.search(p, syn); return int(r.group(1)) if r else 0
lut = sum(g(rf"LUT{k} (\d+)") for k in range(1, 7)); ff = sum(g(rf"{k} (\d+)") for k in ("FDRE", "FDCE", "FDPE", "FDSE"))
dep = g(r"Longest topological path in \S+ \(length=(\d+)\)")
txt = ("(c) Yosys 0.33 estimate (not Vivado)\n\n"
       f"LUT      {lut:,}\nFF       {ff:,}\nDSP48E2  {g(r'DSP48E2 (\d+)')}\nRAM32M16 {g(r'RAM32M16 (\d+)')}\nCARRY4   {g(r"CARRY4 (\d+)")}\n"
       f"LUT levels {dep} (products as DSP)\n\n34 fp32 multipliers (16 lanes × 2 + 2 scalar)\n17 fp32 adders, rsqrt ROM 256 × 32")
ax[2].text(0.02, 0.98, txt, va="top", family="Liberation Mono", fontsize=10.5)
for a in ax[:2]: a.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(os.path.join(H, "R37_3_vu_norm_verif.png"), dpi=170); plt.close()
json.dump(dict(lut=lut, ff=ff, dsp=g(r"DSP48E2 (\d+)"), ram32m16=g(r"RAM32M16 (\d+)"), carry4=g(r"CARRY4 (\d+)"), levels=dep, verdict_ok=ok),
          open(os.path.join(H, "synth_parsed.json"), "w"), indent=1)
print("charts ok", lut, ff, dep, ok)
