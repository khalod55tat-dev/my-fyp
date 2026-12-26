"""Run 41: test vectors for the tile height h in the RTL (h = 1024 >> hs, hs = w6[27:26]), from the golden model
(model/golden/bitsieve_a3.py, Run-41 section: pack_image_h, agu16_h, run_matrix_h).
Every case is one directory in the Run-20 layout (desc.hex, x.hex, ddr.hex, tiers.hex, plan.hex, y.hex, reads.hex);
desc.hex w6 carries hs. Every case asserts run_matrix_h (beat-level replay) == reference_int (int64 GEMV); at hs = 0 also
pack_image_h == pack_image and run_matrix_h == run_matrix (the Run-8 path).
Sets:
  syn  : synthetic weights / activations, d_out 1 024 (n_tiles = 1, 2, 4, 8), M0 / M1 / M3, every hs; plus an M1 case per hs
         with the regions moved off alignment (4 KB splits mid-chunk) -> vectors/syn/<case>   (synthetic)
  real : real Qwen3-0.6B weights x real activations (Run-19 real_mini, prompt 'en', last position): L13 o N3.0 at every hs,
         L0 qkv N3.0 at hs 3 (32 tiles of 128 rows), L27 down S2.5 at hs 2, L13 gu N3.5 at hs 1 -> work/run41/real/<case>
usage (repo root): python3 sim/2026-12-26_run41_tile_height/gen_vectors.py [syn] [real]"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
sys.path.insert(0, f"{ROOT}/sim/2026-12-12_run20_rtl_replay")
R19 = f"{ROOT}/sim/2026-12-12_run19_rtl_frontend/vectors/real_mini"

def rd(path): return [int(l.split("//")[0], 16) for l in open(path) if l.split("//")[0].strip()]
def wr(path, vals, bits, cmt):
    nd = (bits + 3) // 4; m = (1 << bits) - 1
    with open(path, "w") as f: f.write(f"// {cmt}\n"); f.write("".join(f"{int(v) & m:0{nd}x}\n" for v in vals))
def wr_ddr(path, img, cmt):
    with open(path, "w") as f: f.write(f"// {cmt}\n"); f.write("".join(bytes(r[::-1]).hex() + "\n" for r in img.reshape(-1, 16)))

def reads_list(ent, lay):
    us = A.units(ent); out = []
    for tau in range(lay["n_tiles"]):
        for ui, u in enumerate(us):
            rl = [(e[0], a, nb) for e in u for (a, nb) in A.agu16_h(e, tau, lay)]
            for k, (reg, a, nb) in enumerate(rl):
                out.append((tau << 80) | (ui << 64) | (reg << 56) | ((nb - 1) << 48) | (int(k == len(rl) - 1) << 40) | a)
    return out

def shifted(lay, img, mode, sh=(0x130, 0x2a0, 0x350)):
    h = A.tile_h(lay["hs"]); nt, d_in, ng = lay["n_tiles"], lay["d_in"], lay["n_groups"]
    ln = nt * d_in * h // 2; ls = nt * ng * h
    n0 = sh[0]; n1 = A._align(n0 + ln) + sh[1] if mode == A.M1 else 0
    sc = A._align((n1 + ln) if mode == A.M1 else (n0 + ln)) + sh[2]
    new = np.zeros(A._align(sc + ls), np.uint8)
    new[n0:n0 + ln] = img[lay["N0_base"]:lay["N0_base"] + ln]
    if mode == A.M1: new[n1:n1 + ln] = img[lay["N1_base"]:lay["N1_base"] + ln]
    new[sc:sc + ls] = img[lay["SC_base"]:lay["SC_base"] + ls]
    return dict(lay, N0_base=n0, N1_base=n1, SC_base=sc), new

def make(d, t, r, s8, x, mode, Nh, Na, hs, note, shift=False):
    img, lay = A.pack_image_h(t, r, s8, mode, hs)
    if hs == 0:
        img0, lay0 = A.pack_image(t, r, s8, mode); assert (img0 == img).all()
    if shift: lay, img = shifted(lay, img, mode)
    fe = A.front_end(x, Nh, Na, mode); tiers = fe["tiers"]; ent = A.plan(tiers, mode, 0)
    yref = A.reference_int(t, r, s8, x, tiers)
    y, info = A.run_matrix_h(img, lay, mode, tiers, x)
    assert (y == yref).all(), "run_matrix_h != reference_int"
    if hs == 0:
        y0, _ = A.run_matrix(img, dict(lay, hs=0), mode, tiers, x); assert (y0 == yref).all()
    d_in = len(x)
    desc = A.descriptor_h(mode, d_in, lay["n_tiles"], lay, Nh, Na, hs)
    os.makedirs(d, exist_ok=True)
    wr(f"{d}/desc.hex", desc, 32, f"descriptor w0..w7, hs = w6[27:26] = {hs} ({note})")
    wr(f"{d}/x.hex", x, 8, "x (int8)")
    wr_ddr(f"{d}/ddr.hex", img, f"DRAM image h = {A.tile_h(hs)}; N0 {lay['N0_base']:#x} N1 {lay['N1_base']:#x} SC {lay['SC_base']:#x}")
    wr(f"{d}/tiers.hex", tiers, 4, "tier map"); wr(f"{d}/plan.hex", [A.plan_word(e) for e in ent], 32, "Plan RAM entries")
    wr(f"{d}/y.hex", y, 48, "expected y_int per row (row tau*h + r)")
    rl = reads_list(ent, lay)
    wr(f"{d}/reads.hex", rl, 96, "golden reads: [95:80] tile [79:64] unit [57:56] region [55:48] ARLEN [40] unit_end [39:0] addr")
    nb = [((v >> 48) & 0xFF) + 1 for v in rl]
    return dict(hs=hs, h=A.tile_h(hs), mode=mode, d_in=d_in, d_out=len(y), n_tiles=lay["n_tiles"], reads=len(rl), beats=int(sum(nb)),
                short_reads=int(sum(b < 16 for b in nb)), entries=len(ent), units=len(A.units(ent)), golden_beats=info["stats"]["beats"],
                bytes=16 * int(sum(nb)))

sets = sys.argv[1:] or ["syn", "real"]
summ = json.load(open(f"{HERE}/vectors_summary.json")) if os.path.exists(f"{HERE}/vectors_summary.json") else {}
if "syn" in sets:
    rng = np.random.default_rng(41); out = {}
    for hs in range(4):
        for mode, d_in, B, rh in ((A.M0, 256, 2.0, 0.0), (A.M1, 512, 3.0, 0.1), (A.M3, 256, 4.0, 0.0)):
            W = rng.standard_normal((1024, d_in)) * (1 + 3 * (rng.random(d_in) < 0.03))[None]
            x = np.clip(np.round(rng.standard_normal(d_in) * 20 * (1 + 4 * (rng.random(d_in) < 0.05))), -128, 127).astype(np.int64)
            s8, S, shw = A.hw_scales(W); t, r = A.quantise(W, shw); Nh, Na = A.budgets(mode, B, rh, d_in)
            name = f"syn_m{mode}_d{d_in}_hs{hs}"
            out[name] = make(f"{HERE}/vectors/syn/{name}", t, r, s8, x, mode, Nh, Na, hs, "synthetic"); print(name, out[name], flush=True)
            if mode == A.M1:
                name2 = name + "_shift"
                out[name2] = make(f"{HERE}/vectors/syn/{name2}", t, r, s8, x, mode, Nh, Na, hs, "synthetic, regions moved", True)
                print(name2, out[name2], flush=True)
    summ["syn"] = out
if "real" in sets:
    sys.path.insert(0, f"{ROOT}/sim/2026-12-06_run8_golden_vectors"); import wload
    meta = json.load(open(f"{R19}/cases.json")); C = rd(f"{R19}/cases.hex"); X = rd(f"{R19}/x.hex")
    want = [("en.13.o.t1.N3.0", hs) for hs in range(4)] + [("en.0.qkv.t1.N3.0", 3), ("en.27.down.t1.S2.5", 2), ("en.13.gu.t1.N3.5", 1)]
    out = {}
    for name, hs in want:
        i = [m["name"] for m in meta].index(name); w = C[i]
        xoff, mode, d_in = w >> 64 & 0xFFFFFFFF, w >> 52 & 3, w >> 32 & 0xFFFF; Nh, Na = w >> 16 & 0xFFFF, w & 0xFFFF
        xs = []
        for a in range(d_in // 4): v = X[xoff + a]; xs += [(v >> (8 * k)) & 0xFF for k in range(4)]
        x = np.array([v - 256 if v > 127 else v for v in xs], np.int64)
        _, l, g, _, _ = name.split(".", 4)
        W = wload.matrix(int(l), g); s8, Sf, shw = A.hw_scales(W); t, r = A.quantise(W, shw)
        cn = f"{name}.hs{hs}"
        out[cn] = make(f"{ROOT}/work/run41/real/{cn}", t, r, s8, x, mode, Nh, Na, hs, f"real Qwen3-0.6B {name}"); print(cn, out[cn], flush=True)
    summ["real"] = out
json.dump(summ, open(f"{HERE}/vectors_summary.json", "w"), indent=1)
