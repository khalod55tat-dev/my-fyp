"""Run 16 E1 + E2: the whole-token golden case (28 layers + final norm + two-pass LM head + greedy pick), bit-exact,
and a short greedy generation through the complete A3 decode path, as the first RTL top-level / board-demo target.

Everything follows A3 after Run 15: N3.0 engine (M1, B 3.0, r_hi 0.05) in the Run-8 hardware weight format with an exact
integer GEMV, §7.5 VU ops (fp32 RNE/FTZ, SFU ROMs, INT8 q/K/V with FP16 cache scales, UINT8 P*s_v, 256-position blocks),
per-channel K smoothing (alpha = 1, factors from Run-15 kcal.py), uniform-S screen + top-K tracker (K = 128) + INT8 pass 2
from the row-major copy, greedy over the K refined logits (ties -> lower row).

Prompts (Qwen3 tokenizer, no chat template):  A "The capital of France is"   B "def fibonacci(n):"
Per prompt: prefill positions 0..n-2 teacher-forced (builds the INT8 KV caches), then NGEN decode steps, one position at a
time, through decode_layer() (cache append + attn_decode) and the head. Checks [meas]:
  C1 decode path == teacher-forced pass over the final sequence, bit for bit (final h at every decode position, all layers)
  C2 (prompt A, step 0, every one of the 112 matrices) golden beat-level engine replay (pack_image + front_end + run_matrix,
     4 slices) == int64 GEMV, golden tier map == run7lib scan
  C3 (every step) top-K tracker with timing (FIFO 8, 8-cycle inserts) == topk_reference
  C4 FP reference: FP greedy continuation, and per step the FP model's argmax / KL on the same prefix
Vectors (prompt A, step 0): vectors/tokA_L<l>_p<P>/ in the Run-15 token format (FORMAT_RUN15.md) for all 28 layers, and
vectors/tokA_head/ (FORMAT_RUN16.md).
usage (repo root, after Run-15 kcal.py): python3 sim/2026-12-10_run16_whole_token/whole_token.py   (~18 min, ~4.5 GB)
The repo keeps layers 0, 13, 27 and the head (git size); rebuild all 28 layer directories (~4 min, checked against
vectors/MANIFEST_sha256.json by sv/run_sv.sh):  PROMPT_KEYS=A NGEN=1 OUTJSON=regen.json python3 .../whole_token.py"""
import sys, os, json, time, hashlib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
R15 = f"{ROOT}/sim/2026-12-10_run15_vu_formats"; sys.path.insert(0, R15); sys.path.insert(0, HERE)
import hwlin as H, token_case as TC, headspec as HS
from hwlin import Q, V, A
from tokenizers import Tokenizer
F32 = np.float32; NGEN = int(os.environ.get("NGEN", "16")); K = 128
OUT = f"{HERE}/vectors"
PROMPTS = {"A": "The capital of France is", "B": "def fibonacci(n):"}
PROMPTS = {k: PROMPTS[k] for k in os.environ.get("PROMPT_KEYS", "A B").split()}
OUTJ = f"{HERE}/" + os.environ.get("OUTJSON", "whole_token.json")


def eng_int(xq, name):
    yi, S = H.y_int(np.asarray(xq)[None], name, exact=True); return yi[0], S, None


BEATS = {}
def eng_beat(xq, name):
    """golden beat-level replay (4 slices) + checks; 'BEATS' collects per-matrix stats."""
    t0 = time.time(); y, S, tiers, st = TC.engine(np.asarray(xq), name)
    BEATS[name] = dict(beats=int(st["beats"]), sec=round(time.time() - t0, 1)); return y, S, tiers


def decode_layer(h, l, cache, pos, eng, keep=None):
    """one decode step of layer l at position pos; cache[l] = [K, sK, V, sV] of positions < pos (appended here)."""
    W = Q.W; rt = V.rope_table(pos + 1); cs = (rt[0][pos], rt[1][pos])
    x = V.rmsnorm(h, W[f"{l}.input_layernorm"]); xq, sx = V.q8(x)
    yq, Sq, tq = eng(xq, f"{l}.qkv"); y = V.final_scale(yq, sx, Sq)
    q = y[:2048].reshape(16, 128); k = y[2048:3072].reshape(8, 128); v = y[3072:].reshape(8, 128)
    qn = V.rmsnorm(q, W[f"{l}.self_attn.q_norm"]); kn = V.rmsnorm(k, W[f"{l}.self_attn.k_norm"])
    qr = V.rope(qn, cs[0], cs[1]); kr = V.rope(kn, cs[0], cs[1])
    c = H.KSM[l]; ic = F32(1.0) / c
    kr = V.fmul(kr, ic); qr = V.fmul(qr, np.repeat(c, 2, 0))
    qi, sq = V.q8(qr); ki, sk = V.q8_kv(kr); vi, sv = V.q8_kv(v)
    Kc, sKc, Vc, sVc = cache[l]
    K2 = np.concatenate([Kc, ki[:, None]], 1); sK2 = np.concatenate([sKc, sk[:, None]], 1)
    V2 = np.concatenate([Vc, vi[:, None]], 1); sV2 = np.concatenate([sVc, sv[:, None]], 1)
    cache[l] = [K2, sK2, V2, sV2]
    tr = []; att = V.attn_decode(qi, sq, K2, sK2, V2, sV2, trace=tr).reshape(2048)
    aq, sa = V.q8(att); yo_i, So, to = eng(aq, f"{l}.o"); yo = V.final_scale(yo_i, sa, So); h1 = V.resid_add(h, yo)
    x2 = V.rmsnorm(h1, W[f"{l}.post_attention_layernorm"]); x2q, s2 = V.q8(x2)
    yg_i, Sg, tg = eng(x2q, f"{l}.gu"); gu = V.final_scale(yg_i, s2, Sg)
    m = V.silu_mul(gu[:3072], gu[3072:]); mq, sm = V.q8(m)
    yd_i, Sd, td = eng(mq, f"{l}.down"); yd = V.final_scale(yd_i, sm, Sd); h2 = V.resid_add(h1, yd)
    if keep is not None:
        keep.update(h=h, x=x, xq=xq, sx=sx, yq=yq, Sq=Sq, tq=tq, qkv=y, qn=qn, kn=kn, qr=qr, kr=kr, qi=qi, sq=sq,
                    ksm_c=np.repeat(c, 2, 0), ksm_ic=ic, K=K2, sK=sK2, V=V2, sV=sV2, att=att, trace=tr, aq=aq, sa=sa,
                    yo_i=yo_i, So=So, to=to, yo=yo, h1=h1, x2=x2, x2q=x2q, s2=s2, yg_i=yg_i, Sg=Sg, tg=tg, gu=gu, m=m,
                    mq=mq, sm=sm, yd_i=yd_i, Sd=Sd, td=td, yd=yd, h2=h2)
    return h2


def prefill(ids):
    """teacher-forced spec pass over ids (all positions); returns the final h (T, 1024) and the per-layer INT8 caches."""
    T = len(ids); h = Q.W["embed"][ids].astype(F32); rt = V.rope_table(T); cache = {}
    lin = lambda x, name: H.lin_spec(x, name, exact=True)
    for l in range(28):
        kp = {}; h = H.layer_spec(h, l, rt, lin, keep=kp)
        cache[l] = [kp["ki"].transpose(1, 0, 2), kp["sk"].T, kp["vi"].transpose(1, 0, 2), kp["sv"].T]
    return h, cache


def lsm(z): z = np.asarray(z, np.float64); z = z - z.max(); return z - np.log(np.exp(z).sum())


def hx(v, bits): return format(int(v) & ((1 << bits) - 1), f"0{(bits + 3) // 4}x")


def write_head(rec, hf, d):
    os.makedirs(d, exist_ok=True); h = HS.build(); rows = rec["rows"]
    TC.wf(f"{d}/h_last.hex", hf, "h after layer 27 (1024)"); TC.wf(f"{d}/g_norm.hex", Q.W["norm"], "gamma final norm")
    TC.wf(f"{d}/hn.hex", rec["hn"], "final RMSNorm output"); TC.wr(f"{d}/xq.hex", rec["xq"], 8, "head x int8")
    TC.wf(f"{d}/sx.hex", [rec["sx"]], "s_x of the head input")
    TC.wr(f"{d}/tiers.hex", rec["tiers"], 4, "head screen tier map (2 hi, 1 lo, 0 skip), N3.0")
    TC.wr(f"{d}/y.hex", rec["y"], 48, "screen reduce output y_int per row (int36, sign-extended to 48 b), rows 0..151935")
    ok = (rec["y"][rows] + (1 << 35)).astype(np.int64)
    with open(f"{d}/topk.hex", "w") as f:
        f.write(f"// expected tracker output, K = {K}, sorted by {{ok, ~row}} descending: [57:40] row, [39:0] ordered key ok\n")
        f.write("\n".join(hx((int(r) << 40) | int(o), 64) for r, o in zip(rows, ok)) + "\n")
    TC.wr(f"{d}/q8rows.hex", h["q8"][rows], 8, f"row-major INT8 copy q = 16t + r of the {K} rows, [k][1024]")
    TC.wr(f"{d}/s8rows.hex", h["s8"][rows], 8, f"s8 of the {K} rows, [k][8]"); TC.wh(f"{d}/Srows.hex", h["S"][rows], "per-row FP16 S_i")
    TC.wr(f"{d}/y2.hex", rec["y2"], 64, "pass-2 y_int of the K rows (int64)"); TC.wf(f"{d}/z.hex", rec["z"], "refined logits fp32")
    TC.wr(f"{d}/token.hex", [rec["token"]], 32, "greedy token id (max z, ties -> lower row)")


def head_of(hfinal, tracker=True):
    hn = V.rmsnorm(hfinal, Q.W["norm"]); rec = HS.two_pass(hn, K, tracker=tracker); rec["hn"] = hn; return rec


def sha(a): return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()[:16]


if __name__ == "__main__":
    t00 = time.time()
    Q.load(f"{ROOT}/models/qwen3-0.6b"); tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
    km = np.load(f"{ROOT}/work/run15/kmax.npy").astype(np.float64)
    c = np.maximum(km, 1e-3); c = c / np.exp(np.log(c).mean(-1, keepdims=True))
    H.KSM.update({l: c[l].astype(F32) for l in range(28)}); V.set_format("fp32", ksm=True)
    HS.build(); print("head quantised", round(time.time() - t00), flush=True)
    res = dict(K=K, NGEN=NGEN, prompts={})
    for pk, text in PROMPTS.items():
        ids = tok.encode(text).ids; n = len(ids); P0 = n - 1
        t0 = time.time(); hpre, cache = prefill(ids[:-1])
        seq = list(ids); steps = []; hfin_dec = []
        for s in range(NGEN):
            pos = len(seq) - 1; h = Q.W["embed"][seq[-1]].astype(F32)
            beat = (pk == "A" and s == 0)
            for l in range(28):
                kp = {} if beat else None
                h = decode_layer(h, l, cache, pos, eng_beat if beat else eng_int, kp)
                if beat:
                    TC.P = pos; TC.write_token(kp, l, (V.rope_table(pos + 1)[0][pos], V.rope_table(pos + 1)[1][pos]), f"{OUT}/tokA_L{l}_p{pos}")
            rec = head_of(h); hfin_dec.append(h.copy())
            if beat: write_head(rec, h, f"{OUT}/tokA_head")
            # FP reference on the same prefix
            hf = Q.hidden(np.array(seq)[None])[0][-1]; lf = lsm(hf @ Q.W["embed"].T)
            lm = lsm(HS.merged(rec))
            steps.append(dict(pos=pos, token=rec["token"], fp_argmax=int(lf.argmax()), agree=bool(rec["token"] == int(lf.argmax())),
                              kl_merged=float((np.exp(lf) * (lf - lm)).sum()), fp_rank_of_token=int((lf > lf[rec["token"]]).sum()),
                              fp_argmax_in_topK=bool(int(lf.argmax()) in set(rec["rows"].tolist())),
                              screen_rank_of_token=int(np.where(rec["rows"] == rec["token"])[0][0]),
                              tracker=rec["tracker"], z_top2_gap=float(np.sort(rec["z"])[-1] - np.sort(rec["z"])[-2])))
            seq.append(rec["token"])
            print(pk, s, pos, repr(tok.decode([rec["token"]])), steps[-1]["agree"], round(steps[-1]["kl_merged"], 4), round(time.time() - t0), flush=True)
        # FP greedy continuation
        fseq = list(ids)
        for s in range(NGEN):
            hf = Q.hidden(np.array(fseq)[None])[0][-1]; fseq.append(int((hf @ Q.W["embed"].T).argmax()))
        # C1: teacher-forced spec pass over the final sequence == decode path (bit for bit)
        htf, _ = prefill(seq[:-1])
        same = [bool(np.array_equal(V.bits(htf[st["pos"]]), V.bits(hd))) for st, hd in zip(steps, hfin_dec)]
        tf_tokens = [head_of(htf[st["pos"]], tracker=False)["token"] for st in steps]
        res["prompts"][pk] = dict(text=text, prompt_ids=ids, P0=P0, spec_tokens=seq[n:], spec_text=tok.decode(seq[n:]),
                                  fp_tokens=fseq[n:], fp_text=tok.decode(fseq[n:]),
                                  identical_prefix=int(next((i for i, (a, b) in enumerate(zip(seq[n:], fseq[n:])) if a != b), NGEN)),
                                  decode_equals_teacher_forced=same, tf_tokens_equal=bool(tf_tokens == seq[n:]),
                                  steps=steps, h_final_sha=[sha(V.bits(x)) for x in hfin_dec], sec=round(time.time() - t0, 1))
        print(pk, "spec:", repr(tok.decode(seq[n:])), "| fp:", repr(tok.decode(fseq[n:])), "| C1", all(same), res["prompts"][pk]["tf_tokens_equal"], flush=True)
        json.dump(res, open(OUTJ, "w"), indent=1)
    res["engine_beat_replay_promptA_step0"] = dict(matrices=len(BEATS), beats=int(sum(b["beats"] for b in BEATS.values())),
                                                   sec=round(sum(b["sec"] for b in BEATS.values()), 1), per_matrix=BEATS)
    res["sec"] = round(time.time() - t00, 1)
    json.dump(res, open(OUTJ, "w"), indent=1); print("done", res["sec"])
