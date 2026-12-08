"""Run 12 step 3: new RTL test vectors from the A3.1 golden model (`model/golden/bitsieve_a3.py`, Run-12 additions).
  vectors/engine_axi16/<case>/axi16.hex : the 16-beat AXI reads (A3 §6.3) of the 7 Run-8 full-chain cases, built with
                                          golden agu16() and checked to merge back into the Run-8 agu.hex pieces
  vectors/stream_syn/                   : STREAM descriptor (mode 2), 37 reads from a non-4K-aligned start, random bytes
  vectors/stream_realK/                 : STREAM of a real Qwen3-0.6B layer-13 K cache (kv head 3, 128 positions, INT8)
  vectors/topk_real/                    : real LM-head N3.0 screen of one token (151 936 rows): y_int, S_i, key, top-128
  vectors/topk_ties/                    : synthetic, 4096 rows with heavy key ties and both signs, K = 16
Format: vectors/FORMAT_RUN12.md. usage (repo root): python3 sim/2026-12-08_run12_verif_kit/gen_vectors.py"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
R8 = f"{ROOT}/sim/2026-12-06_run8_golden_vectors/vectors"; OUT = f"{HERE}/vectors"
def wr(path, vals, width, note):
    os.makedirs(os.path.dirname(path), exist_ok=True); m = (1 << width) - 1; nd = (width + 3) // 4
    with open(path, "w") as f:
        f.write(f"// {note}\n"); f.write("\n".join(format(int(v) & m, f"0{nd}x") for v in vals) + "\n")
def rd(path): return [int(l, 16) for l in open(path).read().split("\n")[1:] if l.strip() and not l.startswith("//")]
summary = {}
# ---------------- 1. 16-beat AXI reads of the Run-8 engine cases
for case in sorted(os.listdir(R8)):
    if not os.path.exists(f"{R8}/{case}/agu.hex"): continue
    desc = rd(f"{R8}/{case}/desc.hex"); ents = [A.unpack_word(w) for w in rd(f"{R8}/{case}/plan.hex")]
    agu = rd(f"{R8}/{case}/agu.hex")
    d_in, nt = desc[1] & 0xFFFF, desc[1] >> 16
    lay = dict(N0_base=desc[2], N1_base=desc[3], SC_base=desc[4], n_tiles=nt, d_in=d_in, n_groups=d_in // 128)
    us = A.units(ents); out = []; k = 0
    for tau in range(nt):
        for u in us:
            s = agu[k] >> 62
            for e in u:
                for a, nb in A.agu(e, tau, lay):
                    w = agu[k]; k += 1
                    assert (w & ((1 << 40) - 1)) == a and ((w >> 40) & 0xFF) == nb - 1 and (w >> 62) == s
                for a, nb in A.agu16(e, tau, lay):
                    assert nb <= 16 and (a // 4096) == ((a + 16 * nb - 1) // 4096)
                    out.append((s << 62) | (tau << 50) | (e[0] << 48) | ((nb - 1) << 40) | a)
    assert k == len(agu)
    wr(f"{OUT}/engine_axi16/{case}/axi16.hex", out, 64, f"{case}: 16-beat AXI reads in issue order [63:62] slice [61:50] tile [49:48] region [47:40] ARLEN [39:0] addr")
    summary[f"axi16_{case}"] = dict(reads=len(out), run8_pieces=len(agu))
# ---------------- 2. STREAM cases
def stream_case(name, img, start, n, note, extra=None):
    desc = A.stream_descriptor(start, n, consumer=0)
    reads = A.stream_reads(desc); fifo = A.stream_fifo(img, desc)
    pad = (-len(img)) % 16; img16 = np.concatenate([img, np.zeros(pad, np.uint8)])
    words = [int.from_bytes(img16[16 * i:16 * i + 16].tobytes(), "little") for i in range(len(img16) // 16)]
    wr(f"{OUT}/{name}/desc.hex", desc, 32, f"{name}: STREAM descriptor w0..w7 (w0 mode 2, w1 n_reads, w2 start)")
    wr(f"{OUT}/{name}/ddr.hex", words, 128, f"{name}: DRAM image, 16 B per line, byte 0 in [7:0]")
    wr(f"{OUT}/{name}/reads.hex", [(s << 62) | (15 << 40) | a for s, a, nb in reads], 64, f"{name}: reads in global order [63:62] slice [47:40] ARLEN [39:0] addr")
    wr(f"{OUT}/{name}/vufifo.hex", [int.from_bytes(w.tobytes(), "little") for w in fifo], 512, f"{name}: VU FIFO words (64 B) in drain order, byte 0 in [7:0]")
    info = dict(note=note, start=start, n_reads=n, words=len(fifo), image_bytes=len(img16))
    if extra: info.update(extra)
    json.dump(info, open(f"{OUT}/{name}/expected.json", "w"), indent=1); summary[name] = info
rng = np.random.default_rng(12)
stream_case("stream_long", rng.integers(0, 256, 260 * 1024, dtype=np.uint8), 0x1000, 1024, "synthetic random bytes, 1024 reads (256 KB = the K stream of one kv head at context 2048), for bandwidth sweeps")
stream_case("stream_syn", rng.integers(0, 256, 64 * 1024, dtype=np.uint8), 0x3100, 37, "synthetic random bytes, start 0x3100 (256-B but not 4 KB aligned), 37 reads (not a multiple of 4)")
kv = np.load(f"{ROOT}/work/run12/kv13.npz"); K = kv["k"]; q = kv["q"]           # K (8, 128 pos, 128), q (16, 128, 128)
ks = np.abs(K).max(2) / 127.0; Ki = np.clip(np.rint(K / ks[..., None]), -127, 127).astype(np.int8)
Kscale = ks.astype(np.float16)
img = np.concatenate([Ki.reshape(-1).view(np.uint8), np.zeros(4096 - 0, np.uint8)])
kvh, P = 3, 128; start = kvh * P * 128
# informative VU reference: q heads 6, 7 (GQA group of kv head 3) at position 127, INT8 per head
qs = np.abs(q[6:8, 127]).max(1) / 127.0; qi = np.clip(np.rint(q[6:8, 127] / qs[:, None]), -127, 127).astype(np.int64)
qk = qi @ Ki[kvh].astype(np.int64).T                                            # (2, 128) int dot products
score = qk * qs[:, None] * Kscale[kvh].astype(np.float64)[None] / np.sqrt(128)
ref = q[6:8, 127] @ K[kvh].T / np.sqrt(128)
wr(f"{OUT}/stream_realK/qk_int.hex", qk.reshape(-1), 32, "informative: int32 q_int8 . k_int8, q heads 6,7 (pos 127) x 128 positions, head-major")
wr(f"{OUT}/stream_realK/k_scale.hex", Kscale[kvh].view(np.uint16), 16, "FP16 K scale per position (kv head 3), separate array per A3 §11")
stream_case("stream_realK", img, start, P * 128 // 256, "real Qwen3-0.6B layer 13 K cache (after k_norm + RoPE), wiki window 24, INT8 per (pos, head), layout [kv head][pos][128 B]; streams kv head 3",
            dict(kv_head=kvh, positions=P, score_rel_err_int8=float(np.abs(score - ref).max() / np.abs(ref).max())))
# ---------------- 3. top-K tracker cases
sc = np.load(f"{ROOT}/work/run12/screen16.npz"); S = sc["S"]
def topk_case(name, y, S, K, note):
    f, ok = A.topk_key(y, S); rows, keys = A.topk_reference(y, S, K)
    r2, k2, st = A.topk_tracker(y, S, K, fifo_depth=16, cyc_per_tile=6443)
    assert (rows == r2).all()
    wr(f"{OUT}/{name}/y.hex", y, 48, f"{name}: reduce output y_int per row (int36, sign-extended to 48 b)")
    if S is not None:
        wr(f"{OUT}/{name}/S.hex", np.asarray(S, np.float16).view(np.uint16), 16, f"{name}: per-row FP16 super-scale S_i")
        wr(f"{OUT}/{name}/key.hex", f.view(np.uint32), 32, f"{name}: fp32 key bits = fp32(fp32(y_int) * fp32(S_i)), RNE (check for the FP IP)")
    wr(f"{OUT}/{name}/topk.hex", [(int(r) << 40) | int(ok[r]) for r in rows], 64,
       f"{name}: expected tracker output, K = {K}, sorted by {{ok, ~row}} descending: [57:40] row, [39:0] ordered key ok")
    info = dict(note=note, key="y_int (uniform-S head, default)" if S is None else "fp32(y_int*S_i) (per-row S, fallback)",
                rows=len(y), K=K, log2K=int(np.log2(K)), tracker_stats_fifo16=st); json.dump(info, open(f"{OUT}/{name}/expected.json", "w"), indent=1)
    summary[name] = info
topk_case("topk_real", sc["yu0"], None, 128, "real Qwen3-0.6B LM head quantised with one super-scale (Run-12 rule), N3.0 screen, golden front-end, wiki window 24 position 1, FP layers")
topk_case("topk_real_rowS", sc["y0"], S, 128, "as topk_real but per-row S_i (fallback key fp32(y_int*S_i))")
yt = rng.choice(np.array([-(2 ** 35), -7, 0, 0, 5, 5, 5, 9, 2 ** 34, 2 ** 35 - 1]), 4096); St = rng.choice(np.array([1e-4, 1e-4, 2e-4, 6e-8], np.float16), 4096)
topk_case("topk_ties", yt, None, 16, "synthetic, uniform-S key: 10 y values incl. -2^35, 2^35-1 and 0; many exact ties (lower row wins)")
topk_case("topk_ties_rowS", yt, St, 16, "synthetic, fp32 key: as topk_ties with 4 S values incl. the FP16 subnormal floor")
json.dump(summary, open(f"{HERE}/vectors_summary.json", "w"), indent=1); print(json.dumps(summary, indent=1))
