"""Run 9 step 3: cycle-level model of the KV260 engine on real Qwen3-0.6B plans (8 decode tokens, 2 prompts).
E1 operating points x DRAM bounds (+ LM head INT8 / INT4) -> ms/token, tok/s (engine only), loss breakdown
E2 outstanding reads O x HP latency L (N3.0 and D4)
E3 ablations at N3.0: dispatch claim rule, half-group units for o/down, reduce rate, pass-2 rate, drain length
E4 per-group breakdown (front-end, stream, tail) at N3.0
E5 A7-Lite (1 slice, DDR3 x16 via MIG, 100 MHz)
usage: cd sim/2026-12-07_run9_cycle_model && python3 study.py -> results.json  (~2-4 min on 1 CPU)"""
import json, time, numpy as np, common as M
PEN = json.load(open(f"{M.HERE}/calib.json"))["pen_ns"]
DRAM = {"optimistic": dict(eta=0.914, pen_ns=0.0, L_ns=300), "nominal": dict(eta=0.845, pen_ns=PEN, L_ns=300),
        "pessimistic": dict(eta=0.845, pen_ns=28.0, L_ns=600)}
TOK = range(8); F = 250e6
cache = {}
def mats(point, tok, half=()):
    k = (point, tok, half)
    if k not in cache: cache[k] = M.layer_mats(point, tok, half)
    return cache[k]
def run(point, cfg, toks=TOK, half=()):
    ms, rows_all, nb = [], [], 0
    for t in toks:
        m, nb = mats(point, t, half); T, rows = M.C.token(m, cfg); ms.append(T / cfg["f"] * 1e3); rows_all.append(rows)
    return ms, rows_all, nb
def lm(kind, cfg):
    m, nb = M.lm_head(kind); T, rows = M.C.token([m], cfg); return T / cfg["f"] * 1e3, nb
out = dict(pen_ns=PEN, dram=DRAM, tokens=len(TOK)); t0 = time.time()
# ---------- E1
e1 = {}
for dn, dk in DRAM.items():
    cfg = M.cfg(**dk); e1[dn] = {}
    for kind in ("int8", "int4"):
        ms, nb = lm(kind, cfg); e1[dn][f"lm_{kind}"] = dict(ms=ms, MB=nb / 1e6, ideal_ms=nb / 16e9 * 1e3)
    for p in M.POINTS:
        ms, rows, nb = run(p, cfg)
        r0 = [r for rr in rows for r in rr]
        fe = np.mean([sum(r["fe"] for r in rr) for rr in rows]) / F * 1e3
        tail = np.mean([sum(r["tail"] for r in rr) for rr in rows]) / F * 1e3
        stream = np.mean([sum(r["stream"] for r in rr) for rr in rows]) / F * 1e3
        e1[dn][p] = dict(ms_mean=float(np.mean(ms)), ms_min=float(np.min(ms)), ms_max=float(np.max(ms)), MB=nb / 1e6,
                         ideal_ms=nb / 16e9 * 1e3, fe_ms=fe, stream_ms=stream, tail_ms=tail,
                         port_util=float(np.mean([r["port_util"] for r in r0])),
                         stall_scale_cyc=float(np.mean([sum(r["stall_scale"] for r in rr) for rr in rows])),
                         buf_violations=int(sum(r["buf_violations"] for r in r0)))
        for kind in ("int8", "int4"):
            tot = e1[dn][p]["ms_mean"] + e1[dn][f"lm_{kind}"]["ms"]
            e1[dn][p][f"tok_s_lm_{kind}"] = 1e3 / tot
            e1[dn][p][f"tok_s_lm_{kind}_vu"] = 1e3 / (tot + 1.8)    # + attention at ctx 512 with a 128-MAC VU [est, A3 §3.1]
    print("E1", dn, {p: round(e1[dn][p]["ms_mean"], 2) for p in M.POINTS}, round(time.time() - t0), flush=True)
out["E1"] = e1
# ---------- E2
e2 = {}
for p in ("N3.0", "D4"):
    e2[p] = {}
    for L in (100, 200, 300, 500, 800):
        for O in (1, 2, 4, 8, 16, 32):
            cfg = M.cfg(**DRAM["nominal"]); cfg.update(L_ns=L, O=O)
            ms, rows, nb = run(p, cfg, toks=(0, 4)); e2[p][f"L{L}_O{O}"] = dict(ms=float(np.mean(ms)), ideal_ms=nb / 16e9 * 1e3)
print("E2 done", round(time.time() - t0), flush=True)
out["E2"] = e2
# ---------- E3
base = M.cfg(**DRAM["nominal"]); e3 = {}
var = {"nominal (claim at issue, p2 4, reduce 4 rows/c, drain 256)": (dict(), ()),
       "claim only when unit consumed": (dict(claim="done"), ()),
       "half-group units for o and down": (dict(), ("o", "down")),
       "half-group units for all groups": (dict(), ("qkv", "o", "gu", "down")),
       "reduce 1 row/cycle": (dict(red=1), ()),
       "pass 2 at 1 column/cycle": (dict(p2=1), ()),
       "drain 128 cycles (8 DSPs)": (dict(drain=128), ()),
       "3 slices": (dict(S=3), ()), "2 slices": (dict(S=2), ()), "8 slices": (dict(S=8), ())}
for name, (kw, half) in var.items():
    c = dict(base); c.update(kw); ms, rows, nb = run("N3.0", c, half=half)
    e3[name] = dict(ms=float(np.mean(ms)), MB=nb / 1e6,
                    tail_ms=np.mean([sum(r["tail"] for r in rr) for rr in rows]) / F * 1e3,
                    fe_ms=np.mean([sum(r["fe"] for r in rr) for rr in rows]) / F * 1e3,
                    port_util=float(np.mean([r["port_util"] for rr in rows for r in rr])))
print("E3 done", round(time.time() - t0), flush=True)
out["E3"] = e3
# ---------- E4
ms, rows, nb = run("N3.0", base); e4 = {}
for g in M.GROUPS:
    rs = [r for rr in rows for r in rr if r["label"].endswith("." + g)]
    tot = sum(r["total"] for r in rs); e4[g] = dict(fe_pct=100 * sum(r["fe"] for r in rs) / tot, tail_pct=100 * sum(r["tail"] for r in rs) / tot,
                                                   stream_pct=100 * sum(r["stream"] for r in rs) / tot, us_per_matrix=tot / len(rs) / F * 1e6,
                                                   port_util=float(np.mean([r["port_util"] for r in rs])))
out["E4"] = e4
# ---------- E5 A7-Lite
e5 = {}
for p in ("D4", "N3.0", "S2.5"):
    c = dict(M.C.A7LITE); ms, rows, nb = run(p, c, toks=(0, 4))
    lm8, _ = lm("int8", c); e5[p] = dict(ms=float(np.mean(ms)), ideal_ms=nb / 1.6e9 * 1e3, lm_int8_ms=lm8,
                                         tok_s_lm_int8=1e3 / (np.mean(ms) + lm8))
out["E5"] = e5
json.dump(out, open(f"{M.HERE}/results.json", "w"), indent=1, default=float); print("done", round(time.time() - t0))
