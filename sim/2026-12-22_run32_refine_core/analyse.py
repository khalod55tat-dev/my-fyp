"""Run 32: analysis of the two-pass LM head in one descriptor (tb_head2 results) -> analysis.json, tables.md.
Inputs: sv_results.txt (one line per run), cycles.csv (positive runs), vectors/*_summary.json, synth/synth_summary.txt.
Reference numbers from earlier runs (same RTL pass 1, same BFM seed 7, same real cases): Run 29 pass-1 done cycles and
Run 31 standalone pass-2 cycles (nominal BFM). usage: python3 analyse.py"""
import os, json, csv, re
H = os.path.dirname(os.path.abspath(__file__)); F = 250e6
COLS = ["case", "fault", "seed", "lmin", "lmax", "sbr", "K", "gum", "done", "last_y", "eng_fin", "first_tk", "last_tk",
        "first_rf", "last_rf", "tok", "p2c", "pick", "beats", "txn", "ins", "err", "verdict"]
R29 = {"real_en_p37_S2_K512": 793437, "real_en_p37_S2G_K128_T1.0": 789029, "real_code_p35_S2_K512": 793551}   # Run 29 tb_head (pass 1 only)
R31 = {512: 10588, 128: 2745}                                                                                  # Run 31 tb_refine nominal (pass 2 alone)
rows = [dict(zip(COLS, r)) for r in csv.reader(open(f"{H}/cycles.csv"))]
for r in rows:
    for k in COLS[1:-2]: r[k] = int(r[k])
    r["name"] = os.path.basename(r["case"])
lines = open(f"{H}/sv_results.txt").read().splitlines()
pos = [l for l in lines if l.startswith("tb_head2 ") and "FAULT_CTL 0 " in l]
flt = [l for l in lines if l.startswith("tb_head2 ") and "FAULT_CTL 0 " not in l and "BAD" not in l and "P2ERR" not in l]
bad = [l for l in lines if l.startswith("tb_head2 BAD")]
p2e = [l for l in lines if l.startswith("tb_head2 P2ERR")]
out = dict(n_pos=len(pos), n_pos_pass=sum(l.endswith("PASS") for l in pos),
           n_fault=len(flt), faults_caught=sum(l.endswith("FAIL") for l in flt),
           faults={re.search(r"FAULT_CTL (\d+)", l).group(1) + " " + os.path.basename(l.split()[1]): l.split()[-1] for l in flt},
           n_bad=len(bad), bad_rejected=sum(l.endswith("PASS") for l in bad), n_p2err=len(p2e), p2err_pass=sum(l.endswith("PASS") for l in p2e))
per = []
for r in rows:
    if r["fault"] != 0: continue
    e = dict(name=r["name"], seed=r["seed"], lat=f"{r['lmin']}-{r['lmax']}", sbr=r["sbr"], K=r["K"], gum=r["gum"], done=r["done"],
             sorted_out=r["last_tk"] - r["first_tk"], tail_after_last_tracker_word=r["done"] - r["last_tk"],
             p2_cycles=r["p2c"], first_rf_after_fin=r["first_rf"] - r["eng_fin"], verdict=r["verdict"],
             cyc_per_row=round(r["p2c"] / r["K"], 2))
    if r["name"] in R29:
        e["run29_pass1"] = R29[r["name"]]; e["serial_estimate"] = R29[r["name"]] + R31[r["K"]]
        e["overhead_vs_pass1"] = r["done"] - R29[r["name"]]; e["ms_per_token"] = round(r["done"] / F * 1e3, 3)
        e["saved_vs_serial"] = e["serial_estimate"] - r["done"]
    per.append(e)
out["runs"] = per
real = [e for e in per if e["name"].startswith("real_")]
out["real"] = real
sm = {}
for f in ("syn_summary.json", "real_summary.json"):
    p = f"{H}/vectors/{f}"
    if os.path.exists(p): sm.update(json.load(open(p)))
out["cases"] = {k: {kk: v[kk] for kk in ("K", "gumbel_en", "T", "pick_row", "p2_reads", "p2_beats", "golden_beats", "golden_reads", "y2_bits")
                    if kk in v} | ({"token": v["token"], "two_pass_eq_full": v["two_pass_eq_full"], "full_int8_pick": v["full_int8_pick"]} if "token" in v else {})
                for k, v in sm.items()}
s = open(f"{H}/synth/synth_summary.txt").read().split("==")
def tot(block):
    nums = re.findall(r"(LUT[1-6]|FDCE|FDRE|FDPE|FDSE)\s+(\d+)", block.split("Number of cells")[-1])
    return sum(int(n) for k, n in nums if k.startswith("LUT")), sum(int(n) for k, n in nums if k.startswith("FD"))
out["yosys_glue"] = {"run31": tot(s[1]), "run32": tot(s[2])}
json.dump(out, open(f"{H}/analysis.json", "w"), indent=1)
with open(f"{H}/tables.md", "w") as f:
    f.write("| case | seed | BFM lat | SBR | K | G | done (cycles) | sorted output | tail after last tracker word | pass-2 cycles | per row | verdict |\n|---|---|---|---|---|---|---|---|---|---|---|---|\n")
    for e in per:
        f.write(f"| {e['name']} | {e['seed']} | {e['lat']} | {e['sbr']} | {e['K']} | {e['gum']} | {e['done']} | {e['sorted_out']} | {e['tail_after_last_tracker_word']} | {e['p2_cycles']} | {e['cyc_per_row']} | {e['verdict']} |\n")
    f.write("\n| real case | Run 29 pass 1 | Run 29 + Run 31 (serial) | Run 32 one descriptor | ms per token | over pass 1 | saved vs serial |\n|---|---|---|---|---|---|---|\n")
    for e in real:
        if "run29_pass1" in e:
            f.write(f"| {e['name']} | {e['run29_pass1']} | {e['serial_estimate']} | {e['done']} | {e['ms_per_token']} | {e['overhead_vs_pass1']} | {e['saved_vs_serial']} |\n")
print(json.dumps({k: v for k, v in out.items() if k not in ("runs", "cases", "real")}, indent=1))
for e in real: print(e)
