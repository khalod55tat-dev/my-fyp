"""Run 42: the Run-39 tile-height engine model (nm_cycle.sim_matrix_h) with two additions, so it can be checked against
the RTL bench and then used with an explicit outstanding-read limit O and HP latency L.

  bfm mode  (cfg["bfm"] = dict(lmin, lmax, rv, ar, pipe, seed)): the memory of the Run-12 randomised AXI BFM used by
            tb_core41 instead of the shared DDR: every port is served on its own (no shared DRAM queue), a read waits
            for AR acceptance (geometric, probability ar per cycle), then a latency drawn uniformly from lmin..lmax
            cycles, then its beats arrive at rv beats per cycle (RVALID probability); pipe = fixed RTL cycles per read
            outside the BFM (AGU -> AR register, R -> router -> lane registers), the one fitted parameter.
  ddr mode  (default): exactly nm_cycle.sim_matrix_h (checked by selftest()).
Both modes keep the Run-9 rules for front-end, dispatch, look-ahead claim, drain h/4, reduce h/4, O outstanding reads.
"""
import heapq, os, sys, random
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-25_run39_nm2_ranks"); import nm_cycle as NC
A = NC.A


def sim_matrix_h(per_group, d_in, n_tiles, h, cfg, t0=0.0):
    S, O = cfg["S"], cfg["O"]; drain = h * cfg["drain"] / 1024
    cyc_ns = 1e9 / cfg["f"]; L = cfg["L_ns"] / cyc_ns; Lq = Lr = L / 2
    Rb = cfg["peak"] * cfg["eta"] / cfg["f"]
    pen = cfg["pen_ns"] / cyc_ns
    bfm = cfg.get("bfm"); rng = random.Random(bfm["seed"]) if bfm else None
    t_desc = t0 + (0 if cfg.get("desc_prefetch") else L + 8)
    t_scan = t_desc + (0 if cfg.get("hist_fused") else d_in / 4) + 15
    ready = {}; t = t_scan
    for g in range(d_in // A.G):
        t = t + A.G / cfg["p2"]; ready[g] = t + 4
    queue = [(ready[g], tau, rd) for tau in range(n_tiles) for g, rd in per_group]
    # Run 26 ORD 1 (cfg["ord"] = 1, the bs_core default): once the plan is complete (last group ready), each tile's
    # remaining units go out largest first (ties -> plan order); before that, plan order (front-end overlap)
    ordp = cfg.get("ord", 0); t_pdone = max(ready.values()); nu = len(per_group)
    ubytes = [sum(b for _, b in rd) for _, rd in per_group]; left = [list(range(nu)) for _ in range(n_tiles)]; ctile = 0
    qi = 0; dram_free = t0; port_free = [t0] * S
    lane_free = [t0] * S; hist = [[] for _ in range(S)]
    cur = [None] * S; k_idx = [0] * S; inflight = [[] for _ in range(S)]
    beats = [0] * S; first_issue = None; unit_log = []
    heap = [(t0, s) for s in range(S)]; heapq.heapify(heap)
    cur_tile = [0] * S; bank_ok = [0.0] * S
    while heap:
        t, s = heapq.heappop(heap)
        if cur[s] is None:
            if qi >= len(queue): continue
            if ordp:
                lt = left[ctile]
                j = max(lt, key=lambda u: (ubytes[u], -u)) if t >= t_pdone else lt[0]
                lt.remove(j); av, tau, rd = ready[per_group[j][0]], ctile, per_group[j][1]
                if not lt: ctile += 1
                qi += 1
            else:
                av, tau, rd = queue[qi]; qi += 1
            cur[s] = rd; k_idx[s] = 0; cur_tile[s] = tau
            hh = hist[s]; bank_ok[s] = hh[-2] if len(hh) >= 2 else t0
            heapq.heappush(heap, (max(t, av), s)); continue
        k = k_idx[s]; rd = cur[s]; flag, nb = rd[k]; nbeat = nb / 16
        ti = t
        if first_issue is None: first_issue = ti
        if bfm:
            acc = 0
            while rng.random() > bfm["ar"]: acc += 1
            lat = rng.randint(bfm["lmin"], bfm["lmax"]) + bfm["pipe"]
            st = max(ti + acc + lat, port_free[s]); dur = nbeat / bfm["rv"]; port_free[s] = st + dur
            ds = st; de_bus = st + dur
        else:
            arr = ti + Lq; st = arr if arr > dram_free else dram_free
            dur = nb / Rb + (pen if flag else 0.0); dram_free = st + dur
            ds = st + Lr; de_bus = st + dur + Lr
        lf = lane_free[s]
        if k == 0: lf = max(lf, bank_ok[s])
        ds = max(ds, lf); de = max(ds + nbeat, de_bus)
        lane_free[s] = de; inflight[s].append(de); beats[s] += nbeat
        k += 1; k_idx[s] = k
        nxt = ti + (cfg.get("ar_gap", 1))
        if len(inflight[s]) >= O: nxt = max(nxt, inflight[s][-O])
        if k >= len(rd):
            hh = hist[s]; d_start = max(de, hh[-1] if hh else t0); hh.append(d_start + drain)
            unit_log.append((cur_tile[s], s, de, d_start + drain)); cur[s] = None
            if cfg["claim"] != "issue": nxt = de
        heapq.heappush(heap, (nxt, s))
        if len(inflight[s]) > 4 * O: inflight[s] = inflight[s][-O:]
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
    for O in (16, 32):
        cfg = M.cfg(pen_ns=3.77, desc_prefetch=True, hist_fused=True, O=O)
        for mode, B, rh in ((A.M1, 3.0, 0.05), (A.M0, 2.0, 0.0)):
            Nh, Na = A.budgets(mode, B, rh, 1024); tiers = A.front_end(xi, Nh, Na, mode)["tiers"]
            for h in (1024, 256, 128):
                pg = NC.matrix_units_h(tiers, mode, h)
                r0 = NC.sim_matrix_h(pg, 1024, 4, h, cfg); r1 = sim_matrix_h(pg, 1024, 4, h, cfg)
                assert abs(r0["t_done"] - r1["t_done"]) < 1e-6, (h, r0["t_done"], r1["t_done"])
    return True


if __name__ == "__main__":
    print("selftest ddr mode == Run-39 nm_cycle:", selftest())
