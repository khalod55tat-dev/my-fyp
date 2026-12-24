"""Run 37 (2026-12-24 PM): test vectors for rtl/bs_vu_norm.sv (VU RMSNorm, A3 §7.5) from the golden VU model.

Every expected value comes from model/golden/vu_a3.py rmsnorm (fp32 RNE + FTZ, lane-ordered vsum, ROM rsqrt + Newton).
Cases (one memory image each, jobs run back to back):
  syn_edge   zeros / -0, squares that underflow (FTZ), 1e17 values, one massive outlier, d = 16 / 128 / 1 024, eps 1e-5
  syn_rand1  random jobs: n_vec 1..8, nbeat in {1, 2, 3, 8, 16, 33, 64}, log-normal magnitudes, random signs, g ~ N(1, 0.4)
  syn_rand2  same generator, another seed
  real       Qwen3-0.6B Run-15 token vectors (layers 0 / 13 / 27, position 299): input norm (h_in, g_in -> x),
             post-attention norm (h1, g_post -> x2), q head norms (16 x 128, two jobs of 8) and k head norms (8 x 128).
             The golden output is first asserted equal to the stored Run-15 x / x2 / qn / kn files.
Files per case (plain $readmemh text): mem.hex (4 096 beats x 512 b, lane 0 in bits 31:0; y regions pre-filled with
0xDEADBEEF), jobs.hex (count, then 9 words per job: n_vec nbeat h_base h_stride g_base y_base y_stride inv_d eps),
chk_a.hex (count, then the beat address of every expected y beat), chk_d.hex (those beats).
usage (repo root): python3 sim/2026-12-24_run37_vu_rmsnorm/gen_vectors.py
"""
import json, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, "../.."))
sys.path.insert(0, os.path.join(R, "model/golden"))
import vu_a3 as vu
F32 = np.float32; NB = 4096; V15 = os.path.join(R, "sim/2026-12-10_run15_vu_formats/vectors")


class Case:
    def __init__(self, name):
        self.name = name; self.mem = np.zeros((NB, 16), np.uint32); self.free = 0; self.jobs = []; self.chk = {}

    def alloc(self, nbeats):
        a = self.free; self.free += nbeats; assert self.free <= NB, (self.name, self.free); return a

    def put(self, addr, v):                       # v: (n * 16,) fp32 -> consecutive beats
        w = np.asarray(v, F32).view(np.uint32).reshape(-1, 16); self.mem[addr:addr + len(w)] = w

    def job(self, h, g, eps=vu.EPS, h_gap=0, y_gap=0):
        """h (n_vec, d) fp32, g (d,) fp32. Vectors are placed h_stride = nbeat + h_gap beats apart."""
        h = np.asarray(h, F32); g = np.asarray(g, F32); nv, d = h.shape; nb = d // 16; assert d % 16 == 0 and 1 <= nv <= 8
        hs, ys = nb + h_gap, nb + y_gap
        hb = self.alloc(hs * nv); gb = self.alloc(nb); yb = self.alloc(ys * nv)
        for s in range(nv): self.put(hb + s * hs, h[s])
        self.put(gb, g); self.mem[yb:yb + ys * nv] = 0xDEADBEEF
        old = vu.EPS; vu.EPS = F32(eps)
        try: y = vu.rmsnorm(h, g)
        finally: vu.EPS = old
        inv_d = F32(1.0 / d)
        for s in range(nv):
            w = y[s].view(np.uint32).reshape(-1, 16)
            for b in range(nb): self.chk[yb + s * ys + b] = w[b]
        self.jobs.append([nv, nb, hb, hs, gb, yb, ys, int(inv_d.view(np.uint32)), int(F32(eps).view(np.uint32))])
        return y

    def write(self):
        D = os.path.join(H, "vectors", self.name); os.makedirs(D, exist_ok=True)
        beat = lambda w: "".join(f"{int(x):08x}" for x in w[::-1])
        with open(os.path.join(D, "mem.hex"), "w") as f:
            f.write(f"// {self.name}: vector memory, {NB} beats x 512 b, lane 0 = bits 31:0\n")
            f.write("\n".join(beat(w) for w in self.mem) + "\n")
        with open(os.path.join(D, "jobs.hex"), "w") as f:
            f.write(f"// {self.name}: count, then n_vec nbeat h_base h_stride g_base y_base y_stride inv_d eps per job\n")
            f.write(f"{len(self.jobs):08x}\n" + "\n".join(" ".join(f"{int(x):08x}" for x in j) for j in self.jobs) + "\n")
        ks = sorted(self.chk)
        with open(os.path.join(D, "chk_a.hex"), "w") as f:
            f.write(f"// {self.name}: count, then expected y beat addresses\n{len(ks):08x}\n" + "\n".join(f"{k:08x}" for k in ks) + "\n")
        with open(os.path.join(D, "chk_d.hex"), "w") as f:
            f.write(f"// {self.name}: expected y beats (golden vu_a3.rmsnorm)\n" + "\n".join(beat(self.chk[k]) for k in ks) + "\n")
        return dict(case=self.name, jobs=len(self.jobs), beats_used=self.free, y_beats=len(ks),
                    shapes=[f"{j[0]}x{16 * j[1]}" for j in self.jobs])


def rd32(path):
    v = [l.split("//")[0].strip() for l in open(path)]; v = [x for x in v if x]
    return np.array([int(x, 16) for x in v], np.uint32).view(F32)


def syn_edge():
    c = Case("syn_edge"); rng = np.random.default_rng(37)
    d = 128; hv = []
    hv.append(np.zeros(d, F32))                                              # ss = 0 -> a = eps
    z = np.zeros(d, F32); z[::2] = F32(-0.0); z[5] = F32(3.0); hv.append(z)  # -0 / +0 mixed, one value
    hv.append(F32(1e-25) * rng.standard_normal(d).astype(F32))               # squares flush to zero
    hv.append(F32(1e17) * rng.standard_normal(d).astype(F32))                # large but finite sum
    o = F32(1e-3) * rng.standard_normal(d).astype(F32); o[77] = F32(-3.1e4); hv.append(o)   # massive activation
    hv.append(np.ones(d, F32))                                               # ss = 128 -> a = 1 + eps
    hv.append(np.full(d, F32(2.0 ** -60)))                                   # squares 2^-120 (normal), sum 2^-113
    hv.append(-np.abs(rng.standard_normal(d)).astype(F32) * F32(7.5))
    g = rng.normal(1.0, 0.5, d).astype(F32); g[3] = F32(-0.0); g[9] = F32(0.0)
    c.job(np.stack(hv), g)
    o = rng.standard_normal(1024).astype(F32); o[[11, 500]] = F32(9000.0), F32(-2500.0)
    c.job(o[None], rng.normal(1.0, 0.2, 1024).astype(F32))                   # one d = 1 024 vector with outliers
    c.job(rng.standard_normal((3, 16)).astype(F32), rng.standard_normal(16).astype(F32))   # d = 16 (inv_d 1/16)
    c.job(rng.standard_normal((2, 128)).astype(F32) * F32(1e-3), np.ones(128, F32), eps=1e-5)   # eps matters
    c.job(rng.standard_normal((5, 128)).astype(F32), rng.standard_normal(128).astype(F32), h_gap=3, y_gap=1)  # strides
    return c


def syn_rand(name, seed, budget=3900):
    c = Case(name); rng = np.random.default_rng(seed)
    while True:
        nv = int(rng.integers(1, 9)); nb = int(rng.choice([1, 2, 3, 8, 16, 33, 64])); hg, yg = (int(x) for x in rng.integers(0, 3, 2))
        need = (nb + hg) * nv + nb + (nb + yg) * nv
        if c.free + need > budget: break
        mag = np.exp(rng.normal(0, 1.5, (nv, 1)) + rng.normal(0, 1.0, (nv, 16 * nb)))
        h = (mag * rng.choice([-1, 1], (nv, 16 * nb))).astype(F32)
        h *= F32(10.0) ** rng.integers(-4, 5, (nv, 1)).astype(F32)
        c.job(h.astype(F32), rng.normal(1.0, 0.4, 16 * nb).astype(F32), h_gap=hg, y_gap=yg)
    return c


def real():
    c = Case("real"); rep = {}
    for L in (0, 13, 27):
        D = os.path.join(V15, f"token_L{L}_p299")
        h_in, g_in, x = rd32(f"{D}/h_in.hex"), rd32(f"{D}/g_in.hex"), rd32(f"{D}/x.hex")
        h1, g_post, x2 = rd32(f"{D}/h1.hex"), rd32(f"{D}/g_post.hex"), rd32(f"{D}/x2.hex")
        qkv, g_qn, g_kn, qn, kn = (rd32(f"{D}/{n}.hex") for n in ("qkv", "g_qn", "g_kn", "qn", "kn"))
        q = qkv[:2048].reshape(16, 128); k = qkv[2048:3072].reshape(8, 128)
        y = c.job(h_in[None], g_in); assert np.array_equal(y[0].view(np.uint32), x.view(np.uint32)), L
        y = c.job(h1[None], g_post); assert np.array_equal(y[0].view(np.uint32), x2.view(np.uint32)), L
        ya = c.job(q[:8], g_qn); yb = c.job(q[8:], g_qn)
        assert np.array_equal(np.concatenate([ya, yb]).reshape(-1).view(np.uint32), qn.view(np.uint32)), L
        y = c.job(k, g_kn); assert np.array_equal(y.reshape(-1).view(np.uint32), kn.view(np.uint32)), L
        rep[f"L{L}"] = "golden rmsnorm = Run-15 x, x2, qn, kn (bit for bit)"
    return c, rep


if __name__ == "__main__":
    out = []
    for c in (syn_edge(), syn_rand("syn_rand1", 3701), syn_rand("syn_rand2", 3702)): out.append(c.write())
    c, rep = real(); s = c.write(); s["check"] = rep; out.append(s)
    json.dump(out, open(os.path.join(H, "vectors_summary.json"), "w"), indent=1)
    for s in out: print(s["case"], s["jobs"], "jobs,", s["y_beats"], "y beats,", s["beats_used"], "beats used")
