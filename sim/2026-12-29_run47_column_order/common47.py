"""Run 47 shared code: column orders. An order p lists the old column numbers in their new sequence (new column j = old column p[j]).
What is free: o inside one kv head (both q heads of the pair share it; it folds into the v columns of qkv), down over all FFN neurons (folds into the
gate and up columns), and ONE order for the whole residual stream (embedding, every layer's qkv / gate;up input, every o / down output, the head)."""
import os, sys
_H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(f"{_H}/../2026-12-29_arch1_energy_basis"))
from ebasis import *
HERE = _H; W47 = f"{ROOT}/work/run47"; os.makedirs(W47, exist_ok=True)
GR = ("qkv", "o", "gu", "down"); RES = [f"{l}.{g}" for l in range(NL) for g in ("qkv", "gu")]
_c = {}
def heat():
    if "h" not in _c: z = np.load(f"{W47}/heat.npz"); _c["h"] = {k: z[k] for k in z.files}
    return _c["h"]
def colnorm():
    """log2 of the column's size in the weights: rms over rows of w_ij / (row's mean |w|), i.e. what the group scale sees"""
    if "n" not in _c:
        o = {}
        for k in [f"{l}.{g}" for l in range(NL) for g in GR]: w = Q.W[k]; o[k] = np.log2(np.sqrt(((w / np.sqrt((w * w).mean(0, keepdims=True) + 1e-20)) ** 2).mean(1)) + 1e-9)
        _c["n"] = o
    return _c["n"]
def by(key): return np.argsort(-key, kind="stable")
def two(gkey, ikey):
    """groups of 128 by gkey, inside a group by ikey"""
    p = by(gkey); return np.concatenate([p[i:i + G][by(ikey[p[i:i + G]])] for i in range(0, len(p), G)])
def heads(key):
    """o: same order for the two q heads of a kv head"""
    k = key.reshape(NQ, HD); out = []
    for g in range(NK): p = by(k[2 * g] + k[2 * g + 1]); out += [(2 * g) * HD + p, (2 * g + 1) * HD + p]
    return np.concatenate(out)
def orders(kind):
    """raw | rand | heat | norm | normheat (groups by weight size, inside by heat) | heatfree (one order per matrix also for the residual inputs: needs a gather of x)"""
    if kind == "raw": return {k: np.arange(dict(qkv=H, o=2048, gu=H, down=FF)[k.split(".")[1]]) for k in [f"{l}.{g}" for l in range(NL) for g in GR]} | {"head": np.arange(H)}
    P = {}; h = heat(); n = colnorm(); rng = np.random.default_rng(47); hr = sum(h[f"pl.{k}"] for k in RES) / len(RES) + 1e-3 * sum(h[f"lg.{k}"] for k in RES) / len(RES); nr = sum(n[k] for k in RES) / len(RES)
    pr = {"rand": rng.permutation(H), "heat": by(hr), "norm": by(nr), "normheat": two(nr, hr), "heatfree": by(hr)}[kind]
    for l in range(NL):
        for g in ("qkv", "gu"): P[f"{l}.{g}"] = by(h[f"pl.{l}.{g}"] + 1e-3 * h[f"lg.{l}.{g}"]) if kind == "heatfree" else pr
        k = h[f"pl.{l}.o"] + 1e-3 * h[f"lg.{l}.o"]; P[f"{l}.o"] = heads(rng.random(2048) if kind == "rand" else k)
        k = h[f"pl.{l}.down"] + 1e-3 * h[f"lg.{l}.down"]; nd = n[f"{l}.down"]; P[f"{l}.down"] = {"rand": rng.permutation(FF), "norm": by(nd), "normheat": two(nd, k)}.get(kind, by(k))
    P["head"] = pr; return P
