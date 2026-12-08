"""BitSieve A3.1 vector unit (VU) + whole-token timeline model (Run 11, 2026-12-08).

The Run-9 cycle model (bitsieve_cycle.py) times the BitSieve engine matrix by matrix. This module adds everything the
firmware (A3 §7.4) does between the matrices, so a decode step has a full time:
  * VU element-wise passes (final y scaling, RMSNorm, q/k head norms, RoPE, residual adds, SiLU·mul, INT8 quantise);
  * attention over a context of `ctx` tokens: K and V streamed from DDR4, QK and AV on an M-MAC/cycle INT8 array,
    softmax exponentials on the element-wise lanes;
  * the KV append (write of the new token's K and V);
  * PicoRV32 firmware cost per VU command and per `bs` call;
  * the LM head (pass 1 from the cycle model / Run 10, pass 2 on the VU) and the final norm.

It is an OP-LEVEL model (one formula per pass), not cycle-by-cycle. Every parameter is a [spec] choice or an [est];
results built with it are labelled [sim, op-level VU + cycle-level engine].

Pass cost: ceil(n / E) + P cycles (E element lanes, P pipeline fill). A pass that ends in a reduction (sum of squares,
max) adds `sfu` cycles (rsqrt / reciprocal LUT latency). Max-abs for INT8 quantisation is tracked inside the pass that
produces the vector, so quantisation itself is one more pass.
KV stream: rate = min(ports * 16 B/cycle, ports * O * 256 B / L_kv, DRAM sustained) bytes/cycle, one latency per
stream (reads of the next head are issued before the current one finishes: the 8 heads of K form one stream, V another).
Attention phase time = max(bytes / rate, MACs / M, exps / E) + latency (the three overlap in a stream).
Qwen3-0.6B shapes: hidden 1024, 16 q heads, 8 kv heads (GQA 2), head 128, FFN 3072, 28 layers.
"""
import math

QWEN3 = dict(H=1024, nq=16, nkv=8, hd=128, F=3072, layers=28, vocab=151936)

VU_KV260 = dict(f=250e6, E=16, M=128, P=16, sfu=24,
                fw_cmd=40, fw_bs=40, cmdq=False,          # PicoRV32 cycles per VU command / per bs call; cmdq = VU command queue
                kv_ports=1, kv_L_ns=400.0, kv_O=16,       # A3.1: VU reads the KV cache through S_AXI_HPC0 (1 port)
                dram_Bpc=19.2e9 * 0.845 / 250e6,          # sustained DDR4 bytes per PL cycle (64.9)
                kv_bits=8, ctx=512, tile_stream=False, p2_K=128)
VU_A7 = dict(VU_KV260, f=100e6, E=4, M=16, kv_ports=1, kv_L_ns=200.0, kv_O=8, dram_Bpc=1.6e9 * 0.963 / 100e6)


def passes(n, k, v, red=False):
    """k passes over n elements; red = ends in a reduction + SFU (rsqrt / 1/x)."""
    return k * (math.ceil(n / v["E"]) + v["P"]) + (v["sfu"] if red else 0)


def kv_rate(v):
    Lc = v["kv_L_ns"] * 1e-9 * v["f"]
    per_port = min(16.0, v["kv_O"] * 256.0 / Lc)
    return min(v["kv_ports"] * per_port, v["dram_Bpc"]), Lc


def attention(v, m=QWEN3):
    """Cycles of one layer's attention at context ctx (positions 0..ctx-1 including the new token)."""
    L = v["ctx"]; rate, Lc = kv_rate(v)
    kv_bytes = m["nkv"] * L * (m["hd"] * v["kv_bits"] / 8 + 2)        # K (or V) of all kv heads + an FP16 scale per (pos, head)
    macs = m["nq"] * L * m["hd"]                                       # QK (same for AV)
    exps = m["nq"] * L
    qk = max(kv_bytes / rate, macs / v["M"], exps / v["E"]) + Lc
    av = max(kv_bytes / rate, macs / v["M"]) + Lc
    norm = passes(m["nq"] * m["hd"], 1, v, red=True)                  # 1/sum and scale; tracks max for the INT8 quantise
    return dict(qk=qk, av=av, norm=norm, total=qk + av + norm, kv_bytes=2 * kv_bytes,
                bound="DRAM/port" if kv_bytes / rate >= macs / v["M"] else "MAC")


def vu_steps(v, m=QWEN3):
    """Per-layer VU steps, in firmware order. Each: (phase, name, cycles, tile_separable). tile_separable = the step works
    row by row on a matrix output, so with tile_stream it can run on tile tau while the engine streams tile tau+1."""
    H, nq, nkv, hd, F = m["H"], m["nq"], m["nkv"], m["hd"], m["F"]
    qd, kd = nq * hd, nkv * hd
    s = []
    # before qkv: RMSNorm of the residual stream, then INT8 quantise (front-end input)
    s += [("pre_qkv", "rmsnorm (sum sq + rsqrt, scale·γ, max)", passes(H, 2, v, red=True), False),
          ("pre_qkv", "quantise x (INT8)", passes(H, 1, v), False)]
    # after qkv: final scale of the 4096 outputs, q/k head norms, RoPE, quantise q, k, v, KV append
    s += [("post_qkv", "final scale y (4096)", passes(qd + 2 * kd, 1, v), True),
          ("post_qkv", "q/k head RMSNorm (24 heads)", passes(qd + kd, 2, v, red=True), True),
          ("post_qkv", "RoPE q, k", passes(qd + kd, 1, v), True),
          ("post_qkv", "quantise q, k, v (INT8, per head)", passes(qd + 2 * kd, 1, v), True)]
    rate, Lc = kv_rate(v)
    s += [("post_qkv", "KV append (write 2 KB)", math.ceil(2 * kd * v["kv_bits"] / 8 / rate) + 8, False)]
    a = attention(v, m)
    s += [("attn", "attention QK + softmax", a["qk"], False), ("attn", "attention AV", a["av"], False),
          ("attn", "attention normalise", a["norm"], False),
          ("attn", "quantise attn out (INT8)", passes(qd, 1, v), False)]
    s += [("post_o", "final scale + residual add", passes(H, 1, v), False),
          ("post_o", "rmsnorm", passes(H, 2, v, red=True), False),
          ("post_o", "quantise x (INT8)", passes(H, 1, v), False)]
    s += [("post_gu", "final scale y (6144)", passes(2 * F, 1, v), True),
          ("post_gu", "SiLU(g)·u (+ max)", passes(F, 1, v), True),
          ("post_gu", "quantise (INT8)", passes(F, 1, v), False)]
    s += [("post_down", "final scale + residual add", passes(H, 1, v), False)]
    return s


def head_steps(v, m=QWEN3):
    rate, Lc = kv_rate(v); K = v["p2_K"]
    p2 = Lc + max(K * 1034 / rate, K * m["H"] / v["M"]) + passes(K, 1, v)
    st = [("final", "final rmsnorm + quantise", passes(m["H"], 3, v, red=True))]
    if K: st += [("final", f"head pass 2 (top-{K} rows, INT8)", p2), ("final", "argmax over merged logits", passes(K, 1, v))]
    return st                      # K = 0: one-pass head (INT8 / INT4); its argmax is done by the same top-K tracker (K = 1)


def token_time(eng, v, m=QWEN3, head_cyc=0.0):
    """eng: list over layers of dict group -> dict(total, red_end(list, relative to matrix start)), engine cycles from
    bitsieve_cycle.sim_matrix. head_cyc: LM-head pass-1 cycles. Returns the total cycles and a breakdown by category."""
    steps = vu_steps(v, m); br = dict(engine=0.0, vu_elem=0.0, attention=0.0, fw=0.0, head=0.0, overlap_saved=0.0)
    fw_cmd = 0 if v["cmdq"] else v["fw_cmd"]; fw_bs = (8 if v["cmdq"] else v["fw_bs"])
    after = {"qkv": "post_qkv", "o": "post_o", "gu": "post_gu", "down": "post_down"}
    for l in range(m["layers"]):
        e = eng[l]
        for ph in ("pre_qkv",):
            for p, n, c, ts in steps:
                if p == ph: br["vu_elem"] += c; br["fw"] += fw_cmd
        for g in ("qkv", "o", "gu", "down"):
            br["engine"] += e[g]["total"]; br["fw"] += fw_bs
            post = [(n, c, ts) for p, n, c, ts in steps if p == after[g]]
            sep = sum(c for n, c, ts in post if ts); nonsep = [(n, c) for n, c, ts in post if not ts]
            if v["tile_stream"] and sep > 0:
                red = e[g]["red_end"]; nt = len(red); per = sep / nt; t = 0.0
                for k in range(nt): t = max(t, red[k]) + per        # VU chain on tile outputs
                exposed = max(0.0, t - e[g]["total"]); br["overlap_saved"] += sep - exposed; br["vu_elem"] += exposed
                br["fw"] += fw_cmd if fw_cmd else 0
            else:
                br["vu_elem"] += sep; br["fw"] += fw_cmd * sum(1 for n, c, ts in post if ts)
            for n, c in nonsep:
                br["fw"] += fw_cmd; br["vu_elem"] += c
            if g == "qkv":
                for p, n, c, ts in steps:
                    if p == "attn":
                        br["fw"] += fw_cmd
                        if n.startswith("attention"): br["attention"] += c
                        else: br["vu_elem"] += c
    for p, n, c in head_steps(v, m):
        br["fw"] += fw_cmd; br["vu_elem" if "pass 2" not in n else "head"] += c
    br["head"] += head_cyc; br["fw"] += fw_bs
    tot = sum(val for k, val in br.items() if k != "overlap_saved")
    return tot, br


def scratchpad_bytes(v, m=QWEN3, online_block=None):
    """Peak scratchpad bytes during a layer [est]: residual h (FP32), x (INT8), y (32 b per row), q, scores (FP16), attention
    accumulator (FP32). online_block = None: scores of all heads over the whole context are kept; else flash-style blocks."""
    H, nq, hd, F, L = m["H"], m["nq"], m["hd"], m["F"], v["ctx"]
    gu = 4 * H + 1 * H + 4 * 2 * F                        # h + x + y of gate;up
    sc = 2 * nq * (L if online_block is None else online_block)
    att = 4 * H + nq * hd + sc + 4 * nq * hd               # h + q + scores + out accumulator
    return dict(gu=gu, attn=att, peak=max(gu, att))
