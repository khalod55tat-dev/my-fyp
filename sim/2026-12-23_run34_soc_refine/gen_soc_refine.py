"""Run 34: firmware runs of the ONE-DESCRIPTOR LM head (pass 1 + pass 2, w0.refine_en) through rtl/bs_soc.sv
(PicoRV32 + bs_pcpi + CSRs at 0x1100_0000 incl. the Run-32 pass-2 CSRs RQ_BASE / RSC_BASE / RSX / RINVT + bs_core).

Builds one case directory for sv/tb_soc_refine.sv and fw/main_refine.c from the Run-32 golden vectors
(sim/2026-12-22_run32_refine_core/vectors/syn_rf_* in git, real cases in work/run32 from its gen_vectors.py real):
  ddr.hex      syn: all four Run-32 synthetic heads packed at 8 MB offsets (pass-1 planes + Q region + scale region of
               each head relocated by the same offset; sparse @-addressed $readmemh image); real: none (+DDR = the Run-32
               S2.0 image work/run32/img_S2/ddr.hex)
  rfd.hex      sparse Q / scale records of the listed rows (real: copied from the Run-32 case)
  fw_data.h    head descriptors (bases relocated), x vectors, the record program (one row per firmware record)
  tk<f>.hex    expected tracker words of completed descriptor f (y_dst + i)
  rw<f>.hex    expected refine words {[49:32] row, [31:0] z} (y_dst + K + i, tracker order)
  tw<f>.hex    expected token: row, score (fp32 bits), z (fp32 bits) (y_dst + 2K, y_dst + 2K + 1 [31:0])
  order.hex    per completed descriptor: {K[31:20], file[19:16], y_dst[15:0]}
  expect.hex   per firmware record (8 words): status, BEATS_TOTAL, AXI_TXN, JOBS, check word, token row, score, z
  case.json    golden numbers + the program
Program rows PROG[r] = {head, seed write, Gumbel CSR write, pass-2 CSR write mask (1 RQ, 2 RSC, 4 RSX, 8 RINVT),
                        TOK, GSCALE, GSH, RQ_BASE, RSC_BASE, RSX, RINVT, y_dst, bad}
Sets:
  syn   h0 syn_rf_k64 (greedy K 64), h1 syn_rf_g16 (Gumbel K 16, T 0.7), h2 syn_rf_k256 (greedy K 256),
        h3 syn_rf_g128 (Gumbel K 128, T 1.5, 3 tiles):
          0 h0 with RQ_BASE + 0x200 (not 1 KB aligned)          -> rejected (err, nothing read / written, JOBS 0)
          1 h0 greedy, pass-2 CSRs written                       -> token
          2 GSEED + rk_ok poll, TOK / GSCALE / GSH, pass-2 CSRs incl. RINVT, h1 Gumbel -> token
          3 h2 greedy with y_dst = 8 192 - (2K + 2) = 7 678 (result region ends exactly at the scratchpad end) -> token
          4 h2 with y_dst = 7 679 (one word past the end)        -> rejected (Run-33 bounds check)
          5 h3 Gumbel, new TOK / GSCALE / GSH / RINVT, no re-seed -> token
          6 h0 greedy again: RQ / RSC / RSX rewritten, RINVT (1/1.5) and the Gumbel CSRs left set -> same token as 1
  real  ra: 0 real_en_p37_S2_K512 with RSC_BASE + 8 (not 16-B aligned) -> rejected; 1 the same, correct -> token ' to'
        rb: 0 GSEED + TOK 37 + GSCALE / GSH + RINVT (1/0.7), real_en_p37_S2G_K128_T0.7 -> token
Labels: golden model numbers are exact; inputs synthetic (random weights, random pass-2 records) or real (Qwen3-0.6B tied
head, Run-16 uniform-S planes for pass 1, per-row-S INT8 copy for pass 2, FP-model hidden state, prompt 'en' pos 37).
usage (repo root): python3 sim/2026-12-23_run34_soc_refine/gen_soc_refine.py syn <outdir> | real <outdir_ra> <outdir_rb>"""
import os, sys, json, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
V32 = f"{ROOT}/sim/2026-12-22_run32_refine_core/vectors"; W32 = f"{ROOT}/work/run32"
SEED = 0x1918111009080100
X_WORD, DESC_WORD = 0x3000, 0x3200          # 32-b word offsets: x 64-b words 6144..6271, descriptor 64-b words 6400..6403
SPY = 8192
OFF = 0x0080_0000                           # syn: 8 MB per head


def rd(path):
    return [int(l.split("//")[0], 16) for l in open(path) if l.split("//")[0].strip() and not l.startswith("@")]


def wr(path, vals, bits, cmt):
    nd = (bits + 3) // 4; m = (1 << bits) - 1
    with open(path, "w") as f:
        f.write(f"// {cmt}\n"); f.write("".join(f"{int(v) & m:0{nd}x}\n" for v in vals))


def ysum(words32):
    """firmware check word (Run 24): h = rotl(h, 5) ^ w; h += 0x9E3779B9 over 32-b words."""
    h = 0x811C9DC5
    for w in words32:
        h = (((h << 5) | (h >> 27)) & 0xFFFFFFFF) ^ int(w); h = (h + 0x9E3779B9) & 0xFFFFFFFF
    return h


def load_head(d):
    c = json.load(open(f"{d}/case.json"))
    desc = rd(f"{d}/desc.hex"); x = [v - 256 if v > 127 else v for v in rd(f"{d}/x.hex")]
    cnt = rd(f"{d}/cnt.hex"); csr = rd(f"{d}/csr.hex"); rf = rd(f"{d}/rf.hex")
    tk = rd(f"{d}/topk.hex"); ex = rd(f"{d}/exp.hex"); tok = rd(f"{d}/tok.hex")
    K = 1 << ((desc[0] >> 26) & 15)
    assert desc[0] >> 6 & 1 and desc[0] >> 25 & 1 and len(tk) == K and len(ex) == K
    return dict(dir=d, name=os.path.basename(d), desc=desc, x=x, beats=cnt[0] + c["p2_beats"], reads=cnt[1] + c["p2_reads"],
                p1_beats=cnt[0], p1_reads=cnt[1], csr=csr, rf=rf, tk=tk, ex=ex, tok=tok, K=K, gum=(desc[0] >> 30) & 1,
                T=c.get("T", 1.0), pick=tok[0])


def relocate_sparse(src, dst_f, off_words, skip_comment=True):
    """copy a $readmemh image (sequential or @-addressed) to dst_f, adding off_words to every address"""
    addr_set = False
    for l in open(src):
        s = l.strip()
        if not s or s.startswith("//"): continue
        if s.startswith("@"): dst_f.write(f"@{int(s[1:], 16) + off_words:x}\n"); addr_set = True; continue
        if not addr_set: dst_f.write(f"@{off_words:x}\n"); addr_set = True
        dst_f.write(s + "\n")


def rec(head, seed=0, gcsr=0, mask=0, rq=0, rsc=0, rsx=0, rinvt=0, y_dst=0, bad=0, tok=0, gs=0, gsh=0):
    return dict(head=head, seed=seed, gcsr=gcsr, mask=mask, tok=tok, gs=gs, gsh=gsh, rq=rq, rsc=rsc, rsx=rsx, rinvt=rinvt,
                y_dst=y_dst, bad=bad)


def write_case(out, heads, prog, extra):
    os.makedirs(out, exist_ok=True)
    order, expect, recs = [], [], []
    for ri, p in enumerate(prog):
        h = heads[p["head"]]
        if p["bad"]:
            expect += [0x7, 0, 0, 0, 0, 0, 0, 0]; recs.append(dict(p, record=ri)); continue
        assert p["y_dst"] + 2 * h["K"] + 2 <= SPY
        f = len(order); K = h["K"]
        wr(f"{out}/tk{f}.hex", h["tk"], 64, f"record {ri} ({h['name']}): tracker words, y_dst + i")
        wr(f"{out}/rw{f}.hex", h["ex"], 64, f"record {ri}: refine words {{row, z}}, y_dst + K + i")
        wr(f"{out}/tw{f}.hex", h["tok"], 32, f"record {ri}: token row, score, z")
        order.append((K << 20) | (f << 16) | p["y_dst"])
        tokw = (h["tok"][0] << 32) | h["tok"][1]
        w64 = h["tk"] + h["ex"] + [tokw]
        chk = ysum([v for w in w64 for v in (w & 0xFFFFFFFF, w >> 32)])
        expect += [(1 << 16) | 0x5, h["beats"], h["reads"], 1, chk, h["tok"][0], h["tok"][1], h["tok"][2]]
        recs.append(dict(p, record=ri, file=f, K=K, check=f"{chk:08x}", row=h["tok"][0], beats=h["beats"], reads=h["reads"]))
    wr(f"{out}/order.hex", order, 32, "per completed descriptor: {K[31:20], file[19:16], y_dst[15:0]}")
    wr(f"{out}/expect.hex", expect, 32, "per record: status, BEATS_TOTAL, AXI_TXN, JOBS, check word, token row, score, z")
    with open(f"{out}/fw_data.h", "w") as f:
        f.write(f"// generated by gen_soc_refine.py ({extra['set']})\n#include <stdint.h>\n#define NH {len(heads)}\n#define NREC {len(prog)}\n")
        f.write("static const uint32_t DESC[NH][8] = {\n" + ",\n".join(
            "  {" + ", ".join(f"0x{v & 0xFFFFFFFF:08x}u" for v in h["desc"]) + "}" for h in heads) + "};\n")
        xw, xo = [], []
        for h in heads:
            xb = [int(v) & 0xFF for v in h["x"]]; xo.append(len(xw))
            xw += [xb[4 * a] | xb[4 * a + 1] << 8 | xb[4 * a + 2] << 16 | xb[4 * a + 3] << 24 for a in range(len(xb) // 4)]
        f.write("static const uint32_t XWORDS[NH] = {" + ", ".join(str(len(h["x"]) // 4) for h in heads) + "};\n")
        f.write("static const uint32_t XOFF[NH] = {" + ", ".join(map(str, xo)) + "};\n")
        f.write(f"static const uint32_t XB[{len(xw)}] = {{\n" + ",\n".join(
            ", ".join(f"0x{v:08x}u" for v in xw[i:i + 8]) for i in range(0, len(xw), 8)) + "};\n")
        f.write(f"#define SEED_LO 0x{SEED & 0xFFFFFFFF:08x}u\n#define SEED_HI 0x{SEED >> 32:08x}u\n")
        f.write("// PROG[r] = {head, seed write, Gumbel CSR write, pass-2 CSR mask, TOK, GSCALE, GSH, RQ_BASE, RSC_BASE, RSX, RINVT, y_dst, bad}\n")
        keys = ["head", "seed", "gcsr", "mask", "tok", "gs", "gsh", "rq", "rsc", "rsx", "rinvt", "y_dst", "bad"]
        f.write("static const uint32_t PROG[NREC][13] = {\n" + ",\n".join(
            "  {" + ", ".join(f"0x{p[k] & 0xFFFFFFFF:x}u" for k in keys) + "}" for p in prog) + "};\n")
        f.write(f"#define X_WORD 0x{X_WORD:x}u\n#define DESC_WORD 0x{DESC_WORD:x}u\n")
    json.dump(dict(extra, heads=[{k: v for k, v in h.items() if k not in ("desc", "x", "tk", "ex")} for h in heads],
                   records=recs), open(f"{out}/case.json", "w"), indent=1)


def syn(out):
    os.makedirs(out, exist_ok=True)
    names = ["syn_rf_k64", "syn_rf_g16", "syn_rf_k256", "syn_rf_g128"]
    heads = []
    with open(f"{out}/ddr.hex", "w") as fd, open(f"{out}/rfd.hex", "w") as fr:
        fd.write("// Run 34: four Run-32 synthetic heads, head h at h * 8 MB (pass-1 planes, Q region, scale region)\n")
        fr.write("// Run 34: pass-2 records of the four heads, relocated by h * 8 MB\n")
        for i, nm in enumerate(names):
            h = load_head(f"{V32}/{nm}"); off = i * OFF
            assert h["desc"][3] == 0 and max(h["desc"][2], h["desc"][4]) < 0x0040_0000      # M0: no N1 region
            h["desc"] = list(h["desc"]); h["desc"][2] += off; h["desc"][4] += off
            h["rf"] = [h["rf"][0] + off, h["rf"][1] + off, h["rf"][2], h["rf"][3]]
            relocate_sparse(f"{V32}/{nm}/ddr.hex", fd, off >> 4); relocate_sparse(f"{V32}/{nm}/rfd.hex", fr, off >> 4)
            h["base"] = off; heads.append(h)
    h0, h1, h2, h3 = heads
    rfw = lambda h, m=15: dict(mask=m, rq=h["rf"][0], rsc=h["rf"][1], rsx=h["rf"][2], rinvt=h["rf"][3])
    g = lambda h: dict(tok=h["csr"][2], gs=h["csr"][3], gsh=h["csr"][4])
    assert all((hh["csr"][1] << 32 | hh["csr"][0]) == SEED for hh in (h1, h3))
    P = [rec(0, bad=1, **dict(rfw(h0), rq=h0["rf"][0] + 0x200)),
         rec(0, **rfw(h0)),
         rec(1, seed=1, gcsr=1, **rfw(h1), **g(h1)),
         rec(2, y_dst=SPY - (2 * h2["K"] + 2), **rfw(h2)),
         rec(2, y_dst=SPY - (2 * h2["K"] + 2) + 1, bad=1, **rfw(h2)),
         rec(3, gcsr=1, **rfw(h3), **g(h3)),
         rec(0, **rfw(h0, 7))]
    extra = dict(set="syn", source="Run-32 synthetic heads (random weights, S2.0, d_in 1024, random pass-2 records), golden A3.1 model",
                 ddr_bytes=4 * OFF)
    write_case(out, heads, P, extra)
    print(json.dumps({r["record"]: (r.get("row"), r.get("check")) for r in json.load(open(f"{out}/case.json"))["records"]}))


def real(out_a, out_b):
    ha = load_head(f"{W32}/real_en_p37_S2_K512"); hb = load_head(f"{W32}/real_en_p37_S2G_K128_T0.7")
    assert (hb["csr"][1] << 32 | hb["csr"][0]) == SEED
    rfw = lambda h: dict(mask=15, rq=h["rf"][0], rsc=h["rf"][1], rsx=h["rf"][2], rinvt=h["rf"][3])
    src = "real Qwen3-0.6B tied head (Run-16 uniform-S planes, S2.0 screen; per-row-S INT8 copy for pass 2), FP-model hidden state, prompt 'en' position 37"
    os.makedirs(out_a, exist_ok=True); shutil.copy(f"{ha['dir']}/rfd.hex", f"{out_a}/rfd.hex")
    write_case(out_a, [ha], [rec(0, bad=1, **dict(rfw(ha), rsc=ha["rf"][1] + 8)), rec(0, **rfw(ha))],
               dict(set="real_a", source=src, ddr="work/run32/img_S2/ddr.hex"))
    os.makedirs(out_b, exist_ok=True); shutil.copy(f"{hb['dir']}/rfd.hex", f"{out_b}/rfd.hex")
    write_case(out_b, [hb], [rec(0, seed=1, gcsr=1, tok=hb["csr"][2], gs=hb["csr"][3], gsh=hb["csr"][4], **rfw(hb))],
               dict(set="real_b", source=src, ddr="work/run32/img_S2/ddr.hex"))
    print("real cases", out_a, out_b, ha["pick"], hb["pick"])


if __name__ == "__main__":
    if sys.argv[1] == "syn": syn(sys.argv[2])
    else: real(sys.argv[2], sys.argv[3])
