"""Run 23 (Astra port): golden test vectors for the corner cases the Astra review found (A3 §6.2, §6.3, §6.6).
Cases (Run-20 layout: desc.hex, x.hex, ddr.hex, tiers.hex, plan.hex, y.hex, reads.hex; see sim/2026-12-12_run20_rtl_replay):
  maxplan_d4096 : (work/run23/vectors, git-ignored; _t1 = 1-tile copy for CI) M1, d_in 4096, 2 tiles, x = (nonzero, 0, nonzero, 0, ...), N_hi = N_any = 2048, theta 0 -> every group
                  has 1 SC + 64 single-column N0 runs + 64 N1 runs = 129 entries; 32 groups -> 4 128 Plan RAM entries
                  (the analytic worst case; > 4 096 = the Run-20 Plan RAM depth).
  empty_m0      : M0, d_in 256, 1 tile, N_any = 0 -> every column skipped, no plan entry; y = 0 for every row.
  empty_m1_2t   : M1, d_in 512, 2 tiles, N_hi = N_any = 0 -> empty plan with 2 tiles (zero rows for both tiles).
Every case asserts run_matrix (beat-level golden replay) == reference_int (int64 GEMV); the empty cases are checked
against reference_int only (no entry -> no read). usage (repo root): python3 sim/2026-12-14_run23_astra_port/gen_vectors.py"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
# writers copied from the Run-20 generator (its module runs its sets on import)
def wr(path, vals, bits, cmt):
    nd = (bits + 3) // 4; m = (1 << bits) - 1
    with open(path, "w") as f:
        f.write(f"// {cmt}\n"); f.write("".join(f"{int(v) & m:0{nd}x}\n" for v in vals))
def wr_ddr(path, img, cmt):
    w = img.reshape(-1, 16)
    with open(path, "w") as f:
        f.write(f"// {cmt}\n"); f.write("".join(bytes(r[::-1]).hex() + "\n" for r in w))
def reads_list(ent, lay):
    us = A.units(ent); out = []
    for tau in range(lay["n_tiles"]):
        for ui, u in enumerate(us):
            rl = [(e[0], a, nb) for e in u for (a, nb) in A.agu16(e, tau, lay)]
            for k, (reg, a, nb) in enumerate(rl):
                out.append((tau << 80) | (ui << 64) | (reg << 56) | ((nb - 1) << 48) | (int(k == len(rl) - 1) << 40) | a)
    return out

def case(name, d_out, d_in, mode, x, Nh, Na, theta=0, seed=23, outdir=None):
    rng = np.random.default_rng(seed)
    w = rng.standard_normal((d_out, d_in)) * 0.02
    s8, Sf, shw = A.hw_scales(w); t, r = A.quantise(w, shw)
    img, lay = A.pack_image(t, r, s8, mode)
    fe = A.front_end(x, Nh, Na, mode); tiers = fe["tiers"]; ent = A.plan(tiers, mode, theta)
    yr = A.reference_int(t, r, s8, x, tiers)
    if ent:
        y, info = A.run_matrix(img, lay, mode, tiers, x, S=4, promo_en=0, theta=theta)
        assert (y == yr).all() and info["entries"] == ent
    else:
        assert (yr == 0).all()
    desc = A.descriptor(mode, d_in, lay["n_tiles"], lay, Nh, Na, theta, 0)
    d = f"{outdir or HERE + '/vectors'}/{name}"; os.makedirs(d, exist_ok=True)
    wr(f"{d}/desc.hex", desc, 32, f"descriptor w0..w7 (Run 23 {name})")
    wr(f"{d}/x.hex", x, 8, "x (int8)")
    wr_ddr(f"{d}/ddr.hex", img, f"DRAM image; N0_base {lay['N0_base']:#x} N1_base {lay['N1_base']:#x} SC_base {lay['SC_base']:#x}")
    wr(f"{d}/tiers.hex", tiers, 4, "tier map (2 hi, 1 lo, 0 skip)")
    wr(f"{d}/plan.hex", [A.plan_word(e) for e in ent], 32, "Plan RAM entries (A3 §6.2)")
    wr(f"{d}/y.hex", yr, 48, "expected y_int per row")
    rl = reads_list(ent, lay)
    wr(f"{d}/reads.hex", rl, 96, "golden reads: [95:80] tile [79:64] unit [57:56] region [55:48] ARLEN [40] unit_end [39:0] addr")
    nb = [((v >> 48) & 0xFF) + 1 for v in rl]
    st = dict(entries=len(ent), units=len(A.units(ent)), n_tiles=lay["n_tiles"], d_in=d_in, mode=mode, N_hi=Nh, N_any=Na,
              reads=len(rl), beats=int(sum(nb)), bytes=16 * int(sum(nb)), image_bytes=int(len(img)))
    print(name, st, flush=True); return st

rng = np.random.default_rng(1223)
out = {}
d = 4096; x = np.zeros(d, np.int64); v = rng.integers(1, 128, d // 2) * rng.choice([-1, 1], d // 2); x[0::2] = v
W = os.environ.get("RUN23_WORK", f"{ROOT}/work/run23/vectors")   # 8-17 MB DRAM images: git-ignored, rebuilt in ~4 s (also by CI)
out["maxplan_d4096"] = case("maxplan_d4096", 2048, d, A.M1, x, d // 2, d // 2, outdir=W)
out["maxplan_d4096_t1"] = case("maxplan_d4096_t1", 1024, d, A.M1, x, d // 2, d // 2, outdir=W)   # 1 tile, for CI
assert out["maxplan_d4096"]["entries"] == out["maxplan_d4096_t1"]["entries"] == 4128
if os.environ.get("RUN23_ONLY_MAX"): sys.exit(0)
x = np.clip(np.round(rng.laplace(0, 30, 256)), -127, 127).astype(np.int64)
out["empty_m0"] = case("empty_m0", 1024, 256, A.M0, x, 0, 0)
x = np.clip(np.round(rng.laplace(0, 30, 512)), -127, 127).astype(np.int64)
out["empty_m1_2t"] = case("empty_m1_2t", 2048, 512, A.M1, x, 0, 0)
json.dump(out, open(f"{HERE}/vectors_summary.json", "w"), indent=1)
