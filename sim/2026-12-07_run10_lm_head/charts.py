"""Run 10 charts (Liberation Serif, palette teal #1b8db6 / orange #f2603d / maroon #a0526e, hatched bars).
R10_2 head quality vs head time (Pareto, FP layers, wiki)   R10_3 two-pass: recall and KL vs K
R10_4 end-to-end tok/s + KL (N3.0 / D4 layers)              R10_5 head-input statistics (per-channel mean |h|)
R10_bytes  bytes / time per token for the S2 v2 storyboard
usage: python3 charts.py  (needs results.json, cycle_results.json, work/run10/h_FP.npz)"""
import os, json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 10})
TE, OR, MA, GR = "#1b8db6", "#f2603d", "#a0526e", "#777777"
R = json.load(open(f"{HERE}/results.json")); res = R["results"]; C = json.load(open(f"{HERE}/cycle_results.json"))
hm = C["head"]["nominal"]; p2 = {int(k): v for k, v in C["p2_est_ms"]["nominal"].items()}
def t_of(v):
    if v.startswith("2P:"):
        s, K = v[3:].split("+"); return hm[s]["ms"] + p2[int(K)]
    return hm[v]["ms"] if v in hm else None
def g(cfg, v, s, k="kl"): return res[f"{cfg}|{v}|{s}"][k]
# ---------- R10_2 Pareto
f, ax = plt.subplots(1, 2, figsize=(11, 4.2))
for a, s in zip(ax, ("wiki", "code")):
    single = ["I8n", "I4", "Hot16", "Hot64", "Hot128", "Dyn6.25", "Dyn12.5", "Dyn25", "N3.0", "N3.5", "N4.0", "N5.0", "S2.0", "S2.5", "S3.0", "S3.5"]
    for v in single:
        c = MA if v.startswith(("N", "Dyn", "Hot")) or v == "I8n" else TE
        a.scatter(t_of(v), g("FP", v, s), c=c, marker="o", s=30, zorder=3); a.annotate(v, (t_of(v), g("FP", v, s)), fontsize=7, xytext=(3, 3), textcoords="offset points")
    for scr, mk in (("I4", "^"), ("S3.0", "s"), ("S2.5", "D"), ("S2.0", "v"), ("N3.0", "P")):
        xs = [t_of(f"2P:{scr}+{K}") for K in (8, 32, 128, 512)]; ys = [g("FP", f"2P:{scr}+{K}", s) for K in (8, 32, 128, 512)]
        a.plot(xs, ys, color=OR, marker=mk, ms=5, lw=1, label=f"two-pass, screen {scr} (K = 8…512)")
    a.axhline(g("FP", "A8", s), color=GR, ls=":", lw=1); a.text(a.get_xlim()[0] if False else 2.6, g("FP", "A8", s) * 1.08, "INT8-x floor (A8, FP weights)", fontsize=7, color=GR)
    a.set_yscale("log"); a.set_xlabel("LM-head time per token, ms [sim, KV260 cycle model]"); a.set_ylabel("KL to FP head, nats [meas]")
    a.set_title(f"({'a' if s == 'wiki' else 'b'}) {s}: head-only error (FP layers)"); a.grid(alpha=.3)
ax[0].legend(fontsize=7, loc="upper right")
plt.tight_layout(); plt.savefig(f"{HERE}/R10_2_head_pareto.png", dpi=160); plt.close()
# ---------- R10_3 recall / KL vs K
f, ax = plt.subplots(1, 2, figsize=(10, 3.8)); Ks = (8, 32, 128, 512)
for scr, c, mk in (("I4", TE, "^"), ("S3.0", OR, "s"), ("S2.5", MA, "D"), ("S2.0", GR, "v"), ("N3.0", "#333333", "P")):
    ax[0].plot(Ks, [100 * g("FP", f"2P:{scr}+{K}", "wiki", "recall") for K in Ks], marker=mk, color=c, label=f"screen {scr}")
    ax[1].plot(Ks, [g("FP", f"2P:{scr}+{K}", "wiki") for K in Ks], marker=mk, color=c, label=f"screen {scr}")
ax[1].axhline(g("FP", "I8n", "wiki"), color="k", ls="--", lw=1); ax[1].text(9, g("FP", "I8n", "wiki") * 1.1, "INT8 head (I8n, today)", fontsize=8)
ax[1].axhline(g("FP", "I4", "wiki"), color=TE, ls=":", lw=1); ax[1].text(9, g("FP", "I4", "wiki") * 1.1, "INT4 head", fontsize=8, color=TE)
for a in ax: a.set_xscale("log", base=2); a.set_xticks(Ks); a.set_xticklabels(Ks); a.set_xlabel("K rows refined at INT8 (pass 2)"); a.grid(alpha=.3)
ax[0].set_ylabel("FP argmax in pass-1 top-K, % [meas]"); ax[0].set_title("(a) recall of the screen (wiki, FP layers)")
ax[1].set_yscale("log"); ax[1].set_ylabel("KL to FP head, nats [meas]"); ax[1].set_title("(b) KL after refinement"); ax[0].legend(fontsize=8)
plt.tight_layout(); plt.savefig(f"{HERE}/R10_3_two_pass.png", dpi=160); plt.close()
# ---------- R10_4 end-to-end
ts = C["tok_s_nominal"]; best = R.get("chosen", "2P:N3.0+128")
rows = [("D4", "I8n", "dense INT4 + INT8 head"), ("D4", "I4", "dense INT4 + INT4 head"), ("D4", "2P:I4+128", "dense INT4 + two-pass head (I4+128)"), ("N3.0", "I8n", "N3.0 + INT8 head (A3.1)"),
        ("N3.0", "I4", "N3.0 + INT4 head"), ("N3.0", best, f"N3.0 + two-pass head ({best[3:]})")]
f, ax = plt.subplots(1, 2, figsize=(11, 3.8))
for k, (L, hv, lab) in enumerate(rows):
    c = TE if L == "D4" else (MA if hv in ("I8n", "I4") else OR)
    ax[0].barh(k, ts[f"{L}|{hv}"], color="white", edgecolor=c, hatch="///", lw=1.5); ax[0].text(ts[f"{L}|{hv}"] + 0.5, k, f"{ts[f'{L}|{hv}']:.1f}", va="center", fontsize=9)
    for j, s in enumerate(("wiki", "code")):
        ax[1].barh(k + (j - .5) * .38, g(L, hv, s), height=.36, color="white", edgecolor=c, hatch=("..." if j else "///"), lw=1.2)
        ax[1].text(g(L, hv, s) * 1.02, k + (j - .5) * .38, f"{g(L, hv, s):.3f}", va="center", fontsize=7)
for a in ax: a.set_yticks(range(len(rows))); a.set_yticklabels([r[2] for r in rows]); a.invert_yaxis(); a.grid(axis="x", alpha=.3)
ax[0].set_xlim(0, 75); ax[0].set_xlabel("tok/s, engine only [sim, nominal DRAM]"); ax[0].set_title("(a) speed")
ax[1].set_xlabel("KL to FP model, nats [meas] (hatched: wiki, dotted: code)"); ax[1].set_title("(b) end-to-end quality"); ax[1].set_yticklabels([])
plt.tight_layout(); plt.savefig(f"{HERE}/R10_4_end_to_end.png", dpi=160); plt.close()
# ---------- R10_5 head-input statistics
h = np.load(f"{ROOT}/work/run10/h_FP.npz"); win = list(h["wiki_win"]); cal = [win.index(w) for w in range(8, 24)]
hc = h["wiki_h"][cal][:, 16:].reshape(-1, 1024); ma = np.abs(hc).mean(0); o = np.argsort(-ma)
f, ax = plt.subplots(1, 2, figsize=(11, 3.4))
ax[0].bar(range(1024), ma, color=TE, width=1.0); ax[0].set_yscale("log"); ax[0].set_xlabel("channel of h (LM-head input)"); ax[0].set_ylabel("mean |h| (calibration)")
for c in o[:5]: ax[0].annotate(str(c), (c, ma[c]), fontsize=7, color=OR)
ax[0].set_title("(a) per-channel mean |h|: a few channels dominate [meas]")
cs = np.cumsum((hc[:, o] ** 2).sum(0)) / (hc ** 2).sum()
ax[1].plot(np.arange(1, 1025), 100 * cs, color=MA); ax[1].set_xscale("log"); ax[1].set_xlabel("top-n channels by mean |h|"); ax[1].set_ylabel("% of Σh² energy")
ax[1].axvline(16, color=GR, ls=":"); ax[1].text(17, 20, f"top 16: {100*cs[15]:.0f} %", fontsize=8); ax[1].grid(alpha=.3); ax[1].set_title("(b) energy concentration [meas]")
plt.tight_layout(); plt.savefig(f"{HERE}/R10_5_hstats.png", dpi=160); plt.close()
# ---------- bytes/time for the S2 v2 storyboard
LAY = C["layers_ms_run9_nominal"]; LMB = {"D4": 223.64, "N3.0": 168.59}
K = int(best.split("+")[1]); scr = best[3:].split("+")[0]
bars = [("dense INT4 + INT8 head", LMB["D4"], hm["I8n"]["MB"], LAY["D4"], hm["I8n"]["ms"]),
        ("N3.0 + INT8 head (A3.1)", LMB["N3.0"], hm["I8n"]["MB"], LAY["N3.0"], hm["I8n"]["ms"]),
        (f"N3.0 + two-pass head ({scr} + K={K})", LMB["N3.0"], hm[scr]["MB"] + K * 1034 / 1e6, LAY["N3.0"], hm[scr]["ms"] + p2[K])]
f, ax = plt.subplots(1, 2, figsize=(14, 3.0))
for k, (lab, lb, hb, lt, ht) in enumerate(bars):
    for a, (x1, x2, u) in zip(ax, ((lb, hb, "MB"), (lt, ht, "ms"))):
        a.barh(k, x1, color="white", edgecolor=TE, hatch="///", lw=1.3); a.barh(k, x2, left=x1, color="white", edgecolor=OR, hatch="xx", lw=1.3)
        a.text(x1 + x2 + 3 * (1 if u == "MB" else .1), k, f"{x1 + x2:.1f} {u}" + (f"  ({1e3/(x1+x2):.1f} tok/s)" if u == "ms" else ""), va="center", fontsize=9)
for a, t in zip(ax, ("weight bytes per token (layers ///, LM head xx)", "time per token, engine only [sim]")):
    a.set_yticks(range(3)); a.set_yticklabels([b[0] for b in bars]); a.invert_yaxis(); a.set_title(t, fontsize=10); a.grid(axis="x", alpha=.3)
ax[0].set_xlim(0, 450); ax[1].set_xlim(0, 30); ax[1].set_yticklabels([])
plt.tight_layout(); plt.savefig(f"{HERE}/R10_bytes.png", dpi=160); plt.close(); print("charts ok")
