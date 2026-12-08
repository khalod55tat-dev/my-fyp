"""BitSieve A3.1 cycle-level engine model (Run 9, 2026-12-07).

Discrete-event model of one decode token on the KV260 build (A3 §2, §6): a shared front-end, S replay slices, each on
its own AXI HP port, a shared DDR4 controller, ping-pong accumulator banks with a 256-cycle scale drain, and a tile-end
reduce. Work units and AXI reads come from the A3.1 golden model (model/golden/bitsieve_a3.py: front_end, plan, units),
so the burst list is the real one for each token's activations.

Granularity: one event per 16-beat (256 B) AXI read. The PS slices any HP-port burst longer than 16 beats into 16-beat
bursts (AMD wiki "Traffic Shaping of HP Ports"), and every BitSieve chunk is exactly 256 B, so the engine issues 16-beat
reads directly. The outstanding-read limit O counts these 16-beat commands (HP-port issuing capability is a 4-bit field,
1..16 commands).

Timing rules (all in PL cycles at f_pl):
  AR issue      : <= 1 read per cycle per port; read k waits until read k-O has been consumed (O outstanding).
  DRAM          : one shared FCFS server; a read arrives L/2 after issue; service = 16/R cycles (+ pen cycles if the
                  read starts a new run, i.e. a non-contiguous address: row-miss proxy); data returns L/2 later.
  port + lanes  : <= 1 beat per cycle per slice; the lanes consume a beat when it arrives (router + operand table).
  scale stage   : at unit end the bank swaps and the 4 DSPs drain it in `drain` cycles; unit n may not start its first
                  beat before the drain of unit n-2 (same bank) is done (STALL_SCALE).
  dispatch      : dynamic, in (tile, group) order. claim='issue': a slice claims its next unit as soon as it has issued
                  the last read of the current one (look-ahead, A3 intent); claim='done': only after its data is consumed.
  front-end     : desc fetch (L + 8) -> pass 1 (d_in/4) -> scan (15) -> pass 2 + planner at p2 columns/cycle; group g's
                  unit is available when its plan entries exist (overlap, A3 §6.1 step 5).
  matrix end    : last drain, then the last tile's reduce (1024/red rows per cycle) -> done. Earlier tiles' reduces overlap.
The model is engine-only: VU work between matrices (norms, RoPE, attention, SiLU) is not included here; Run 11 adds it in
model/cycle/bitsieve_vu.py (token timeline). Run 11 also adds the cfg options desc_prefetch and hist_fused (default off)
and returns the per-tile reduce end times (red_end).
"""
import heapq, math, sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "golden"))
import bitsieve_a3 as A

KV260 = dict(name="KV260", S=4, f=250e6, peak=19.2e9, eta=0.845, L_ns=300, O=16, pen_ns=0.0, claim="issue",
             p2=4, red=4, drain=256, half_units=())
A7LITE = dict(name="A7-Lite", S=1, f=100e6, peak=1.6e9, eta=0.963, L_ns=200, O=8, pen_ns=0.0, claim="issue",
              p2=4, red=4, drain=256, half_units=())


def unit_reads(u, half=False):
    """16-beat reads of one work unit: list of run-start flags (1 = first read of an SC burst or of a run).
    half=True splits the unit at column 64 of its group into two units, each re-reading the 1 KB scale burst."""
    def reads(es):
        out = []
        for e in es:
            n = 4 if e[0] == A.REG_SC else 2 * e[2]          # SC 1 KB = 4 x 256 B; a column = 2 planes x 256 B
            out += [1] + [0] * (n - 1)
        return out
    if not half: return [reads(u)]
    sc = [e for e in u if e[0] == A.REG_SC]; g = sc[0][1] if sc else None
    data = [e for e in u if e[0] != A.REG_SC]
    if g is None or not data: return [reads(u)]
    lo, hi = [], []
    for e in data:
        reg, s, n = e[0], e[1], e[2]; mid = g * A.G + 64
        if s + n <= mid: lo.append(e)
        elif s >= mid: hi.append(e)
        else: lo.append((reg, s, mid - s) + e[3:]); hi.append((reg, mid, s + n - mid) + e[3:])
    return [reads(sc + p) for p in (lo, hi) if p]


def matrix_units(tiers, mode, n_tiles, half=False):
    us = A.units(A.plan(tiers, mode))
    per_group = []
    for u in us:
        g = u[0][1] if u[0][0] == A.REG_SC else u[0][1] // A.G
        per_group.append((g, unit_reads(u, half)))
    return per_group                      # same plan for every tile


def sim_matrix(per_group, d_in, n_tiles, cfg, t0=0.0):
    """Simulate one matrix (one descriptor). Returns a dict of times (cycles) and counters."""
    S, O, drain = cfg["S"], cfg["O"], cfg["drain"]
    cyc_ns = 1e9 / cfg["f"]; L = cfg["L_ns"] / cyc_ns; Lq = Lr = L / 2
    R = cfg["peak"] * cfg["eta"] / 16 / cfg["f"]          # sustained DRAM beats per PL cycle
    svc = 16.0 / R; pen = cfg["pen_ns"] / cyc_ns
    # front-end
    # Run 11 options: desc_prefetch = descriptor already fetched during the previous VU step (no L + 8);
    # hist_fused = the VU's INT8 quantise pass also fills the 15-bin histogram, so pass 1 is not on the critical path.
    t_desc = t0 + (0 if cfg.get("desc_prefetch") else L + 8)
    t_scan = t_desc + (0 if cfg.get("hist_fused") else d_in / 4) + 15
    n_groups = d_in // A.G; ready = {}
    t = t_scan
    for g in range(n_groups):
        t = max(t + A.G / cfg["p2"], t)                    # pass 2 at p2 columns/cycle; planner keeps up (1 entry/cycle)
        ready[g] = t + 4
    queue = []                                              # (avail, tile, reads)
    for tau in range(n_tiles):
        for g, parts in per_group:
            for rd in parts: queue.append((ready[g], tau, rd))
    qi = 0
    dram_free = t0
    lane_free = [t0] * S; ar_free = [t0] * S
    hist = [[] for _ in range(S)]                           # per slice: drain_end of each unit taken
    cur = [None] * S; k_idx = [0] * S; inflight = [[] for _ in range(S)]
    beats = [0] * S; stall_scale = [0.0] * S; first_issue = None
    unit_log = []                                           # (tile, slice, cons_end, drain_end)
    heap = [(t0, s) for s in range(S)]; heapq.heapify(heap); done = [False] * S
    cur_tile = [0] * S; bank_ok = [0.0] * S; ustart = [0.0] * S
    while heap:
        t, s = heapq.heappop(heap)
        if cur[s] is None:                                  # claim the next unit
            if qi >= len(queue): done[s] = True; continue
            av, tau, rd = queue[qi]; qi += 1
            tc = max(t, av)
            cur[s] = rd; k_idx[s] = 0; cur_tile[s] = tau
            h = hist[s]; bank_ok[s] = h[-2] if len(h) >= 2 else t0
            heapq.heappush(heap, (tc, s)); continue
        k = k_idx[s]; rd = cur[s]
        ti = t
        if first_issue is None: first_issue = ti
        arr = ti + Lq; st = arr if arr > dram_free else dram_free
        dur = svc + (pen if rd[k] else 0.0); dram_free = st + dur
        ds = st + Lr
        lf = lane_free[s]
        if k == 0:
            if bank_ok[s] > max(ds, lf): stall_scale[s] += bank_ok[s] - max(ds, lf)
            lf = max(lf, bank_ok[s])
        ds = max(ds, lf); de = max(ds + 16, st + dur + Lr)
        if k == 0: ustart[s] = ds
        lane_free[s] = de; inflight[s].append(de); beats[s] += 16
        ar_free[s] = ti + 1
        k += 1; k_idx[s] = k
        if k < len(rd):
            nxt = ti + 1
            if len(inflight[s]) >= O: nxt = max(nxt, inflight[s][-O])
            heapq.heappush(heap, (nxt, s))
        else:                                               # unit fully issued
            cons_end = de; h = hist[s]
            d_start = max(cons_end, h[-1] if h else t0); d_end = d_start + drain; h.append(d_end)
            unit_log.append((cur_tile[s], s, cons_end, d_end, ustart[s], len(rd)))
            cur[s] = None
            if cfg["claim"] == "issue":
                nxt = ti + 1
                if len(inflight[s]) >= O: nxt = max(nxt, inflight[s][-O])
            else: nxt = de
            heapq.heappush(heap, (nxt, s))
        if len(inflight[s]) > 64: inflight[s] = inflight[s][-O:]
    # tile-end reduces (sequential reduce unit), last one exposed
    red_c = A.T / cfg["red"]; red_end = {}; viol = 0
    by_tile = {}
    for tau, s, ce, de_, *_ in unit_log: by_tile.setdefault(tau, []).append(de_)
    prev = t0
    for tau in range(n_tiles):
        rs = max(max(by_tile[tau]), prev); red_end[tau] = rs + red_c; prev = red_end[tau]
    for tau, s, ce, de_, *_ in unit_log:                   # partial-y buffer reuse check (tile parity, 2 buffers)
        if tau >= 2 and de_ - drain < red_end[tau - 2]: viol += 1
    t_cons = max(u[2] for u in unit_log)
    t_done = red_end[n_tiles - 1] + 2
    busy_beats = sum(beats)
    return dict(t0=t0, t_first_issue=first_issue, t_cons=t_cons, t_done=t_done, beats=busy_beats,
                beats_slice=beats, stall_scale=sum(stall_scale), buf_violations=viol,
                port_util=busy_beats / (S * (t_cons - first_issue)), units=len(queue),
                red_end=[red_end[k] for k in range(n_tiles)],
                t_fe_scan=t_scan, unit_log=unit_log if cfg.get("log") else None)


def token(mats, cfg):
    """mats: list of (per_group, d_in, n_tiles, label). Matrices run back to back (VU time excluded).
    Returns total cycles and a per-matrix breakdown."""
    t = 0.0; rows = []
    for per_group, d_in, nt, lab in mats:
        r = sim_matrix(per_group, d_in, nt, cfg, t0=t)
        r["label"] = lab; r["fe"] = r["t_first_issue"] - t; r["tail"] = r["t_done"] - r["t_cons"]
        r["stream"] = r["t_cons"] - r["t_first_issue"]; r["total"] = r["t_done"] - t
        rows.append(r); t = r["t_done"]
    return t, rows
