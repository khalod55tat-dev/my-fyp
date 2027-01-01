"""Image format, selection and exact integer result of the R2 / R3 / R4 cores, written from the RTL so that no weight archive is needed.
Checked two ways: the RTL reproduces every depth and every y, and the synthetic cases below reproduce the cycle and byte counts in Khalid's R4T checks/panel_r4_1.csv."""
import numpy as np
GAP = (0, 3, 6, 10)
def image(code, sc, fmt):
    """code (r, d): D4 (fmt 0) signed -7..7, A5 (fmt 2) 0..255; sc (r, d/128) 1..255"""
    r, d = code.shape; P = 4 if fmt else 2; u = (np.asarray(code) + (0 if fmt else 8)).astype(np.uint8); T = r // 1024; out = []
    def plane(p, t):
        c = (u[t * 1024:(t + 1) * 1024].T >> (2 * (P - 1 - p))) & 3; c = c[np.arange(d) ^ ((0, 128, 64, 0)[p] if fmt else 0)].reshape(d, 256, 4)
        return (c[..., 0] | c[..., 1] << 2 | c[..., 2] << 4 | c[..., 3] << 6).astype(np.uint8).tobytes()
    for a in range(0, P, 2):
        for t in range(T): out += [plane(a, t), plane(a + 1, t)]
    for t in range(T): out.append(np.asarray(sc)[t * 1024:(t + 1) * 1024].T.astype(np.uint8).tobytes())
    return b"".join(out)
def select(x, q):
    """planes (0..4) per column of one x (d,), as bs_select: q 4 = two planes for every non-zero x, 27 / 33 = ladder within q/10 bits per weight"""
    x = np.asarray(x, np.int64); a = np.abs(x); d = len(x)
    if q == 4: return (a > 0) * 2
    e = np.zeros(d, np.int64)
    for k in range(1, 9): e = np.where(a >> k > 0, k, e)
    b = np.where(a == 0, -99, 2 * e + np.where(e == 0, 1, (a >> np.maximum(e - 1, 0)) & 1)); left = d * q // 20; cut = 15
    while cut >= 0:
        n = sum(int((b == cut + g).sum()) for g in GAP)
        if n > left: break
        left -= n; cut -= 1
    dep = sum((b - g > cut).astype(np.int64) for g in GAP); tie = sum(((b - g == cut) & (b - g >= 0)).astype(np.int64) for g in GAP)
    return dep + ((np.cumsum(tie) <= left) & (tie > 0))
def oracle(code, sc, x, q):
    """depths (K, d) and y (K, r) int64"""
    code, sc = np.asarray(code, np.int64), np.asarray(sc, np.int64); r, d = code.shape; D, Y = [], []
    for v in np.asarray(x, np.int64):
        dep = select(v, q)
        if q == 4: t = code * 16 * (dep > 0)
        else: st = 1 << (8 - 2 * dep); t = np.where(dep > 0, 2 * (code & (256 - st)) + st - 256, 0)
        D.append(dep); Y.append(((t * v).reshape(r, d // 128, 128).sum(2) * sc).sum(1))
    return np.stack(D), np.stack(Y)
def read_bytes(dep, r, fmt, ctl=0, K=1, cached=0):
    """AXI read bytes of one job. ctl 0 steered, 1 every plane of the used columns, 2 everything; cached = scale groups already held (reg 0x94)"""
    dep = np.asarray(dep).reshape(-1, np.shape(dep)[-1]).max(0); P = 4 if fmt else 2; u = np.full_like(dep, P) if ctl == 2 else np.where(dep > 0, P, 0) if ctl == 1 else dep; u = u.reshape(-1, 128)
    return int(r // 1024 * (256 * u.sum() + 1024 * (u.max(1) > 0).sum()) + dep.size * K * 9 // 8 - 1024 * cached)
