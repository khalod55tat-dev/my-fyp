"""Run 5 extra: footprint-capped plans at intermediate budgets to find the dense-INT4-quality point under caps 4.0 and 5.0 b/w."""
import json, os, r5_holdout as H, r4_mixed as R
R.LPF = R.run({}); D = H.load_all(); RES = json.load(open(H.out_file("J")))
for B, cap in ((3.25, 4.0), (3.75, 4.0), (3.25, 5.0)):
    for h in ("h0", "h1"):
        p, a = H.alloc_layer(D, h, B, cap)
        H.rec(RES, "J", f"J|layer|{h}|B{B}|cap{cap}", a, b=R.avg_bits(a), store=H.stored_bits(a), pred=p, assign=a, hash=H.phash(a))
