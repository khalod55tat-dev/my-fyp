"""What is the column choice worth against a dense 4-bit read that is tuned the same way and shares its reads too? For every use: the budget at which the steered read has the KL of the dense one
(d4, the better of the two 4-bit codes), then speed at that budget against the dense read [meas KL, sim speed].
  one word per pass : KL of Run 52 (its tuned INT4 x the ratio d4 / i4 of this run)       two, four words : quality53.py       four users : m4, moved along the slope of s4 [est]
  one user with guesses : answers53.py, every budget + 0.3 b/w has KL 0.97 (0.90 to 1.06) of the dense read; speed from speed_one53.json
usage: python3 gain53.py -> gain53.json/.txt"""
from speed53 import *
ST = json.load(open(f"{HERE}/stats53.json"))["formats"]; R52 = json.load(open(f"{HERE}/../2027-01-02_run52_board_quality/stats_fresh.json"))["formats"]; L = []; out = {}
def at(c, t):
    """budget where the log of the KL curve c = [(bits, KL)] reaches t"""
    c = sorted(c); i = next((i for i in range(len(c) - 1) if c[i + 1][1] <= t), len(c) - 2); (a, x), (b, y) = c[i], c[i + 1]; return a + np.log(t / x) * (b - a) / np.log(y / x)
if __name__ == "__main__":
    A = np.load(f"{WK}/acts.npz"); A = {k: A[k] for k in A.files}; d4 = ST["d4"]["kl"]; c4 = [(b, ST[f"s4:{b}"]["kl"]) for b in (3.0, 3.4, 3.7, 4.0)]; c2 = [(b, ST[f"s2:{b}"]["kl"]) for b in (3.0, 3.4)]; c1 = [(b, R52[v]["kl"]) for b, v in ((2.7, "a27up"), (3.0, "a30up"), (3.3, "a33up"))]
    B = {"one word per pass": (1, at(c1, R52["i4up"]["kl"] * d4 / ST["i4"]["kl"])), "two words": (2, at(c2, d4)), "four words, prompt": (4, at(c4, d4))}; B["four users"] = (4, 3.4 + at(c4, d4) - at(c4, ST["m4:3.4"]["kl"]))
    O = json.load(open(f"{HERE}/speed_one53.json"))
    for N in (1, 8):
        Q9 = S49[f"{N}|Run 49, q, equal KL"]["passes"]; hd = np.mean([P.engine(A, t, 4, N)[1] for t in TOK])
        def rate(use, K, f, fe):
            ls = [layers(A, t, K, N, f, fe)[0] for t in TOK]
            if use == "four users": return K / np.mean([P.pass_ms(l, hd, K, N, share_kv=False)[0] for l in ls]) * 1e3
            if K < 4: a = [P.pass_ms(l, 0.0, K, N, ho=0) for l in ls]; return K / (np.mean([x[0] - x[1].get("head", 0) for x in a]) + Q9[str(K)]["head_ms"]) * 1e3
            return K / np.mean([P.pass_ms(l, 0.0, K, N, head=False)[0] for l in ls]) * 1e3
        for u, (K, b) in B.items(): s, d = rate(u, K, float(b), "same"), rate(u, K, 4, "none"); out[f"{N}|{u}"] = dict(bits=float(b), steered=float(s), dense=float(d), gain=float(s / d - 1)); L.append(f"N {N} {u:22s} steered {b:.2f} b/w {s:7.1f} tok/s | dense 4 b/w {d:7.1f} | {s / d - 1:+.1%}"); print(L[-1], flush=True)
        s, d = O[f"{N}|steered +0.3"]["tok_s"], O[f"{N}|fixed 4"]["tok_s"]; out[f"{N}|one user, guesses"] = dict(bits=3.3, steered=s, dense=d, gain=s / d - 1); L.append(f"N {N} {'one user, guesses':22s} steered 2.9 to 3.3 b/w {s:7.1f} tok/s | dense 4 b/w {d:7.1f} | {s / d - 1:+.1%}"); print(L[-1], flush=True)
    json.dump(out, open(f"{HERE}/gain53.json", "w"), indent=1); open(f"{HERE}/gain53.txt", "w").write("\n".join(L) + "\n")
