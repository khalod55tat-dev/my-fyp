"""Run 15 E3: token-level vector case: one real Qwen3-0.6B decoder layer, one decode step, through the A3 VU ops and the
A3 engine, bit-exact. Plus SFU vectors and the VU op error budget on real data.
Prompt: WikiText-2 tokens 3072..3371 (300 tokens); decode position P = 299 (context 300 -> 2 online-softmax blocks).
Steps
 1. teacher-forced spec forward of positions 0..P through layers 0..L (exact integer engine GEMV) -> K/V cache of layer L
 2. decode step of layer L at P with the golden VU ops (vu_a3.attn_decode) and the beat-level golden engine
    (bitsieve_a3.front_end + pack_image + run_matrix, 4 slices) for qkv, o, gate;up, down
 3. checks: engine y_int == numpy int64 reference == teacher-forced y_int; golden tier map == run7lib scan;
    decode h_out == teacher-forced h_out[P] (two code paths, bit for bit)
 4. VU op error budget vs float64 on the same inputs [meas]
 5. vectors/ ($readmemh; FORMAT_RUN15.md) for sv/tb_vu.sv
usage: LAYERS="13 0 27" python3 sim/2026-12-10_run15_vu_formats/token_case.py   (~4 min per layer, ~4.5 GB)"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import hwlin as H
from hwlin import Q, V, A
from tokenizers import Tokenizer
F32 = np.float32; P = 299
OUT = f"{HERE}/vectors"


def hx(v, bits): return format(int(v) & ((1 << bits) - 1), f"0{(bits + 3) // 4}x")
def wr(path, vals, bits, comment):
    vals = np.asarray(vals).reshape(-1)
    with open(path, "w") as f:
        f.write(f"// {comment}\n"); f.write("\n".join(hx(v, bits) for v in vals) + "\n")
def wf(path, a, comment): wr(path, V.bits(np.asarray(a, F32)), 32, comment + " (fp32 bits)")
def wh(path, a, comment): wr(path, np.asarray(a, np.float16).view(np.uint16), 16, comment + " (fp16 bits)")


def engine(xq, name):
    t, r, s8, S = H.hw(name); d_in = t.shape[1]
    img, lay = A.pack_image(t, r, s8, A.M1)
    Nh, Na = A.budgets(A.M1, 3.0, 0.05, d_in)
    fe = A.front_end(xq, Nh, Na, A.M1)
    y, info = A.run_matrix(img, lay, A.M1, fe["tiers"], xq, S=4)
    yr = A.reference_int(t, r, s8, xq, fe["tiers"]); assert (y == yr).all(), name
    mh, ma = H.tiers(xq[None], d_in); tt = ma[0].astype(int) + mh[0].astype(int)
    assert (tt == fe["tiers"]).all(), name
    return y, S, fe["tiers"], info["stats"]


def decode_layer(h, l, K, sK, Vc, sV, cs, keep):
    """golden decode step (single position), cache K/V (8, P, 128) of positions < P."""
    W = Q.W
    x = V.rmsnorm(h, W[f"{l}.input_layernorm"]); xq, sx = V.q8(x)
    yq, Sq, tq, stq = engine(xq, f"{l}.qkv"); y = V.final_scale(yq, sx, Sq)
    q = y[:2048].reshape(16, 128); k = y[2048:3072].reshape(8, 128); v = y[3072:].reshape(8, 128)
    qn = V.rmsnorm(q, W[f"{l}.self_attn.q_norm"]); kn = V.rmsnorm(k, W[f"{l}.self_attn.k_norm"])
    qr = V.rope(qn, cs[0], cs[1]); kr = V.rope(kn, cs[0], cs[1])
    if V.OPT["ksm"]:                                      # A3 §7.5 K smoothing (Run 15): k' = k*(1/c), q' = q*c
        c = H.KSM[l]; ic = F32(1.0) / c; keep.update(ksm_c=np.repeat(c, 2, 0), ksm_ic=ic)
        kr = V.fmul(kr, ic); qr = V.fmul(qr, np.repeat(c, 2, 0))
    qi, sq = V.q8(qr); ki, sk = V.q8_kv(kr); vi, sv = V.q8_kv(v)
    K2 = np.concatenate([K, ki[:, None]], 1); sK2 = np.concatenate([sK, sk[:, None]], 1)
    V2 = np.concatenate([Vc, vi[:, None]], 1); sV2 = np.concatenate([sV, sv[:, None]], 1)
    tr = []; att = V.attn_decode(qi, sq, K2, sK2, V2, sV2, trace=tr).reshape(2048)
    aq, sa = V.q8(att); yo_i, So, to, sto = engine(aq, f"{l}.o"); yo = V.final_scale(yo_i, sa, So); h1 = V.resid_add(h, yo)
    x2 = V.rmsnorm(h1, W[f"{l}.post_attention_layernorm"]); x2q, s2 = V.q8(x2)
    yg_i, Sg, tg, stg = engine(x2q, f"{l}.gu"); gu = V.final_scale(yg_i, s2, Sg)
    m = V.silu_mul(gu[:3072], gu[3072:]); mq, sm = V.q8(m)
    yd_i, Sd, td, std = engine(mq, f"{l}.down"); yd = V.final_scale(yd_i, sm, Sd); h2 = V.resid_add(h1, yd)
    keep.update(h=h, x=x, xq=xq, sx=sx, yq=yq, Sq=Sq, tq=tq, qkv=y, qn=qn, kn=kn, qr=qr, kr=kr, qi=qi, sq=sq,
                K=K2, sK=sK2, V=V2, sV=sV2, att=att, trace=tr, aq=aq, sa=sa, yo_i=yo_i, So=So, to=to, yo=yo, h1=h1,
                x2=x2, x2q=x2q, s2=s2, yg_i=yg_i, Sg=Sg, tg=tg, gu=gu, m=m, mq=mq, sm=sm, yd_i=yd_i, Sd=Sd, td=td, yd=yd, h2=h2,
                beats=int(stq["beats"] + sto["beats"] + stg["beats"] + std["beats"]))
    return h2


def rel(a, b):
    a = np.asarray(a, np.float64); b = np.asarray(b, np.float64)
    return float(np.linalg.norm(a - b) / max(np.linalg.norm(b), 1e-30))


def error_budget(k, l):
    """each VU op vs float64 evaluation on the golden op's own inputs [meas]"""
    W = Q.W; d = lambda a: np.asarray(a, np.float64)
    def rms64(x, g): return x / np.sqrt((x * x).mean(-1, keepdims=True) + 1e-6) * g
    eb = {}
    eb["rmsnorm_in"] = rel(k["x"], rms64(d(k["h"]), d(W[f"{l}.input_layernorm"])))
    eb["final_scale_qkv"] = rel(k["qkv"], d(k["yq"]) * d(k["sx"]) / 16 * d(k["Sq"]))
    eb["rmsnorm_qk"] = rel(k["qn"], rms64(d(k["qkv"][:2048].reshape(16, 128)), d(W[f"{l}.self_attn.q_norm"])))
    c, s = (d(a) for a in V.rope_table(P + 1)); c, s = c[P], s[P]
    x = d(k["qn"]); r64 = np.concatenate([x[:, :64] * c - x[:, 64:] * s, x[:, 64:] * c + x[:, :64] * s], -1)
    if "ksm_c" in k: r64 = r64 * d(k["ksm_c"])           # qr holds q*c when K smoothing is on
    eb["rope"] = rel(k["qr"], r64)
    eb["q8_x"] = rel(d(k["xq"]) * d(k["sx"]), k["x"])
    # attention: (a) same integer q/K/V, float64 softmax + AV; (b) exact float64 from unquantised q and float K/V is not
    # available for past positions (cache is INT8), so (b) uses dequantised K/V with float q
    rep = 2; Kd = np.repeat(d(k["K"]) * d(k["sK"])[..., None], rep, 0); Vd = np.repeat(d(k["V"]) * d(k["sV"])[..., None], rep, 0)
    def att64(qv):
        sc = np.einsum("hd,hnd->hn", qv, Kd) / np.sqrt(128); p = np.exp(sc - sc.max(1, keepdims=True)); p /= p.sum(1, keepdims=True)
        return np.einsum("hn,hnd->hd", p, Vd).reshape(-1)
    eb["attn_same_int_inputs"] = rel(k["att"], att64(d(k["qi"]) * d(k["sq"])[:, None]))
    eb["attn_vs_fp_q"] = rel(k["att"], att64(d(k["qr"])))
    g, u = d(k["gu"][:3072]), d(k["gu"][3072:])
    eb["silu_mul"] = rel(k["m"], g / (1 + np.exp(-g)) * u)
    eb["q8_m"] = rel(d(k["mq"]) * d(k["sm"]), k["m"])
    eb["resid_add"] = rel(k["h2"], d(k["h1"]) + d(k["yd"]))
    return eb


def write_token(k, l, cs, d):
    os.makedirs(d, exist_ok=True); W = Q.W
    wf(f"{d}/h_in.hex", k["h"], "h in (1024)"); wf(f"{d}/g_in.hex", W[f"{l}.input_layernorm"], "gamma input_layernorm")
    wf(f"{d}/x.hex", k["x"], "x = rmsnorm(h)"); wr(f"{d}/xq.hex", k["xq"], 8, "x int8"); wf(f"{d}/sx.hex", [k["sx"]], "s_x")
    wr(f"{d}/y_qkv.hex", k["yq"], 64, "engine y_int qkv (4096; int64)"); wh(f"{d}/S_qkv.hex", k["Sq"], "super-scale S_i qkv")
    wf(f"{d}/qkv.hex", k["qkv"], "final-scaled q;k;v (4096)")
    wf(f"{d}/g_qn.hex", W[f"{l}.self_attn.q_norm"], "gamma q_norm"); wf(f"{d}/g_kn.hex", W[f"{l}.self_attn.k_norm"], "gamma k_norm")
    wf(f"{d}/qn.hex", k["qn"], "q after head RMSNorm (16x128)"); wf(f"{d}/kn.hex", k["kn"], "k after head RMSNorm (8x128)")
    wf(f"{d}/cos.hex", cs[0], f"RoPE cos row, position {P} (64)"); wf(f"{d}/sin.hex", cs[1], f"RoPE sin row, position {P} (64)")
    wf(f"{d}/qr.hex", k["qr"], "q after RoPE (x c if K smoothing)"); wf(f"{d}/kr.hex", k["kr"], "k after RoPE (x 1/c if K smoothing)")
    if "ksm_c" in k:
        wf(f"{d}/ksm_c.hex", k["ksm_c"], "K smoothing c per (q head 16, channel 128)"); wf(f"{d}/ksm_ic.hex", k["ksm_ic"], "1/c per (kv head 8, channel 128)")
    wr(f"{d}/qi.hex", k["qi"], 8, "q int8 (16x128)"); wf(f"{d}/sq.hex", k["sq"], "s_q per head (16)")
    wr(f"{d}/K.hex", k["K"], 8, f"K cache int8 [kv head 8][pos {P + 1}][128] incl. the new position"); wh(f"{d}/sK.hex", k["sK"], "K scales [8][pos]")
    wr(f"{d}/V.hex", k["V"], 8, "V cache int8 [8][pos][128]"); wh(f"{d}/sV.hex", k["sV"], "V scales [8][pos]")
    wf(f"{d}/att.hex", k["att"], "attention output (16x128)")
    wf(f"{d}/att_ml.hex", np.stack([np.stack([t["m"], t["l"]], 1) for t in k["trace"]], 0), "per block, per head: {m, l} after the block")
    wr(f"{d}/aq.hex", k["aq"], 8, "o input int8 (2048)"); wf(f"{d}/sa.hex", [k["sa"]], "s of o input")
    wr(f"{d}/y_o.hex", k["yo_i"], 64, "engine y_int o (1024)"); wh(f"{d}/S_o.hex", k["So"], "S_i o"); wf(f"{d}/yo.hex", k["yo"], "o output fp32")
    wf(f"{d}/h1.hex", k["h1"], "h after attention residual"); wf(f"{d}/g_post.hex", W[f"{l}.post_attention_layernorm"], "gamma post_attention_layernorm")
    wf(f"{d}/x2.hex", k["x2"], "x2 = rmsnorm(h1)"); wr(f"{d}/x2q.hex", k["x2q"], 8, "x2 int8"); wf(f"{d}/s2.hex", [k["s2"]], "s of x2")
    wr(f"{d}/y_gu.hex", k["yg_i"], 64, "engine y_int gate;up (6144)"); wh(f"{d}/S_gu.hex", k["Sg"], "S_i gate;up"); wf(f"{d}/gu.hex", k["gu"], "gate;up fp32")
    wf(f"{d}/m.hex", k["m"], "SiLU(gate)*up (3072)"); wr(f"{d}/mq.hex", k["mq"], 8, "m int8"); wf(f"{d}/sm.hex", [k["sm"]], "s of m")
    wr(f"{d}/y_down.hex", k["yd_i"], 64, "engine y_int down (1024)"); wh(f"{d}/S_down.hex", k["Sd"], "S_i down"); wf(f"{d}/yd.hex", k["yd"], "down fp32")
    wf(f"{d}/h2.hex", k["h2"], "h out (1024)")
    for nm, tk in (("tiers_qkv", "tq"), ("tiers_o", "to"), ("tiers_gu", "tg"), ("tiers_down", "td")):
        wr(f"{d}/{nm}.hex", k[tk], 4, "engine tier map (2 hi, 1 lo, 0 skip), N3.0")


def sfu_vectors(d):
    os.makedirs(d, exist_ok=True); rng = np.random.default_rng(1510)
    wf(f"{d}/rom_rcp.hex", V.ROM_RCP, "rcp ROM [frac[22:15]]"); wf(f"{d}/rom_rsqrt.hex", V.ROM_RSQRT, "rsqrt ROM [odd*128 + frac[22:16]]")
    wf(f"{d}/rom_exp2.hex", V.ROM_EXP2[8], "exp2 ROM 2^(k/256)")
    a = np.concatenate([F32([1.0, 2.0, 0.5, 1.9999999, 3.0, 1e-30, 1e30, 127.0, 255.0]),
                        F32(np.exp(rng.uniform(-60, 60, 4087)))]).astype(F32)
    wf(f"{d}/rcp_in.hex", a, "rcp inputs"); wf(f"{d}/rcp_out.hex", V.rcp(a), "rcp outputs")
    wf(f"{d}/rsqrt_in.hex", a, "rsqrt inputs"); wf(f"{d}/rsqrt_out.hex", V.rsqrt(a), "rsqrt outputs")
    t = np.concatenate([F32([0.0, -0.0, -1.0, -0.5, -125.9, -126.0, -126.5, -127.0, -150.0, -1e-8, -2.0 ** -20, -0.99999994]),
                        -F32(rng.uniform(0, 40, 2042)), -F32(np.exp(rng.uniform(-20, 4, 2042)))]).astype(F32)
    wf(f"{d}/exp2_in.hex", t, "exp2 inputs (t <= 0)"); wf(f"{d}/exp2_out.hex", V.exp2(t), "exp2 outputs")
    g = np.concatenate([F32([0.0, -0.0, 1.0, -1.0, 20.0, -20.0, 88.0, -88.0, -100.0]), F32(rng.normal(0, 4, 4087))]).astype(F32)
    u = F32(rng.normal(0, 2, len(g)))
    wf(f"{d}/silu_g.hex", g, "SiLU gate"); wf(f"{d}/silu_u.hex", u, "up"); wf(f"{d}/silu_out.hex", V.silu_mul(g, u), "SiLU(g)*u")
    yi = np.concatenate([np.array([0, 1, -1, (1 << 35) - 1, -(1 << 35), (1 << 24) + 1, (1 << 25) + 3]), rng.integers(-(1 << 35), 1 << 35, 4089)])
    sx = F32(rng.uniform(1e-3, 1, len(yi))); S = np.float16(rng.uniform(6.2e-5, 1e-2, len(yi)))
    wr(f"{d}/fs_y.hex", yi, 64, "y_int"); wf(f"{d}/fs_sx.hex", sx, "s_x"); wh(f"{d}/fs_S.hex", S, "S_i")
    wf(f"{d}/fs_out.hex", V.final_scale(yi, sx, S)[np.arange(len(yi)), np.arange(len(yi))] if False else
       V.fmul(V.i2f(yi), V.fmul(V.fmul(sx, F32(0.0625)), S.astype(F32))), "final scale out")


if __name__ == "__main__":
    Q.load(f"{H.ROOT}/models/qwen3-0.6b")
    tok = Tokenizer.from_file(f"{H.ROOT}/models/qwen3-0.6b/tokenizer.json")
    w = np.array(tok.encode(open(f"{H.ROOT}/work/data/wikitext2_test_head.txt", encoding="utf-8").read()).ids)
    ids = w[3072:3072 + P + 1]
    lin = lambda x, name: H.lin_spec(x, name, exact=True)
    if os.environ.get("KSM_ALPHA"):                       # per-channel K smoothing from kcal.py
        a = float(os.environ["KSM_ALPHA"]); km = np.load(f"{H.ROOT}/work/run15/kmax.npy").astype(np.float64)
        c = np.maximum(km, 1e-3) ** a; c = c / np.exp(np.log(c).mean(-1, keepdims=True))
        H.KSM.update({l: c[l].astype(F32) for l in range(28)}); V.set_format("fp32", ksm=True)
    sfu_vectors(f"{OUT}/sfu")
    summary = json.load(open(f"{HERE}/token_case.json")) if os.path.exists(f"{HERE}/token_case.json") else {}
    rt = V.rope_table(P + 1); cs = (rt[0][P], rt[1][P])
    for l in [int(s) for s in os.environ.get("LAYERS", "13").split()]:
        t0 = time.time(); keep_tf = {}
        _, hs = H.hidden_spec(ids, lin, upto=l + 1, keep_layer=l, keep=keep_tf)
        h_in = hs[0]
        K = keep_tf["ki"].transpose(1, 0, 2)[:, :P]; sK = keep_tf["sk"].T[:, :P]
        Vc = keep_tf["vi"].transpose(1, 0, 2)[:, :P]; sV = keep_tf["sv"].T[:, :P]
        k = {}; h2 = decode_layer(h_in[P], l, K, sK, Vc, sV, cs, k)
        same = {nm: bool(np.array_equal(V.bits(k[a]), V.bits(keep_tf[b][P]))) for nm, a, b in
                (("qkv", "qkv", "qkv"), ("attention", "att", "att"), ("h_mid", "h1", "h1"), ("gate_up", "gu", "gu"), ("h_out", "h2", "h2"))}
        same["K_new"] = bool((k["K"][:, P] == keep_tf["ki"][P]).all())
        eb = error_budget(k, l)
        d = f"{OUT}/token_L{l}_p{P}"; write_token(k, l, cs, d)
        nblk = len(k["trace"])
        summary[f"L{l}"] = dict(layer=l, position=P, context=P + 1, blocks=nblk, decode_equals_teacher_forced=same,
                                engine_beats=k["beats"], error_budget=eb, h_out_rel_change=rel(k["h2"], k["h"]),
                                max_abs_h=float(np.abs(k["h2"]).max()), max_abs_gu=float(np.abs(k["gu"]).max()),
                                sec=round(time.time() - t0, 1))
        print(l, json.dumps(summary[f"L{l}"], indent=0), flush=True)
        json.dump(summary, open(f"{HERE}/token_case.json", "w"), indent=1)
