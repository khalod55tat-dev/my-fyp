"""Test cases without the R2 archive. usage: python3 cases.py <out dir> [real]
edge*, max*: the same random stream as kv260_r3/sim/cases.py part 3, so bytes and cycles can be compared with checks/panel_r4_1.csv
real: Qwen3-0.6B matrices quantised here (not Khalid's weight files): layer 27 down, layer 13 qkv rows 0-2047 and o; x = real activations. Needs models/ and work/arch1/acts.npz"""
import sys, struct, zlib, os
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent)); from fmt import *
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); BASE = 0x400000; names = {"edge": [], "real": []}
def write(grp, name, q, code, sc, x):
    x = np.asarray(x, np.int64); r, d = code.shape; assert len(x) == 1, 'one token only'; fmt = 0 if q == 4 else 2; dep, y = oracle(code, sc, x, q); blob = image(code, sc, fmt);
    cmd = struct.pack("<7I", 0x31465342, 1, 1, BASE, len(blob), r << 16 | d, q << 16 | 1 << 8 | fmt); cmd += struct.pack("<I", zlib.crc32(cmd)); bits = lambda v, n: np.packbits(((v[:, None] >> np.arange(n)) & 1).astype(np.uint8), bitorder="little").tobytes()
    o = y[0].reshape(-1, 4, 16).transpose(0, 2, 1).reshape(-1)
    xx, yy = bits(x.T.reshape(-1), 9), bits(o, 37); meta = (dep << 9 | (x & 511)).T.astype("<u2"); (OUT / f"{name}.test").write_bytes(cmd + struct.pack("<IIII", len(xx), len(yy), len(blob), read_bytes(dep, r, fmt)) + xx + yy + meta.tobytes() + blob); names[grp].append(name); return dep
rng = np.random.default_rng(37)
for t in range(24):
    d, r = ((3072, 1024), (2048, 1024), (1024, 2048))[t % 3]; fmt, q = ((0, 4), (2, 27), (2, 33))[(t // 3) % 3]; k = (1, 1, 2, 4, 3)[t % 5]
    code = rng.integers(-7, 8, (r, d)) if fmt == 0 else rng.integers(0, 256, (r, d)); sc = rng.integers(1, 256, (r, d // 128)); kind = t % 6
    if kind == 0: x = rng.integers(-255, 256, (k, d))
    elif kind == 1: x = rng.choice([-16, 16, 17, -31, 0, 1], (k, d))
    elif kind == 2: x = rng.integers(-255, 256, (k, d)) * (rng.random((k, d)) < 0.02)
    elif kind == 3: x = np.rint(rng.laplace(0, 20, (k, d))).clip(-255, 255).astype(int)
    elif kind == 4: x = rng.integers(-3, 4, (k, d))
    else: x = np.rint(rng.laplace(0, 12, (k, d))).clip(-255, 255).astype(int); x[:, (np.arange(d) // 128) % 3 != 1] = 0
    if k == 1: write("edge", f"edge{t:02d}_K1", q, code, sc, x)
for s in (1, -1): write("edge", f"max{'p' if s > 0 else 'n'}_K1", 33, np.full((1024, 3072), 255), np.full((1024, 24), 255), np.full((1, 3072), 255 * s))
write("edge", "empty_K1", 4, rng.integers(-7, 8, (1024, 2048)), rng.integers(1, 256, (1024, 16)), np.zeros((1, 2048), int))
if "real" in sys.argv:
    R = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "sim/2026-12-29_arch1_energy_basis")]; import ebasis as E; E.Q.load(str(R / "models/qwen3-0.6b")); A = np.load(R / "work/arch1/acts.npz")
    for nm, key, rows in (("down", "27.down", 1024), ("qkv", "13.qkv", 2048), ("o", "13.o", 1024)):
        w = E.Q.W[key].T[:rows].astype(np.float64); r, d = w.shape; m = np.abs(w.reshape(r, -1, 128)).max(2); S = m.max(1, keepdims=True) / 255; sc = np.clip(np.ceil(m / S), 1, 255).astype(int); st = (S * sc)[:, :, None]; g = w.reshape(r, -1, 128)
        d4 = np.clip(np.round(g / (st / 7)), -7, 7).astype(int).reshape(r, d); a5 = (np.clip(np.floor(g / (st / 128)), -128, 127) + 128).astype(int).reshape(r, d)
        for i, tk in enumerate((0, 8, 16)):                                       # wiki, code, notes
            x = np.round(A[key][tk:tk + 1].astype(float) * 255 / 511).astype(int)
            for q in (4, 27, 33): dep = write("real", f"{nm}{i}_{q}", q, d4 if q == 4 else a5, sc, x); print(f"{nm}{i}_{q}: non-zero x {int((x != 0).sum())} of {d}, {2 * dep.sum() / d:.2f} bits per weight")
for g, v in names.items(): (OUT / f"{g}.list").write_text("\n".join(v) + "\n")
print({g: len(v) for g, v in names.items()})
