"""Passes of one user with text lookup on the 16 real answers (gen.json of the A5 study): which rows of a 4-wide pass are used?
Slot 0 is the certain token. Slot k > 0 is a guess; it is used only if guesses 1..k were all right. The lookup also knows how long the matching
text was (m tokens, at most 16); a longer match means a safer guess. -> passes50.json: P(slot used) by match class, for both halves of the data
usage: python3 passes50.py"""
import json, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); A5 = f"{HERE}/../2026-12-29_arch1_energy_basis"
GEN = json.load(open(f"{A5}/gen.json")); CLS = (1, 2, 4, 8, 99); CN = ("1", "2", "3-4", "5-8", "9+")
def lookup(ctx, nmax, nmin, k):
    """same choice as draft.py (longest suffix up to nmax, latest occurrence); also returns the full length of the match (up to 16)"""
    n = len(ctx)
    for m in range(min(nmax, n - 1), nmin - 1, -1):
        suf = ctx[n - m:]
        for s in range(n - m - 1, -1, -1):
            if ctx[s:s + m] == suf:
                L = m
                while L < 16 and s - 1 - (L - m) >= 0 and ctx[s - 1 - (L - m)] == ctx[n - 1 - L]: L += 1
                return ctx[s + m:s + m + k], L
    return [], 0
def passes(r, K=4, nmax=4, nmin=1):
    """list of (first output index, guesses, accepted, match length)"""
    ctx, out = list(r["prompt"]) + [r["out"][0]], r["out"]; i = 1; P = []
    while i < len(out):
        d, L = lookup(ctx, nmax, nmin, K - 1) if K > 1 else ([], 0); a = 0
        while a < len(d) and i + a < len(out) and d[a] == out[i + a]: a += 1
        em = min(a + 1, len(out) - i); P.append((i, d, em - 1, L)); ctx += out[i:i + em]; i += em
    return P
def cls(L): return next(i for i, c in enumerate(CLS) if L <= c)
if __name__ == "__main__":
    res = {}
    for K in (4, 8):
        for half in ("greedy", "sampled"):
            U = np.zeros((5, K)); N = np.zeros((5, K)); w1 = 0; npass = ntok = 0
            for r in GEN:
                if r["mode"] != half: continue
                for i, d, a, L in passes(r, K):
                    npass += 1; ntok += a + 1
                    if not d: w1 += 1; continue
                    c = cls(L); N[c, :len(d) + 1] += 1; U[c, :a + 1] += 1
            res[f"K{K}|{half}"] = dict(passes=npass, tokens=ntok, no_guess=w1, n=N[:, 0].tolist(), p=(U / np.maximum(N, 1)).round(3).tolist(), p_all=(U.sum(0) / N.sum(0)).round(3).tolist())
            print(f"K {K} {half}: {npass} passes, {ntok} tokens ({ntok / npass:.2f} per pass), {w1} without a guess; P(slot used) all: {res[f'K{K}|{half}']['p_all']}")
            for c in range(5): print(f"   match {CN[c]:>4s}: {int(N[c, 0]):4d} passes, P(slot used) {(U[c] / max(N[c, 0], 1)).round(2).tolist()}")
    json.dump(res, open(f"{HERE}/passes50.json", "w"), indent=0)
