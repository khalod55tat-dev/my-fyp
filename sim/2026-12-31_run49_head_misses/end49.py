"""Is the end-of-answer word found? One token per pass, float probes. Positions: every place where the full head's best word is <|im_end|>, in the 16 test outputs (gen) and in the 32 short chats of
chat49.py (not used by the heads 'old' and 'new').   usage: python3 end49.py -> end49.json"""
from rules49 import *
if __name__ == "__main__":
    E, g = load(); Q.W.clear(); res = {}
    for s, h in (("gen", "h_gen"), ("chats", "h_cal3")):
        x = (urms(np.load(f"{W49}/{h}.npy")) * g).astype(F); top = np.concatenate([(x[i:i + 256] @ E.T).argmax(1) for i in range(0, len(x), 256)]); e = np.flatnonzero(top == 151645)
        for hd in ("old", "new"):
            lab = np.load(f"{W49}/lab_{hd}.npy"); d = x[e] @ np.load(f"{W49}/probe_{hd}.npy").T; b = np.floor(2 * (d.max(1, keepdims=True) - d)).astype(int); tl = lab[151645]
            for nm, lim, bo in (("limit 12", 24, 0), ("limit 12, flagged", 24, 8), ("limit 10, flagged", 20, 8)):
                y = b.copy(); y[:, tl] = np.maximum(y[:, tl] - bo, 0); miss = 0
                for r in y: c = np.cumsum(np.bincount(np.minimum(r, 32), minlength=33))[:lim]; miss += not r[tl] < max(1, int((c <= 128).sum()))
                res[f"{s}|{hd}|{nm}"] = [int(miss), len(e)]; print(s, hd, nm, "missed", miss, "of", len(e))
    json.dump(res, open(f"{HERE}/end49.json", "w"), indent=0)
