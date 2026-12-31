"""One design choice removed at a time, everything else unchanged: cycles (geomean of the nine board cases, 30-cycle DDR latency).
usage: python3 ablation.py <case dir> <R3 object dir> <work dir>   -> docs/ablation.json"""
import json, os, shutil, subprocess, sys
from pathlib import Path
from statistics import geometric_mean as gm
C, O, W = sys.argv[1], sys.argv[2], Path(sys.argv[3]).resolve(); H = Path(__file__).resolve().parent
names = open(f"{C}/board.list").read().split()
natural = [n.replace("_map", "_base") for n in names]


def run(obj, cases=names, **env):
    e = {**os.environ, "LAT": "30", "BLAT": "30", "DYN": "1", **{k: str(v) for k, v in env.items()}}
    r = [l.split(",") for l in subprocess.run([f"{obj}/bench", C, *cases], env=e, capture_output=True, text=True, check=True).stdout.splitlines()]
    r = [int(x[4]) for x in r if x[0] == "JOB" and x[-1] == "PASS"]; assert len(r) == len(cases); return round(gm(r))


def variant(name, *edits):
    d = W / name; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
    for f in (H.parent / "rtl").glob("*.sv"): shutil.copy(f, d)
    s = (d / "bs_slice.sv").read_text()
    for a, b in edits: assert s.count(a) == 1, a; s = s.replace(a, b)
    (d / "bs_slice.sv").write_text(s)
    subprocess.run([H / "build.sh", "r3", "1", str(W / f"obj_{name}")], env={**os.environ, "RTL": str(d)}, check=True); return str(W / f"obj_{name}")


ready = "assign b_r = t_v && t_t != T_END && !busy[fb];"
res = {"r3": run(O), "fixed_map": run(O, DYN=0), "natural_dynamic": run(O, natural), "natural_fixed": run(O, natural, DYN=0)}
res["inflight"] = {n: run(O, AFI=n) for n in (1, 2, 3, 4, 8)}
res["inflight_slow_ddr"] = {n: run(O, AFI=n, LAT=120, BLAT=120) for n in (1, 2, 4, 8)}
res["lanes"] = {64: res["r3"]}
for n in (2, 4, 8):      # accept a plane beat every n-th cycle: the rate of 64/n lanes
    res["lanes"][64 // n] = run(variant(f"lanes{64//n}", (ready, f"logic [3:0] slot; always_ff @(posedge clk) slot <= (!rstn || slot == {n}-1) ? 4'd0 : slot + 4'd1;\n  assign b_r = t_v && t_t != T_END && !busy[fb] && (t_t == T_SCALE || slot == 0);")))
res["drain4"] = run(variant("drain4", ("if (own_run) own_a <= own_a + 1'b1;", "if (own_run) tog <= !tog; if (own_run && tog) own_a <= own_a + 1'b1;"),
                            ("wire own_end = own_run && &own_a;", "logic tog; wire own_end = own_run && &own_a && tog;"),
                            ("      d1_v <= d0_v; d2_v", "      if (!own_run) tog <= 0;\n      d1_v <= d0_v; d2_v")))
res["one_bank"] = run(variant("onebank", (ready, "assign b_r = t_v && t_t != T_END && busy == 0;")))
(H.parent / "docs/ablation.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res))
