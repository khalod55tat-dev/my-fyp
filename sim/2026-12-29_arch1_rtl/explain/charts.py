"""Charts C1 to C5 for the explanation, drawn from the result files of the two study folders (nothing typed in except the labels and today's time split)."""
import json, os, re, sys, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); ST = f"{HERE}/../../2026-12-29_arch1_energy_basis"; OUT = f"{HERE}/charts"; os.makedirs(OUT, exist_ok=True)
TEAL, OR, MA, G, INK = "#1b8db6", "#f2603d", "#a0526e", "#d9d9d9", "#333333"
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 12, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#888888", "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK, "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left"})
J = lambda f: json.load(open(f"{ST}/{f}")); wiki = lambda r: np.mean([r[w]["kl"] for w in ("wiki0", "wiki1", "wiki2")])
def save(f, n): f.savefig(f"{OUT}/{n}.png", dpi=200, bbox_inches="tight", facecolor="white"); plt.close(f)
kl, kk, kh, sp = J("kl.json"), J("kl_k.json"), J("kl_hw.json"), J("speed.json")
# C1 quality against bits
f, a = plt.subplots(figsize=(7.2, 3.9)); a.grid(axis="y", color="#eeeeee"); a.set_axisbelow(True)
new = [(1, 2.7, wiki(kh["raw:lad:2.7:x9:hw"])), (2, 3.2, wiki(kh["raw:lad:3.2:x9:K=2:hw"])), (4, 3.5, wiki(kh["raw:lad:3.5:x9:K=4:hw"])), (8, 3.7, wiki(kh["raw:lad:3.7:x9:K=8:hw"]))]
a.plot([b for _, b, _ in new], [k for *_, k in new], "-o", color=OR, lw=2, ms=9, mec="white", mew=1.5, label="shared ladder (new)")
for K, b, k in new: a.annotate(f"{K} token{'s' * (K > 1)}\n{k:.3f}", (b, k), (0, -12), textcoords="offset points", ha="center", va="top", fontsize=11)
o1, o4, i4 = wiki(kl["raw:old:3.0"]), wiki(kk["raw:old:3.5:K=4"]), wiki(kl["raw:I4"])
a.plot([3.0], [o1], "s", color=TEAL, ms=10, mec="white", mew=1.5, label="today's rule {8, 4, skip}"); a.plot([3.5], [o4], "s", color=TEAL, ms=10, mec="white", mew=1.5); a.plot([4.0], [i4], "D", color=MA, ms=10, mec="white", mew=1.5, label="plain INT4, no steering")
a.annotate(f"today, 1 token\n{o1:.3f}", (3.0, o1), (0, 10), textcoords="offset points", ha="center", fontsize=11); a.annotate(f"today's rule, 4 tokens\n{o4:.3f}", (3.5, o4), (0, 10), textcoords="offset points", ha="center", fontsize=11); a.annotate(f"any number of tokens\n{i4:.3f}", (4.0, i4), (-10, 0), textcoords="offset points", ha="right", va="center", fontsize=11)
a.set(xlim=(2.4, 4.15), ylim=(0.08, .56), xlabel="bits read per weight, for all tokens of the pass together", ylabel="KL to full precision (lower is better)"); a.legend(frameon=False, loc="upper left", fontsize=11); save(f, "C1_quality_vs_bits")
# C2 bits per token
f, a = plt.subplots(figsize=(7.2, 2.7)); v = [("today", 3.0)] + [(f"{K} token{'s' * (K > 1)} per read", b / K) for K, b, _ in new]; y = np.arange(len(v))[::-1]
a.barh(y, [x for _, x in v], height=.62, color=[TEAL] + [OR] * 4)
for yy, (_, x) in zip(y, v): a.text(x + .04, yy, f"{x:.2f}", va="center", fontsize=12)
a.set_yticks(y, [n for n, _ in v]); a.set(xlim=(0, 3.4), xlabel="weight bits read per weight and per token"); save(f, "C2_bits_per_token")
# C3 one user by task
f, a = plt.subplots(figsize=(7.2, 3.6)); e = sp["spec|1|4|n1"]["each"]; nm = dict(rewrite="correct a text", extract="extract data as JSON", code_edit="edit given code", qa_text="answer from a text", summarise="summarise a text", chat="travel plan", code_new="write new code", explain="explain a topic")
it = sorted(e.items(), key=lambda t: t[1]); y = np.arange(len(it)); a.barh(y, [v for _, v in it], height=.62, color=OR); t0 = sp["today"]["1"]; av = sp["spec|1|4|n1"]["tok_s"]
for yy, (_, v) in zip(y, it): a.text(v + 2, yy, f"{v:.0f}", va="center")
a.axvline(t0, color=TEAL, lw=2); a.text(t0 - 2, len(it) - .35, f"today {t0:.0f}", color=INK, ha="right", va="bottom"); a.axvline(av, color=INK, lw=1.2, ls="--"); a.text(av + 2, len(it) - .35, f"average {av:.0f}", va="bottom")
a.set_yticks(y, [nm[k] for k, _ in it]); a.set(xlim=(0, 172), ylim=(-.6, len(it) + .3), xlabel="tokens per second, one user, up to 4 tokens per read"); save(f, "C3_one_user_by_task")
# C4 time per pass
f, a = plt.subplots(figsize=(7.2, 2.9)); br = sp["1|plane"]; today = dict(engine=11.35, head=2.66, attention=1.90, vu_elem=.17); rows = [("today: 1 token", today, 1, 16.08)] + [(f"new: {K} token{'s' * (K > 1)}", br[str(K)]["br"], K, br[str(K)]["ms"]) for K in (1, 2, 4)]
y = np.arange(4)[::-1]; left = np.zeros(4)
for key, lab, col in (("engine", "layer weights", TEAL), ("head", "LM head weights", OR), ("attention", "KV cache", MA), ("vu_elem", "vector steps", "#7a7a7a")):
    v = np.array([r[1][key] for r in rows]); a.barh(y, v, left=left, height=.58, color=col, label=lab, edgecolor="white", linewidth=1.5); left += v
for yy, t, (_, _, K, ms) in zip(y, left, rows): a.text(t + .3, yy, f"{ms:.1f} ms" + (f" = {ms / K:.2f} per token" if K > 1 else ""), va="center")
a.set_yticks(y, [r[0] for r in rows]); a.set(xlim=(0, 27), xlabel="time of one pass, one DDR4 channel, context 512 (ms)"); a.legend(frameon=False, ncol=4, loc="lower left", bbox_to_anchor=(-.02, 1.0), fontsize=11, handlelength=1, columnspacing=1.2); save(f, "C4_time_per_pass")
# C5 lane size
s = open(f"{HERE}/../synth/sizes.txt").read(); g = lambda t: int(re.search(re.escape(t) + r"\s+LUT\s+(\d+)", s)[1]); rows = [("today, 1 token", g("today: lanes (one of 4)"), None), ("new, 1 token: first version", 6412, None)] + [(f"new, {K} token{'s' * (K > 1)}: optimised", g(n), g(f"lanes K={K}, no hand mapping")) for K, n in ((1, "lanes K=1 (one of 4)"), (2, "lanes K=2 "), (4, "lanes K=4 "))]
f, a = plt.subplots(figsize=(7.2, 2.9)); y = np.arange(5)[::-1]
for yy, (n, v, w) in zip(y, rows):
    if w: a.barh(yy, w, height=.58, color="#fbd0c4")
    a.barh(yy, v, height=.58, color=TEAL if n.startswith("today") else OR); a.text((w or v) + 150, yy, f"{v:,}".replace(",", " ") + (f"  ({w:,} without hand mapping)".replace(",", " ") if w else ""), va="center")
a.set_yticks(y, [r[0] for r in rows]); a.set(xlim=(0, 19500), xlabel="LUTs of one lane block (the engine has four), Yosys estimate"); save(f, "C5_lane_size")
print({k: round(v, 3) for k, v in dict(o1=o1, o4=o4, i4=i4).items()}, new)
