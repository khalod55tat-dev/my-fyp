"""Run 3 sweep driver: writes r3_results.jsonl (one line per config; resumable)."""
import json, os, time, r3_dram as D
OUT = "r3_results.jsonl"; done = set()
if os.path.exists(OUT): done = {json.loads(l)["key"] for l in open(OUT)}
MODES = [("dense4", 4.0, None), ("T4S", 3.0, None), ("T4S", 2.0, None), ("T4S", 1.0, None), ("T42S", 2.0, 0.5),
         ("N84sep", 3.0, 0.05), ("N84intl", 3.0, 0.05), ("N84sep", 3.5, 0.1), ("N84intl", 3.5, 0.1), ("N84sep", 4.0, 0.15), ("N84intl", 4.0, 0.15)]
PLAT = {"ddr3_1600": dict(dram="DDR3", org="DDR3_4Gb_x16", timing="DDR3_1600K", width=16, tx=16),
        "ddr3_800": dict(dram="DDR3", org="DDR3_4Gb_x16", timing="DDR3_800E", width=16, tx=16),
        "ddr4_2400x64": dict(dram="DDR4", org="DDR4_8Gb_x16", timing="DDR4_2400R", width=64, tx=64)}
cfgs = []
for m, B, r in MODES:
    for C in (64, 256, 1024):
        for th in ((0,) if m == "dense4" else (0, 1, 2, 3, 4)):
            cfgs.append(("ddr3_1600", m, B, r, C, th))
for p in ("ddr3_800", "ddr4_2400x64"):
    for m, B, r in MODES:
        for th in ((0,) if m == "dense4" else (0, 2)):
            cfgs.append((p, m, B, r, 256, th))
TOK, LAY = [0, 5], [0, 5, 11]
tr = "/home/claude/ram/cur.trace"
for p, m, B, r, C, th in cfgs:
    key = f"{p}|{m}|{B}|{r}|{C}|{th}"
    if key in done: continue
    P = dict(PLAT[p]); tx = P.pop("tx"); t = time.time()
    a, acc = D.build(m, B, r, C, th, TOK, LAY, tx=tx, path=tr)
    st = D.ramulator(tr, **P)
    rec = dict(key=key, plat=p, mode=m, B=B, r=r, C=C, theta=th, **{k: int(v) for k, v in acc.items()}, **st, sec=round(time.time() - t, 1))
    open(OUT, "a").write(json.dumps(rec) + "\n"); print(key, st["cycles"], acc["txn"], rec["sec"], flush=True)
print("ALL DONE", flush=True)
