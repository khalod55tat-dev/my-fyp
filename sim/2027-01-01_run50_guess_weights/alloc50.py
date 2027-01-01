"""Budget per match class that keeps the mean KL per output token and reads the fewest bits. KL_c(B) = KL_c(3.4) * exp(-s (B - 3.4)); optimum: tokens per pass * KL_c * exp(..) equal in
every class, limited to +-range. Reads the per-token KL files of kl50.py. usage: python3 alloc50.py <file> <var at 3.4> <var at 3.0> ..."""
from flow50 import *
if __name__ == "__main__":
    f = Flow([r for r in GEN if r["mode"] == sys.argv[1].split("/")[-1].split(":")[1]], 4); z = np.load(f"{W50}/{sys.argv[1].split(':')[0]}.npz"); k = z["k"]; c = f.cl[k]; sq = np.concatenate([np.full(s.nr, i) for i, s in enumerate(f.S)])[k]; rng = np.random.default_rng(1)
    print("tokens per class", [int((c == q).sum()) for q in range(-1, 5)], "passes", [int((f.cl[f.start] == q).sum()) for q in range(-1, 5)]); B = [rng.integers(0, len(k), len(k)) for _ in range(400)]
    b = z[sys.argv[2]][0]
    for n in sys.argv[2:]:
        v, t = z[n]; r = [v[i].mean() / b[i].mean() for i in B]; print(f"{n:10s} KL {v.mean():.4f} (x{v.mean() / b.mean():.3f} +- {np.std(r):.3f}) changed top words {int((1 - t).sum())} | by class", [round(float(v[c == q].mean()), 4) for q in range(-1, 5)], "median", round(float(np.median(v)), 4), "| top 1 % of tokens hold", round(float(np.sort(v)[-len(v) // 100:].sum() / v.sum()), 2))
