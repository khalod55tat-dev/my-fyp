"""Paired comparison of the prompt variants: KL per answer word on the same words, bootstrap over the 16 texts (the two answers of one prompt stay together).
usage: python3 stats51.py <out.json> <reference> <npz> ... (work/run51/, written by prompt51.py)"""
import sys, json, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); W = f"{H}/../../work/run51"; out, ref = sys.argv[1:3]; D = {}; rng = np.random.default_rng(0)
for f in sys.argv[3:]: z = np.load(f"{W}/{f}.npz"); D.update({n: z[n] for n in z.files if n not in ("k", "seq", "names")}); seq, names = z["seq"], z["names"]
cl = np.array([n.split("|")[0] for n in names])[seq]; u = list(dict.fromkeys(cl)); gen = np.array(["|" in n for n in names])[seq]; res = {}
for n, v in D.items():
    kl, r = v[0], D[ref][0]; row = dict(changed=int((v[1] == 0).sum()), n=len(kl), better_texts=int(sum(kl[cl == c].mean() < r[cl == c].mean() for c in u)), texts=len(u))
    for tag, m in (("gen", gen), ("win", ~gen), ("all", np.ones(len(kl), bool))):
        if not m.any(): continue
        c = [q for q in u if (m & (cl == q)).any()]; A = np.array([[kl[cl == q].sum(), r[cl == q].sum(), (cl == q).sum()] for q in c]); B = A[rng.integers(0, len(c), (4000, len(c)))].sum(1); q = B[:, 0] / B[:, 1]; row[tag] = dict(kl=float(kl[m].mean()), ratio=float(A[:, 0].sum() / A[:, 1].sum()), lo=float(np.percentile(q, 5)), hi=float(np.percentile(q, 95)))
    res[n] = row; print(f"{n:8s}", " | ".join(f"{t} KL {row[t]['kl']:.4f} x{row[t]['ratio']:.2f} [{row[t]['lo']:.2f}, {row[t]['hi']:.2f}]" for t in ("gen", "win", "all") if t in row), f"| top word changed {row['changed']} / {row['n']} | better in {row['better_texts']} of {row['texts']} texts")
json.dump(dict(reference=ref, variants=res), open(f"{H}/{out}", "w"), indent=0)
