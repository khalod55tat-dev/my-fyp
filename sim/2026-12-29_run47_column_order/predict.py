"""How much of the planes a column gets (K = 4, 3.5 b/w, held-out) is explained by its calibration average -> predict.json"""
from common47 import *
import speed as P
if __name__ == "__main__":
    h = heat(); A = np.load(f"{WK}/acts.npz"); o = {}
    for g in GR:
        r = []
        for l in range(NL): k = f"{l}.{g}"; b = np.stack([P.plan_bits(A[k][t:t + 8], 3.5, 4) // 2 for t in range(0, 24, 4)]).astype(float); r.append(1 - ((b - h[f"pl.{k}"]) ** 2).mean() / b.var())
        o[g] = float(np.mean(r))
    print(o); json.dump(o, open(f"{HERE}/predict.json", "w"))
