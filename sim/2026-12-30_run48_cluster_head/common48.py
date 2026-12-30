"""Run 48 shared code: LM head by word clusters. Rows (vocabulary words) with similar logits are stored together as one tile of h rows; one probe vector per tile predicts
how good the tile is for the current token; only the best tiles are read."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(f"{HERE}/../2026-12-29_arch1_energy_basis"))
from ebasis import *
HERE = os.path.dirname(os.path.abspath(__file__)); W48 = f"{ROOT}/work/run48"
V = 151936
def load(): Q.load(f"{ROOT}/models/qwen3-0.6b"); return Q.W["embed"], Q.W["norm"]
def windows(kind):
    """(windows, 512, 1024) hidden states of the 13 held-out windows; kind fp | q; names, token ids"""
    a, b = np.load(f"{W48}/h_{kind}_a.npy"), np.load(f"{W48}/h_{kind}_b.npy"); n = [f"{x}" for x in json.load(open(f"{W48}/names_a.json"))] + [f"{x}+" for x in json.load(open(f"{W48}/names_b.json"))]
    return np.concatenate([a, b]), n, np.concatenate([np.load(f"{W48}/ids_a.npy"), np.load(f"{W48}/ids_b.npy")])
def lsm(z): z = z.astype(np.float64); z = z - z.max(1, keepdims=True); return z - np.log(np.exp(z).sum(1, keepdims=True))
def qx(x, bits=9): xi, s = actq(x, bits); return xi, (xi * s).astype(F)
def balanced(S, cap):
    """rows -> clusters with at most cap rows each. S (rows, C) similarity. Every open cluster keeps its best applicants, the rest try again."""
    n, C = S.shape; lab = np.full(n, -1); free = np.full(C, cap); left = np.arange(n)
    while len(left):
        s = S[left]; s[:, free == 0] = -np.inf; c = s.argmax(1); v = s[np.arange(len(left)), c]; o = np.lexsort((-v, c)); cs_ = c[o]; st = np.r_[0, np.flatnonzero(np.diff(cs_)) + 1]; rk = np.arange(len(o)) - np.repeat(st, np.diff(np.r_[st, len(o)]))
        ok = rk < free[cs_]; lab[left[o[ok]]] = cs_[ok]; free -= np.bincount(cs_[ok], minlength=C); left = np.sort(left[o[~ok]])
    return lab
