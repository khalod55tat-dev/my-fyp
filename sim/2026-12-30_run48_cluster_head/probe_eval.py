"""One token, held-out hidden states of the quantised engine, tile height 256: tiles read against what is lost, for each probe vector set and distance limit. Loss = KL between the full head and a head
that knows the rows it read exactly and gives every unread tile the mass its probe predicts (never less than 0). usage: python3 probe_eval.py <lab> -> probe_eval.json"""
from quality import *
import glob
if __name__ == "__main__":
    a = sys.argv[1]; E, g = load(); Q.W.clear(); o = np.argsort(np.load(f"{W48}/lab_{a}.npy"), kind="stable"); L = np.load(f"{W48}/lab_{a}.npy"); st = np.cumsum(np.bincount(L)) - np.bincount(L); hq, names, _ = windows("q"); X = (urms(hq[:, np.arange(16, 511, 2)].reshape(-1, H)) * g).astype(F); p = f"{W48}/eval_{a}.npy"
    if not os.path.exists(p):
        out = []; Eo = E[o]
        for i in range(0, len(X), 256): z = X[i:i + 256] @ Eo.T; m = z.max(1, keepdims=True); out.append(np.stack([np.add.reduceat(np.exp(z - m), st, 1), np.maximum.reduceat(z, st, 1) - m]))
        np.save(p, np.concatenate(out, 1))
    ms, mx = np.load(p); ms = ms / ms.sum(1, keepdims=True); top = mx.argmax(1); R = {"ls": f"{W48}/pfit_{a}.npy"}; R.update({f"trained {q.split('_')[-1][:-4]}": q for q in sorted(glob.glob(f"{W48}/ptr_{a}_*.npy"))}); res = {}
    for n, q in R.items():
        s = X @ np.load(q).T; s -= s.max(1, keepdims=True); pr = np.exp(s); pr /= pr.sum(1, keepdims=True)
        for d in (4, 6, 8, 10, 12, 99):
            for P in (64, 128, 256):
                th = -np.partition(-s, P - 1, 1)[:, P - 1:P]; rd = (s >= -d) & (s >= th); if_ = rd.sum(1); un = (ms * ~rd).sum(1); upr = np.maximum((pr * ~rd).sum(1), 1e-9); kl = un * np.log(np.maximum(un, 1e-12) / upr) + (1 - un) * np.log(np.maximum(1 - un, 1e-12) / (1 - upr)); miss = ~rd[np.arange(len(X)), top]
                res[f"{n}|{d}|{P}"] = dict(tiles=float(if_.mean()), miss=float(miss.mean()), unread=float(un.mean()), kl_split=float(kl.mean()))
                if P != 64 or d == 99: print(f"{n:16s} limit {d:3d} cap {P:4d}: tiles {if_.mean():6.1f}  word missed {100 * miss.mean():.2f} %  unread mass {un.mean():.4f}  KL {kl.mean():.4f}", flush=True)
    json.dump(res, open(f"{HERE}/probe_eval.json", "w"), indent=0)
