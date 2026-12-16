#!/usr/bin/env python3
"""Run 26: unit-level model of the end of a matrix (4 replay slices, dynamic group dispatch, A3 §6.3).

Inputs (real Qwen3-0.6B matrix runs, git-ignored, rebuilt by sim/2026-12-12_run20_rtl_replay/gen_vectors.py real):
  work/run20/real/<case>/reads.hex (golden reads: tile, unit, ARLEN, unit_end), plan.hex (Plan RAM words).
RTL reference: ../cycles.csv of this folder (tb_engine, ORD 0 / 1, nominal BFM, seed 7).

Model (simulated, behavioural, not RTL): a slice serves one unit at a time; a unit of b beats takes b / r cycles; a slice
that starts a unit after being idle pays a start latency L (with the look-ahead claim, back-to-back units hide it);
unit u becomes available when its group_end entry has been written (tb writes one plan word per cycle with p = PW/100);
the matrix ends with the fixed 519-cycle drain + reduce tail (Run 21). r and L are fitted to the RTL ORD-0 cycles and the
fit is checked against the RTL ORD-1 cycles (independent check of the model).
Policies: P0 plan order (RTL ORD 0); P1 largest-first once the plan is complete (RTL ORD 1, scan delay nu + 1);
P2 oracle largest-first from cycle 0 (plan known up front); P3 = P1 + Stream-K-style split of the matrix tail (an idle
slice takes half of the remaining beats of the most loaded slice's unit; costs the 64-beat SC read + L); IDEAL = perfect
balance (sum of beats / 4 / r).
Usage: python3 tailmodel.py   -> tailmodel.json
"""
import os, json, csv, heapq
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{H}/../..")
W = f"{ROOT}/work/run20/real"; S = 4; TAIL = 519; PW = 0.5


def rdhex(p):
    return [int(l.strip(), 16) for l in open(p) if l.strip() and not l.startswith("//")]


def load(case):
    rd = rdhex(f"{W}/{case}/reads.hex"); pl = rdhex(f"{W}/{case}/plan.hex")
    nt = max(r >> 80 & 0xFFFF for r in rd) + 1
    nu = max(r >> 64 & 0xFFFF for r in rd) + 1
    ub = np.zeros(nu, np.int64)
    for r in rd:
        if (r >> 80 & 0xFFFF) == 0: ub[r >> 64 & 0xFFFF] += (r >> 48 & 0xFF) + 1
    ends, n = [], 0
    for i, w in enumerate(pl):
        if w >> 7 & 1: ends.append(i)
        if w >> 6 & 1: n = i + 1; break
    avail = np.array([(e + 1) / PW for e in ends])      # expected cycle the group_end word is written
    return dict(ub=ub, nt=nt, nu=nu, avail=avail, plan_done=n / PW)


def simulate(m, pol, r, L):
    ub, nt, nu, av, pd = m["ub"], m["nt"], m["nu"], m["avail"], m["plan_done"]
    free = [0.0] * S; idle = [True] * S          # slice free time, idle-before flag
    rem_end = [0.0] * S; cur = [None] * S
    t_scan = pd + nu + 1
    seq = []
    for tau in range(nt):
        left = list(range(nu))
        while left:
            s = int(np.argmin(free)); t = free[s]
            if pol == "P2": u = max(left, key=lambda k: (ub[k], -k))
            elif pol in ("P1", "P3") and max(t, av[left[0]] if tau == 0 else 0) >= t_scan:
                u = max(left, key=lambda k: (ub[k], -k)); t = max(t, t_scan)
            else: u = left[0]
            if tau == 0 and pol != "P2": t = max(t, av[u])
            lat = L if (t > free[s] + 1e-9 or idle[s]) else 0.0
            start = t + lat; end = start + ub[u] / r
            idle[s] = False; free[s] = end; left.remove(u); seq.append((s, start, end))
    if pol == "P3":      # Stream-K tail: repeatedly let the earliest-free slice take half of the latest slice's remainder
        for _ in range(16):
            sf = int(np.argmin(free)); sl = int(np.argmax(free))
            gap = free[sl] - free[sf]
            gain = gap / 2 - (L + 64 / r) / 2
            if gain <= 32: break
            rem = free[sl] - free[sf]                          # cycles of work the late slice still has after sf frees
            give = (rem - (L + 64 / r)) / 2
            free[sl] -= give; free[sf] += L + 64 / r + give
    return max(free) + TAIL


def main():
    rows = [r for r in csv.reader(open(f"{H}/cycles.csv"))]
    rtl = {}
    for r in rows:
        name = os.path.basename(r[0]); o = int(r[2])
        if "/work/run20/real/" in r[0] or r[0].startswith("work/run20/real/"): rtl[(name, o)] = int(r[11])
    cases = sorted({k[0] for k in rtl})
    M = {c: load(c) for c in cases}
    # fit r, L to ORD 0
    best = None
    for r in np.arange(0.85, 1.001, 0.005):
        for L in range(0, 401, 20):
            e = [simulate(M[c], "P0", r, L) / rtl[(c, 0)] - 1 for c in cases if (c, 0) in rtl]
            sc = float(np.mean(np.square(e)))
            if best is None or sc < best[0]: best = (sc, r, L)
    _, r, L = best
    out = dict(fit=dict(r=round(float(r), 3), L=L), cases={})
    for c in cases:
        m = M[c]; d = {p: simulate(m, p, r, L) for p in ("P0", "P1", "P2", "P3")}
        d["IDEAL"] = m["ub"].sum() * m["nt"] / S / r + TAIL
        d["rtl0"] = rtl.get((c, 0)); d["rtl1"] = rtl.get((c, 1)); d["nu"] = int(m["nu"]); d["nt"] = int(m["nt"])
        d["ub_cv"] = float(m["ub"].std() / m["ub"].mean())
        out["cases"][c] = d
    def err(p, o):
        e = [v[p] / v[f"rtl{o}"] - 1 for v in out["cases"].values() if v.get(f"rtl{o}")]
        return dict(mean=float(np.mean(e)), mae=float(np.mean(np.abs(e))), max=float(np.max(np.abs(e))))
    out["fit_err_P0_vs_rtl0"] = err("P0", 0); out["check_P1_vs_rtl1"] = err("P1", 1)
    grp = {}
    for c, v in out["cases"].items():
        g = c.split(".")[2]; grp.setdefault(g, []).append(v)
    out["by_group"] = {g: {p: float(np.mean([x[p] / x["P0"] - 1 for x in vs])) for p in ("P1", "P2", "P3", "IDEAL")} for g, vs in grp.items()}
    json.dump(out, open(f"{H}/tailmodel.json", "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("fit", "fit_err_P0_vs_rtl0", "check_P1_vs_rtl1", "by_group")}, indent=1))


if __name__ == "__main__":
    main()
