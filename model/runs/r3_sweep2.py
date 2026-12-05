"""Run 3 sweep 2: address-mapping check (MOP4CLXOR ~ MIG ROW_COLUMN_BANK-style interleave) and DDR4 x64 at C = 64 B."""
import json, os, time, r3_dram as D
OUT = "r3_results2.jsonl"; done = set()
if os.path.exists(OUT): done = {json.loads(l)["key"] for l in open(OUT)}
MODES = [("dense4", 4.0, None), ("T4S", 3.0, None), ("T4S", 2.0, None), ("T4S", 1.0, None), ("N84sep", 3.0, 0.05), ("N84intl", 3.0, 0.05)]
PLAT = {"ddr3_1600": dict(dram="DDR3", org="DDR3_4Gb_x16", timing="DDR3_1600K", width=16, tx=16),
        "ddr4_2400x64": dict(dram="DDR4", org="DDR4_8Gb_x16", timing="DDR4_2400R", width=64, tx=64)}
cfgs = []
for p in PLAT:
    for mp in ("MOP4CLXOR", "RoBaRaCoCh"):
        for C in (64, 256):
            if p == "ddr3_1600" and mp == "RoBaRaCoCh": continue
            for m, B, r in MODES:
                for th in ((0,) if m == "dense4" else (0, 2)):
                    cfgs.append((p, mp, m, B, r, C, th))
tr = "/home/claude/ram/cur2.trace"
for p, mp, m, B, r, C, th in cfgs:
    key = f"{p}|{mp}|{m}|{B}|{r}|{C}|{th}"
    if key in done: continue
    P = dict(PLAT[p]); tx = P.pop("tx"); t = time.time()
    a, acc = D.build(m, B, r, C, th, [0, 5], [0, 5, 11], tx=tx, path=tr)
    st = D.ramulator(tr, mapper=mp, **P)
    rec = dict(key=key, plat=p, mapper=mp, mode=m, B=B, r=r, C=C, theta=th, **{k: int(v) for k, v in acc.items()}, **st)
    open(OUT, "a").write(json.dumps(rec) + "\n"); print(key, st["cycles"], st["read_throughput_MBps"], flush=True)
print("ALL DONE", flush=True)
