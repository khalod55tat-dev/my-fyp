"""Run 30: firmware head runs through rtl/bs_soc.sv (PicoRV32 + PCPI + Gumbel CSRs at 0x1100_0000 + bs_core).

Builds one case directory for sv/tb_soc_head.sv and fw/main_head.c from the A3.1 golden model:
  ddr.hex      DRAM image (all heads of the case packed at 4 KB-aligned offsets; real case: +DDR= the Run-29 S2 image)
  fw_data.h    head descriptors (bases relocated), x vectors, the record program (CSR values, TOK, seed writes)
  topk<h>.hex  expected tracker words per *descriptor run* (scratchpad order y_dst + i: [57:40] row, [39:0] ok)
  order.hex    per completed descriptor: {K-word count[31:20], expected-file index[19:16], y_dst[15:0]}
  expect.hex   per firmware record (8 words): status, BEATS_TOTAL, AXI_TXN, JOBS, result check word, top row, 0, 0
  case.json    golden numbers
Sets:
  syn   synthetic heads = the Run-29 synthetic set regenerated (same RNG, asserted equal to the Run-29 topk.hex):
        h0 S2.0 K 64 (normal), h1 S2.0 K 16 (Gumbel), h2 N3.0 K 32 (Gumbel, n_pad 1000)
        records: 0 Gumbel descriptor before any GSEED write -> rejected (err, nothing read, JOBS 0)
                 1 h0 greedy
                 2 GSEED write + rk_ok poll, TOK / GSCALE / GSH, h1 Gumbel at TOK t
                 3 h1 at TOK t + 1 (no re-seed: only TOK changes -> different noise, keys and top-16)
                 4 h2 Gumbel with its own GSCALE / GSH
                 5 h0 greedy again with the Gumbel CSRs still set (gumbel_en = 0 must bypass the noise)
  real  the Run-29 real 'en' position-37 S2.0 cases (work/run29, rebuild with the Run-29 gen_vectors.py real):
                 0 Gumbel descriptor before any GSEED write -> rejected
                 1 S2.0 K 512 greedy (full 149-tile head, 151 936 rows)
                 2 GSEED + TOK 37 + GSCALE / GSH, S2.0 Gumbel T = 1, K 128
Labels: golden model numbers are exact; inputs synthetic (syn) or real Qwen3-0.6B head + FP-model hidden state (real).
usage (repo root): python3 sim/2026-12-18_run30_soc_head/gen_head_soc.py syn|real <outdir>"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
R29 = f"{ROOT}/sim/2026-12-17_run29_head_core"
SEED = 0x1918111009080100
X_WORD, Y_DST = 0x3000, 0


def wr(path, vals, bits, cmt):
    nd = (bits + 3) // 4; m = (1 << bits) - 1
    with open(path, "w") as f:
        f.write(f"// {cmt}\n"); f.write("".join(f"{int(v) & m:0{nd}x}\n" for v in vals))


def rd(path):
    return [int(l.split("//")[0], 16) for l in open(path) if l.split("//")[0].strip()]


def ysum(words):
    """firmware check word (same as Run 24): h = rotl(h, 5) ^ w; h += 0x9E3779B9 over 32-b words."""
    h = 0x811C9DC5
    for w in words:
        h = (((h << 5) | (h >> 27)) & 0xFFFFFFFF) ^ int(w); h = (h + 0x9E3779B9) & 0xFFFFFFFF
    return h


def topk_words(keys, n_rows, K):
    rows, _ = A.topk_reference(np.asarray(keys[:n_rows], np.int64), None, K)
    ok = (np.asarray(keys, np.int64)[rows] + (1 << 35)).astype(np.uint64)
    return [(int(r) << 40) | int(o) for r, o in zip(rows, ok)]


def read_counts(ent, lay):
    n = b = 0
    for tau in range(lay["n_tiles"]):
        for u in A.units(ent):
            for e in u:
                for (_a, nb) in A.agu16(e, tau, lay): n += 1; b += nb
    return n, b


def head_desc(mode, d_in, lay, Nh, Na, th, lk, gum, n_pad):
    d = A.descriptor(mode, d_in, lay["n_tiles"], lay, Nh, Na, th, 0)
    d[0] |= (1 << 25) | ((lk & 15) << 26) | ((gum & 1) << 30)
    d[6] = (n_pad & 0xFFFF) << 16
    return d


def syn_heads():
    """the Run-29 synthetic set, regenerated with the same RNG sequence (gen_vectors.py syn); keeps y."""
    rng = np.random.default_rng(29); H = []
    cfgs = [("syn_s2_k64", A.M0, 256, 3, 300, 2.0, 0.0, 0, 6, 0), ("syn_s2_g16", A.M0, 256, 3, 300, 2.0, 0.0, 0, 4, 1),
            ("syn_n3_k128", A.M1, 384, 2, 0, 3.0, 0.05, 0, 7, 0), ("syn_n3_g32", A.M1, 384, 2, 1000, 3.0, 0.05, 1, 5, 1)]
    for (nm, mode, d_in, nt, n_pad, B, rh, th, lk, gum) in cfgs:
        n_rows = 1024 * nt - n_pad
        x = np.clip(np.rint(rng.standard_normal(d_in) * 30 * (1 + 3 * (rng.random(d_in) < 0.05))), -127, 127).astype(np.int64)
        W = rng.standard_normal((1024 * nt, d_in)) * (1 + 3 * (rng.random((1024 * nt, 1)) < 0.05))
        W[n_rows:] = 3 * np.abs(W[n_rows:]) * np.sign(x + 0.5)[None, :]
        s8, _S, shw = A.hw_scales(W); t, r = A.quantise(W, shw)
        Nh, Na = A.budgets(mode, B, rh, d_in)
        img, lay = A.pack_image(t, r, s8, mode)
        tiers = A.front_end(x.astype(np.int8), Nh, Na, mode)["tiers"]; ent = A.plan(tiers, mode, th)
        y = A.reference_int(t, r, s8, x, tiers)
        c = 1.0 / float(np.std(y[:n_rows]) * 0.5 + 1)
        H.append(dict(name=nm, mode=mode, d_in=d_in, n_rows=n_rows, n_pad=n_pad, Nh=Nh, Na=Na, th=th, lk=lk, gum=gum,
                      x=x, y=np.asarray(y, np.int64), img=img, lay=lay, ent=ent, c=c, tok0=1234 + lk))
    return H


def gkeys(h, tok, gs, gsh, rk, ROM):
    return A.gumbel_unit_seg(h["y"], np.arange(len(h["y"])), rk, tok, ROM, gs, gsh)["key"]


def write_case(out, heads, program, ddr_img, ddr_note, extra):
    """heads: list of dict(desc, x, nreads, nbeats); program: list of records
       (head, gum_desc, seed_write, tok, gs, gsh, bad, words (expected K words or None))"""
    os.makedirs(out, exist_ok=True)
    order, expect, recs = [], [], []
    for ri, p in enumerate(program):
        if p["bad"]:
            expect += [0x7, 0, 0, 0, 0, 0, 0, 0]; recs.append(dict(record=ri, bad=1)); continue
        f = len(order); wr(f"{out}/topk{f}.hex", p["words"], 64, f"record {ri}: expected tracker words (y_dst + i)")
        K = len(p["words"]); order.append((K << 20) | (f << 16) | Y_DST)
        chk = ysum([w2 for w in p["words"] for w2 in (w & 0xFFFFFFFF, w >> 32)])
        hd = heads[p["head"]]
        expect += [(1 << 16) | 0x5, hd["nbeats"], hd["nreads"], 1, chk, p["words"][0] >> 40, 0, 0]
        recs.append(dict(record=ri, head=p["head"], K=K, tok=p["tok"], gscale=p["gs"], gsh=p["gsh"], check=f"{chk:08x}",
                         top_row=int(p["words"][0] >> 40), beats=hd["nbeats"], reads=hd["nreads"]))
    wr(f"{out}/order.hex", order, 32, "per completed descriptor: {K[31:20], file[19:16], y_dst[15:0]}")
    wr(f"{out}/expect.hex", expect, 32, "per record: status, BEATS_TOTAL, AXI_TXN, JOBS, check word, top row, 0, 0")
    if ddr_img is not None:
        w = ddr_img.reshape(-1, 16)
        with open(f"{out}/ddr.hex", "w") as fh:
            fh.write(f"// {ddr_note}\n"); fh.write("".join(bytes(rw[::-1]).hex() + "\n" for rw in w))
    with open(f"{out}/fw_data.h", "w") as f:
        f.write(f"// generated by gen_head_soc.py ({extra['set']})\n#include <stdint.h>\n#define NH {len(heads)}\n#define NREC {len(program)}\n")
        f.write("static const uint32_t DESC[NH][8] = {\n" + ",\n".join("  {" + ", ".join(f"0x{v & 0xFFFFFFFF:08x}u" for v in h["desc"]) + "}" for h in heads) + "};\n")
        xw, xo = [], []
        for h in heads:
            xb = [int(v) & 0xFF for v in h["x"]]; xo.append(len(xw))
            xw += [xb[4 * a] | xb[4 * a + 1] << 8 | xb[4 * a + 2] << 16 | xb[4 * a + 3] << 24 for a in range(len(xb) // 4)]
        f.write("static const uint32_t XWORDS[NH] = {" + ", ".join(str(len(h["x"]) // 4) for h in heads) + "};\n")
        f.write("static const uint32_t XOFF[NH] = {" + ", ".join(map(str, xo)) + "};\n")
        f.write(f"static const uint32_t XB[{len(xw)}] = {{\n" + ",\n".join(", ".join(f"0x{v:08x}u" for v in xw[i:i + 8]) for i in range(0, len(xw), 8)) + "};\n")
        f.write(f"#define SEED_LO 0x{SEED & 0xFFFFFFFF:08x}u\n#define SEED_HI 0x{SEED >> 32:08x}u\n")
        f.write("// PROG[r] = {head, gumbel_en, seed write, csr write, TOK, GSCALE, GSH, bad}\n")
        f.write("static const uint32_t PROG[NREC][8] = {\n" + ",\n".join(
            "  {%d, %d, %d, %d, %d, %d, %d, %d}" % (p["head"], p["gum_desc"], p["seed_write"], p["csr_write"], p["tok"], p["gs"], p["gsh"], p["bad"])
            for p in program) + "};\n")
        f.write(f"#define X_WORD 0x{X_WORD:x}u\n#define Y_DST {Y_DST}u\n")
    json.dump(dict(extra, heads=[{k: v for k, v in h.items() if k not in ("desc", "x")} for h in heads], records=recs),
              open(f"{out}/case.json", "w"), indent=1)


def syn(out):
    H = syn_heads(); rk = A.speck_round_keys(SEED); ROM, _ = A.gn_lut_seg(); ROM = ROM.astype(np.int64)
    use = [0, 1, 3]                       # h0 = syn_s2_k64, h1 = syn_s2_g16, h2 = syn_n3_g32
    heads, off, parts, gsc = [], 0, [], {}
    for k in use:
        h = H[k]; lay = h["lay"]
        # sanity: the regenerated set gives exactly the Run-29 topk.hex
        if h["gum"]:
            gs, gsh = A.gn_scale_csr(1.0, h["c"]); keys = gkeys(h, h["tok0"], gs, gsh, rk, ROM); gsc[k] = (gs, gsh)
            assert rd(f"{R29}/vectors/{h['name']}/csr.hex")[2:] == [h["tok0"], gs, gsh]
        else:
            keys = h["y"]
        assert topk_words(keys, h["n_rows"], 1 << h["lk"]) == rd(f"{R29}/vectors/{h['name']}/topk.hex"), h["name"]
        lay2 = dict(lay, N0_base=lay["N0_base"] + off, N1_base=(lay["N1_base"] + off) if h["mode"] == A.M1 else 0,
                    SC_base=lay["SC_base"] + off)
        desc = head_desc(h["mode"], h["d_in"], lay2, h["Nh"], h["Na"], h["th"], h["lk"], h["gum"], h["n_pad"])
        nreads, nbeats = read_counts(h["ent"], lay)
        heads.append(dict(desc=desc, x=h["x"], name=h["name"], base=off, nreads=nreads, nbeats=nbeats, K=1 << h["lk"],
                          n_rows=h["n_rows"], n_pad=h["n_pad"]))
        parts.append((off, h["img"])); off = (off + len(h["img"]) + 4095) // 4096 * 4096
    big = np.zeros(off, np.uint8)
    for o, im in parts: big[o:o + len(im)] = im
    h0, h1, h2 = H[0], H[1], H[3]; (g1s, g1h), (g2s, g2h) = gsc[1], gsc[3]
    t1 = h1["tok0"]; t2 = h2["tok0"]
    P = [dict(head=1, gum_desc=1, seed_write=0, csr_write=0, tok=0, gs=0, gsh=0, bad=1, words=None),
         dict(head=0, gum_desc=0, seed_write=0, csr_write=0, tok=0, gs=0, gsh=0, bad=0, words=topk_words(h0["y"], h0["n_rows"], 64)),
         dict(head=1, gum_desc=1, seed_write=1, csr_write=1, tok=t1, gs=g1s, gsh=g1h, bad=0,
              words=topk_words(gkeys(h1, t1, g1s, g1h, rk, ROM), h1["n_rows"], 16)),
         dict(head=1, gum_desc=1, seed_write=0, csr_write=1, tok=t1 + 1, gs=g1s, gsh=g1h, bad=0,
              words=topk_words(gkeys(h1, t1 + 1, g1s, g1h, rk, ROM), h1["n_rows"], 16)),
         dict(head=2, gum_desc=1, seed_write=0, csr_write=1, tok=t2, gs=g2s, gsh=g2h, bad=0,
              words=topk_words(gkeys(h2, t2, g2s, g2h, rk, ROM), h2["n_rows"], 32)),
         dict(head=0, gum_desc=0, seed_write=0, csr_write=0, tok=0, gs=0, gsh=0, bad=0, words=topk_words(h0["y"], h0["n_rows"], 64))]
    s2, s3 = set(w >> 40 for w in P[2]["words"]), set(w >> 40 for w in P[3]["words"])
    extra = dict(set="syn", source="synthetic heads (Run-29 RNG), golden A3.1 model", tok_change_top16_overlap=len(s2 & s3),
                 ddr_bytes=int(off))
    write_case(out, heads, P, big, "Run 30 syn heads at " + " ".join(f"{h['base']:#x}" for h in heads), extra)
    print(json.dumps(extra), [h["nbeats"] for h in heads])


def real(out):
    W = f"{ROOT}/work/run29"; cases = ["real_en_p37_S2_K512", "real_en_p37_S2G_K128"]; heads = []
    for cn in cases:
        d = f"{W}/{cn}"; desc = rd(f"{d}/desc.hex"); x = [v - 256 if v > 127 else v for v in rd(f"{d}/x.hex")]
        cnt = rd(f"{d}/cnt.hex"); heads.append(dict(desc=desc, x=x, name=cn, nbeats=cnt[0], nreads=cnt[1], n_rows=cnt[2],
                                                    words=rd(f"{d}/topk.hex"), csr=rd(f"{d}/csr.hex")))
    c = heads[1]["csr"]; assert (c[1] << 32 | c[0]) == SEED
    P = [dict(head=1, gum_desc=1, seed_write=0, csr_write=0, tok=0, gs=0, gsh=0, bad=1, words=None),
         dict(head=0, gum_desc=0, seed_write=0, csr_write=0, tok=0, gs=0, gsh=0, bad=0, words=heads[0]["words"]),
         dict(head=1, gum_desc=1, seed_write=1, csr_write=1, tok=c[2], gs=c[3], gsh=c[4], bad=0, words=heads[1]["words"])]
    for h in heads: h.pop("words"); h.pop("csr")
    write_case(out, heads, P, None, "", dict(set="real", source="real Qwen3-0.6B head (Run-16 uniform-S planes), prompt 'en' position 37, FP-model hidden state",
                                             ddr="work/run29/img_S2/ddr.hex"))
    print("real case written", out)


if __name__ == "__main__":
    {"syn": syn, "real": real}[sys.argv[1]](sys.argv[2])
