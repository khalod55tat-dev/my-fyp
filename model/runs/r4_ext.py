"""Run 4 Phase D: add the Day-2 best uniform option at 3.0 b (nested {8,4,skip}, r = 0.05) to the menu,
measure its isolated per-type KL, the uniform model, and re-solve/validate the allocations at B = 2.5, 3.0, 3.5 ('C+' keys)."""
import r4_mixed as R
R.MENU["N3.0"] = ("N84", 3.0, 0.05); R.BITS["N3.0"] = 3.0
import r4_alloc as A
A.OPTS = list(R.MENU)
R.LPF = R.run({})
for t in R.TYPES: R.rec(f"A|{R.SHORT[t]}|N3.0", R.full({t: "N3.0"}), b=3.0)
R.rec("U|N3.0", R.full({t: "N3.0" for t in R.TYPES}), b=3.0, pred=A.pred_uniform("N3.0"))
for B in (2.5, 3.0, 3.5):
    pT, aT = A.alloc_type(B); pL, aL = A.alloc_layer(B)
    R.rec(f"C+|type|B{B}", R.full(aT), b=R.avg_bits(R.full(aT)), pred=pT, assign=aT)
    R.rec(f"C+|layer|B{B}", aL, b=R.avg_bits(aL), pred=pL, assign=aL)
    print(B, aT, round(pT, 4), round(pL, 4), flush=True)
print("D DONE", flush=True)
