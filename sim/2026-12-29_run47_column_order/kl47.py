"""KL to the full-precision model with reordered columns (held-out text, hardware number formats, as kl_eval.py). Permuting the residual stream, the FFN
neurons and the v channels only renames rows, so x[:, p] @ W[p] is the whole effect.
usage: python3 kl47.py <out.json> <order>:<bits>:<K>[:mix] ...      order "scale" / "code" = original order with the read-aware scales / codes of readcode.py      "today" = the {8, 4, skip} rule at 3.0 b/w, one token"""
from common47 import *
import kl_eval as KE
def stored(o, l, g): z = np.load(f"{W47}/{'dense' if o.startswith('dense') else 'code'}_{l}.{g}.npz"); return z["q0" if o.endswith("scale") else "q"], z["s"]
def more():
    """8 more held-out windows, used by no calibration and no earlier study: wiki tokens 512-2560, two other source files, two project documents"""
    from tokenizers import Tokenizer
    import numpy.linalg._linalg as la, statistics as sta
    tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); enc = lambda p, a: np.array(tok.encode(open(p, encoding="utf-8").read()).ids)[a:a + 512]
    w = f"{ROOT}/work/data/wikitext2_test_head.txt"; ev = {f"wiki{i}": enc(w, 512 + 512 * i) for i in range(4)}
    ev.update(code0=enc(la.__file__, 2048), code1=enc(sta.__file__, 2048), tech0=enc(f"{ROOT}/docs/A3_BitSieve_Architecture_Spec.md", 4096), tech1=enc(f"{ROOT}/docs/A4_BitSieve_NearMemory_Draft.md", 1024)); return ev
def run(names_v, tag):
    ev, _ = texts(); names = ["wiki0", "wiki1", "wiki2", "code0", "tech0"]; mix = any(v.endswith(":mix") for v in names_v)
    if "more" in tag: ev = more(); names = list(ev)
    if mix: names = ["wiki0", "wiki2", "code0", "tech0"]
    ids = np.stack([ev[n] for n in names]); W = Q.W; B, T = ids.shape; cs = Q.rope(T); h0 = W["embed"][ids].reshape(B * T, H); vs = []
    for v in names_v:
        p = v.split(":")
        vs.append(dict(name=v, kind="raw", rule="old", B=3.0, sh=False, x="x8", g={}, o="raw", mix=0) if p[0] == "today" else dict(name=v, kind="raw", rule="lad", B=float(p[1]), sh=False, x="x9", g={"K": p[2]}, o=p[0], mix=4 if p[-1] == "mix" else 0))
    O = {o: orders("raw" if o in ("scale", "code", "dense", "densescale") else o) for o in {v["o"] for v in vs}}; hs = {v["name"]: h0 for v in vs}; fp = h0; st = {v["name"]: [] for v in vs}; t0 = time.time()
    for l in range(NL):
        fp = fp + attn((urms(fp) * W[f"{l}.input_layernorm"]) @ W[f"{l}.qkv"], l, B, T, cs) @ W[f"{l}.o"]; fp = fp + silu_mul((urms(fp) * W[f"{l}.post_attention_layernorm"]) @ W[f"{l}.gu"]) @ W[f"{l}.down"]
        for o in O:
            mine = [v for v in vs if v["o"] == o]; out = {v["name"]: hs[v["name"]] for v in mine}; pend = {}
            for g in GR:                                                        # one matrix at a time keeps the memory small
                p = O[o][f"{l}.{g}"]; w = W[f"{l}.{g}"][p]; wt = dict(fp=w)
                if any(v["rule"] == "old" for v in mine): wt["old"] = quant(w)
                if any(v["rule"] == "lad" for v in mine): q, s = stored(o, l, g) if o in ("scale", "code", "dense", "densescale") else quant_prefix_hw(w); wt["D"] = {b: dec_prefix(q, s, b) for b in BITS}
                for v in mine:
                    n = v["name"]; h = out[n]
                    x = {"qkv": lambda: urms(h) * W[f"{l}.input_layernorm"], "o": lambda: attn(pend[n], l, B, T, cs), "gu": lambda: urms(h) * W[f"{l}.post_attention_layernorm"], "down": lambda: silu_mul(pend[n])}[g]()
                    xp = x[:, p].astype(F)
                    if o.startswith("dense"): xi, sx = actq(xp, 9); y = ((xi * sx).astype(F) @ wt["D"][4]).astype(F)      # every column at 4 bits, 4.0 b/w
                    else: y = KE.fetch(xp, None, wt, v, g, st[n]).astype(F)
                    if g in ("qkv", "gu"): pend[n] = y
                    else: out[n] = h + y; del pend[n]
                del wt, w
            hs.update(out)
        if l % 7 == 6: print("layer", l, round(time.time() - t0), "s", flush=True)
    hs["FP"] = fp; KE.score(hs, vs, st, f"../2026-12-29_run47_column_order/{tag}", ids, names)
if __name__ == "__main__": Q.load(f"{ROOT}/models/qwen3-0.6b"); run(sys.argv[2:], sys.argv[1])
