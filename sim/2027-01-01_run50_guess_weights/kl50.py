"""KL per output token on real guess passes (flow50.py). usage: python3 kl50.py <greedy|sampled> <out.json> <K> <variant> ...
variant = name@shifts@budgets[@rule]   shifts: 5 groups (match 1, 2, 3-4, 5-8, 9+) of digits for slots 0..K-1, e.g. 0111,0111,0111,0011,0000 or one group for all;
budgets: 5 numbers (or one) for passes of full width in b/w; narrower passes get the same change"""
from flow50 import *
def parse(s, f):
    p = s.split("@"); g = p[1].split(","); g = g * 5 if len(g) == 1 else g; S = [[int(c) for c in q.ljust(8, q[-1])] for q in g]; b = [float(v) for v in p[2].split(",")]; b = b * 5 if len(b) == 1 else b
    return Var(p[0], f, S, b, p[3] if len(p) > 3 else "sum")
if __name__ == "__main__":
    half, out, K = sys.argv[1], sys.argv[2], int(sys.argv[3]); Q.load(f"{ROOT}/models/qwen3-0.6b"); f = Flow([r for r in GEN if r["mode"] == half], K); VS = [parse(s, f) for s in sys.argv[4:]]
    print(half, "K", K, "prompt rows", f.NP, "pass rows", f.NR, "used", int(f.used.sum()), flush=True); k, R = run(f, VS); res = report(f, VS, k, R); np.savez(f"{W50}/{half[0]}{K}{os.environ.get('TAG', '')}.npz", k=k, **{n: v for n, v in R.items()})
    for s, v in zip(sys.argv[4:], VS): res[v.name].update(spec=s, answers=[s_.name for s_ in f.S])
    p = f"{HERE}/{out}"; o = json.load(open(p)) if os.path.exists(p) else {}; o.update({f"{half}|K{K}|{n}": r for n, r in res.items()}); json.dump(o, open(p, "w"), indent=0)
