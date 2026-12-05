"""Run 3: capture real per-token tier maps from GPT-2 124M (real weights) for DRAM trace generation.
For each sampled decode token and each of the 48 linear layers, store |x_q| (INT8 per-token activation magnitude).
Tier maps are then produced by the hardware-exact budget scan (Ckt-1 log-bin, 15 bins, boundary admit in column order)."""
import numpy as np, gpt2np, sys
gpt2np.load(); seqs = np.load("eval_seqs.npy")
SEQ_IDS = [0, 7, 13, 21]           # 4 sequences
POS = [40, 100]                    # 2 positions each -> 8 tokens
CAP = {}
def cap_linear(x, w, b, name):
    CAP.setdefault(name, []).append(x.copy()); return x @ w + b
def actq(x):
    sx = np.abs(x).max(1, keepdims=True) / 127.0; sx[sx == 0] = 1e-8
    return np.clip(np.round(x / sx), -127, 127)
def bins(v):
    e = np.floor(np.log2(np.maximum(v, 1))).astype(np.int64)
    m = np.where(e == 0, 1, (v.astype(np.int64) >> np.maximum(e - 1, 0)) & 1)
    return np.where(v == 0, 0, 2 * e + m)
def scan(bn, Ns, nb=15):
    R, d = bn.shape
    cnt = np.zeros((R, nb), np.int64); np.add.at(cnt, (np.repeat(np.arange(R), d), bn.ravel()), 1)
    cd = np.cumsum(cnt[:, ::-1], 1); out = []
    for N in Ns:
        kf = (cd <= N).sum(1); b = nb - kf
        cum = np.where(kf > 0, cd[np.arange(R), np.maximum(kf - 1, 0)], 0); r = N - cum
        eq = bn == (b - 1)[:, None]; rank = np.cumsum(eq, 1)
        out.append((bn >= b[:, None]) | (eq & (rank <= r[:, None])))
    return out
if __name__ == "__main__":
    ids = seqs[SEQ_IDS, :max(POS) + 1]
    gpt2np.forward(ids, cap_linear)
    names = list(CAP.keys()); A = {}
    for n in names:
        x = CAP[n][0].reshape(len(SEQ_IDS), ids.shape[1], -1)[:, POS].reshape(len(SEQ_IDS) * len(POS), -1)
        A[n] = np.abs(actq(x)).astype(np.uint8)
    np.savez("r3_absx.npz", **A)
    print("saved", len(A), "layers; tokens", A[names[0]].shape[0], "dims", sorted({a.shape[1] for a in A.values()}))
