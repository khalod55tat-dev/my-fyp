"""Test cases for the R2 and R3 cores, written as <out>/<name>.test files.

usage: python3 cases.py <BitSieve_KV260_R2 folder> <out folder>
Uses the R2 archive's own packer and integer reference (host/images.py) and its stored vectors, so
R3 is judged by the same numbers as the board. Weights stay outside this repository.
"""
import sys, struct, zlib
from pathlib import Path
import numpy as np

R2, OUT = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(R2 / "host"))
from images import pack, result, oracle, image  # noqa: E402

BASE = 0x400000
ORDER = np.array([0,1,2,3,15,7,4,5,16,10,11,6,21,13,17,8,22,14,19,9,23,18,20,12])  # bs37_balance.py
OUT.mkdir(parents=True, exist_ok=True)


def write(name, d, r, q, fmt, blob, x, dep, y, k_active):
    """x, dep: (active lanes, d); y: (active lanes, rows)."""
    phys = 4 if k_active == 3 else k_active
    if k_active == 3:
        x = np.vstack([x, np.zeros((1, d), int)]); dep = np.vstack([dep, np.zeros((1, d), int)])
    cmd = struct.pack("<7I", 0x31465342, 1, 1, BASE, len(blob), r << 16 | d,
                      q << 16 | ((1 << k_active) - 1) << 8 | fmt)
    cmd += struct.pack("<I", zlib.crc32(cmd))
    xx, yy = pack(np.asarray(x).T.reshape(-1), 9), result(np.asarray(y))
    assert len(xx) == d * phys * 9 // 8 and len(yy) == r * phys * 37 // 8, (len(xx), len(yy))
    # read bytes the board counters must show: scales of active groups + needed planes (union of lanes)
    union = np.asarray(dep).max(0).reshape(-1, 128)
    tiles = r // 1024
    bytes_ = int(tiles * (256 * union.sum() + 1024 * (union.max(1) > 0).sum())) + len(xx)
    meta = (np.asarray(dep, "i8") << 9 | (np.asarray(x, "i8") & 511)).T.astype("<u2")
    with (OUT / (name + ".test")).open("wb") as f:
        f.write(cmd + struct.pack("<IIII", len(xx), len(yy), len(blob), bytes_))
        for b in (xx, yy, meta.tobytes(), blob):
            f.write(b)


def unpack_matrix(fmt):
    raw = (R2 / "vectors" / ("plain.bin" if fmt else "plainD.bin")).read_bytes()
    p = 4 if fmt else 2
    b = np.frombuffer(raw, np.uint8)
    sc = b[-24576:].reshape(24, 1024).T
    w = np.zeros((3072, 1024), np.uint8)
    for i, v in enumerate(b[:-24576].reshape(p, 3072, 256)):
        ix = np.arange(3072) ^ ([0, 128, 64, 0][i] if fmt else 0)
        w = (w << 2) | ((v[ix, :, None] >> np.arange(0, 8, 2, dtype=np.uint8)) & 3).reshape(3072, 1024)
    w = w.T.astype(np.int16) - (0 if fmt else 8)
    assert image(w, sc, fmt) == raw
    return w, sc, raw


mats = {f: unpack_matrix(f) for f in (0, 2)}
names = {"board": [], "k1": [], "k2": [], "k4": [], "edge": []}

# 1) the nine board jobs (x1..x3) and x0, in both layouts
for tag, src, q, fmt in (("plainD4", "escape4", 4, 0), ("plain27", "pool27", 27, 2), ("plain33", "pool33", 33, 2)):
    w, sc, raw = mats[fmt]
    z = np.load(R2 / "vectors" / (src + "_K4.npz"))
    for lay, order in (("base", np.arange(24)), ("map", ORDER)):
        idx = (order[:, None] * 128 + np.arange(128)).ravel()
        blob = raw if lay == "base" else image(w[:, idx], sc[:, order], fmt)
        for i in range(4):
            x = z["x"][i:i + 1][:, idx]
            dep, y = oracle(w[:, idx], sc[:, order], x, q)
            assert np.array_equal(y[0], z["y"][i]) and np.array_equal(dep[0], z["depth"][i][idx])
            n = f"{tag}_x{i}_{lay}"
            write(n, 3072, 1024, q, fmt, blob, x, dep, y, 1)
            names["board" if (lay == "base") == (fmt == 0) and i else "k1"].append(n)
    # 2) the archive's several-token vectors
    for k in (2, 3, 4):
        z2 = np.load(R2 / "vectors" / (src + f"_K{k}.npz"))
        n = f"{tag}_K{k}"
        write(n, 3072, 1024, q, fmt, raw, z2["x"], z2["depth"], z2["y"], k)
        names["k2" if k == 2 else "k4"].append(n)

# 2b) real QKV (1,024 in, 2,048 out) and O (2,048 in, 1,024 out) matrices of the archive, unpacked as in R3P's sim/matrices.py
names["shapes"] = []
for mat in ("qkv", "o"):
    z = np.load(R2 / "tests/sources" / (mat + ".npz")); xv, mem = z["x"].astype("i8"), z["mem"]; d = len(xv); r = 2097152 // d
    pt = ((mem[:d * r].reshape(2, -1, d, 2, 256, 1) >> np.arange(0, 8, 2)) & 3).reshape(2, -1, d, 2, 1024)
    hi, lo = (4 * pt[:, :, :, 0] + pt[:, :, :, 1]).transpose(0, 1, 3, 2).reshape(2, r, d)
    m = np.where(hi & 8, -(hi & 7), hi).astype(int); u = (128 + m * 16 + ((lo ^ 8) - 8)).astype("u1")
    sc = mem[d * r:].reshape(-1, d // 128, 1024).transpose(0, 2, 1).reshape(r, -1)
    for q in (4, 27, 33):
        w = m if q == 4 else u; dep, y = oracle(w, sc, xv[None], q); n = f"{mat}_{q}"
        write(n, d, r, q, 0 if q == 4 else 2, image(w, sc, 0 if q == 4 else 2), xv[None], dep, y, 1); names["shapes"].append(n)
        print(n, "non-zero x", int((xv != 0).sum()), "of", d, "planes", int(dep.sum()), "budget", q * d // 20 if q > 4 else "-", "bits/weight %.2f" % (2 * dep.sum() / d))

# 3) edge cases: all shapes, budgets that do bind, ties, extreme sums, empty groups
rng = np.random.default_rng(37)
for t in range(24):
    d, r = ((3072, 1024), (2048, 1024), (1024, 2048))[t % 3]
    fmt, q = ((0, 4), (2, 27), (2, 33))[(t // 3) % 3]
    k = (1, 1, 2, 4, 3)[t % 5]
    code = rng.integers(-7, 8, (r, d)) if fmt == 0 else rng.integers(0, 256, (r, d))
    sc = rng.integers(1, 256, (r, d // 128))
    kind = t % 6
    if kind == 0: x = rng.integers(-255, 256, (k, d))                       # dense: the budget binds
    elif kind == 1: x = rng.choice([-16, 16, 17, -31, 0, 1], (k, d))        # many ties
    elif kind == 2: x = rng.integers(-255, 256, (k, d)) * (rng.random((k, d)) < 0.02)
    elif kind == 3: x = np.rint(rng.laplace(0, 20, (k, d))).clip(-255, 255).astype(int)
    elif kind == 4: x = rng.integers(-3, 4, (k, d))
    else:                                                                  # whole groups empty
        x = np.rint(rng.laplace(0, 12, (k, d))).clip(-255, 255).astype(int)
        x[:, (np.arange(d) // 128) % 3 != 1] = 0
    x = x.astype("i8")
    dep, y = oracle(code, sc, x, q)
    n = f"edge{t:02d}_K{k}"
    write(n, d, r, q, fmt, image(code, sc, fmt), x, dep, y, k)
    names["edge"].append(n)
# largest sums (|y| = 44 583 220 800 needs 37 bits), and an all-zero input
for s in (1, -1):
    code = np.full((1024, 3072), 255); sc = np.full((1024, 24), 255); x = np.full((1, 3072), 255 * s)
    dep, y = oracle(code, sc, x, 33)
    assert abs(int(y[0, 0])) > 2 ** 35
    n = f"max{'p' if s > 0 else 'n'}_K1"; write(n, 3072, 1024, 33, 2, image(code, sc, 2), x, dep, y, 1); names["edge"].append(n)
# budgets that end anywhere on the ladder: scan the density until every cut level 1..15 has been used
seen = {}
for t in range(400):
    q = (27, 33)[t % 2]; k = (1, 2, 4)[t % 3]; p = rng.uniform(0.2, 1.0); top = int(rng.choice([4, 16, 64, 255]))
    x = (rng.integers(-top, top + 1, (k, 3072)) * (rng.random((k, 3072)) < p)).astype("i8")
    a = np.abs(x[0]); e = np.floor(np.log2(np.maximum(a, 1))).astype(int)
    b = np.where(a == 0, -99, 2 * e + np.where(e == 0, 1, (a >> np.maximum(e - 1, 0)) & 1))
    sc_ = np.sort(np.concatenate([b - g for g in (0, 3, 6, 10)]))[::-1]; n = 3072 * q // 20
    if sc_[n - 1] < 0 or sc_[n - 1] != sc_[n]:
        continue                                                            # no cut, or no tie at the cut
    key = (k, int(sc_[n]))
    if key in seen:
        continue
    code = rng.integers(0, 256, (1024, 3072)); sc = rng.integers(1, 256, (1024, 24))
    dep, y = oracle(code, sc, x, q); n_ = f"cut{key[1]:02d}_K{k}"; seen[key] = n_
    write(n_, 3072, 1024, q, 2, image(code, sc, 2), x, dep, y, k); names["edge"].append(n_)
print("cut levels tested:", {k: sorted(c for kk, c in seen if kk == k) for k in (1, 2, 4)})
x = np.zeros((1, 2048), int); code = rng.integers(-7, 8, (1024, 2048)); sc = rng.integers(1, 256, (1024, 16))
dep, y = oracle(code, sc, x, 4); write("empty_K1", 2048, 1024, 4, 0, image(code, sc, 0), x, dep, y, 1); names["edge"].append("empty_K1")
for k, v in names.items():
    (OUT / f"{k}.list").write_text("\n".join(v) + "\n")
print({k: len(v) for k, v in names.items()})
