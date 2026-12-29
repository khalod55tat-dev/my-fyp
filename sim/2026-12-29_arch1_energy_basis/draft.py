"""Replay of draft acceptance on the real outputs in gen.json. Drafter = prompt lookup: the longest suffix of the text so far (n = nmax..nmin
tokens) that occurred earlier; its continuation is the draft (nothing is stored except token ids). One pass takes 1 + len(draft) tokens
through the model (at most K) and emits 1 + accepted tokens.  -> draft.json: passes by width and tokens per pass"""
import json, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
def lookup(ctx, nmax, nmin, k):
    n = len(ctx)
    for m in range(min(nmax, n - 1), nmin - 1, -1):
        suf = ctx[n - m:]
        for s in range(n - m - 1, -1, -1):                 # latest earlier occurrence
            if ctx[s:s + m] == suf: return ctx[s + m:s + m + k]
    return []
def replay(r, K, nmax=4, nmin=2):
    ctx, out = list(r["prompt"]), r["out"]; i = 0; hist = {}; ctx.append(out[0]); i = 1     # token 0 comes from the prompt pass
    while i < len(out):
        d = lookup(ctx, nmax, nmin, K - 1) if K > 1 else []; a = 0
        while a < len(d) and i + a < len(out) and d[a] == out[i + a]: a += 1
        em = min(a + 1, len(out) - i); ctx += out[i:i + em]; i += em; hist[1 + len(d)] = hist.get(1 + len(d), 0) + 1
    return hist, len(out) - 1
if __name__ == "__main__":
    R = json.load(open(f"{HERE}/gen.json")); res = {}
    for K in (1, 2, 4, 8):
        for nmin in (1, 2, 3):
            if K == 1 and nmin > 1: continue
            rows = []
            for r in R:
                h, n = replay(r, K, 4, nmin); rows.append(dict(name=r["name"], mode=r["mode"], passes=h, tokens=n))
            res[f"K{K}|n{nmin}"] = rows; tp = lambda rr: sum(x["tokens"] for x in rr) / sum(sum(x["passes"].values()) for x in rr)
            print(f"K {K} nmin {nmin}: tokens per pass {tp(rows):.2f} |", " ".join(f"{nm} {tp([x for x in rows if x['name'] == nm]):.2f}" for nm in dict.fromkeys(x["name"] for x in rows)), "| wide passes", round(sum(v for x in rows for w, v in x["passes"].items() if int(w) > 1) / sum(sum(x["passes"].values()) for x in rows), 2))
    json.dump(res, open(f"{HERE}/draft.json", "w"))
