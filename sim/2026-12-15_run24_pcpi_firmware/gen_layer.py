"""Run 24: one real Qwen3-0.6B layer (qkv, o, gate;up, down) as a firmware test for rtl/bs_soc.sv.

For a layer L and a format (N3.0, N3.5, S2.5, D4) it takes the Run-19 real_mini activations of that layer (prompt 'en',
last position, one token; each group's x was captured from the FP model at that group's input), packs the four
matrices into ONE DRAM image (4 KB-aligned regions, as in the A3 §5 layout), runs the golden model
(model/golden/bitsieve_a3.py; beat-level run_matrix == reference_int is asserted) and writes:
  <out>/ddr.hex          combined DRAM image (128-b words, Run-8 format)
  <out>/y<g>.hex         expected y_int per row of group g (48 b, sign-extended)
  <out>/order.hex        per completed descriptor, in execution order: {group[3:0], y_dst[15:0]} (tb row check)
  <out>/expect.hex       per firmware record: status, BEATS_TOTAL, AXI_TXN, JOBS, CRC0..2 (tb mailbox check)
  <out>/fw_data.h        descriptors, x vectors and the run program for fw/main.c
  <out>/case.json        golden numbers (beats, reads, entries, CRCs) per group
The run program (same for every layer):
  records 0-3: one bs.cfg / bs.run / bs.wait per matrix in A3 §7.4 order (qkv, o, gate;up, down), y at row 0
  record 4   : one hardware chain qkv -> o -> down (w6 links, no CPU between them), y at rows 0 / 4096 / 5120
  record 5   : an invalid descriptor (qkv with d_in = 0): status must show err, no read, JOBS 0
  record 6   : o again after the error (bs.cfg clears err)
usage: python3 sim/2026-12-15_run24_pcpi_firmware/gen_layer.py <layer> <fmt> <outdir>   (fmt 'syn' = synthetic CI layer)"""
import os, sys, json, zlib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
sys.path.insert(0, f"{ROOT}/sim/2026-12-06_run8_golden_vectors")
try: import wload                       # needs models/qwen3-0.6b (not for the synthetic CI layer)
except Exception: wload = None
R19 = f"{ROOT}/sim/2026-12-12_run19_rtl_frontend/vectors/real_mini"
GROUPS = ["qkv", "o", "gu", "down"]
SYN = [(128, 2048), (256, 1024), (128, 1024), (384, 1024)]   # (d_in, d_out) of the synthetic CI layer
X_WORD = 0x3000          # x region (32-b word offset) for single runs; chain uses 0x3000 / 0x3100 / 0x3300
CHAIN = [(0, 0x3000, 0), (1, 0x3100, 4096), (3, 0x3300, 5120)]
# run program: (list of (group, x_word, y_dst), bad)
PROGRAM = [([(0, X_WORD, 0)], 0), ([(1, X_WORD, 0)], 0), ([(2, X_WORD, 0)], 0), ([(3, X_WORD, 0)], 0),
           (CHAIN, 0), ([(0, X_WORD, 0)], 1), ([(1, X_WORD, 0)], 0)]

def rd(path):
    return [int(l.split("//")[0], 16) for l in open(path) if l.split("//")[0].strip()]

def wr(path, vals, bits, cmt):
    nd = (bits + 3) // 4; m = (1 << bits) - 1
    with open(path, "w") as f:
        f.write(f"// {cmt}\n"); f.write("".join(f"{int(v) & m:0{nd}x}\n" for v in vals))

def ysum(words):
    """firmware check word (fw/main.c ysum): h = rotl(h, 5) ^ w; h += 0x9E3779B9 over 32-b words."""
    h = 0x811C9DC5
    for w in words.tolist():
        h = (((h << 5) | (h >> 27)) & 0xFFFFFFFF) ^ int(w); h = (h + 0x9E3779B9) & 0xFFFFFFFF
    return h

def align4k(n): return (n + 4095) // 4096 * 4096

def main(L, fmt, out):
    os.makedirs(out, exist_ok=True)
    meta = json.load(open(f"{R19}/cases.json")); C = rd(f"{R19}/cases.hex"); X = rd(f"{R19}/x.hex")
    idx = {m["name"]: i for i, m in enumerate(meta)}
    imgs, descs, xs, ys, info = [], [], [], [], {}
    off = 0
    rng = np.random.default_rng(24 + L)
    for gi, g in enumerate(GROUPS):
        if fmt == "syn":     # synthetic CI layer: small shapes, random weights and activations (no model file needed)
            name = f"syn.{L}.{g}"; d_in, d_out = SYN[gi]; mode, th = A.M1, 0
            Nh, Na = A.budgets(A.M1, 3.0, 0.05, d_in)
            x = np.clip(np.round(rng.standard_t(3, d_in) * 12), -128, 127).astype(np.int64)
            xb = [int(v) & 0xFF for v in x]
            W = rng.standard_normal((d_out, d_in)) * 0.02
        else:
            name = f"en.{L}.{g}.t1.{fmt}"; i = idx[name]; w = C[i]
            xoff, mode, th, d_in = w >> 64 & 0xFFFFFFFF, w >> 52 & 3, w >> 48 & 7, w >> 32 & 0xFFFF
            Nh, Na = w >> 16 & 0xFFFF, w & 0xFFFF
            xb = []
            for a in range(d_in // 4):
                v = X[xoff + a]; xb += [(v >> (8 * k)) & 0xFF for k in range(4)]
            x = np.array([v - 256 if v > 127 else v for v in xb], np.int64)
            W = wload.matrix(L, g)
        s8, Sf, shw = A.hw_scales(W); t, r = A.quantise(W, shw)
        img, lay = A.pack_image(t, r, s8, mode)
        fe = A.front_end(x, Nh, Na, mode); tiers = fe["tiers"]; ent = A.plan(tiers, mode, th)
        y = A.reference_int(t, r, s8, x, tiers)
        yb, rinfo = A.run_matrix(img, lay, mode, tiers, x, S=4, promo_en=0, theta=th)
        assert (yb == y).all(), name
        lay2 = dict(lay, N0_base=lay["N0_base"] + off, N1_base=(lay["N1_base"] + off) if mode == A.M1 else 0,
                    SC_base=lay["SC_base"] + off)
        desc = A.descriptor(mode, d_in, lay["n_tiles"], lay2, Nh, Na, th, 0)
        nreads = sum(len(A.agu16(e, tau, lay)) for tau in range(lay["n_tiles"]) for e in ent)
        beats = sum(nb for tau in range(lay["n_tiles"]) for e in ent for (_, nb) in A.agu16(e, tau, lay))
        assert beats == rinfo["stats"]["beats"], (beats, rinfo["stats"]["beats"])
        crc = ysum(np.asarray(y, np.int64).astype("<i8").view("<u4"))
        info[g] = dict(name=name, mode=int(mode), theta=int(th), d_in=int(d_in), d_out=int(len(y)), n_tiles=int(lay["n_tiles"]),
                       N_hi=int(Nh), N_any=int(Na), entries=len(ent), reads=int(nreads), beats=int(beats), crc=f"{crc:08x}",
                       base=off, bytes=int(len(img)))
        print(name, info[g], flush=True)
        imgs.append((off, img)); descs.append(desc); xs.append(xb); ys.append(y)
        off = align4k(off + len(img))
    big = np.zeros(off, np.uint8)
    for o, im in imgs: big[o:o + len(im)] = im
    w = big.reshape(-1, 16)
    with open(f"{out}/ddr.hex", "w") as f:
        f.write(f"// layer {L} {fmt}: qkv/o/gu/down at " + " ".join(f"{info[g]['base']:#x}" for g in GROUPS) + "\n")
        f.write("".join(bytes(rw[::-1]).hex() + "\n" for rw in w))
    for k, g in enumerate(GROUPS): wr(f"{out}/y{k}.hex", ys[k], 48, f"expected y_int, {info[g]['name']}")
    order, expect = [], []
    for ri, (run, bad) in enumerate(PROGRAM):
        if bad:
            expect.append([0x7, 0, 0, 0, 0, 0, 0]); continue
        for (g, xw, yd) in run: order.append((g << 16) | yd)
        crcs = [int(info[GROUPS[g]]["crc"], 16) for (g, _, _) in run] + [0] * (3 - len(run))
        st = (len(run) << 16) | 0x5          # JOBS, irq seen (firmware sets irq_en on the last descriptor), done
        expect.append([st, sum(info[GROUPS[g]]["beats"] for g, _, _ in run), sum(info[GROUPS[g]]["reads"] for g, _, _ in run),
                       len(run)] + crcs)
    wr(f"{out}/order.hex", order, 32, "per completed descriptor: {group[19:16], y_dst[15:0]}")
    wr(f"{out}/expect.hex", [v for rec in expect for v in rec], 32, "per record: status, BEATS_TOTAL, AXI_TXN, JOBS, CRC0, CRC1, CRC2")
    # firmware data
    with open(f"{out}/fw_data.h", "w") as f:
        f.write(f"// generated by gen_layer.py: Qwen3-0.6B layer {L}, {fmt}, prompt 'en', last position\n#include <stdint.h>\n")
        f.write(f"#define NG 4\n#define NRUN {len(PROGRAM)}\n")
        f.write("static const uint32_t DESC[NG][8] = {\n" + ",\n".join("  {" + ", ".join(f"0x{v & 0xFFFFFFFF:08x}u" for v in d) + "}" for d in descs) + "};\n")
        xw, xo = [], []
        for xb in xs:
            xo.append(len(xw)); xw += [xb[4 * a] | xb[4 * a + 1] << 8 | xb[4 * a + 2] << 16 | xb[4 * a + 3] << 24 for a in range(len(xb) // 4)]
        f.write("static const uint32_t XWORDS[NG] = {" + ", ".join(str(len(x) // 4) for x in xs) + "};\n")
        f.write("static const uint32_t XOFF[NG] = {" + ", ".join(map(str, xo)) + "};\n")
        f.write("static const uint32_t ROWS[NG] = {" + ", ".join(str(info[g]["d_out"]) for g in GROUPS) + "};\n")
        f.write(f"static const uint32_t XB[{len(xw)}] = {{\n" + ",\n".join(", ".join(f"0x{v:08x}u" for v in xw[i:i + 8]) for i in range(0, len(xw), 8)) + "};\n")
        f.write("// RUN[r][j] = {group (-1 = none), x word, y_dst row}; RUNBAD[r] = 1: d_in of the first descriptor set to 0\n")
        f.write(f"static const int32_t RUN[NRUN][3][3] = {{\n")
        for run, bad in PROGRAM:
            ent = [list(e) for e in run] + [[-1, 0, 0]] * (3 - len(run))
            f.write("  {" + ", ".join("{%d, 0x%x, %d}" % tuple(e) for e in ent) + "},\n")
        f.write("};\nstatic const uint32_t RUNBAD[NRUN] = {" + ", ".join(str(b) for _, b in PROGRAM) + "};\n")
    json.dump(dict(layer=L, fmt=fmt, ddr_bytes=int(off), groups=info, program=[[list(map(list, r)), b] for r, b in PROGRAM]),
              open(f"{out}/case.json", "w"), indent=1)

if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2], sys.argv[3])
