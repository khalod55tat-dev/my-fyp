"""Day-2 follow-up points: where does {8,4,skip} beat {4,skip}? Fills in B = 3.5 / 4.0 / 5.0 and small r."""
import json, time, numpy as np, tierset_study as T
OUT = "results_day2.json"; res = json.load(open(OUT))
LPF = T.run(T.make_linear("fp")); tgt = T.seqs[:, T.SKIP + 1:]
def metrics(lp):
    P = np.exp(LPF); kl = (P * (LPF - lp)).sum(-1).mean()
    return float(kl), float((lp.argmax(-1) == LPF.argmax(-1)).mean()), float(np.exp(-np.take_along_axis(lp, tgt[..., None], -1).mean()))
C = [("T4S_B3.5", "T4S", 3.5, None), ("T84S_B3.5_r0.1", "T84S", 3.5, 0.1), ("T84S_B3.5_r0.2", "T84S", 3.5, 0.2),
     ("T84S_B4.0_r0.15", "T84S", 4.0, 0.15), ("T84S_B5.0_r0.25", "T84S", 5.0, 0.25), ("T84S_B5.0_r0.4", "T84S", 5.0, 0.4),
     ("T84S_B6.0_r0.5", "T84S", 6.0, 0.5), ("T84S_B5.0_r0.333", "T84S", 5.0, 1/3),
     ("T84S_B4.0_r0.05", "T84S", 4.0, 0.05), ("T84S_B3.0_r0.05", "T84S", 3.0, 0.05), ("T84S_B2.0_r0.1", "T84S", 2.0, 0.1), ("T84S_B2.0_r0.05", "T84S", 2.0, 0.05)]
for name, ts, B, r in C:
    if name in res: continue
    fh, fl = T.fracs(ts, B, r if r is not None else 1.0)
    if fh + fl > 1 + 1e-9: print("infeasible", name); continue
    t = time.time(); kl, ag, ppl = metrics(T.run(T.make_linear(ts, fh, fl, "hw")))
    res[name] = dict(kl=kl, agree=ag, ppl=ppl, b=B, tset=ts, r=r, fhi=fh, flo=fl, skip=1 - fh - fl, sel="hw", only=None)
    print(f"{name:26s} B={B:.2f} fh={fh:.3f} fl={fl:.3f} KL={kl:.4f} top1={ag*100:5.1f}% ppl={ppl:7.2f} {time.time()-t:.0f}s", flush=True)
    json.dump(res, open(OUT, "w"), indent=1)
print("EXTRA DONE", flush=True)
