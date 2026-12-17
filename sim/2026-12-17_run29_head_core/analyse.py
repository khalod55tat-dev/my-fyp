"""Run 29: parse sv_results.txt (tb_head) -> analysis.json + tables.md. Uses the last line of every distinct run."""
import os, re, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
F = 250e6
L = [l.strip() for l in open(f"{HERE}/sv_results.txt") if l.startswith("tb_head")]
rx = re.compile(r"tb_head (\S+) FAULT_CTL (\d+) seed (\d+) LAT (\d+)-(\d+) SBR (\d+) K (\d+) gumbel (\d+): done (\d+) cycles \(start (\d+), rk_ok (-?\d+)\), "
                r"first_plan (-?\d+), last y (-?\d+), last key (-?\d+), first result (-?\d+), CYC_BUSY (\d+) CYC_FRONT (\d+) BEATS (\d+) TXN (\d+) "
                r"STALL_DRAM (\d+) SLICE_IDLE (\d+), TOPK cand (\d+) ins (\d+) stall (\d+) cyc (\d+), util (\d+) %, (\d+) mismatches -> (\w+)")
rb = re.compile(r"tb_head BAD (\d+) (\S+): (\d+) cycles, err (\d), irq (\d+), writes (\d+), reads (\d+), jobs (\d+), (\d+) mismatches -> (\w+)")
runs, bad = {}, {}
for l in L:
    m = rx.match(l)
    if m:
        g = m.groups(); case = os.path.basename(g[0])
        key = (case, int(g[1]), int(g[2]), int(g[3]), int(g[4]), int(g[5]), "PREWAIT" if (int(g[10]) >= 0 and int(g[9]) > int(g[10]) + 5) else "")
        names = ["fault", "seed", "lmin", "lmax", "sbr", "K", "gumbel", "done", "start", "rk_ok", "first_plan", "last_y", "last_key",
                 "first_result", "cyc_busy", "cyc_front", "beats", "txn", "stall_dram", "slice_idle", "tk_cand", "tk_ins", "tk_stall", "tk_cyc", "util", "mism"]
        d = dict(case=case, **{n: int(v) for n, v in zip(names, g[1:-1])}, result=g[-1]); runs[key] = d; continue
    m = rb.match(l)
    if m: bad[int(m.group(1))] = dict(case=os.path.basename(m.group(2)), err=int(m.group(4)), irq=int(m.group(5)), writes=int(m.group(6)),
                                      reads=int(m.group(7)), jobs=int(m.group(8)), result=m.group(10))
R = list(runs.values())
pos = [r for r in R if r["fault"] == 0]; neg = [r for r in R if r["fault"] != 0]
real = [r for r in pos if r["case"].startswith("real")]
for r in real:
    meta = json.load(open(f"{ROOT}/work/run29/{r['case']}/case.json")) if os.path.exists(f"{ROOT}/work/run29/{r['case']}/case.json") else \
        json.load(open(f"{HERE}/vectors/real_summary.json"))[r["case"]]
    r["golden_beats"] = meta["golden_beats"]; r["golden_tracker"] = meta["golden_tracker_fifo8_cins8"]
    r["engine_ms"] = (r["last_y"] - r["start"]) / F * 1e3; r["pass1_ms"] = (r["done"]) / F * 1e3
    r["exposed_after_last_y"] = r["done"] - r["last_y"]; r["noise_latency"] = r["last_key"] - r["last_y"]
    r["output_cycles"] = r["done"] - r["first_result"]
    r["source"] = meta["source"]
summ = dict(n_pos=len(pos), n_pos_pass=sum(r["result"] == "PASS" for r in pos),
            n_neg=len(neg), n_neg_fail=sum(r["result"] == "FAIL" for r in neg),
            neg=[(r["case"], r["fault"], r["result"]) for r in neg],
            n_bad=len(bad), n_bad_pass=sum(b["result"] == "PASS" for b in bad.values()), bad=bad,
            real=real, syn=[r for r in pos if r["case"].startswith("syn")],
            words_checked=sum(r["K"] for r in pos),
            run17_model_ms={"S2.0 nominal": 2.63, "S2.0 pessimistic": 3.56, "N3.0 nominal": 3.83})
st = {}
for f in ["bs_ctrl", "bs_ctrl_r28"]:
    p = f"{HERE}/synth/{f}_stat.txt"
    if os.path.exists(p):
        t = open(p).read(); lut = sum(int(x) for x in re.findall(r"LUT\d\s+(\d+)", t)); ff = sum(int(x) for x in re.findall(r"FD[CRPS]E\s+(\d+)", t))
        dep = re.findall(r"length=(\d+)", open(f"{HERE}/synth/{f}_depth.txt").read())
        st[f] = dict(LUT=lut, FF=ff, levels=int(dep[0]) if dep else None)
summ["synth"] = st
json.dump(summ, open(f"{HERE}/analysis.json", "w"), indent=1)
with open(f"{HERE}/tables.md", "w") as f:
    f.write("## Real LM-head pass 1 through bs_core [sim, Icarus, Run-12 BFM ARREADY 70 % / RVALID 80 % / latency 40-160, seed 7]\n\n")
    f.write("| case | K | Gumbel | beats | AXI reads | port util | last y (cycles) | last key | done | engine ms | pass-1 ms | exposed after last y | inserts (RTL / golden) | reduce stall | result |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")
    for r in real:
        f.write(f"| {r['case']} | {r['K']} | {r['gumbel']} | {r['beats']:,} | {r['txn']:,} | {r['util']} % | {r['last_y']:,} | {r['last_key']:,} | {r['done']:,} | "
                f"{r['engine_ms']:.2f} | {r['pass1_ms']:.2f} | {r['exposed_after_last_y']:,} | {r['tk_ins']:,} / {r['golden_tracker']['inserts']:,} | {r['tk_stall']:,} | {r['result']} |\n")
    f.write("\n## Synthetic regression [sim]\n\n| case | seed | BFM latency | port-B ready % | K | Gumbel | done | inserts | result |\n|---|---|---|---|---|---|---|---|---|\n")
    for r in summ["syn"]:
        f.write(f"| {r['case']} | {r['seed']} | {r['lmin']}-{r['lmax']} | {r['sbr']} | {r['K']} | {r['gumbel']} | {r['done']:,} | {r['tk_ins']} | {r['result']} |\n")
    f.write("\n## Planted faults (must FAIL) and rejected descriptors (must PASS)\n\n| fault | case | result |\n|---|---|---|\n")
    for c, fl, res in summ["neg"]: f.write(f"| FAULT_CTL {fl} | {c} | {res} |\n")
    for b, v in sorted(bad.items()): f.write(f"| BAD {b} | {v['case']} | {v['result']} (err {v['err']}, irq {v['irq']}, reads {v['reads']}, writes {v['writes']}) |\n")
    f.write(f"\n## Yosys [est]\n\n{json.dumps(st)}\n")
print(json.dumps({k: v for k, v in summ.items() if k not in ("real", "syn", "bad")}, indent=1))
for r in real: print(r["case"], r["done"], r["pass1_ms"], r["exposed_after_last_y"], r["tk_ins"], r["golden_tracker"]["inserts"], r["result"])
