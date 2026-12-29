"""Run 46: check the integer fp32 -> fp16 reference (golden f32_to_f16_sat) against numpy's cast on 4 M values incl. every
rounding boundary class; numpy overflow (inf) is mapped to the saturated value. Writes check_f2h.json."""
import os, sys, json, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")); sys.path.insert(0, f"{ROOT}/model/golden")
import bitsieve_a3 as A
rng = np.random.default_rng(46)
parts = {
 "random_bits": rng.integers(0, 2**32, 2_000_000, dtype=np.uint64).astype(np.uint32),
 "fp16_range": (rng.uniform(-1, 1, 1_000_000) * 2.0 ** rng.integers(-30, 18, 1_000_000)).astype(np.float32).view(np.uint32),
}
# halfway cases: fp16 value + exactly half an ulp (normal and subnormal), and +-1 fp32 ulp around them
h = np.arange(0, 0x7C00, dtype=np.uint16); hv = h.view(np.float16).astype(np.float64)
nxt = (h + 1).view(np.float16).astype(np.float64); mid = ((hv + nxt) / 2).astype(np.float32).view(np.uint32)
parts["halfway"] = np.concatenate([mid, mid + 1, mid - 1, mid | 0x80000000])
parts["edges"] = np.array([0, 0x80000000, 0x477FE000, 0x477FF000, 0x477FEFFF, 0x47800000, 0x7F800000, 0xFF800000,
                           0x33000000, 0x33000001, 0x33800000, 0x387FC000, 0x38800000, 0x00800000, 0x007FFFFF], np.uint32)
res = {}
for k, u in parts.items():
    f = u.view(np.float32)
    ok_in = np.isfinite(f) | np.isinf(f)                      # no NaN inputs (fp32 ops never make NaN here)
    f = f[ok_in & ~np.isnan(f)]
    # the RTL sees FTZ fp32 (no fp32 subnormal input): flush them like the multiplier does
    fz = np.where(np.abs(f) < np.float32(2.0 ** -126), np.copysign(np.float32(0), f), f).astype(np.float32)
    with np.errstate(over="ignore"):
        ref = fz.astype(np.float16).view(np.uint16).copy()
    ref = np.where((ref & 0x7FFF) == 0x7C00, (ref & 0x8000) | 0x7BFF, ref)
    got = A.f32_to_f16_sat(fz)
    res[k] = dict(n=int(len(fz)), mismatches=int((got != ref).sum()))
    print(k, res[k])
json.dump(res, open(os.path.join(os.path.dirname(__file__), "check_f2h.json"), "w"), indent=1)
assert all(v["mismatches"] == 0 for v in res.values())
print("PASS")
