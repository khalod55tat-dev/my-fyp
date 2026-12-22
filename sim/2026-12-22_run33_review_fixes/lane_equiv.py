"""Run 33: exhaustive bit-level check that the adopted one-adder lane update (rtl/bs_lanes.sv, Run 33) equals the
Run-21..32 two-adder update for every plane type pt (P0 P1 R0 R1), 2-b code, INT8 x, latched sign, fresh flag, and
4 096 accumulator words (all 2^24 corner words + random), as written in the RTL (AW = 24, modulo 2^24).
  old: o + sext(cs) + neg                     (R planes)      o + (sext(cs) << 4) + (neg << 4)      (P planes)
  new: ((o << 1 | 1) + (sext17(dr) << 1 | neg)) >> 1  with dr = sext17(cs) (R) or {cs, 4 x neg} (P)
Also produces the worked example used in Figure R33.1.  usage: python3 lane_equiv.py -> lane_equiv.json"""
import json, numpy as np
AW = 24; M = (1 << AW) - 1
def sx(v, b): v &= (1 << b) - 1; return v - (1 << b) if v >> (b - 1) else v
def operand(pt, code, x, sgn):
    x1 = x; x2 = 2 * x; x3 = x1 + x2
    if pt == 0: sel = code & 1; neg = code >> 1; shl2 = 1
    elif pt == 1: sel = code; neg = sgn; shl2 = 0
    elif pt == 2: sel = 2 if code == 2 else int(code != 0); neg = code >> 1; shl2 = 1
    else: sel = code; neg = 0; shl2 = 0
    v = [0, x1, x2, x3][sel]; c = (v << 2) if shl2 else v
    cs = (c & 0xFFF) ^ (0xFFF if neg else 0)          # 12-b one's complement, +1 enters as carry-in
    return sx(cs, 12), neg
def old(pt, cs, neg, o):
    return (o + cs + neg) & M if pt >= 2 else (o + (cs << 4) + (neg << 4)) & M
def new(pt, cs, neg, o):
    dr = sx(cs, 17) if pt >= 2 else sx(((cs & 0xFFF) << 4) | (0xF if neg else 0) | ((cs >> 11) & 1) << 16, 17)
    return (((((o & M) << 1) | 1) + ((dr << 1) | neg)) >> 1) & M
rng = np.random.default_rng(33)
olds = [0, 1, M, M - 1, 1 << 23, (1 << 23) - 1, 0x0FFFF0, 0xF0000F] + [int(v) for v in rng.integers(0, 1 << 24, 4088)]
n = bad = 0
for pt in range(4):
    for code in range(4):
        for x in range(-128, 128):
            for sgn in (0, 1):
                cs, neg = operand(pt, code, x, sgn)
                for fresh in (0, 1):
                    for o in (olds if fresh else [0]):
                        a, b = old(pt, cs, neg, o), new(pt, cs, neg, o); n += 1; bad += a != b
ex = []
for pt, code, x, sgn, o in [(0, 3, -37, 0, 0), (1, 2, -37, 1, 1234 * 16), (2, 2, 91, 0, 5000), (3, 3, 91, 0, 5000 - 728)]:
    cs, neg = operand(pt, code, x, sgn)
    ex.append(dict(plane=["P0", "P1", "R0", "R1"][pt], code=code, x=x, sign=sgn, old_word=o, operand=cs, neg=neg,
                   result_old=sx(old(pt, cs, neg, o), 24), result_new=sx(new(pt, cs, neg, o), 24)))
json.dump(dict(cases=n, mismatches=bad, examples=ex), open("lane_equiv.json", "w"), indent=1)
print("cases", n, "mismatches", bad); [print(e) for e in ex]
