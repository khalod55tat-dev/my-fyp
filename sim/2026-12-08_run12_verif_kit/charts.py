"""Run 12 charts (matplotlib, Liberation Serif, teal / orange / maroon, hatched bars).
R12_2_head_ranking.png : two-pass head with 4 ways of ranking pass 1 (KL + FP-argmax recall) [meas]
R12_3_tracker.png      : top-K tracker on real screens: cumulative replacements vs row, FIFO depth vs stalls [sim]
R12_4_axi.png          : clocked AXI testbenches: engine port utilisation per case/profile and STREAM staging sweep [sim, Icarus]
usage (repo root): python3 sim/2026-12-08_run12_verif_kit/charts.py  (after head_tracker.py, tracker_timing.py, sv/run_sv.sh)"""
import os, sys, re, json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11, "hatch.linewidth": 0.8})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#8a8a8a"
H = json.load(open(f"{HERE}/head_results.json"))
# ---------------- R12_2
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
lab = {"E": "exact\nS_i·y_int", "F": "fp32 key\n(fallback)", "N": "y_int only\n(A3 as written)", "U": "uniform S\n(Run-12 rule)"}
xs = np.arange(4); w = 0.36
for k, (K, col, hat) in enumerate(((32, TEAL, "//"), (128, ORANGE, "\\\\"))):
    kl = [H[f"{v}{K}"]["kl"] for v in "EFNU"]; rc = [100 * (1 - H[f"{v}{K}"]["rec"]) for v in "EFNU"]
    ax[0].bar(xs + (k - .5) * w, kl, w, color="white", edgecolor=col, hatch=hat, label=f"K = {K}")
    ax[1].bar(xs + (k - .5) * w, rc, w, color="white", edgecolor=col, hatch=hat, label=f"K = {K}")
    for x, v in zip(xs + (k - .5) * w, kl): ax[0].text(x, v + 2e-4, f"{v:.4f}", ha="center", fontsize=8, rotation=90)
    for x, v in zip(xs + (k - .5) * w, rc): ax[1].text(x, v + .05, f"{v:.1f}", ha="center", fontsize=9)
ax[0].axhline(H["A8_full"]["kl"], color=MAROON, ls="--", lw=1); ax[0].text(-0.45, H["A8_full"]["kl"] - 9e-4, "full INT8 head (64 pos.)", color=MAROON, fontsize=8, ha="left", bbox=dict(fc="white", ec="none", pad=0.5))
for a in ax: a.set_xticks(xs); a.set_xticklabels([lab[v] for v in "EFNU"], fontsize=9); a.legend(frameon=False, fontsize=9)
ax[0].set_ylabel("KL(FP ‖ merged logits)"); ax[0].set_ylim(0, 0.016); ax[0].set_title("(a) two-pass head quality by pass-1 ranking", fontsize=11)
ax[1].set_ylabel("FP argmax NOT in the pass-1 set (%)"); ax[1].set_title("(b) recall miss", fontsize=11); ax[1].set_ylim(0, 3.5)
fig.text(0.01, 0.0, f"[meas] real Qwen3-0.6B tied head (151 936 × 1024), N3.0 screen with the golden front-end, {H['positions']} positions (wiki + code), FP layers.", fontsize=8.5)
fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(f"{HERE}/R12_2_head_ranking.png", dpi=170); plt.close(fig)
# ---------------- R12_3
d = np.load(f"{ROOT}/work/run12/screen16.npz"); T = json.load(open(f"{HERE}/tracker_timing.json"))
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
for t, c in ((0, TEAL), (20, MAROON), (40, ORANGE)):
    y = d[f"yu{t}"]; _, ok = A.topk_key(y); v = ok.astype(np.float64) - np.arange(len(ok)) * 1e-9
    import heapq; hp = list(v[:128]); heapq.heapify(hp); cnt = np.zeros(len(v))
    for j in range(128, len(v)):
        if v[j] > hp[0]: heapq.heapreplace(hp, v[j]); cnt[j] = 1
    ax[0].plot(np.arange(len(v)) / 1024, np.cumsum(cnt), color=c, lw=1.4, label=f"real token {t}")
rng = np.random.default_rng(0); v = rng.random(len(v)); hp = list(v[:128]); heapq.heapify(hp); cnt = np.zeros(len(v))
for j in range(128, len(v)):
    if v[j] > hp[0]: heapq.heapreplace(hp, v[j]); cnt[j] = 1
ax[0].plot(np.arange(len(v)) / 1024, np.cumsum(cnt), color=GREY, ls="--", lw=1.2, label="random order (A3 estimate)")
ax[0].set_xlabel("tile (1024 rows) of the 149-tile head"); ax[0].set_ylabel("replacements after the fill (K = 128)"); ax[0].legend(frameon=False, fontsize=9)
ax[0].set_title("(a) where the tracker inserts", fontsize=11)
tb = T["table"]; fd = [4, 8, 16, 32]
st8 = [tb[f"uniformS K128 fifo{f} c8"]["stall_cycles"][1] for f in fd]
ax[1].bar(np.arange(4) - .18, st8, .36, color="white", edgecolor=TEAL, hatch="//", label="heap insert 8 cycles")
st16 = tb["uniformS K128 fifo16 c16"]["stall_cycles"][1]
ax[1].bar([2 + .18], [st16], .36, color="white", edgecolor=ORANGE, hatch="\\\\", label="heap insert 16 cycles")
ax[1].axhline(6443, color=MAROON, ls="--", lw=1); ax[1].text(-.4, 6443 + 150, "one tile period (6 443 cycles): stalls hidden below it", color=MAROON, fontsize=8.5)
ax[1].set_xticks(range(4)); ax[1].set_xticklabels([f"FIFO {f}" for f in fd]); ax[1].set_ylabel("reduce stall cycles / token (max of 16)")
ax[1].set_ylim(0, 7600); ax[1].legend(frameon=False, fontsize=9, loc="upper left", bbox_to_anchor=(0.0, 0.92)); ax[1].set_title("(b) insert FIFO depth vs reduce stalls", fontsize=11)
fig.text(0.01, 0.0, "[sim] behavioural tracker (golden topk_tracker) on 16 real N3.0 head screens; 4 rows/cycle from the reduce; result = reference sort in every run.", fontsize=8.5)
fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(f"{HERE}/R12_3_tracker.png", dpi=170); plt.close(fig)
# ---------------- R12_4 (needs sv_results.txt)
p = f"{HERE}/sv/sv_results.txt"
if os.path.exists(p):
    L = open(p).read().split("\n"); eng = {}; stg = {}
    for l in L:
        m = re.match(r"tb_engine_axi (\S+) seed \d+ PAR (\d+) PRV (\d+) PRR \d+ LAT (\d+)-(\d+) OUT (\d+) FAULT 0: .* port util (\d+) %.*PASS", l)
        if m:
            prof = {"90": "nominal", "50": "harsh", "100": "ideal"}[m.group(2)] + (" O=4" if m.group(6) == "4" else "")
            eng.setdefault(m.group(1), {}).setdefault(prof, []).append(int(m.group(7)))
        m = re.match(r"tb_stream_axi stream_long seed \d+ STG (\d+) PVU (\d+) PAR (\d+) PRV (\d+) LAT (\d+)-(\d+) .* eff (\d+\.\d+), 0 mismatches -> PASS", l)
        if m and m.group(3) in ("90", "100"):
            prof = ("fixed 280 ns" if m.group(5) == "70" else "jitter 80-1600 ns") if m.group(3) == "100" else ("nominal" + (", VU 90 %" if m.group(2) == "90" else ""))
            stg.setdefault(prof, {}).setdefault(int(m.group(1)), []).append(float(m.group(7)))
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 3.9))
    cases = list(eng); profs = ["ideal", "nominal", "nominal O=4", "harsh"]; cols = [TEAL, ORANGE, MAROON, GREY]; hats = ["", "//", "xx", "\\\\"]
    for k, pr in enumerate(profs):
        vals = [np.mean(eng[c].get(pr, [0])) for c in cases]
        ax[0].bar(np.arange(len(cases)) + (k - 1.5) * .2, vals, .2, color="white", edgecolor=cols[k], hatch=hats[k], label=pr)
    ax[0].set_xticks(range(len(cases))); ax[0].set_xticklabels([c.replace("_", "\n", 1) for c in cases], fontsize=7.5)
    ax[0].set_ylabel("port utilisation (% of 4 beats/cycle)"); ax[0].set_ylim(0, 100); ax[0].legend(frameon=False, fontsize=8, ncol=2)
    ax[0].set_title("(a) engine read path: all PASS, bit-exact", fontsize=11)
    for k, (pr, c) in enumerate(zip(stg, cols)):
        xs = sorted(stg[pr]); ax[1].plot(xs, [np.mean(stg[pr][x]) for x in xs], marker="os^D"[k], color=c, label=pr)
    ax[1].set_xticks([1, 2, 4]); ax[1].set_xlabel("staging slots of 256 B per slice"); ax[1].set_ylabel("VU words / cycle (1.0 = 64 B/cycle)")
    ax[1].set_ylim(0, 1.05); ax[1].legend(frameon=False, fontsize=8); ax[1].set_title("(b) STREAM: in-order drain vs staging depth", fontsize=11)
    fig.text(0.01, 0.0, "[sim, Icarus 12] clocked testbenches against a randomised AXI read-slave BFM (random ARREADY / latency / RVALID / RREADY); a stress model, not the KV260's PS.", fontsize=8.5)
    fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(f"{HERE}/R12_4_axi.png", dpi=170); plt.close(fig)
    json.dump(dict(engine_util=eng, stream_eff=stg), open(f"{HERE}/sv_summary.json", "w"), indent=1)
print("charts done")
