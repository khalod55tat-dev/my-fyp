"""Run 20 step 1: test vectors for RTL blocks 3-4 (rtl/bs_replay.sv: dispatcher, AGU + 4 KB splitter, router, STREAM merge),
from the A3.1 golden model (model/golden/bitsieve_a3.py: plan, units, agu16, run_matrix, reference_int).
Every case is one directory in the Run-8 layout (desc.hex, x.hex, ddr.hex, tiers.hex, plan.hex, y.hex) plus
  reads.hex (96 b): the golden AXI reads in issue order: [95:80] tile, [79:64] unit index in the tile, [57:56] region,
                    [55:48] ARLEN, [40] unit_end (last read of the unit), [39:0] byte address  (golden agu16()).
Sets (format in vectors/FORMAT_RUN20.md):
  run8   : reads.hex for the 7 Run-8 full-chain cases (other files stay in sim/2026-12-06_run8_golden_vectors/vectors/<case>)
  shift  : the 4 synthetic Run-8 cases with every region moved off its 4 KB / 256 B alignment (N0 +0x130, N1 +0x2a0,
           SC +0x350): reads are cut by the 4 KB rule and start mid-chunk, so the splitter and router labels are exercised
  real   : real Qwen3-0.6B weights x real activations (Run-19 real_mini: prompt 'en', last position, layers 0/13/27 x
           4 groups x N3.0/N3.5/S2.5/D4 = 48 matrix runs) -> work/run20/real/<case> (git-ignored, ~120 MB);
           also the 3 real Run-8 cases shifted -> work/run20/real_shift/<case>
The STREAM cases are the Run-12 vectors (sim/2026-12-08_run12_verif_kit/vectors/stream_*), used unchanged.
Every case asserts: run_matrix (beat-level golden replay) == reference_int (int64 GEMV) and the reads of run_matrix == agu16().
usage (repo root): python3 sim/2026-12-12_run20_rtl_replay/gen_vectors.py [run8|shift|real ...]   (real needs models/qwen3-0.6b)"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
R8 = f"{ROOT}/sim/2026-12-06_run8_golden_vectors/vectors"
R19 = f"{ROOT}/sim/2026-12-12_run19_rtl_frontend/vectors/real_mini"
SHIFT = (0x130, 0x2a0, 0x350)

def rd(path):
    return [int(l.split("//")[0], 16) for l in open(path) if l.split("//")[0].strip()]

def wr(path, vals, bits, cmt):
    nd = (bits + 3) // 4; m = (1 << bits) - 1
    with open(path, "w") as f:
        f.write(f"// {cmt}\n"); f.write("".join(f"{int(v) & m:0{nd}x}\n" for v in vals))

def wr_ddr(path, img, cmt):
    w = img.reshape(-1, 16)
    with open(path, "w") as f:
        f.write(f"// {cmt}\n")
        f.write("".join(bytes(r[::-1]).hex() + "\n" for r in w))

def read_ddr(path):
    rows = [l.strip() for l in open(path) if l.strip() and not l.startswith("//")]
    return np.frombuffer(b"".join(bytes.fromhex(r)[::-1] for r in rows), np.uint8).copy()

def reads_list(ent, lay):
    us = A.units(ent); out = []
    for tau in range(lay["n_tiles"]):
        for ui, u in enumerate(us):
            rl = [(e[0], a, nb) for e in u for (a, nb) in A.agu16(e, tau, lay)]
            for k, (reg, a, nb) in enumerate(rl):
                out.append((tau << 80) | (ui << 64) | (reg << 56) | ((nb - 1) << 48) | (int(k == len(rl) - 1) << 40) | a)
    return out

def check_golden(img, lay, mode, tiers, x, ent, theta, promo_en, yref):
    """beat-level golden replay = reference y, and its AXI pieces == agu16 order (sanity of the expected reads)."""
    y, info = A.run_matrix(img, lay, mode, tiers, x, S=4, promo_en=promo_en, theta=theta)
    assert (y == yref).all()
    assert info["entries"] == ent
    return info["stats"]

def write_case(d, desc, x, img, lay, tiers, ent, y, note):
    os.makedirs(d, exist_ok=True)
    wr(f"{d}/desc.hex", desc, 32, f"descriptor w0..w7 ({note})")
    wr(f"{d}/x.hex", x, 8, "x (int8)")
    wr_ddr(f"{d}/ddr.hex", img, f"DRAM image; N0_base {lay['N0_base']:#x} N1_base {lay['N1_base']:#x} SC_base {lay['SC_base']:#x}")
    wr(f"{d}/tiers.hex", tiers, 4, "tier map (2 hi, 1 lo, 0 skip)")
    wr(f"{d}/plan.hex", [A.plan_word(e) for e in ent], 32, "Plan RAM entries (A3 §6.2)")
    wr(f"{d}/y.hex", y, 48, "expected y_int per row")
    rl = reads_list(ent, lay)
    wr(f"{d}/reads.hex", rl, 96, "golden reads: [95:80] tile [79:64] unit [57:56] region [55:48] ARLEN [40] unit_end [39:0] addr")
    return rl

def run8_case(cn):
    dw = rd(f"{R8}/{cn}/desc.hex"); mode, th, pe = dw[0] & 3, dw[0] >> 3 & 7, dw[0] >> 2 & 1
    d_in, nt = dw[1] & 0xFFFF, dw[1] >> 16
    lay = dict(N0_base=dw[2], N1_base=dw[3], SC_base=dw[4], n_tiles=nt, d_in=d_in, n_groups=d_in // 128)
    x = np.array([v - 256 if v > 127 else v for v in rd(f"{R8}/{cn}/x.hex")])[:d_in]
    tiers = np.array(rd(f"{R8}/{cn}/tiers.hex"))[:d_in]
    ent = A.plan(tiers, mode, th); assert [A.plan_word(e) for e in ent] == rd(f"{R8}/{cn}/plan.hex")
    y = np.array([v - (1 << 48) if v >> 47 else v for v in rd(f"{R8}/{cn}/y.hex")])
    img = read_ddr(f"{R8}/{cn}/ddr.hex")
    return dw, mode, th, pe, lay, x, tiers, ent, y, img

def shifted(dw, mode, lay, img):
    """move every region off its alignment (copy bytes), same content."""
    nt, d_in, ng = lay["n_tiles"], lay["d_in"], lay["n_groups"]
    ln = nt * d_in * A.COLB; ls = nt * ng * 1024
    n0 = SHIFT[0]; n1 = A._align(n0 + ln) + SHIFT[1] if mode == A.M1 else 0
    sc = A._align((n1 + ln) if mode == A.M1 else (n0 + ln)) + SHIFT[2]
    new = np.zeros(A._align(sc + ls), np.uint8)
    new[n0:n0 + ln] = img[lay["N0_base"]:lay["N0_base"] + ln]
    if mode == A.M1: new[n1:n1 + ln] = img[lay["N1_base"]:lay["N1_base"] + ln]
    new[sc:sc + ls] = img[lay["SC_base"]:lay["SC_base"] + ls]
    lay2 = dict(lay, N0_base=n0, N1_base=n1, SC_base=sc)
    dw2 = list(dw); dw2[2], dw2[3], dw2[4] = n0, n1, sc
    return dw2, lay2, new

def stats_of(rl, ent, lay):
    nb = [((v >> 48) & 0xFF) + 1 for v in rl]
    return dict(reads=len(rl), beats=int(sum(nb)), short_reads=int(sum(b < 16 for b in nb)), entries=len(ent),
                units=len(A.units(ent)), n_tiles=lay["n_tiles"], d_in=lay["d_in"])

sets = sys.argv[1:] or ["run8", "shift", "real"]
summary = {}
if "run8" in sets:
    out = {}
    for cn in sorted(os.listdir(R8)):
        if not os.path.exists(f"{R8}/{cn}/desc.hex"): continue
        dw, mode, th, pe, lay, x, tiers, ent, y, img = run8_case(cn)
        check_golden(img, lay, mode, tiers, x, ent, th, pe, y)
        d = f"{HERE}/vectors/run8/{cn}"; os.makedirs(d, exist_ok=True)
        rl = reads_list(ent, lay)
        wr(f"{d}/reads.hex", rl, 96, "golden reads: [95:80] tile [79:64] unit [57:56] region [55:48] ARLEN [40] unit_end [39:0] addr")
        out[cn] = stats_of(rl, ent, lay); print("run8", cn, out[cn])
    summary["run8"] = out
if "shift" in sets or "real" in sets:
    out, outr = {}, {}
    for cn in sorted(os.listdir(R8)):
        if not os.path.exists(f"{R8}/{cn}/desc.hex"): continue
        real = cn.startswith("real")
        if real and "real" not in sets: continue
        if not real and "shift" not in sets: continue
        dw, mode, th, pe, lay, x, tiers, ent, y, img = run8_case(cn)
        dw2, lay2, img2 = shifted(dw, mode, lay, img)
        check_golden(img2, lay2, mode, tiers, x, ent, th, pe, y)
        d = f"{ROOT}/work/run20/real_shift/{cn}" if real else f"{HERE}/vectors/shift/{cn}"
        rl = write_case(d, dw2, x, img2, lay2, tiers, ent, y, f"Run-8 {cn} with regions moved by {[hex(s) for s in SHIFT]}")
        (outr if real else out)[cn] = stats_of(rl, ent, lay2); print("shift", cn, stats_of(rl, ent, lay2))
    if out: summary["shift"] = out
    if outr: summary["real_shift"] = outr
if "real" in sets:
    sys.path.insert(0, f"{ROOT}/sim/2026-12-06_run8_golden_vectors"); import wload
    meta = json.load(open(f"{R19}/cases.json")); C = rd(f"{R19}/cases.hex"); X = rd(f"{R19}/x.hex")
    out, cache = {}, {}
    for i, m in enumerate(meta):
        w = C[i]; xoff, mode, th, d_in = w >> 64 & 0xFFFFFFFF, w >> 52 & 3, w >> 48 & 7, w >> 32 & 0xFFFF
        Nh, Na = w >> 16 & 0xFFFF, w & 0xFFFF
        xs = []
        for a in range(d_in // 4):
            v = X[xoff + a]; xs += [(v >> (8 * k)) & 0xFF for k in range(4)]
        x = np.array([v - 256 if v > 127 else v for v in xs], np.int64)
        _, l, g, _, pt = m["name"].split(".", 4)
        key = (int(l), g)
        if key not in cache:
            cache.clear(); W = wload.matrix(int(l), g); s8, Sf, shw = A.hw_scales(W); t, r = A.quantise(W, shw); cache[key] = (t, r, s8)
        t, r, s8 = cache[key]
        img, lay = A.pack_image(t, r, s8, mode)
        fe = A.front_end(x, Nh, Na, mode); tiers = fe["tiers"]; ent = A.plan(tiers, mode, th)
        y = A.reference_int(t, r, s8, x, tiers)
        st = check_golden(img, lay, mode, tiers, x, ent, th, 0, y)
        desc = A.descriptor(mode, d_in, lay["n_tiles"], lay, Nh, Na, th, 0)
        rl = write_case(f"{ROOT}/work/run20/real/{m['name']}", desc, x, img, lay, tiers, ent, y, f"real Qwen3-0.6B {m['name']}")
        out[m["name"]] = dict(stats_of(rl, ent, lay), golden_beats=st["beats"]); print("real", m["name"], out[m["name"]], flush=True)
    summary["real"] = out
old = json.load(open(f"{HERE}/vectors_summary.json")) if os.path.exists(f"{HERE}/vectors_summary.json") else {}
old.update(summary); json.dump(old, open(f"{HERE}/vectors_summary.json", "w"), indent=1)
