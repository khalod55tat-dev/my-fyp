"""Run 17 E1: how cheap can the pass-1 screen of the two-pass LM head be? (BACKLOG two-pass head follow-up (d))
Everything else at spec (captured by capture.py): N3.0 layers + §7.5 VU + K smoothing; head = Run-16 headspec
(uniform-S screen planes, tracker = golden topk_reference, INT8 pass 2 from the per-row-S row-major copy, greedy ties -> lower row).
Screens (same uniform-S planes, golden scan via run7lib.scan == front-end): N3.0 (A3 now), S3.0, S2.5, S2.0, S1.5, S1.0
({4,skip} at B b/w = B/4 of the columns), I4 (all columns at 4 b).  K = 32, 128, 256, 512, 1024.
Per position (16..510 of each window, 1 980 positions) [meas, real Qwen3-0.6B]:
  KL(FP || merged)  merged = screen logits outside the K rows, refined INT8 logits on them (KL only; hardware never has them)
  top1              hardware greedy token (argmax of the K refined logits) == FP argmax
  eq_i8             hardware greedy token == full-INT8-head argmax (the two-pass head's own target)
  rec_fp / rec_i8   FP argmax / INT8-head argmax inside the K rows
  rank_i8           rank of the INT8-head argmax in the screen order (tells which K would be needed)
usage (repo root): python3 sim/2026-12-11_run17_head_screen/screens.py  (~25 min, ~4.5 GB; needs capture.py) -> screens.json"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
R16 = f"{ROOT}/sim/2026-12-10_run16_whole_token"; sys.path.insert(0, R16); sys.path.insert(0, f"{ROOT}/sim/2026-12-06_run7_qwen3_perlayer")
import headspec as HS
from headspec import Q, A, V
from run7lib import bins as rbins, scan as rscan
W17 = f"{ROOT}/work/run17"; SKIP, BT = 16, 64
SCREENS = {"N3.0": (A.M1, 3.0, 0.05), "S3.0": (A.M0, 3.0, 0.0), "S2.5": (A.M0, 2.5, 0.0), "S2.0": (A.M0, 2.0, 0.0),
           "S1.5": (A.M0, 1.5, 0.0), "S1.0": (A.M0, 1.0, 0.0), "I4": (A.M3, 4.0, 0.0)}
KS = [32, 128, 256, 512, 1024]; KMAX = max(KS)


def tiers(xq, scr):
    mode, B, rh = SCREENS[scr]
    if mode == A.M3: return np.ones(xq.shape, int)
    Nh, Na = A.budgets(mode, B, rh, 1024); mh, ma = rscan(rbins(np.abs(xq)), (Nh, Na))
    return mh.astype(int) + ma.astype(int)


def topk(y, K):
    """= A.topk_reference(y, None, K)[0] (sorted by y desc, ties -> lower row), via a partition first (checked in __main__)."""
    th = np.partition(y, len(y) - K)[len(y) - K]; c = np.nonzero(y >= th)[0]
    return c[np.lexsort((c, -y[c].astype(np.float64)))][:K]


def rank(y, a): return int((y > y[a]).sum() + ((y == y[a]) & (np.arange(len(y)) < a)).sum())


def lsm(z): z = z - z.max(-1, keepdims=True); return z - np.log(np.exp(z).sum(-1, keepdims=True))


if __name__ == "__main__":
    t00 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); hq = HS.build(); print("head built", round(time.time() - t00), flush=True)
    _y = np.random.default_rng(0).integers(-50, 50, HS.NV); assert (topk(_y, 1024) == A.topk_reference(_y, None, 1024)[0]).all()
    Su = np.full(HS.NV, hq["Su"][0], np.float16); E = Q.W["embed"]
    acc = {}; out = {"screens": list(SCREENS), "K": KS, "windows": {}}
    for name in ("wiki0", "wiki1", "wiki2", "code0"):
        t0 = time.time(); hn = np.load(f"{W17}/{name}_hn.npy"); hf = np.load(f"{W17}/{name}_hf.npy"); ids = np.load(f"{W17}/{name}_ids.npy")
        R = {f"{s}|{K}": dict(kl=[], top1=[], eq_i8=[], rec_fp=[], rec_i8=[], nll=[]) for s in SCREENS for K in KS}
        R.update({f"{s}|screen": dict(kl=[], top1=[], rank_i8=[], rank_fp=[]) for s in SCREENS}); R["I8full"] = dict(kl=[], top1=[], nll=[])
        R["FPhead"] = dict(kl=[], top1=[])
        for b0 in range(SKIP, len(ids) - 1, BT):
            pos = np.arange(b0, min(b0 + BT, len(ids) - 1)); n = len(pos)
            lf = lsm((hf[pos] @ E.T).astype(np.float64)); pf = np.exp(lf); af = lf.argmax(1); tgt = ids[pos + 1]
            kl = lambda L: (pf * (lf - L)).sum(1)
            lfp = lsm((hn[pos] @ E.T).astype(np.float64)); R["FPhead"]["kl"] += kl(lfp).tolist(); R["FPhead"]["top1"] += (lfp.argmax(1) == af).tolist()
            xq, sx = V.q8(hn[pos]); y8 = HS.pass2_all(xq)
            z8 = np.stack([V.final_scale(y8[:, i], sx[i], hq["S"]) for i in range(n)]).astype(np.float64); del y8
            L8 = lsm(z8); a8 = z8.argmax(1)                                     # np.argmax -> lower row on ties (= greedy rule)
            R["I8full"]["kl"] += kl(L8).tolist(); R["I8full"]["top1"] += (a8 == af).tolist(); R["I8full"]["nll"] += (-L8[np.arange(n), tgt]).tolist(); del L8
            for s in SCREENS:
                y = HS.screen(xq, tiers(xq, s))
                scr = np.stack([V.final_scale(y[:, i], sx[i], Su) for i in range(n)]).astype(np.float64)
                Ls = lsm(scr); r = R[f"{s}|screen"]; r["kl"] += kl(Ls).tolist(); r["top1"] += (scr.argmax(1) == af).tolist(); del Ls
                for i in range(n):
                    yi = y[:, i]; rows = topk(yi, KMAX)
                    r["rank_i8"].append(rank(yi, a8[i])); r["rank_fp"].append(rank(yi, af[i]))
                    for K in KS:
                        rk = rows[:K]; m = scr[i].copy(); m[rk] = z8[i, rk]; Lm = lsm(m)
                        tok = int(rk[np.lexsort((rk, -z8[i, rk]))[0]]); q = R[f"{s}|{K}"]
                        q["kl"].append(float((pf[i] * (lf[i] - Lm)).sum())); q["top1"].append(int(tok == af[i])); q["eq_i8"].append(int(tok == a8[i]))
                        q["rec_fp"].append(int(af[i] in set(rk.tolist()))); q["rec_i8"].append(int(a8[i] in set(rk.tolist()))); q["nll"].append(float(-Lm[tgt[i]]))
                del y, scr
            print(name, b0, round(time.time() - t0), flush=True)
        for k, v in R.items():
            acc.setdefault(k, {}); [acc[k].setdefault(m, []).extend(x) for m, x in v.items()]
        out["windows"][name] = {k: {m: float(np.mean(x)) for m, x in v.items() if m not in ("rank_i8", "rank_fp")} for k, v in R.items()}
        for s in SCREENS:
            out["windows"][name][f"{s}|screen"]["rank_i8_p99"] = float(np.percentile(R[f"{s}|screen"]["rank_i8"], 99))
            out["windows"][name][f"{s}|screen"]["rank_i8_max"] = int(np.max(R[f"{s}|screen"]["rank_i8"]))
        print(name, {s: round(out["windows"][name][f"{s}|128"]["kl"], 4) for s in SCREENS}, round(time.time() - t0), flush=True)
        json.dump(out, open(f"{HERE}/screens.json", "w"), indent=1)
    # pooled: wiki (3 windows) and code
    for grp, wins in (("wiki", ("wiki0", "wiki1", "wiki2")), ("code", ("code0",))):
        out[grp] = {k: {m: float(np.mean([out["windows"][w][k][m] for w in wins])) for m in out["windows"]["wiki0"][k]} for k in out["windows"]["wiki0"]}
    out["ranks"] = {s: dict(rank_i8=acc[f"{s}|screen"]["rank_i8"], rank_fp=acc[f"{s}|screen"]["rank_fp"]) for s in SCREENS}
    out["sec"] = round(time.time() - t00); json.dump(out, open(f"{HERE}/screens.json", "w"), indent=1); print("done", out["sec"])
