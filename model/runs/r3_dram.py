"""Run 3: DRAM validation of BitSieve burst plans with Ramulator 2.1 (cycle-level, simulated).
Real GPT-2 124M tier maps (from r3_tiermaps.py) -> bit-plane layout -> Q-aware coalescer (gap <= Theta, AXI 4 KB split)
-> 16-B (DDR3 x16, BL8) or 64-B (DDR4 x64) read requests -> Ramulator (FR-FCFS, open row, RoBaRaCoCh = MIG ROW_BANK_COLUMN).

Layout (A2 spec): row tile of T = 4C rows; per tile, per input column j, one chunk of C bytes per 2-bit plane.
  INT4 sign-magnitude: [S0_j S1_j] interleaved per column.
  Nested INT8 {8,4,skip}: N0 = INT4 pair, N1 = residual pair.  'intl' = [N0a N0b N1a N1b] per column;
                          'sep' = all N0 pairs of the tile, then all N1 pairs of the tile.
Tier per column (per token, hardware budget scan on |x|): 0 skip, 1 = 4-bit, 2 = 8-bit (nested) / for T42S: 1 = 2-bit, 2 = 4-bit.
"""
import numpy as np, sys, os, json, time, subprocess
sys.path.insert(0, "/home/claude/ram/ramulator2/python")
from r3_tiermaps import bins, scan
GPT2 = [("attn.c_attn", 768, 2304), ("attn.c_proj", 768, 768), ("mlp.c_fc", 768, 3072), ("mlp.c_proj", 3072, 768)]
A = dict(np.load("r3_absx.npz"))
def tiers(mode, B, r, v):
    """v: |x_q| row (d,) -> tier vector"""
    d = v.shape[0]; bn = bins(v[None].astype(np.int64))
    if mode == "dense4": return np.ones(d, np.int8)
    if mode == "T4S":
        (m,) = scan(bn, (int(round(B / 4 * d)),)); return m[0].astype(np.int8)
    if mode == "T42S":        # {4,2,skip}: hi = 4-bit (2 chunks), lo = 2-bit (S0 only)
        f = B / (4 * r + 2 * (1 - r)); mh, mt = scan(bn, (int(round(r * f * d)), int(round(f * d))))
        return (mt[0].astype(np.int8) + mh[0].astype(np.int8))
    if mode.startswith("N84"):
        f = B / (8 * r + 4 * (1 - r)); mh, mt = scan(bn, (int(round(r * f * d)), int(round(f * d))))
        return (mt[0].astype(np.int8) + mh[0].astype(np.int8))
    raise ValueError(mode)
def need_chunks(mode, k):
    """per-tile chunk need vector (bool) and 'usable-if-fetched' vector (promotion rule)"""
    d = len(k)
    if mode in ("dense4", "T4S"):
        n = np.repeat(k >= 1, 2); u = np.ones(2 * d, bool)                  # promotion lemma: any gap chunk usable
    elif mode == "T42S":
        n = np.stack([k >= 1, k >= 2], 1).ravel(); u = np.ones(2 * d, bool)
    elif mode == "N84intl":
        n = np.stack([k >= 1, k >= 1, k >= 2, k >= 2], 1).ravel(); u = np.ones(4 * d, bool)
    elif mode == "N84sep":
        n = np.concatenate([np.repeat(k >= 1, 2), np.repeat(k >= 2, 2)])
        u = np.concatenate([np.ones(2 * d, bool), np.repeat(k >= 1, 2)])   # N1 gap chunk usable only if its N0 is fetched
    return n, u
def coalesce(need, theta):
    """runs (start, len) in chunks: a gap of <= theta unneeded chunks between needed chunks is merged (fetched)"""
    idx = np.flatnonzero(need)
    if len(idx) == 0: return []
    brk = np.flatnonzero(np.diff(idx) - 1 > theta)
    starts = np.concatenate([[idx[0]], idx[brk + 1]]); ends = np.concatenate([idx[brk], [idx[-1]]]) + 1
    return list(zip(starts.tolist(), (ends - starts).tolist()))
def n_axi(a, nbytes, lmax=4096):
    """AXI transactions for a byte range: split at Lmax / 4 KB boundaries"""
    return (a + nbytes - 1) // lmax - a // lmax + 1
FOOT = {"dense4": 0.5, "T4S": 0.5, "T42S": 0.5, "N84intl": 1.0, "N84sep": 1.0}   # bytes per weight stored
def build(mode, B, r, C, theta, toks, layers, tx=16, path=None):
    """returns request address array and accounting dict"""
    addrs = []; acc = dict(need=0, fetch=0, usable=0, txn=0, runs=0)
    base = 0; tile_pad = 4096
    for tok in toks:
        base = 0
        for l in range(12):
            for typ, din, dout in GPT2:
                fb = FOOT[mode]; size = int(din * dout * fb)
                if l in layers:
                    k = tiers(mode, B, r, A[f"transformer.h.{l}.{typ}"][tok])
                    T = 4 * C; nt = -(-dout // T)
                    need, usable = need_chunks(mode, k)
                    for t in range(nt):
                        rows = min(T, dout - t * T); Ct = rows // 4          # partial last tile: smaller chunks
                        tb = base + t * int(din * T * fb)
                        bursts = coalesce(need, theta)
                        fet = np.zeros(len(need), bool)
                        for s0, n in bursts:
                            a0 = tb + s0 * Ct; nbytes = n * Ct
                            addrs.append(np.arange(a0, a0 + nbytes, tx, dtype=np.int64))
                            fet[s0:s0 + n] = True; acc["txn"] += n_axi(a0, nbytes); acc["runs"] += 1
                        acc["fetch"] += int(fet.sum()) * Ct; acc["usable"] += int((fet & (need | usable)).sum()) * Ct
                        acc["need"] += int(need.sum()) * Ct
                base += -(-size // tile_pad) * tile_pad
    a = np.concatenate(addrs) if addrs else np.zeros(0, np.int64)
    if path:
        with open(path, "w") as f: f.write("\n".join("LD " + s for s in map(str, a.tolist())) + "\n")
    return a, acc
def ramulator(path, dram="DDR3", org="DDR3_4Gb_x16", timing="DDR3_1600K", width=16, mapper="RoBaRaCoCh"):
    import ramulator as R
    fe = R.frontend.LoadStoreTrace(clock_ratio=1, path=path)
    d = (R.dram.DDR3 if dram == "DDR3" else R.dram.DDR4)(org_preset=org, timing_preset=timing, channel_width=width)
    c = R.controller.GenericDDR(dram=d, scheduler=R.scheduler.FRFCFS(), refresh_manager=R.refresh_manager.AllBank(),
                                row_policy=R.row_policy.Open(), addr_mapper=getattr(R.addr_mapper, mapper)())
    m = R.memory_system.GenericDRAM(clock_ratio=1, controllers=[c], channel_mapper=R.channel_mapper.CacheLineInterleave())
    s = R.Simulation(fe, m); s.run(); st = s.stats["memory_system"]["controller"]
    return {k: st[k] for k in ("cycles", "num_read_reqs", "row_hits", "row_misses", "row_conflicts", "read_throughput_MBps", "avg_read_latency")}
