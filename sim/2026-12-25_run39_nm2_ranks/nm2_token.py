"""Run 39 E3: NM2 token model, N BitSieve units (one per rank / DIMM) behind one shared host link
[sim, cycle-level engine (E1, nm2_engine.json) + Run-11 op-level VU + link model].

Placement = Run-38 MEM-B per unit: weights, plans, lanes, reduce, top-K tracker, pass 2 and attention (KV stream + MACs)
memory side; the host keeps the element-wise VU (norms, RoPE, SiLU, quantise) and control.
  matrices   : each unit runs its row slice (E1); matrix time = busiest unit.
  attention  : the 8 kv heads are split over the units (N <= 8), each unit streams its heads' K / V from its own rank.
  LM head    : pass 1 tiles round robin; each unit keeps its own top-K (K = 512) and refines its own K rows (pass 2 per
               unit = K rows, as one unit today); the host picks the best of N*K refined logits (= exact: the union of the
               local top-K lists contains the global top-K). Option 'p2split' (est.): a second round trip sends the merged
               global top-K back and each unit refines only its share (~K/N rows).
Link (one shared host link, rate R, extra round trip RTT): per matrix descriptor (32 B per unit) + x (INT8 d_in + 4 B
s_x, sent once with a rank broadcast, or N times unicast) in, y rows as 64-b words out (or narrowed: 2 B fp16 / row after
a memory-side final scale), one RTT per matrix; per layer q + new k / v in, attention output (fp32) out, one RTT; head x
in, N * (2K + 2) words out. 'serial': link time adds to the engine time (Run 38). 'overlap': only x and the y rows of the
last tile of each unit are exposed; earlier tiles' y crosses while later tiles stream.
Baselines: HOST (one engine at the host on the shared channel = N 1, no link: the A3 KV260 build, 62.1 tok/s for
Qwen3-0.6B at ctx 512 in Run 38), dense INT4 (D4) at the host and in N units.
usage (repo root): python3 sim/2026-12-25_run39_nm2_ranks/nm2_token.py -> nm2_token.json"""
import os, sys, json, math, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/cycle"); import bitsieve_vu as VU
E = json.load(open(f"{HERE}/nm2_engine.json")); MODELS = E["models"]
F = 250e6; L_DDR = 300.0; K = 512; YB = 8
FIX = dict(VU.VU_KV260, cmdq=True, tile_stream=True, kv_ports=4, kv_L_ns=L_DDR)
DEFAULT_LINK = dict(rate=16.2, rtt=100, bcast=True, ybytes=8, mode="serial")      # the shared DDR4 channel itself
RATES = [2, 4, 8, 16.2, 32, 64]; RTTS = [100, 500, 1000]


def shapes(m):
    return {"qkv": ((m["nq"] + 2 * m["nkv"]) * m["hd"], m["H"]), "o": (m["H"], m["nq"] * m["hd"]),
            "gu": (2 * m["F"], m["H"]), "down": (m["H"], m["F"])}


def eng_list(r, m):
    """expand the simulated layers to all layers (sampled models: nearest simulated layer)."""
    lay = r["layers"]; n = m["layers"]; out = []
    for i in range(n):
        j = min(len(lay) - 1, round(i * (len(lay) - 1) / max(1, n - 1)))
        out.append({g: dict(total=v["cyc"], red_end=v["red_end"]) for g, v in lay[j].items()})
    return out


def p2_cycles(v, m, rows):
    rate, Lc = VU.kv_rate(v)
    return Lc + max(rows * (m["H"] + 16) / rate, rows * m["H"] / v["M"]) + VU.passes(rows, 1, v)


def link_cycles(r, m, N, lk, ctx):
    sh = shapes(m); b_in = b_out = 0.0; exp_out = 0.0; pairs = 0
    lay = r["layers"]; xrep = 1 if lk["bcast"] else N
    for g, (d_out, d_in) in sh.items():
        v = lay[len(lay) // 2][g]
        b_in += m["layers"] * (32 * N + xrep * (d_in + 4))
        b_out += m["layers"] * lk["ybytes"] * d_out
        exp_out += m["layers"] * lk["ybytes"] * min(d_out, N * v["h"])        # last tile of every unit
        pairs += m["layers"]
    qd, kd = m["nq"] * m["hd"], m["nkv"] * m["hd"]
    b_in += m["layers"] * (qd + 2 * kd); b_out += m["layers"] * 4 * qd; exp_out += m["layers"] * 4 * qd; pairs += m["layers"]
    b_in += 32 * N + xrep * (m["H"] + 4) + 16; ho = N * (2 * K + 2) * 8; b_out += ho; exp_out += ho; pairs += 1
    Bps = lk["rate"] * 1e9
    t_ser = (b_in + b_out) / Bps * F + pairs * lk["rtt"] * 1e-9 * F
    t_ovl = (b_in + exp_out) / Bps * F + pairs * lk["rtt"] * 1e-9 * F
    return dict(bytes=b_in + b_out, b_in=b_in, b_out=b_out, cyc=t_ser if lk["mode"] == "serial" else t_ovl, pairs=pairs)


def token(name, point, N, policy, dr, ctx, lk, p2split=False):
    m = MODELS[name]; r = E["results"][f"{name}|{point}|{N}|{policy}|{dr}"]
    mm = dict(m); v = dict(FIX, ctx=ctx, p2_K=K)
    T, br = VU.token_time(eng_list(r, m), v, mm, head_cyc=r["head"]["cyc"])
    # attention: kv heads split over N units (own rank, own KV stream + MAC array)
    a1 = VU.attention(v, mm); aN = VU.attention(v, dict(mm, nkv=m["nkv"] / N, nq=m["nq"] / N))
    att_old = m["layers"] * (a1["qk"] + a1["av"]); att_new = m["layers"] * (aN["qk"] + aN["av"])
    # pass 2 with the model's row size; per unit K rows (local top-K) or ~K/N (p2split)
    p2_old = [c for p, n, c in VU.head_steps(v, mm) if "pass 2" in n][0]
    p2_new = p2_cycles(v, m, math.ceil(K / N) if p2split else K)
    T += att_new - att_old + p2_new - p2_old; br["attention"] += att_new - att_old; br["head"] += p2_new - p2_old
    br["link"] = 0.0; lkr = None
    if lk is not None:
        lkr = link_cycles(r, m, N, lk, ctx); T += lkr["cyc"] + (2 * lk["rtt"] * 1e-9 * F if p2split else 0)
        br["link"] = lkr["cyc"]
    eng_layers = sum(sum(g["cyc"] for g in l.values()) for l in r["layers"]) * r["scale"]
    return dict(tok_s=F / T, ms=T / F * 1e3, br={k: v_ / F * 1e3 for k, v_ in br.items()},
                link_MB=(lkr["bytes"] / 1e6 if lkr else 0.0), eng_layers_ms=eng_layers / F * 1e3,
                head_p1_ms=r["head"]["cyc"] / F * 1e3)


def imbalance(name, point, N, policy, dr):
    """idle share of unit-time in the matrices (tile policy: units without a tile; row policy: padding rows)."""
    m = MODELS[name]; sh = shapes(m); r = E["results"][f"{name}|{point}|{N}|{policy}|{dr}"]
    lay = r["layers"]; busy = tot = 0.0
    for l in lay:
        for g, (d_out, d_in) in sh.items():
            c = l[g]["cyc"]; rows_held = l[g]["ntu"] * l[g]["h"] * N
            useful = d_out / rows_held                     # row policy: padding; tile policy: idle units / padding
            busy += c * useful; tot += c
    return 1 - busy / tot


if __name__ == "__main__":
    out = dict(default_link=DEFAULT_LINK, K=K, rates=RATES, rtts=RTTS, rows=[])
    def add(**kw): out["rows"].append(kw)
    for name in MODELS:
        for point in E["points"]:
            for dr in E["dram_rules"]:
                for ctx in (512, 4096):
                    host = token(name, point, 1, "row", dr, ctx, None)
                    add(model=name, point=point, dram=dr, ctx=ctx, place="HOST", N=1, policy="-", **host)
                    for N in E["Ns"]:
                        for pol in E["policies"]:
                            for mode in ("serial", "overlap"):
                                lk = dict(DEFAULT_LINK, mode=mode)
                                t = token(name, point, N, pol, dr, ctx, lk)
                                add(model=name, point=point, dram=dr, ctx=ctx, place=f"NM-{mode}", N=N, policy=pol,
                                    imb=imbalance(name, point, N, pol, dr), **t)
                        t = token(name, point, N, "row", dr, ctx, None)
                        add(model=name, point=point, dram=dr, ctx=ctx, place="NM-nolink", N=N, policy="row", **t)
    # link sweep (Qwen3-0.6B and -8B, N3.0, row, run9 rule, ctx 512)
    for name in ("Qwen3-0.6B", "Qwen3-8B"):
        for N in E["Ns"]:
            for rate in RATES:
                for rtt in RTTS:
                    for bc in (True, False):
                        for yb in (8, 2):
                            for mode in ("serial", "overlap"):
                                lk = dict(rate=rate, rtt=rtt, bcast=bc, ybytes=yb, mode=mode)
                                t = token(name, "N3.0", N, "row", "run9", 512, lk)
                                add(model=name, point="N3.0", dram="run9", ctx=512, place="sweep", N=N, policy="row",
                                    rate=rate, rtt=rtt, bcast=bc, ybytes=yb, mode=mode, **t)
            for sp in (False, True):
                t = token(name, "N3.0", N, "row", "run9", 512, DEFAULT_LINK, p2split=sp)
                add(model=name, point="N3.0", dram="run9", ctx=512, place=f"p2split={sp}", N=N, policy="row", **t)
    json.dump(out, open(f"{HERE}/nm2_token.json", "w"))
    print(len(out["rows"]), "rows")
