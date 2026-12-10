"""Run 15 E1: accuracy of the VU special-function units (A3 §7.5 spec, golden model/golden/vu_a3.py) against float64.
rcp and rsqrt: every fp32 mantissa (2^23 values) at two exponents (one even, one odd); exp2: 2^24 random t in [-30, 0]
plus every fp32 in [-1, 0) with the top 16 mantissa bits (a dense grid); silu: 2^22 random g in [-20, 20].
Variants of exp2: ROM 2^8 + linear term (spec), ROM 2^6 without the linear term, ROM 2^10 without it.
Error = relative error vs float64 of the same fp32 input; also in fp32 ULPs. [measured, software]
usage: python3 sim/2026-12-10_run15_vu_formats/sfu_check.py   (~1 min) -> sfu_check.json"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(f"{HERE}/../../model/golden"))
import vu_a3 as V
F32 = np.float32; rng = np.random.default_rng(15)

def ulp(ref): return np.spacing(np.abs(ref).astype(F32)).astype(np.float64)
def stats(got, ref):
    got = got.astype(np.float64); rel = np.abs(got - ref) / np.abs(ref); u = np.abs(got - ref) / ulp(ref)
    return dict(n=int(len(ref)), max_rel=float(rel.max()), mean_rel=float(rel.mean()), max_ulp=float(u.max()), mean_ulp=float(u.mean()),
                bias_rel=float(((got - ref) / np.abs(ref)).mean()))
out = {}
m = (np.arange(2 ** 23, dtype=np.uint32) | (127 << 23)).view(F32)       # [1, 2)
for name, fn, ref in (("rcp", V.rcp, lambda a: 1 / a), ("rsqrt", V.rsqrt, lambda a: 1 / np.sqrt(a))):
    res = {}
    for e in (0, 1, -7, 20):
        a = (m * F32(2.0 ** e)).astype(F32); res[f"e{e}"] = stats(fn(a), ref(a.astype(np.float64)))
    out[name] = res
t = np.concatenate([-rng.uniform(0, 30, 2 ** 24).astype(F32),
                    -(((np.arange(2 ** 16, dtype=np.uint32) << 7) | (126 << 23)).view(F32))])   # [-1, -0.5) grid
t = t[t > -126]
for tag, opt in (("exp2_rom8_lin", dict(exp_bits=8, exp_lin=True)), ("exp2_rom6", dict(exp_bits=6, exp_lin=False)),
                 ("exp2_rom10", dict(exp_bits=10, exp_lin=False))):
    V.set_format("fp32", **opt); got = V.exp2(t); ref = 2.0 ** t.astype(np.float64); ok = ref >= 2.0 ** -126
    out[tag] = stats(got[ok], ref[ok])
V.set_format("fp32")
g = rng.uniform(-20, 20, 2 ** 22).astype(F32); u = np.ones_like(g)
got = V.silu_mul(g, u); gd = g.astype(np.float64); ref = gd / (1 + np.exp(-gd)); ok = np.abs(ref) > 1e-30
out["silu"] = stats(got[ok], ref[ok])
out["rom_words"] = dict(rcp=256, rsqrt=256, exp2=256, bits_per_word=32, total_bytes=3 * 256 * 4)
json.dump(out, open(f"{HERE}/sfu_check.json", "w"), indent=1)
for k, v in out.items():
    if k == "rom_words": continue
    if "n" in v: print(k, {a: (f"{b:.3g}" if isinstance(b, float) else b) for a, b in v.items()})
    else:
        for e, s in v.items(): print(k, e, {a: (f"{b:.3g}" if isinstance(b, float) else b) for a, b in s.items()})
