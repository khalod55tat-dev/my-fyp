"""How far does text lookup carry? Replay on the 16 real outputs of gen.json (ids only, no model): tokens per pass and passes by width for K = 4, for several places to look.
  last   = today's drafter (A5): longest suffix of 4..n tokens, latest occurrence
  tree   = up to 3 different continuations of the next token share the pass (depth first for the best one)
Speed = Run-47/48 pass times (speed48.json, clusters).   usage: python3 draft49.py -> draft49.json"""
import json, os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); A = f"{HERE}/../2026-12-29_arch1_energy_basis"; sys.path.insert(0, A); from draft import lookup
R = json.load(open(f"{A}/gen.json")); MS = {n: {int(k): v["ms"] for k, v in json.load(open(f"{HERE}/../2026-12-30_run48_cluster_head/speed48.json"))[f"{n}|clusters"]["passes"].items()} for n in (1, 8)}
def cands(ctx, nmax, nmin, k, m):
    """up to m different continuations, longest match first, latest first"""
    out = []; n = len(ctx); seen = set()
    for w in range(min(nmax, n - 1), nmin - 1, -1):
        suf = ctx[n - w:]
        for s in range(n - w - 1, -1, -1):
            if ctx[s:s + w] == suf and ctx[s + w] not in seen: seen.add(ctx[s + w]); out.append(ctx[s + w:s + w + k])
            if len(out) == m: return out
    return out
def replay(r, K, nmin, m):
    ctx = list(r["prompt"]) + [r["out"][0]]; out = r["out"]; i = 1; H = {}
    while i < len(out):
        c = cands(ctx, 4, nmin, K - 1, m); W = 1; paths = []
        if c:
            alts = c[1:][:max(0, K - 2)] if m > 1 else []; first = c[0][:K - 1 - len(alts)]; paths = [first] + [a[:1] for a in alts]; W += sum(map(len, paths))
        best = 0
        for p in paths:
            a = 0
            while a < len(p) and i + a < len(out) and p[a] == out[i + a]: a += 1
            best = max(best, a)
        e = min(best + 1, len(out) - i); ctx += out[i:i + e]; i += e; H[W] = H.get(W, 0) + 1
    return H, len(out) - 1
if __name__ == "__main__":
    res = {}
    for K in (4,):
        for nmin in (1, 2):
            for m in (1, 2, 3):
                rr = [replay(r, K, nmin, m) for r in R]; tok = sum(n for _, n in rr); ps = sum(sum(h.values()) for h, _ in rr); sp = {N: 1e3 * tok / sum(MS[N][w] * c for h, _ in rr for w, c in h.items()) for N in MS}
                res[f"K{K}|n{nmin}|m{m}"] = dict(per_pass=tok / ps, tok_s=sp); print(f"K {K} shortest match {nmin}, continuations {m}: {tok / ps:.2f} tokens per pass, {sp[1]:.1f} tok/s on one channel, {sp[8]:.0f} with 8 units")
    json.dump(res, open(f"{HERE}/draft49.json", "w"), indent=0)
