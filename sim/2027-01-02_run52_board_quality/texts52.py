"""Test windows of Run 52 (512 tokens each), frozen as token ids in ids52.json; calibration windows -> work/run52/cal.npy.
fresh: 24 windows nothing else has used: 8 wiki (WikiText-2 test, tokens 25600 on), 8 code, 8 notes, drawn by texts49.py from the files of this container
old  : the 5 windows on which the ladder was designed (for comparison with earlier runs)
cal  : 20 wiki, 16 code, 16 notes windows of other files, only for the tuned codes.     First: python3 ../2026-12-31_run49_head_misses/texts49.py, then git checkout its texts49.json"""
import json, numpy as np, os
H = os.path.dirname(os.path.abspath(__file__)); R = f"{H}/../.."; b = np.load(f"{R}/work/run49/ids_big.npy"); c1 = np.load(f"{R}/work/run49/ids_cal1.npy"); c2 = np.load(f"{R}/work/run49/ids_cal2.npy"); z = json.load(open(f"{H}/../2026-12-31_run49_head_misses/ev13_ids.json"))
# big = 10 wiki, 6 py 5 go 4 js 1 c, 9 md 5 rst;  cal2 = 16 py 8 go 8 js 4 c, 18 md 10 rst
pick = {"wiki": list(range(8)), "code": [10, 11, 12, 16, 17, 21, 22, 25], "notes": [26, 27, 28, 29, 35, 36, 37, 38]}; ids = [b[i].tolist() for v in pick.values() for i in v]; names = [f"{k}{j}" for k, v in pick.items() for j in range(len(v))]; old = ["wiki0", "wiki1", "wiki2", "code0", "tech0"]
cal = np.concatenate([c1[:40:2], c2[:36][::2][:16], c2[36:][:28][[i for i in range(28) if i % 7 < 4]]]); seen = {tuple(w[:64]) for w in ids}; assert not any(tuple(w[:64]) in seen for w in cal)
json.dump(dict(fresh=names, ids=ids, old=old, old_ids=[z["ids"][z["names"].index(n)] for n in old]), open(f"{H}/ids52.json", "w")); np.save(f"{R}/work/run52/cal.npy", cal); print(len(ids), cal.shape)
