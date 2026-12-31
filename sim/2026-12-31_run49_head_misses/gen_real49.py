"""Real head cases for rtl/sf/bsf_head.sv with text flags (Run 49): new clusters and probes, 8 following tiles per word, limit 10, bonus 4 -> work/run49/vec/<case>, vectors_real49.json.
Then: cd ../2026-12-30_run48_cluster_head/sv; ./obj_k4/tb +CASE=<dir>"""
import os, sys, json
HERE49 = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE49)
from rules49 import *
import gen_vectors as GV; S = GV.S
if __name__ == "__main__":
    E, g = load(); Q.W.clear(); t = Tab("q", "new"); L = t.lab; o = np.argsort(L, kind="stable"); cnt = np.bincount(L); st0 = np.cumsum(cnt) - cnt; C = len(st0); h = 256; pv = np.load(f"{W49}/probe_new.npy"); hq = np.load(f"{W49}/h_q.npy"); names = json.load(open(f"{HERE49}/ev13_ids.json"))["names"]; res = {}
    codes = lambda w: np.abs(w.reshape(len(w), H // G, G)).max(2) / 128
    def enc(w, SS): s8 = np.clip(np.ceil(codes(w) / SS), 1, 255).astype(np.uint8); return S.quantise(w.astype(np.float64), s8 * np.float64(SS)), s8
    SE = np.abs(E).max() / 128 / 255; SP = np.abs(pv).max() / 128 / 255; pu, ps = enc(np.r_[pv, np.zeros((-C % 256, H), F)], SP); get = lambda T: enc(np.concatenate([np.r_[E[o[st0[i]:st0[i] + cnt[i]]], np.zeros((h - cnt[i], H), F)] for i in T]), SE)
    for nm, win, pos, k, P in (("wiki_k4", "wiki0", 200, 4, 256), ("code_k4", "code0", 300, 4, 256), ("notes_k4", "tech0", 400, 4, 256), ("wiki_k2", "wiki1", 100, 2, 192), ("wiki_k1", "wiki2", 300, 1, 128), ("code_k1", "code0+", 200, 1, 128)):
        w = names.index(win); x = urms(hq[w, pos:pos + k]) * g; xi, sx = actq(x, 9); ft = np.unique(L[t.seq[w][:pos + 1]]); fn = np.unique(t.fol(t.seq[w][pos:pos + k], 8)); fl = np.union1d(ft, fn)
        res[nm] = GV.write(f"{W49}/vec/{nm}", pu, ps, get, C, xi.astype(np.int64), S.token_weights(sx[:, 0]), 4, P, 2, 2, 3 * H // 2, 10.0 * 255 * 2 / (SP * float(sx.max())), ft, .4, fn)
        # for the figure: bins with and without flags, flags of the text and of the pass
        X = np.zeros((4, H), np.int64); X[:k] = xi; W_ = np.zeros(4, np.int64); W_[:k] = S.token_weights(sx[:, 0]); us = np.arange(4) < k; yp = S.y_int(pu, ps, X, S.front_end(X, 4 * H, 2 * 11)["planes"])[:, :C]; b0 = S.tile_bins(yp, W_, us, res[nm]["sh"]); b1 = S.tile_bins(yp, W_, us, res[nm]["sh"], np.isin(np.arange(C), fl), res[nm]["bonus"]); np.savez(f"{W49}/vec/{nm}/bins.npz", b0=b0, b1=b1, ft=ft, fn=fn, sel=S.tile_cut(b1, res[nm]["bmax"], P), sel0=S.tile_cut(b0, res[nm]["bmax"], P)); print(nm, res[nm], flush=True)
    json.dump({a: {b: int(c) for b, c in v.items()} for a, v in res.items()}, open(f"{HERE49}/vectors_real49.json", "w"), indent=0)
