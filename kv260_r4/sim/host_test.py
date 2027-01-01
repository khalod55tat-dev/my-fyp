"""Self-test of host/r4_bench.py without the board kit: stand-ins for its modules, synthetic D4 / A5 images from fmt.py, a fake engine. Checks the script and the C path, no times.
usage: python3 host_test.py"""
import os, runpy, struct, sys, tempfile, types, zlib
from pathlib import Path
import numpy as np
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H)); import fmt as M
bits = lambda v, n: np.packbits(((np.asarray(v, np.int64).reshape(-1)[:, None] >> np.arange(n)) & 1).astype(np.uint8), bitorder="little").tobytes()
result = lambda y: bits(np.asarray(y)[0].reshape(-1, 4, 16).transpose(0, 2, 1), 37)
sel = lambda x, q: np.stack([M.select(v, q) for v in x])
def descriptor(job, epoch, base, n, d, r, f, mask, q): c = struct.pack("<7I", 0x31465342, job, epoch, base, n, r << 16 | d, q << 16 | mask << 8 | f); return c + struct.pack("<I", zlib.crc32(c))
rng = np.random.default_rng(1); plans = []
for nm, lay, q in (("plainD4", "base", 4), ("plain27", "map", 27), ("plain33", "map", 33)):
    code = rng.integers(-7, 8, (1024, 3072)) if q == 4 else rng.integers(0, 256, (1024, 3072)); sc = rng.integers(1, 256, (1024, 24)); im = M.image(code, sc, 0 if q == 4 else 2); p = []
    for i in range(4): x = (rng.integers(-255, 256, 3072) * (rng.random(3072) < .1 * (i + 1))); y = M.oracle(code, sc, x[None], q)[1]; p.append((f"{nm}_x{i}_{lay}", 0, 0, q, 0 if q == 4 else 2, im, bits(x, 9), result(y), 0))
    plans.append(p)
mod = lambda n, **k: sys.modules.__setitem__(n, types.SimpleNamespace(**k))
mod("bs37_balance", prepare=lambda: (plans, None)); mod("smoke", CSR=0xA0000000, SIZE=4 << 20, X=0x3F0000, Y=0x3F8000, descriptor=descriptor); mod("images", image=M.image, oracle=M.oracle, pack=bits, result=result, select=sel)
t = tempfile.mkdtemp()
for mat, d in (("qkv", 1024), ("o", 2048)):                       # the archive's layout of its two other matrices: high and low nibbles by column, then the scales
    r = 2097152 // d; mem = np.concatenate([(rng.integers(0, 256, 2 * d * r // 2, dtype=np.uint8)), rng.integers(1, 256, r * d // 128, dtype=np.uint8)]); hi = mem[:d * r // 2]
    pt = ((hi.reshape(-1, d, 2, 256, 1) >> np.arange(0, 8, 2)) & 3); bad = (pt[:, :, 0] == 2) & (pt[:, :, 1] == 0); k = bad.any(-1); hi.reshape(-1, d, 2, 256)[:, :, 1][k] |= 0x55      # code -0 does not exist
    np.savez(f"{t}/{mat}.npz", x=rng.integers(-255, 256, d), mem=mem)
os.chdir(t); sys.argv = ["r4_bench.py", "--selftest", "--shapes", t]; runpy.run_path(str(H / "../host/r4_bench.py"), run_name="__main__")
