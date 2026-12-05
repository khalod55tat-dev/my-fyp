"""Run 3 analysis + charts (Zafri palette, Liberation Serif). Reads r3_results.jsonl."""
import json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11, "hatch.linewidth": 0.8})
TEAL, TEAL_D, ORANGE, ORANGE_L, CRIMSON, MAROON, PURPLE, GREEN = "#1b8db6", "#0d6f8c", "#f2603d", "#f7a48c", "#c8174e", "#6b1030", "#9b3fe0", "#1d8c2a"
R = [json.loads(l) for l in open("r3_results.jsonl")]
PEAK = {"ddr3_1600": 3200, "ddr3_800": 1600, "ddr4_2400x64": 19200}          # MB/s
TCK = {"ddr3_1600": 1.25, "ddr3_800": 2.5, "ddr4_2400x64": 1 / 1.2}         # ns per controller cycle
def get(p, m, B, r, C, th):
    for x in R:
        if x["plat"] == p and x["mode"] == m and x["B"] == B and x["r"] == r and x["C"] == C and x["theta"] == th: return x
LAB = {("dense4", 4.0, None): "Dense INT4", ("T4S", 3.0, None): "{4,skip} B=3", ("T4S", 2.0, None): "{4,skip} B=2",
       ("T4S", 1.0, None): "{4,skip} B=1", ("T42S", 2.0, 0.5): "{4,2,skip} B=2", ("N84sep", 3.0, 0.05): "Nested-sep B=3",
       ("N84intl", 3.0, 0.05): "Nested-intl B=3", ("N84sep", 3.5, 0.1): "Nested-sep B=3.5", ("N84intl", 3.5, 0.1): "Nested-intl B=3.5",
       ("N84sep", 4.0, 0.15): "Nested-sep B=4", ("N84intl", 4.0, 0.15): "Nested-intl B=4"}
def row(p, k, C, th):
    m, B, r = k; x = get(p, m, B, r, C, th); d = get(p, "dense4", 4.0, None, C, 0)
    ns = x["cycles"] * TCK[p]
    return dict(label=LAB[k], bytes=x["fetch"] / d["fetch"], need=x["need"] / d["fetch"], usable=x["usable"] / x["fetch"],
                time=x["cycles"] / d["cycles"], speedup=d["cycles"] / x["cycles"], bw=x["fetch"] / (ns * 1e-9) / 1e6,
                eff=x["fetch"] / (ns * 1e-9) / 1e6 / PEAK[p], hit=x["row_hits"] / x["num_read_reqs"], txn=x["txn"],
                bpt=x["fetch"] / x["txn"], ns=ns, promo=(x["fetch"] - x["need"]) / max(x["need"], 1), cyc=x["cycles"])
def issue_model(p, k, C, th, t_issue):
    """ESTIMATE: issue-limited AXI front-end, T = max(T_dram, N_txn * t_issue)"""
    m, B, r = k; x = get(p, m, B, r, C, th); return max(x["cycles"] * TCK[p], x["txn"] * t_issue)
if __name__ == "__main__":
    out = {}
    P = "ddr3_1600"
    print("=== Table A: DDR3-1600 x16, C = 256 B, Theta = 0 (Ramulator, real GPT-2 tier maps) ===")
    TA = []
    for k in LAB:
        rw = row(P, k, 256, 0); TA.append(rw)
        print(f"{rw['label']:20s} bytes {rw['bytes']:.3f} time {rw['time']:.3f} speedup {rw['speedup']:.2f} BW {rw['bw']:.0f} MB/s eff {rw['eff']*100:.1f}% hit {rw['hit']*100:.2f}% txn {rw['txn']} B/txn {rw['bpt']:.0f}")
    out["tableA"] = TA
    print("=== Theta sweep (time vs dense; fetched/needed) ===")
    TS = {}
    for C in (64, 256, 1024):
        for k in LAB:
            if k[0] == "dense4": continue
            rs = [row(P, k, C, th) for th in range(5)]
            TS[f"{LAB[k]}|{C}"] = [(r_["time"], r_["bytes"], r_["need"], r_["txn"], r_["eff"]) for r_ in rs]
            print(f"C={C:5d} {LAB[k]:20s} " + "  ".join(f"Θ{t}:{r_['time']:.3f}/{r_['txn']}" for t, r_ in enumerate(rs)))
    out["theta"] = TS
    print("=== Chunk size: efficiency (% of peak) at Theta = 0 ===")
    CE = {}
    for k in LAB:
        CE[LAB[k]] = [row(P, k, C, 0)["eff"] for C in (64, 256, 1024)]
        print(f"{LAB[k]:20s} " + " ".join(f"{e*100:.2f}%" for e in CE[LAB[k]]))
    out["chunk_eff"] = CE
    print("=== Estimated issue-limited model: best Theta (min time) per t_issue ===")
    TI = (0, 10, 20, 40, 80, 160); IM = {}
    for C in (64, 256, 1024):
        for k in LAB:
            if k[0] == "dense4": continue
            best = []
            for ti in TI:
                ts = [issue_model(P, k, C, th, ti) for th in range(5)]
                d = issue_model(P, ("dense4", 4.0, None), C, 0, ti)
                best.append((int(np.argmin(ts)), d / min(ts), d / ts[0]))
            IM[f"{LAB[k]}|{C}"] = best
            print(f"C={C:5d} {LAB[k]:20s} " + "  ".join(f"t{ti}:Θ*={b[0]} S={b[1]:.2f} (Θ0 {b[2]:.2f})" for ti, b in zip(TI, best)))
    out["issue"] = IM
    print("=== Platforms (C = 256 B, Theta = 0 / 2) ===")
    PL = {}
    for p in ("ddr3_800", "ddr3_1600", "ddr4_2400x64"):
        for k in LAB:
            for th in ((0,) if k[0] == "dense4" else (0, 2)):
                rw = row(p, k, 256, th); PL[f"{p}|{LAB[k]}|{th}"] = rw
                print(f"{p:13s} {LAB[k]:20s} Θ{th} speedup {rw['speedup']:.3f} bytes {rw['bytes']:.3f} eff {rw['eff']*100:.1f}% hit {rw['hit']*100:.1f}%")
    out["plat"] = PL
    json.dump(out, open("r3_summary.json", "w"), indent=1, default=float)

    # ---------------- sweep 2 (address mapping, DDR4 C = 64) ----------------
    R2 = [json.loads(l) for l in open("r3_results2.jsonl")]
    def g2(p, mp, m, B, r, C, th):
        for x in R2:
            if (x["plat"], x["mapper"], x["mode"], x["B"], x["r"], x["C"], x["theta"]) == (p, mp, m, B, r, C, th): return x
    print("=== Sweep 2: mapping check ===")
    M2 = {}
    for p, mp in (("ddr3_1600", "MOP4CLXOR"), ("ddr4_2400x64", "MOP4CLXOR"), ("ddr4_2400x64", "RoBaRaCoCh")):
        for C in (64, 256):
            d = g2(p, mp, "dense4", 4.0, None, C, 0)
            for m, B, r in [("dense4", 4.0, None), ("T4S", 3.0, None), ("T4S", 2.0, None), ("T4S", 1.0, None), ("N84sep", 3.0, 0.05), ("N84intl", 3.0, 0.05)]:
                for th in ((0,) if m == "dense4" else (0, 2)):
                    x = g2(p, mp, m, B, r, C, th); eff = x["read_throughput_MBps"] / PEAK[p]
                    M2[f"{p}|{mp}|{LAB[(m, B, r)]}|{C}|{th}"] = dict(speedup=d["cycles"] / x["cycles"], eff=eff, bytes=x["fetch"] / d["fetch"], txn=x["txn"], ns=x["cycles"] * TCK[p])
                    print(f"{p:13s} {mp:10s} C={C:4d} {LAB[(m, B, r)]:18s} Θ{th} speedup {d['cycles']/x['cycles']:.3f} eff {eff*100:.1f}% bytes {x['fetch']/d['fetch']:.3f}")
    out["map2"] = M2
    json.dump(out, open("r3_summary.json", "w"), indent=1, default=float)
    # ---------------- charts ----------------
    fig, ax = plt.subplots(2, 2, figsize=(12.5, 8.8))
    a = ax[0, 0]; ks = [k for k in LAB if k[0] != "dense4"]; xs = np.arange(len(ks))
    by = [row(P, k, 256, 0)["bytes"] for k in ks]; tm = [row(P, k, 256, 0)["time"] for k in ks]
    a.bar(xs - 0.2, by, 0.4, color="white", edgecolor=TEAL_D, hatch="///", label="bytes fetched / dense (ideal time)")
    a.bar(xs + 0.2, tm, 0.4, color=ORANGE, edgecolor="black", hatch="..", label="DRAM time / dense (Ramulator)")
    a.axhline(1, color="black", lw=0.8, ls="--"); a.set_xticks(xs); a.set_xticklabels([LAB[k] for k in ks], rotation=35, ha="right", fontsize=9)
    a.set_ylabel("normalised to dense INT4"); a.set_ylim(0, 1.25); a.set_title("(a) DDR3-1600 ×16: time tracks bytes (C = 256 B, Θ = 0)"); a.legend(fontsize=9, loc="upper left")
    a = ax[0, 1]
    for k, c, ls in [(("T4S", 2.0, None), ORANGE, "-"), (("T4S", 1.0, None), CRIMSON, "-"), (("T42S", 2.0, 0.5), PURPLE, "-"),
                     (("N84sep", 3.0, 0.05), TEAL, "-"), (("N84intl", 3.0, 0.05), TEAL_D, "--")]:
        a.plot(range(5), [row(P, k, 256, th)["time"] for th in range(5)], marker="o", color=c, ls=ls, label=LAB[k])
    a.set_xlabel("Θ (max gap merged, chunks)"); a.set_ylabel("DRAM time / dense INT4"); a.set_xticks(range(5))
    a.set_title("(b) DDR3-1600: Θ > 0 only adds bytes (C = 256 B)"); a.legend(fontsize=9); a.grid(alpha=.3)
    a = ax[1, 0]
    groups = [("ddr3_1600", "MOP4CLXOR", 64, "DDR3 ×16\nC=64"), ("ddr3_1600", "MOP4CLXOR", 256, "DDR3 ×16\nC=256"),
              ("ddr4_2400x64", "MOP4CLXOR", 64, "DDR4 ×64\nC=64"), ("ddr4_2400x64", "MOP4CLXOR", 256, "DDR4 ×64\nC=256"),
              ("ddr4_2400x64", "RoBaRaCoCh", 256, "DDR4 ×64\nC=256, RoBaRaCoCh")]
    sers = [("Dense INT4", TEAL, ""), ("{4,skip} B=3", ORANGE_L, "///"), ("{4,skip} B=2", ORANGE, "\\\\\\"), ("{4,skip} B=1", CRIMSON, "xxx"), ("Nested-sep B=3", TEAL_D, "...")]
    for i, (lb, c, h) in enumerate(sers):
        a.bar(np.arange(len(groups)) + (i - 2) * 0.16, [M2[f"{p}|{mp}|{lb}|{C}|0"]["eff"] * 100 for p, mp, C, _ in groups], 0.16, color=c, edgecolor="black", hatch=h, label=lb)
    a.set_xticks(range(len(groups))); a.set_xticklabels([g[3] for g in groups], fontsize=9); a.set_ylim(60, 106)
    a.set_ylabel("achieved BW, % of peak (Ramulator)"); a.set_title("(c) Efficiency vs platform, chunk C and address map (Θ = 0)"); a.legend(fontsize=7.5, ncol=5, loc="upper center", handlelength=1.5)
    a = ax[1, 1]
    TI2 = (0, 10, 21, 40, 80); rows_ = [(64, 0), (64, 2), (256, 0), (256, 2)]
    pp, mp = "ddr4_2400x64", "MOP4CLXOR"
    dd = {C: M2[f"{pp}|{mp}|Dense INT4|{C}|0"] for C in (64, 256)}
    H = np.array([[max(dd[C]["ns"], dd[C]["txn"] * ti) / max(M2[f"{pp}|{mp}|{{4,skip}} B=2|{C}|{th}"]["ns"], M2[f"{pp}|{mp}|{{4,skip}} B=2|{C}|{th}"]["txn"] * ti) for ti in TI2] for C, th in rows_])
    im = a.imshow(H, cmap="Oranges", vmin=0.5, vmax=2.0, aspect="auto")
    for i in range(len(rows_)):
        for j in range(len(TI2)):
            a.text(j, i, f"{H[i, j]:.2f}×", ha="center", va="center", fontsize=11, color="white" if H[i, j] > 1.4 else "black")
    a.set_xticks(range(len(TI2))); a.set_xticklabels([str(t) for t in TI2]); a.set_yticks(range(len(rows_))); a.set_yticklabels([f"C={C} B, Θ={t}" for C, t in rows_])
    a.set_xlabel("t_issue per AXI transaction, ns (ESTIMATE; 21 ns from Galimberti et al.)"); a.set_title("(d) DDR4 ×64: {4,skip} B=2 speed-up vs dense if issue-limited")
    plt.colorbar(im, ax=a, fraction=0.04)
    plt.tight_layout(); plt.savefig("/home/claude/day1/png/R3_2_DRAM_Results.png", dpi=170)
    fig, a = plt.subplots(figsize=(11, 4.4)); ks3 = [("T4S", 3.0, None), ("T4S", 2.0, None), ("T4S", 1.0, None), ("N84sep", 3.0, 0.05), ("N84intl", 3.0, 0.05)]; xs = np.arange(len(ks3))
    plats = [("ddr3_800", None, TEAL, "///", "DDR3-800 ×16 (RoBaRaCoCh)"), ("ddr3_1600", "MOP4CLXOR", ORANGE, "...", "DDR3-1600 ×16 (MOP4CLXOR)"),
             ("ddr4_2400x64", "MOP4CLXOR", MAROON, "xxx", "DDR4-2400 ×64 (MOP4CLXOR)"), ("ddr4_2400x64", "RoBaRaCoCh", PURPLE, "\\\\", "DDR4-2400 ×64 (RoBaRaCoCh: weak dense baseline)")]
    for i, (p, mp, c, h, nm) in enumerate(plats):
        vals = [row(p, k, 256, 0)["speedup"] if mp is None else M2[f"{p}|{mp}|{LAB[k]}|256|0"]["speedup"] for k in ks3]
        a.bar(xs + (i - 1.5) * 0.2, vals, 0.2, color=c, edgecolor="black", hatch=h, label=nm)
    a.plot(xs, [1 / row("ddr3_1600", k, 256, 0)["bytes"] for k in ks3], "k_", ms=40, mew=2, label="ideal = 1 / bytes")
    a.set_xticks(xs); a.set_xticklabels([LAB[k] for k in ks3], fontsize=10); a.set_ylabel("speed-up vs dense INT4")
    a.set_title("Weight-streaming speed-up per platform and address map (Ramulator 2.1, C = 256 B, Θ = 0, real GPT-2 tier maps)", fontsize=11)
    a.set_ylim(0, 5.9); a.legend(fontsize=8.5, ncol=3, markerscale=0.4); a.grid(axis="y", alpha=.3)
    plt.tight_layout(); plt.savefig("/home/claude/day1/png/R3_3_Platforms.png", dpi=170)
    print("charts done")
