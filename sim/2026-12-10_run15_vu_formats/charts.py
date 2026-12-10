"""Run 15 charts (house palette, Liberation Serif, hatched bars).
R15_2_vu_variants.png : mean KL to the FP model per VU variant (study_results.json) [meas]
R15_3_sfu_error.png   : SFU relative error (sfu_check.json) [meas]
R15_4_op_budget.png   : per-op relative error of the golden VU vs float64 on the real decode step (token_case.json) [meas]
usage: python3 sim/2026-12-10_run15_vu_formats/charts.py"""
import os, json, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 12})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#8a8a8a"
R = json.load(open(f"{HERE}/study_results.json"))
LAB = {"A_ideal": "ideal VU\n(FP K/V,\nRuns 6–14)", "B_spec": "draft spec\n(INT8 K/V\nper pos)", "B3_spec_ksm10": "spec +\nK smoothing\n(adopted)",
       "B2_spec_ksm05": "K smoothing\nα = 0.5", "D_exp6": "draft +\nexp2 ROM 64", "E_bs32": "draft +\nblocks of 32",
       "F_pfp": "draft +\nP·V fp32", "G_bf16": "draft +\nbf16 elem.", "H_fp16": "draft +\nfp16 elem.", "C_fpw": "FPW +\ndraft spec",
       "C2_fpw_qfp": "FPW +\nfp q", "C1_fpw_kvfp": "FPW +\nfp q/K/V", "C4_fpw_ksm10": "FPW + spec\n+ K smooth."}
def agg(v, sets):
    kl = np.concatenate([np.array(R[w][v]["kl"], float) for w in sets if v in R[w]] or [np.array([np.nan])])
    return np.nanmean(kl) if np.isfinite(kl).all() else np.nan
W = [w for w in R]; WIKI = [w for w in W if w.startswith("wiki")]; CODE = [w for w in W if w.startswith("code")]
fig, ax = plt.subplots(figsize=(15, 5.4), dpi=200)
vs = [v for v in LAB if v in R["wiki0"]]
x = np.arange(len(vs))
for k, (sets, c, h, nm) in enumerate(((WIKI, TEAL, "", "WikiText-2 (3 × 512 tokens)"), (CODE, ORANGE, "//", "code (512 tokens)"))):
    vals = [agg(v, sets) for v in vs]
    b = ax.bar(x + (k - .5) * .38, [0 if np.isnan(q) else q for q in vals], .38, color=c, hatch=h, edgecolor="white", label=nm)
    for xi, q in zip(x + (k - .5) * .38, vals):
        ax.text(xi, (0 if np.isnan(q) else q) + .004, "NaN" if np.isnan(q) else f"{q:.3f}", ha="center", va="bottom", fontsize=8.5)
ax.set_xticks(x); ax.set_xticklabels([LAB[v] for v in vs], fontsize=9.5)
ax.set_ylabel("KL(FP model ‖ variant), mean per token"); nn = sum(1 for v in vs if not v.startswith("C")); ax.axvline(nn - .5, color=GREY, lw=.8, ls="--")
ax.set_ylim(0, .34); ax.text(nn - .4, .325, "← N3.0 engine | FP weights (FPW): the VU's own error →", fontsize=10, color="#555")
for s in ("top", "right"): ax.spines[s].set_visible(False)
ax.grid(axis="y", color="#e5e5e5"); ax.set_axisbelow(True); ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.0, 0.93))
ax.set_title("Qwen3-0.6B, real weights: quality of the bit-exact VU formats [meas, teacher-forced, positions 16–510]", fontsize=12.5)
plt.tight_layout(); plt.savefig(f"{HERE}/R15_2_vu_variants.png"); plt.close()

S = json.load(open(f"{HERE}/sfu_check.json"))
items = [("rcp (ROM 256 + Newton)", S["rcp"]["e0"]), ("rsqrt (ROM 2×128 + Newton)", S["rsqrt"]["e0"]), ("exp2 (ROM 256 + linear)", S["exp2_rom8_lin"]),
         ("SiLU (exp2 + rcp)", S["silu"]), ("exp2 ROM 1024, no linear", S["exp2_rom10"]), ("exp2 ROM 64, no linear", S["exp2_rom6"])]
fig, ax = plt.subplots(figsize=(10, 4.2), dpi=200)
y = np.arange(len(items))[::-1]
ax.barh(y + .2, [i[1]["max_rel"] for i in items], .38, color=MAROON, hatch="//", edgecolor="white", label="max relative error")
ax.barh(y - .2, [i[1]["mean_rel"] for i in items], .38, color=TEAL, edgecolor="white", label="mean relative error")
ax.axvline(2 ** -24, color=GREY, ls=":", lw=1); ax.text(2 ** -24 * 1.1, len(items) - .5, "fp32 ½ ulp", fontsize=9, color="#555")
ax.axvline(1 / 254, color=ORANGE, ls="--", lw=1); ax.text(1 / 254 * 1.1, len(items) - .5, "INT8 step/2 at |x|max", fontsize=9, color=ORANGE)
ax.set_xscale("log"); ax.set_yticks(y); ax.set_yticklabels([i[0] for i in items])
for s in ("top", "right"): ax.spines[s].set_visible(False)
ax.legend(frameon=False, loc="lower right", fontsize=10); ax.set_xlabel("relative error vs float64 (log)")
ax.set_title("VU special-function units: accuracy over 2^22–2^24 inputs each [meas]", fontsize=12.5)
plt.tight_layout(); plt.savefig(f"{HERE}/R15_3_sfu_error.png"); plt.close()

if os.path.exists(f"{HERE}/token_case.json"):
    T = json.load(open(f"{HERE}/token_case.json")); Ls = sorted(T, key=lambda k: T[k]["layer"])
    ops = list(T[Ls[0]]["error_budget"])
    fig, ax = plt.subplots(figsize=(12, 4.6), dpi=200); x = np.arange(len(ops)); wd = .8 / len(Ls)
    for i, L in enumerate(Ls):
        ax.bar(x + (i - (len(Ls) - 1) / 2) * wd, [max(T[L]["error_budget"][o], 1e-9) for o in ops], wd,
               color=[TEAL, ORANGE, MAROON][i % 3], hatch=["", "//", ".."][i % 3], edgecolor="white", label=f"layer {T[L]['layer']}")
    ax.set_yscale("log"); ax.set_xticks(x); ax.set_xticklabels([o.replace("_", "\n") for o in ops], fontsize=9.5)
    ax.set_ylabel("relative L2 error vs float64"); ax.legend(frameon=False, ncol=3)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5"); ax.set_axisbelow(True)
    ax.set_title("Error budget of one real decode step (position 299, context 300): each VU op vs float64 on its own inputs [meas]", fontsize=12)
    plt.tight_layout(); plt.savefig(f"{HERE}/R15_4_op_budget.png"); plt.close()
print("charts ok")
