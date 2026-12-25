"""Run 39: the Run-9 cycle-level engine model generalised to a row slice of h rows per tile (NM2, one BitSieve unit
per rank / DIMM). With h = 1024 it reproduces model/cycle/bitsieve_cycle.sim_matrix exactly (checked by selftest()).

A unit that holds h rows of every tile reads, per selected column, 2 planes x h/4 B (= h/2 B contiguous, A3 §5 [S0_j S1_j]),
and h B of s8 scales per scale group (SC). Contiguous ranges are cut into reads of <= 256 B (16 beats). DRAM service
per read = bytes / sustained rate (+ run-start penalty on the first read of a contiguous range), as in Run 9; the
DDR4 x64 burst is 64 B, so a read is rounded up to 64 B (never needed for h >= 128: a column is >= 64 B).
Drain = h / 4 cycles (4 DSPs, Run 21), reduce = h / red cycles. Everything else (front-end, dispatch, O outstanding,
look-ahead claim, ping-pong banks) is the Run-9 model unchanged.
"""
import heapq, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); sys.path.insert(0, f"{ROOT}/model/cycle")
import bitsieve_a3 as A, bitsieve_cycle as C


def unit_reads_h(u, h):
    """reads of one work unit for tile height h: list of (run_start_flag, bytes)."""
    out = []
    for e in u:
        nb = h if e[0] == A.REG_SC else e[2] * h // 2
        first = 1
        while nb > 0:
            b = min(256, nb); out.append((first, max(64, b))); first = 0; nb -= b
    return out


def matrix_units_h(tiers, mode, h):
    us = A.units(A.plan(tiers, mode)); pg = []
    for u in us:
        g = u[0][1] if u[0][0] == A.REG_SC else u[0][1] // A.G
        pg.append((g, unit_reads_h(u, h)))
    return pg


def unit_bytes(pg):
    return sum(b for _, rd in pg for _, b in rd)


def sim_matrix_h(per_group, d_in, n_tiles, h, cfg, t0=0.0):
    S, O = cfg["S"], cfg["O"]; drain = h * cfg["drain"] / 1024
    cyc_ns = 1e9 / cfg["f"]; L = cfg["L_ns"] / cyc_ns; Lq = Lr = L / 2
    Rb = cfg["peak"] * cfg["eta"] / cfg["f"]             # sustained DRAM bytes per PL cycle
    pen = cfg["pen_ns"] / cyc_ns
    t_desc = t0 + (0 if cfg.get("desc_prefetch") else L + 8)
    t_scan = t_desc + (0 if cfg.get("hist_fused") else d_in / 4) + 15
    ready = {}; t = t_scan
    for g in range(d_in // A.G):
        t = t + A.G / cfg["p2"]; ready[g] = t + 4
    queue = [(ready[g], tau, rd) for tau in range(n_tiles) for g, rd in per_group]
    qi = 0; dram_free = t0
    lane_free = [t0] * S; hist = [[] for _ in range(S)]
    cur = [None] * S; k_idx = [0] * S; inflight = [[] for _ in range(S)]
    beats = [0] * S; first_issue = None; unit_log = []
    heap = [(t0, s) for s in range(S)]; heapq.heapify(heap)
    cur_tile = [0] * S; bank_ok = [0.0] * S
    while heap:
        t, s = heapq.heappop(heap)
        if cur[s] is None:
            if qi >= len(queue): continue
            av, tau, rd = queue[qi]; qi += 1
            cur[s] = rd; k_idx[s] = 0; cur_tile[s] = tau
            hh = hist[s]; bank_ok[s] = hh[-2] if len(hh) >= 2 else t0
            heapq.heappush(heap, (max(t, av), s)); continue
        k = k_idx[s]; rd = cur[s]; flag, nb = rd[k]; nbeat = nb / 16
        ti = t
        if first_issue is None: first_issue = ti
        arr = ti + Lq; st = arr if arr > dram_free else dram_free
        dur = nb / Rb + (pen if flag else 0.0); dram_free = st + dur
        ds = st + Lr; lf = lane_free[s]
        if k == 0: lf = max(lf, bank_ok[s])
        ds = max(ds, lf); de = max(ds + nbeat, st + dur + Lr)
        lane_free[s] = de; inflight[s].append(de); beats[s] += nbeat
        k += 1; k_idx[s] = k
        nxt = ti + 1
        if len(inflight[s]) >= O: nxt = max(nxt, inflight[s][-O])
        if k >= len(rd):
            hh = hist[s]; d_start = max(de, hh[-1] if hh else t0); hh.append(d_start + drain)
            unit_log.append((cur_tile[s], s, de, d_start + drain)); cur[s] = None
            if cfg["claim"] != "issue": nxt = de
        heapq.heappush(heap, (nxt, s))
        if len(inflight[s]) > 64: inflight[s] = inflight[s][-O:]
    red_c = h / cfg["red"]; by_tile = {}; red_end = []
    for tau, s, ce, de_ in unit_log: by_tile.setdefault(tau, []).append(de_)
    prev = t0
    for tau in range(n_tiles):
        rs = max(max(by_tile[tau]), prev); prev = rs + red_c; red_end.append(prev)
    t_cons = max(u[2] for u in unit_log)
    return dict(t_first_issue=first_issue, t_cons=t_cons, t_done=red_end[-1] + 2, beats=sum(beats),
                red_end=red_end, port_util=sum(beats) / (S * (t_cons - first_issue)))


def selftest():
    import numpy as np
    sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run9_cycle_model"); import common as M
    rng = np.random.default_rng(1); x = rng.standard_normal(1024) * np.exp(rng.standard_normal(1024))
    xi = np.clip(np.round(x / (np.abs(x).max() / 127)), -127, 127).astype(np.int64)
    cfg = M.cfg(pen_ns=3.77, desc_prefetch=True, hist_fused=True)
    for mode, B, rh in ((A.M1, 3.0, 0.05), (A.M3, 4.0, 0.0), (A.M0, 2.0, 0.0)):
        Nh, Na = A.budgets(mode, B, rh, 1024); fe = A.front_end(xi, Nh, Na, mode)
        r0 = C.sim_matrix(C.matrix_units(fe["tiers"], mode, 4), 1024, 4, cfg)
        r1 = sim_matrix_h(matrix_units_h(fe["tiers"], mode, 1024), 1024, 4, 1024, cfg)
        assert abs(r0["t_done"] - r1["t_done"]) < 1e-6 and r0["beats"] == r1["beats"], (r0["t_done"], r1["t_done"])
    return True


if __name__ == "__main__":
    print("selftest h=1024 == Run-9 model:", selftest())
