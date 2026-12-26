"""Run 40 E2: A4 placement / packet variants for N BitSieve units (one per rank / DIMM) behind one shared host link
[sim: Run-39 token model (nm2_token.token, no link) + a per-packet link model defined here].

Placement variants (each adds to the previous one):
  P0  Run-39 default: weights, plans, lanes, reduce, top-K, pass 2, attention memory side; host does every element-wise
      step. Per matrix: x in (INT8 + s_x, rank broadcast), y out as 64-b words; per layer q / k / v back in (INT8) and the
      attention output out (fp32); head: N * (2K + 2) words. 5 round trips per layer.
  P1  memory-side final scale (A3 §7.5) -> y out as fp16 (2 B / row); attention output fp16; head: only the K refine
      words {row, z} per unit (8 B each).
  P2  head-aligned qkv rows: unit u holds q heads 2g, 2g+1, k head g, v head g for its kv groups g, so q/k norm, RoPE,
      quantise, KV append and attention run in the unit; qkv y never crosses; qkv + attention = one round trip
      (x in, attention output fp16 out). 4 round trips per layer.
  P3  gate / up row pairing: unit holds the same rows of gate and up and returns SiLU(g)*u (fp16, F values) instead of
      2F values.
  P4  P3 + o and down split by INPUT columns (Megatron-style): unit u's attention output and SiLU(g)*u are exactly its
      o / down input columns, so they never cross; each unit returns a partial y of o / down (H values, fp16) and the
      host adds N partials. 2 round trips per layer (x -> qkv, attention, o -> partial; x -> gate;up, SiLU, down ->
      partial). Engine time of o / down taken from the row-slice simulation (same bytes per unit) [est]; the host adds
      N partials (VU passes counted). Quality cost (per-slice INT8 scale and budget scan) measured in colsplit.py.
Options: plan made at the host and sent (Plan RAM words, 4 B each, from the Run-39 real plans) vs in every unit (0 B);
x broadcast vs unicast (N copies); serial (link adds to the engine) vs overlap (only the last tile's y is exposed).
Element-wise VU time is kept at the Run-11 host value in every variant (conservative: moved steps run on 1/N of the
data per unit).
usage (repo root): python3 sim/2026-12-26_run40_nm3_a4/a4_packets.py -> a4_packets.json"""
import os, sys, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
R39 = f"{ROOT}/sim/2026-12-25_run39_nm2_ranks"; sys.path.insert(0, R39)
import nm2_token as T39
E = T39.E; MODELS = T39.MODELS; F = T39.F; K = T39.K
VARS = ["P0", "P1", "P2", "P3", "P4"]
RATES = [2, 4, 8, 16.2, 32, 64]; RTTS = [100, 500, 1000]


def link(name, point, N, var, rate=16.2, rtt=100, bcast=True, plan_host=False, mode="serial"):
    m = MODELS[name]; sh = T39.shapes(m); r = E["results"][f"{name}|{point}|{N}|row|run9"]
    lay = r["layers"]; mid = lay[len(lay) // 2]; L = m["layers"]
    xrep = 1 if bcast else N
    qd, kd = m["nq"] * m["hd"], m["nkv"] * m["hd"]
    yb = 8 if var == "P0" else 2
    b_in = b_out = exp_out = 0.0; rtts = 0; parts = {}
    def add(key, i, o, e=None):
        nonlocal b_in, b_out, exp_out
        b_in += i; b_out += o; exp_out += (o if e is None else e)
        parts[key] = parts.get(key, 0.0) + i + o
    if var == "P4":
        H = m["H"]; pl = lambda g: (sum(l[g]["plan_entries"] for l in lay) / len(lay)) * 4 * L if plan_host else 0.0
        add("qkv+attn+o", 3 * 32 * N * L + xrep * (H + 4) * L + pl("qkv") + pl("o"), 2 * N * H * L); rtts += L
        add("gu+down", 2 * 32 * N * L + xrep * (H + 4) * L + pl("gu") + pl("down"), 2 * N * H * L); rtts += L
        sh = {}
    for g, (d_out, d_in) in sh.items():
        v = mid[g]
        plan_b = (sum(l[g]["plan_entries"] for l in lay) / len(lay)) * 4 * L if plan_host else 0.0
        cmd = 32 * N * L; xin = xrep * (d_in + 4) * L
        if g == "qkv" and var in ("P2", "P3"):
            add("qkv+attn", cmd + xin + plan_b, yb * qd * L)          # attention output only
            rtts += L; continue
        rows = d_out // 2 if (g == "gu" and var == "P3") else d_out
        last = min(rows, N * v["h"] // (2 if (g == "gu" and var == "P3") else 1))
        add(g, cmd + xin + plan_b, yb * rows * L, yb * last * L); rtts += L
    if var in ("P0", "P1"):
        ab = 4 if var == "P0" else 2
        add("attn", (qd + 2 * kd) * L, ab * qd * L); rtts += L
    hin = 32 * N + xrep * (m["H"] + 4) + 16
    hout = N * (2 * K + 2) * 8 if var == "P0" else N * K * 8
    add("head", hin, hout); rtts += 1
    Bps = rate * 1e9
    cyc_ser = (b_in + b_out) / Bps * F + rtts * rtt * 1e-9 * F
    cyc_ovl = (b_in + exp_out) / Bps * F + rtts * rtt * 1e-9 * F
    return dict(MB=(b_in + b_out) / 1e6, MB_in=b_in / 1e6, MB_out=b_out / 1e6, rtts=rtts,
                parts={k: v / 1e6 for k, v in parts.items()}, cyc=cyc_ser if mode == "serial" else cyc_ovl)


def token(name, point, N, var, ctx=512, **lk):
    base = T39.token(name, point, N, "row", "run9", ctx, None)
    Tc = base["ms"] * 1e-3 * F
    l = link(name, point, N, var, **lk)
    T = Tc + l["cyc"]
    if var == "P4":                                   # host adds N partials of o and down per layer
        v = dict(T39.FIX, ctx=ctx, p2_K=K); m = MODELS[name]
        T += 2 * m["layers"] * T39.VU.passes(N * m["H"], 1, v)
    return dict(tok_s=F / T, ms=T / F * 1e3, link_ms=l["cyc"] / F * 1e3, nolink_tok_s=base["tok_s"],
                link_MB=l["MB"], MB_in=l["MB_in"], MB_out=l["MB_out"], rtts=l["rtts"], parts=l["parts"])


if __name__ == "__main__":
    out = dict(vars=VARS, rates=RATES, rtts=RTTS, K=K, rows=[])
    def add(**kw): out["rows"].append(kw)
    for name in MODELS:
        for point in E["points"]:
            for ctx in (512, 4096):
                host = T39.token(name, point, 1, "row", "run9", ctx, None)
                add(kind="host", model=name, point=point, ctx=ctx, tok_s=host["tok_s"], ms=host["ms"])
                for N in E["Ns"]:
                    for var in VARS:
                        for mode in ("serial", "overlap"):
                            add(kind="main", model=name, point=point, ctx=ctx, N=N, var=var, mode=mode,
                                **token(name, point, N, var, ctx, mode=mode))
    for name in MODELS:
        for N in E["Ns"]:
            for var in VARS:
                for rate in RATES:
                    for rtt in RTTS:
                        add(kind="sweep", model=name, point="N3.0", ctx=512, N=N, var=var, rate=rate, rtt=rtt,
                            **token(name, "N3.0", N, var, 512, rate=rate, rtt=rtt))
                for bc in (True, False):
                    for ph in (False, True):
                        add(kind="opt", model=name, point="N3.0", ctx=512, N=N, var=var, bcast=bc, plan_host=ph,
                            **token(name, "N3.0", N, var, 512, bcast=bc, plan_host=ph))
    json.dump(out, open(f"{HERE}/a4_packets.json", "w"))
    print(len(out["rows"]), "rows")
    for row in out["rows"]:
        if row["kind"] == "main" and row["ctx"] == 512 and row["point"] == "N3.0" and row["N"] in (1, 8) and row["mode"] == "serial":
            print(row["model"], row["N"], row["var"], "%.1f tok/s (nolink %.1f) link %.2f MB %d RTT" %
                  (row["tok_s"], row["nolink_tok_s"], row["link_MB"], row["rtts"]))
