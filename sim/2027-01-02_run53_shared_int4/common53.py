"""Run 53 shared code: K tokens per weight read, steered (A5), dense INT4, and a hybrid (INT4 code with optional finer planes).
Word 0 of every text is stored in full precision, so it is a pass of its own; the next words go K at a time (positions 1..K, K+1..2K, ...).
Number formats as in Run 52 (board52.py): 9-bit x with one scale per token, group of 128 columns, step = S_row * s8."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(f"{HERE}/../2027-01-02_run52_board_quality"))
from board52 import *
import readcode as RC, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); W53 = f"{ROOT}/work/run53"; os.makedirs(W53, exist_ok=True)
so = f"{W53}/lad53.so"
if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(f"{HERE}/lad53.c"):
    subprocess.run(["gcc", "-O3", "-march=native", "-ffp-contract=off", "-fno-math-errno", "-fopenmp", "-shared", "-fPIC", "-o", so, f"{HERE}/lad53.c", "-lm"], check=True)
LIB = C.CDLL(so)
LAD = {"a5": ((0, 3, 6, 10), (1, 1, 1, 1)), "sh": ((0, 2, 6, 10), (1, 1, 1, 1)), "hy": ((0, 4, 8), (2, 1, 1))}    # steps in half-octave bins, 2-bit planes added at each step; sh = best for K = 4 in the screening

def starts(N, T, K):
    """first row of every pass for N windows of T rows"""
    one = np.concatenate([[0], np.arange(1, T, K)]); return np.concatenate([one + w * T for w in range(N)] + [[N * T]]).astype(np.int64)
def choose_k(x, st, B, lad="a5"):
    """x (R, d), passes st, B bits per weight -> x in 9 bits, 2-bit planes per pass and column"""
    x = np.ascontiguousarray(x, F); R, d = x.shape; P = len(st) - 1; bud = np.full(P, int(round(d * B / 2)), np.int64); xh = np.empty_like(x); pl = np.empty((P, d), np.int8)
    s, i = (np.array(v, np.int32) for v in (LAD[lad] if isinstance(lad, str) else lad)); LIB.choose(p_(x), C.c_long(R), C.c_long(d), p_(st), C.c_long(P), p_(bud), C.c_int(len(s)), p_(s), p_(i), p_(xh), p_(pl)); return xh, pl
def rows(pl, st): return np.repeat(pl, np.diff(st), 0)
def dec_hy(q4, r4, st, planes):
    """INT4 value t (-7..7) plus residual r (-8..7, unit step / 16); 2 planes = t, 3 = t and the middle of r's upper two bits, 4 = all"""
    sh = q4.shape; g = (q4.shape[0] // G, G, q4.shape[1]); t = q4.reshape(g).astype(F); r = r4.reshape(g)
    if planes == 3: t = t + (((r >> 2).astype(F)) * 4 + 2) / 16
    if planes == 4: t = t + (r.astype(F) + F(.5)) / 16
    return (t * (st / 7).astype(F)).reshape(sh).astype(F)
def dec_d(q, st, b):
    """fixed b-bit code without a zero: 2^b levels at the middles of equal intervals. The A5 code cut after b bits is the same grid"""
    m = F(2.0 ** (b - 1)); g = (q.shape[0] // G, G, q.shape[1]); return ((q.reshape(g).astype(F) + F(.5)) * (st / m).astype(F)).reshape(q.shape).astype(F)
