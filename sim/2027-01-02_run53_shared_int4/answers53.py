"""The same comparison on the 16 real answers (gen.json) with the real passes of text lookup, wrong guesses included: prompt and answer both run in the given format, KL to full precision on the used words.
Harness = prompt51.py, mode 'pass' (Run 51); word 0 of the prompt in full precision (own pass), codes of tune53.py.
usage: python3 answers53.py <format>   format: steer (ladder, prompt 3.4, guess passes 3.0 with the shifts of Run 50, single words 2.6 b/w), d3, d4, mix (qkv and gate/up fixed at 3 bits, o and down as steer), d43 (prompt 4 bits, answer 3), steer+0.3 (every budget 0.3 b/w higher)
-> work/run53/ans_<format>.npz, answers53.json"""
from common53 import *
sys.path.insert(0, f"{ROOT}/sim/2027-01-01_run51_prompt_budget"); import prompt51 as P5
HERE = os.path.dirname(os.path.abspath(__file__))
if __name__ == "__main__":
    fmt = sys.argv[1]; up = float(fmt.split("+")[1]) if "+" in fmt else 0.0; P5.PB = {k: b + up for k, b in P5.PB.items()}; P5.load(); f = P5.Set_("gen", "pass"); new = (f.ppos == 0) | ((f.ppos - 1) % 4 == 0); f.pstart = np.flatnonzero(new); f.pgrp = np.cumsum(new) - 1; f.pw = np.bincount(f.pgrp); z0 = f.ppos == 0
    def codes(l, g):
        z = np.load(f"{W53}/{l}.{g}.npz"); D = {"w": P5.Q.W[f"{l}.{g}"]}; fx = fmt in ("d3", "d4", "d43") or (fmt == "mix" and g in ("qkv", "gu"))
        if fx: b = 4 if fmt == "d4" else 3; D["a"] = dec_d(z[f"d{b}"], z[f"st_d{b}"], b); D["p"] = dec_d(z["d4"], z["st_d4"], 4) if fmt == "d43" else D["a"]
        else: D.update({2 * i: dec(z["s4"], z["st_s4"], "a5", 2 * i) for i in (1, 2, 3, 4)})
        return D
    old = P5.fetch
    def fetch(x, D, sh, start, grp, B, rule="sum"):
        pr = len(x) == f.NP; w = D["w"]
        if "a" in D: y = round9(x).astype(F) @ D["p" if pr else "a"]
        else: y = old(x, {k: v for k, v in D.items() if k != "w"}, sh, start, grp, B)[0]
        if pr: y[z0] = x[z0] @ w
        return y, None
    P5.fetch = fetch; P5.codes = codes; v = P5.V_(f"v@{3.4 + up}", f); k, R = P5.run(f, [v], "pass", every=4); kl, t1 = R["v"]; sq = f.seq[k]; names = [b.name for _, b in f.B]; np.savez(f"{W53}/ans_{fmt}.npz", k=k, seq=sq, kl=kl, same=t1, names=np.array(names))
    p = f"{HERE}/answers53.json"; o = json.load(open(p)) if os.path.exists(p) else {}; o[fmt] = dict(kl=float(kl.mean()), changed=int((t1 == 0).sum()), n=len(kl), by_text={n: float(kl[sq == i].mean()) for i, n in enumerate(names)}); json.dump(o, open(p, "w"), indent=0); print(fmt, {k: v for k, v in o[fmt].items() if k != "by_text"})
