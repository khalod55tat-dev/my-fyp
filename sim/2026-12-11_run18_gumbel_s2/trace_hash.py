"""Run 18 E3: an execution trace (CRC-32 per layer) for the KV260 board demo (BACKLOG idea "output hash", Run 16).

Proposal (A3 §7.3, new monitor registers): the VU feeds every fp32 word of each layer's output h2 (1 024 words, the residual
stream it already writes to the scratchpad) into a CRC-32 unit (IEEE 802.3 polynomial, reflected, = zlib.crc32; one 32-b
word per cycle, off the critical path). After each layer the firmware copies TRACE_CRC into a per-token log; after the head
it adds HEAD_CRC = crc32(row ids u32 || z fp32 bits of the K refined rows, tracker order) and the token id.
Per token the log is 30 words: L0..L27, HEAD, token.  TOKEN_SIG = crc32 of those 30 words.  The PS compares the log with the
golden list below; the first differing word names the first wrong layer (or the head), without dumping any vectors.

Golden here = the A3 decode path at spec after Run 17: N3.0 layers (exact integer engine), §7.5 VU, K smoothing alpha 1,
head = S2.0 screen (golden front-end, M0 B 2.0) + top-512 (topk_reference) + INT8 pass 2 + greedy.
Prompts A "The capital of France is", B "def fibonacci(n):", NGEN greedy tokens each.
Fault experiments (prompt A, every step): F1 = +1 LSB on ONE reduce output (row 100) of layer 13 down; F2 = every VU
rmsnorm output of layer 5 one ulp smaller in element 7 (a rounding bug on one lane); F3 = row 3 of layer 20 gate;up off by
x_0 (as if one residual code at column 0 were +1 with a group scale of 1); F4 = both VU residual adds of layer 5 one
ulp low in element 7 (added after F2 turned out to be absorbed by the INT8 quantisers: rmsnorm outputs only feed q8).
FAULTS="F4" runs only the listed faults and merges them into an existing trace_hash.json (prompts are then not re-run).
Checked per fault: do the 16 tokens change? which trace word differs first?
usage (repo root): NGEN=16 python3 sim/2026-12-11_run18_gumbel_s2/trace_hash.py  (~15 min, ~3.5 GB) -> trace_hash.json, trace_A.hex, trace_B.hex"""
import sys, os, json, time, zlib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
R16 = f"{ROOT}/sim/2026-12-10_run16_whole_token"; sys.path.insert(0, R16)
import whole_token as WT
from whole_token import H, HS, Q, V, A
from tokenizers import Tokenizer
F32 = np.float32; NGEN = int(os.environ.get("NGEN", "16")); KH = 512
NH, NA = A.budgets(A.M0, 2.0, 0.0, 1024)
POLY = 0xEDB88320


def crc32_word_hw(crc, w):
    """bit-serial model of the 32-b/cycle CRC unit (reflected IEEE poly, word fed LSB first = little-endian bytes)."""
    crc ^= w
    for _ in range(32): crc = (crc >> 1) ^ (POLY & -(crc & 1))
    return crc & 0xFFFFFFFF


def crc_words(words):
    """golden: zlib.crc32 of the little-endian bytes of the u32 words (init/final xor 0xFFFFFFFF)."""
    return zlib.crc32(np.ascontiguousarray(np.asarray(words, np.uint32)).astype("<u4").tobytes()) & 0xFFFFFFFF


def crc_words_hw(words):
    c = 0xFFFFFFFF
    for w in np.asarray(words, np.uint32).tolist(): c = crc32_word_hw(c, w)
    return c ^ 0xFFFFFFFF


def head_s2(h):
    hn = V.rmsnorm(h, Q.W["norm"]); xq, sx = V.q8(hn); hq = HS.build()
    t = A.front_end(xq.astype(np.int8), NH, NA, A.M0)["tiers"]; y = HS.screen(xq[None], np.asarray(t)[None])[:, 0]
    rows, _ = A.topk_reference(y, None, KH); y2 = HS.pass2(xq, rows); z = V.final_scale(y2, sx, hq["S"][rows])
    return dict(rows=rows, z=np.asarray(z, F32), token=HS.greedy(z, rows))


def run(ids, eng, fault=None):
    """greedy decode NGEN tokens; returns tokens and the 30-word trace per token."""
    hpre, cache = WT.prefill(ids[:-1]); seq = list(ids); log = []
    for s in range(NGEN):
        pos = len(seq) - 1; h = Q.W["embed"][seq[-1]].astype(F32); L = []
        for l in range(28):
            if fault == "F4" and l == 5:
                ra0 = V.resid_add
                def ra_f(a, b, _r=ra0):
                    o = np.array(_r(a, b), F32); bb = o.reshape(-1).view(np.uint32); bb[7] = bb[7] - 1 if (int(bb[7]) & 0x7FFFFFFF) else bb[7]; return o
                V.resid_add = ra_f; WT.V.resid_add = ra_f
                try: h = WT.decode_layer(h, l, cache, pos, eng)
                finally: V.resid_add = ra0; WT.V.resid_add = ra0
            elif fault == "F2" and l == 5:
                rms0 = V.rmsnorm
                def rms_f(x, g, _r=rms0):
                    o = np.array(_r(x, g), F32); b = o.reshape(-1).view(np.uint32); b[7] = b[7] - 1 if (int(b[7]) & 0x7FFFFFFF) else b[7]; return o
                V.rmsnorm = rms_f; WT.V.rmsnorm = rms_f
                try: h = WT.decode_layer(h, l, cache, pos, eng)
                finally: V.rmsnorm = rms0; WT.V.rmsnorm = rms0
            else:
                h = WT.decode_layer(h, l, cache, pos, (lambda xq, name, _l=l: eng(xq, name, _l)))
            L.append(crc_words(V.bits(h)))
        rec = head_s2(h)
        hc = crc_words(np.concatenate([np.asarray(rec["rows"], np.uint32), rec["z"].view(np.uint32)]))
        words = L + [hc, rec["token"]]; log.append(dict(pos=pos, token=rec["token"], words=words, sig=crc_words(words)))
        seq.append(rec["token"])
    return seq[len(ids):], log


def make_eng(fault=None):
    def eng(xq, name, l=None):
        yi, S = H.y_int(np.asarray(xq)[None], name, exact=True); yi = np.array(yi[0], np.int64)
        if fault == "F1" and name == "13.down": yi[100] += 1
        if fault == "F3" and name == "20.gu": yi[3] += int(np.asarray(xq).astype(np.int64)[0])
        return yi, S, None
    return lambda xq, name, l=None: eng(xq, name, l)


if __name__ == "__main__":
    t00 = time.time()
    # unit check: bit-serial hardware model == zlib on random words + the empty / one-word cases
    rw = np.random.default_rng(5).integers(0, 1 << 32, 300, dtype=np.uint64).astype(np.uint32)
    assert crc_words(rw) == crc_words_hw(rw) and crc_words([0]) == crc_words_hw([0]) and crc_words([]) == 0
    Q.load(f"{ROOT}/models/qwen3-0.6b"); tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
    km = np.load(f"{ROOT}/work/run15/kmax.npy").astype(np.float64); c = np.maximum(km, 1e-3); c = c / np.exp(np.log(c).mean(-1, keepdims=True))
    H.KSM.update({l: c[l].astype(F32) for l in range(28)}); V.set_format("fp32", ksm=True); HS.build()
    res = dict(NGEN=NGEN, K=KH, head="S2.0 + K = 512", crc="CRC-32 IEEE 802.3 reflected (zlib.crc32), u32 words little-endian", prompts={}, faults={})
    FZ = os.environ.get("FAULTS", "F1 F2 F3").split()
    if os.environ.get("FAULTS") and os.path.exists(f"{HERE}/trace_hash.json"): res = json.load(open(f"{HERE}/trace_hash.json"))
    for pk, text in ((("A", "The capital of France is"), ("B", "def fibonacci(n):")) if not os.environ.get("FAULTS") else ()):
        ids = tok.encode(text).ids; t0 = time.time(); toks, log = run(ids, make_eng())
        res["prompts"][pk] = dict(text=text, tokens=toks, text_out=tok.decode(toks), log=log, sec=round(time.time() - t0))
        with open(f"{HERE}/trace_{pk}.hex", "w") as f:
            f.write(f"// Run 18 trace log, prompt {pk} {text!r}: per decode step 30 words L0..L27 (crc32 of h2 fp32), HEAD (crc32 rows||z), token; then TOKEN_SIG\n")
            for e in log: f.write(f"// pos {e['pos']} token {e['token']} {tok.decode([e['token']])!r}\n" + "\n".join(format(w, "08x") for w in e["words"] + [e["sig"]]) + "\n")
        print(pk, repr(res["prompts"][pk]["text_out"]), res["prompts"][pk]["sec"], flush=True)
    base = res["prompts"]["A"]; ids = tok.encode(base["text"]).ids
    for fz in FZ:
        t0 = time.time(); toks, log = run(ids, make_eng(fz), fault=fz)
        first = None
        for s, (a, b) in enumerate(zip(base["log"], log)):
            d = [i for i, (x, y) in enumerate(zip(a["words"], b["words"])) if x != y]
            if d: first = dict(step=s, word=d[0], name=("L%d" % d[0]) if d[0] < 28 else ("HEAD" if d[0] == 28 else "TOKEN"), n_diff=len(d)); break
        nsteps = sum(a["sig"] != b["sig"] for a, b in zip(base["log"], log))
        res.setdefault("faults_logs", {})[fz] = log
        res["faults"][fz] = dict(tokens_equal=(toks == base["tokens"]), n_tokens_diff=int(sum(x != y for x, y in zip(toks, base["tokens"]))),
                                 first_diff=first, steps_with_sig_diff=int(nsteps), sec=round(time.time() - t0))
        print(fz, res["faults"][fz], flush=True)
    res["sec_last"] = round(time.time() - t00); json.dump(res, open(f"{HERE}/trace_hash.json", "w"), indent=1); print("done", res["sec_last"])
