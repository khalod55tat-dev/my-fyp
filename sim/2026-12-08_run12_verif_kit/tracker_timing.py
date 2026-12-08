"""Run 12 step 2b: timing of the top-K tracker on real LM-head screens (A3 §6.6) [sim, behavioural golden model
`topk_tracker`]. 16 real tokens (wiki window 24-25, every 4th captured position), uniform-S head (key = y_int, the Run-12
default) and per-row S with the fp32 key (fallback). Rows arrive from the tile-end reduce at 4 rows/cycle; tiles are
6 443 cycles apart (Run-10 N3.0 screen, 3.84 ms / 149 tiles at 250 MHz [sim]). Sweeps the insert FIFO depth and the heap
insert time c_ins. Checks every run against the reference sort.
usage (repo root, after head_tracker.py): python3 sim/2026-12-08_run12_verif_kit/tracker_timing.py -> tracker_timing.json"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
d = np.load(f"{ROOT}/work/run12/screen16.npz"); S = d["S"]
toks = sorted(int(k[2:]) for k in d.files if k.startswith("yu"))
res = []
for t in toks:
    for kind, y, s in (("uniformS", d[f"yu{t}"], None), ("rowS_fp32", d[f"y{t}"], S)):
        ref, _ = A.topk_reference(y, s, 128)
        for K in (128, 32):
            refK, _ = A.topk_reference(y, s, K)
            for fd in ((None, 4, 8, 16, 32) if K == 128 else (16,)):
                for ci in ((8, 16) if (K == 128 and fd in (None, 16)) else (8,)):
                    rows, _, st = A.topk_tracker(y, s, K, c_ins=ci, fifo_depth=fd, cyc_per_tile=6443)
                    assert (rows == refK).all()
                    res.append(dict(tok=t, key=kind, K=K, fifo=fd, c_ins=ci, **st))
    print(t, flush=True)
def agg(**f):
    r = [x for x in res if all(x[k] == v for k, v in f.items())]
    return {m: (float(np.mean([x[m] for x in r])), int(max(x[m] for x in r))) for m in ("candidates", "inserts", "max_fifo", "stall_cycles", "exposed")}
out = dict(tokens=toks, head_cycles_per_token=149 * 6443, runs=len(res), all_equal_reference=True, table={})
for kind in ("uniformS", "rowS_fp32"):
    for K, fd, ci in ((128, None, 8), (128, 4, 8), (128, 8, 8), (128, 16, 8), (128, 32, 8), (128, None, 16), (128, 16, 16), (32, 16, 8)):
        out["table"][f"{kind} K{K} fifo{fd} c{ci}"] = agg(key=kind, K=K, fifo=fd, c_ins=ci)
out["insert_trace_tok0"] = None
json.dump(out, open(f"{HERE}/tracker_timing.json", "w"), indent=1); print(json.dumps(out["table"], indent=1))
