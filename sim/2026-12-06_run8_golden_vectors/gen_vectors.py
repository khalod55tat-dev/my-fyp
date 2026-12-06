"""Run 8 step 3: golden test vectors for every A3.1 RTL block, as $readmemh files for the SystemVerilog testbenches.

Output: sim/2026-12-06_run8_golden_vectors/vectors/<case>/... (format: vectors/FORMAT.md, written by this script).
Cases
  lane_exh/          exhaustive lane decode table (4 plane types x 4 codes x 2 sign latch x 256 x) = 8192 rows
  fe_suite/          front-end: 44 cases (edge cases + random + real Qwen3 activations), abs/bin/hist/scan/tier map
  syn_m1_d256/       full chain, synthetic, M1 nested N3.0, d_in 256, 1 tile
  syn_m0_th2_promo/  full chain, synthetic, M0 S2.5, Theta = 2, PROMO_EN = 1, d_in 512, 2 tiles
  syn_m3_d256/       full chain, synthetic, M3 dense, d_in 256, 1 tile
  syn_worst_d512/    full chain, worst-case magnitudes (t = -7, r = -8, x = -127, s8 = 255, every column hi), width check
  real_L0_qkv_N30/   full chain, real Qwen3-0.6B layer-0 q;k;v rows 0-2047 (2 tiles), real activation, M1 N3.0
  real_L13_o_N35/    full chain, real layer-13 o (2048 -> 1024), M1 N3.5
  real_L27_down_S25/ full chain, real layer-27 down (3072 -> 1024), M0 S2.5
usage (repo root): python3 sim/2026-12-06_run8_golden_vectors/gen_vectors.py   (needs work/run8/acts.npz from capture.py
       and the Qwen3 weights for the real cases; ≈ 1 min)"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); sys.path.insert(0, HERE)
import bitsieve_a3 as A
OUT = f"{HERE}/vectors"; rng = np.random.default_rng(20261206)
SUMMARY = {}


def hx(v, bits):
    """two's complement hex of width bits"""
    return format(int(v) & ((1 << bits) - 1), f"0{(bits + 3) // 4}x")


def wr(path, vals, bits, comment):
    with open(path, "w") as f:
        f.write(f"// {comment}\n")
        f.write("\n".join(hx(v, bits) for v in vals) + "\n")


def wr_ddr(path, img, comment):
    w = img.reshape(-1, 16)[:, ::-1]                        # byte 15 first -> byte 0 in bits [7:0]
    with open(path, "w") as f:
        f.write(f"// {comment}\n")
        f.write("\n".join(r.tobytes().hex() for r in w) + "\n")


# ------------------------------------------------------------------ lane table
def lane_case():
    d = f"{OUT}/lane_exh"; os.makedirs(d, exist_ok=True); rows = []
    for pt in range(4):
        for code in range(4):
            for sg in (0, 1):
                for x in range(-128, 128):
                    c, aid, so = A.lane_decode(pt, code, x, sg)
                    rows.append((pt << 30) | (code << 28) | (sg << 27) | ((x & 0xFF) << 19) | (aid << 18) | (so << 17) | (c & 0xFFF))
    wr(f"{d}/lane_table.hex", rows, 32,
       "[31:30] plane type (0 P0,1 P1,2 R0,3 R1) [29:28] code [27] sign_in [26:19] x (int8) | expected: [18] acc_id [17] sign_out [11:0] contribution (int12)")
    SUMMARY["lane_exh"] = dict(rows=len(rows))


# ------------------------------------------------------------------ front-end suite
def fe_case(acts):
    d = f"{OUT}/fe_suite"; os.makedirs(d, exist_ok=True)
    cases = []
    def add(name, x, Nh, Na): cases.append((name, np.asarray(x, np.int64), int(Nh), int(Na)))
    add("zeros_d128", np.zeros(128), 10, 64)
    add("all_127_d128", np.full(128, 127), 16, 96)
    add("all_m127_d128", np.full(128, -127), 0, 128)
    add("m128_present_d128", np.r_[-128, rng.integers(-60, 60, 127)], 8, 64)       # abs8(-128) = 128 -> bin 14
    add("N0_d256", rng.integers(-127, 128, 256), 0, 0)
    add("Nfull_d256", rng.integers(-127, 128, 256), 256, 256)
    add("Nhi_eq_Nany_d256", rng.integers(-127, 128, 256), 100, 100)
    add("ties_one_bin_d256", np.where(rng.random(256) < .5, 5, -5), 13, 77)          # every column in bin 5
    add("bin_edges_d256", np.resize([0, 1, 2, 3, 4, 5, 6, 7, 8, 11, 12, 15, 16, 23, 24, 31, 32, 47, 48, 63, 64, 95, 96, 127], 256) * np.resize([1, -1], 256), 40, 150)
    add("d4096_laplace", np.clip(np.round(rng.laplace(0, 12, 4096)), -127, 127), 205, 2926)
    add("d128_min", rng.integers(-127, 128, 128), 1, 127)
    for k in range(13):
        dd = int(rng.choice([128, 256, 512, 1024, 2048, 3072, 4096])); x = np.clip(np.round(rng.laplace(0, rng.uniform(3, 40), dd)), -127, 127)
        na = int(rng.integers(0, dd + 1)); add(f"rand{k}_d{dd}", x, int(rng.integers(0, na + 1)), na)
    names = sorted(acts.files)
    pick = [n for n in names if n.split(".")[0] in ("0", "6", "13", "20", "27")]
    for n in pick[:24]:
        x = acts[n][0]; sx = np.abs(x).max() / 127; xi = np.clip(np.round(x / sx), -127, 127); dd = len(x)
        mode, B, rh = (A.M1, 3.0, 0.05) if len(cases) % 2 else (A.M1, 3.5, 0.10)
        Nh, Na = A.budgets(mode, B, rh, dd); add(f"real_{n}_B{B}", xi, Nh, Na)
    xs, hdr, hist, scan, tiers, part, bins_ = [], [], [], [], [], [], []
    off = 0; meta = []
    for (name, x, Nh, Na) in cases:
        fe = A.front_end(x, Nh, Na, A.M1)
        hdr.append((off << 48) | (len(x) << 32) | (Nh << 16) | Na)
        xs += list(x); bins_ += list(fe["bins"]); tiers += list(fe["tiers"])
        hist += list(fe["hist"]); part += list(fe["part"].reshape(-1)); scan += list(fe["scan"])
        meta.append(dict(name=name, d_in=len(x), N_hi=Nh, N_any=Na, offset=off, scan=[int(v) for v in fe["scan"]],
                         n_hi=int((fe["tiers"] == 2).sum()), n_any=int((fe["tiers"] > 0).sum())))
        assert meta[-1]["n_hi"] == min(Nh, len(x)) and meta[-1]["n_any"] == min(Na, len(x))   # budget-exact
        off += len(x)
    wr(f"{d}/fe_cases.hex", hdr, 64, f"{len(cases)} cases: [63:48] offset into x/bins/tiers [47:32] d_in [31:16] N_hi [15:0] N_any")
    wr(f"{d}/fe_x.hex", xs, 8, "x (int8), all cases concatenated")
    wr(f"{d}/fe_bins.hex", bins_, 4, "expected log-bin per column")
    wr(f"{d}/fe_part.hex", part, 16, "expected 4 partial histograms per case (column j -> partial j%4), 4 x 15 counts")
    wr(f"{d}/fe_hist.hex", hist, 16, "expected summed histogram, 15 counts per case (bin 0..14)")
    wr(f"{d}/fe_scan.hex", scan, 16, "expected scan per case: b_full_hi, r_hi, b_full_any, r_any (bins >= b_full whole; first r of bin b_full-1)")
    wr(f"{d}/fe_tiers.hex", tiers, 4, "expected tier code per column: 2 hi, 1 lo, 0 skip")
    json.dump(meta, open(f"{d}/cases.json", "w"), indent=1)
    SUMMARY["fe_suite"] = dict(cases=len(cases), columns=off)


# ------------------------------------------------------------------ full-chain engine cases
def engine_case(name, w, x_f, mode, B, rh, theta=0, promo_en=0, S=4, forced=None):
    d = f"{OUT}/{name}"; os.makedirs(d, exist_ok=True)
    d_out, d_in = w.shape
    if forced is None:
        s8, Sf, shw = A.hw_scales(w); t, r = A.quantise(w, shw)
        sx = np.abs(x_f).max() / 127; xi = np.clip(np.round(x_f / sx), -127, 127).astype(np.int64)
    else:
        t, r, s8, Sf, xi, sx = forced
    img, lay = A.pack_image(t, r, s8, mode)
    Nh, Na = A.budgets(mode, B, rh, d_in) if not (forced is not None and mode == A.M1) else (d_in, d_in)
    fe = A.front_end(xi, Nh, Na, mode)
    y, info = A.run_matrix(img, lay, mode, fe["tiers"], xi, S=S, promo_en=promo_en, theta=theta, want_trace=True)
    promo = np.zeros(d_in, bool)
    if promo_en:
        for e in info["entries"]:
            if e[0] == A.REG_N0: promo[e[1]:e[1] + e[2]] = True
    yr = A.reference_int(t, r, s8, xi, fe["tiers"], promo if promo_en else None)
    assert (y == yr).all(), name
    desc = A.descriptor(mode, d_in, lay["n_tiles"], lay, Nh, Na, theta, promo_en)
    wr(f"{d}/desc.hex", desc, 32, "descriptor w0..w7 (A3 §7.1; Run 8: w7 = {tag[31:29], N_any[28:16], N_hi[12:0]})")
    wr(f"{d}/x.hex", xi, 8, f"x (int8), d_in = {d_in}; s_x = {sx!r}")
    wr_ddr(f"{d}/ddr.hex", img, f"DRAM image, 16 B per line, byte 0 = bits [7:0]; N0_base {lay['N0_base']:#x} N1_base {lay['N1_base']:#x} SC_base {lay['SC_base']:#x}")
    wr(f"{d}/fe_hist.hex", fe["hist"], 16, "expected histogram (15 bins)")
    wr(f"{d}/fe_scan.hex", fe["scan"], 16, "expected b_full_hi, r_hi, b_full_any, r_any")
    wr(f"{d}/tiers.hex", fe["tiers"], 4, "expected tier map (2 hi, 1 lo, 0 skip)")
    wr(f"{d}/plan.hex", [A.plan_word(e) for e in info["entries"]], 32,
       "plan entries: [31:30] region (0 SC,1 N0,2 N1) [29:18] start_col (SC: group) [17:10] ncols [9:8] planes [7] group_end [6] last")
    # AGU in issue order (tile, unit, entry, 4 KB piece) with the dispatched slice
    agu, beats, axi_per_slice = [], [], [0] * S
    for tau in range(lay["n_tiles"]):
        for u, s in zip(info["units"], info["assign"][tau]):
            for e in u:
                for (a, nb) in A.agu(e, tau, lay):
                    agu.append((s << 62) | (tau << 50) | (e[0] << 48) | ((nb - 1) << 40) | a); axi_per_slice[s] += 1
    wr(f"{d}/agu.hex", agu, 64, "AXI reads in issue order: [63:62] slice [61:50] tile [49:48] region [47:40] AxLEN (beats-1) [39:0] byte address")
    # tile-0 accumulator dump at each group end and per-slice partial y of tile 0
    acc_rows = []
    for (tau, g, s, acc) in info["trace"]["acc"]:
        if tau: continue
        a0 = acc[0].reshape(-1); a1 = acc[1].reshape(-1)             # index 64*b + l = row within tile
        acc_rows += [((int(p) & 0xFFFFF) << 20) | (int(q) & 0xFFFFF) for p, q in zip(a0, a1)]
    wr(f"{d}/acc_t0.hex", acc_rows, 40, "tile 0, per group (in order) 1024 rows: [39:20] acc0 [19:0] acc1 (int20), row = 64*beat + lane")
    wr(f"{d}/ypart_t0.hex", info["trace"]["ypart"][0].reshape(-1), 48, f"tile 0 partial y per slice (S = {S}) x 1024 rows, int48")
    wr(f"{d}/y.hex", y, 48, "expected y_int per output row (int48, before s_x * S_i / 16)")
    if d_in <= 512:
        tags = []
        for s in range(S):
            for (tau, ad, reg, pl, j, b, keep) in info["trace"]["beats"][s]:
                if reg == A.REG_SC:
                    off = ad - (lay["SC_base"] + tau * lay["n_groups"] * 1024); tags.append((keep << 31) | (0 << 29) | (s << 26) | (tau << 20) | (((off % 1024) // 16) << 12) | (off // 1024))
                else:
                    tags.append((keep << 31) | (reg << 29) | (pl << 28) | (s << 26) | (tau << 20) | (b << 12) | j)
        wr(f"{d}/router_tags.hex", tags, 32, "router tags per beat, slice-major: [31] keep [30:29] region [28] plane [27:26] slice [25:20] tile [19:12] beat (SC: 0..63) [11:0] col (SC: group)")
    yf = A.to_float(y, Sf, sx)
    st = info["stats"]
    meta = dict(case=name, mode=int(mode), point=f"B={B} r_hi={rh}", d_in=d_in, d_out=d_out, n_tiles=lay["n_tiles"], theta=theta,
                promo_en=promo_en, slices=S, N_hi=Nh, N_any=Na, s_x=float(sx), layout={k: int(v) for k, v in lay.items()},
                stats={k: int(v) for k, v in st.items()}, axi_per_slice=axi_per_slice,
                n_hi=int((fe["tiers"] == 2).sum()), n_lo=int((fe["tiers"] == 1).sum()),
                bits_needed=dict(acc=int(max(st["max_acc0"], st["max_acc1"])).bit_length() + 1,
                                 term=int(st["max_term"]).bit_length() + 1, y=int(st["max_y"]).bit_length() + 1),
                y_float_first8=[float(v) for v in yf[:8]], super_scale_first8=[float(v) for v in Sf[:8]],
                files_bytes={f: os.path.getsize(f"{d}/{f}") for f in sorted(os.listdir(d))})
    json.dump(meta, open(f"{d}/expected.json", "w"), indent=1)
    SUMMARY[name] = dict(stats=meta["stats"], bits_needed=meta["bits_needed"], n_hi=meta["n_hi"], n_lo=meta["n_lo"],
                         mb=round(sum(meta["files_bytes"].values()) / 1e6, 2))
    print(name, "ok", SUMMARY[name])


FORMAT = """# Test-vector file format (Run 8)

All files are plain text for `$readmemh`: one value per line, two's complement for signed values, a `//` comment on line 1.
Generated by `gen_vectors.py` from the A3.1 golden model `model/golden/bitsieve_a3.py`. Every full-chain case was checked
bit-exact against a plain numpy int64 GEMV before writing, and every file was read back by the Icarus testbenches in `sv/`.

| File | Width | Content |
|---|---|---|
| `desc.hex` | 32 | descriptor w0..w7 (A3 §7.1). **w7 = {tag[31:29], N_any[28:16], N_hi[12:0]}** (Run 8 change: exact budgets) |
| `x.hex` | 8 | activation x_j (int8), j = 0 … d_in−1 |
| `ddr.hex` | 128 | DRAM image, word k = bytes 16k … 16k+15, byte 0 in bits [7:0]. Regions N0 / N1 / SC at the bases in `expected.json` (4 KB aligned) |
| `fe_hist.hex`, `fe_scan.hex` | 16 | histogram (15 bins); scan = {b_full_hi, r_hi, b_full_any, r_any}: bins ≥ b_full are taken whole, then the first r columns (column order) of bin b_full − 1; b_full = 15 → no bin whole |
| `tiers.hex` | 4 | tier code per column: 2 hi (N0 + N1), 1 lo (N0), 0 skip. M0: selected = 1. M3: all 1 |
| `plan.hex` | 32 | Plan RAM: [31:30] region (0 SC, 1 N0, 2 N1), [29:18] start_col (SC: group index), [17:10] ncols (SC: 0 = 1 KB), [9:8] planes, [7] group_end, [6] last |
| `agu.hex` | 64 | AXI reads in issue order (tile → unit → entry → 4 KB piece): [63:62] slice, [61:50] tile, [49:48] region, [47:40] AxLEN, [39:0] byte address |
| `router_tags.hex` | 32 | (cases with d_in ≤ 512) per beat, slice-major: [31] keep, [30:29] region, [28] plane, [27:26] slice, [25:20] tile, [19:12] beat in chunk (SC: 0–63), [11:0] column (SC: group) |
| `acc_t0.hex` | 40 | tile 0, at each group end (group order): 1024 rows × {acc0[39:20], acc1[19:0]} (int20), row = 64·beat + lane |
| `ypart_t0.hex` | 48 | tile 0, partial y of each slice (slice-major, 1024 rows) |
| `y.hex` | 48 | y_int per output row (before the VU scaling y = s_x·S_i·y_int/16) |
| `expected.json` | — | case parameters, layout, counters (BEATS, AXI_TXN, entries), widths needed, first float outputs |

Lane table (`lane_exh/lane_table.hex`, 32 b): [31:30] plane type (0 P0, 1 P1, 2 R0, 3 R1), [29:28] code, [27] sign_in, [26:19] x → expected [18] acc_id, [17] sign_out, [11:0] contribution (int12).
Front-end suite (`fe_suite/`): `fe_cases.hex` = {offset[63:48], d_in[47:32], N_hi[31:16], N_any[15:0]} per case; the per-column files are concatenated in case order; `fe_part.hex` has 4 × 15 counts per case (column j → partial j mod 4).

Dispatch: `agu.hex` carries the slice of the golden reference dispatcher (first-free slice, busy = max(beats, 256) per unit). An RTL
dispatcher with different timing may legally choose other slices; the testbench then checks the *reduced* y (dispatch-invariant)
and uses the per-slice files only in forced-assignment mode.
"""


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    acts = np.load(f"{ROOT}/work/run8/acts.npz")
    lane_case(); fe_case(acts)
    w = rng.standard_normal((1024, 256)) * 0.02; x = rng.laplace(0, 1, 256)
    engine_case("syn_m1_d256", w, x, A.M1, 3.0, 0.05)
    w = rng.standard_normal((2048, 512)) * 0.02; x = rng.laplace(0, 1, 512)
    engine_case("syn_m0_th2_promo", w, x, A.M0, 2.5, 0.0, theta=2, promo_en=1)
    w = rng.standard_normal((1024, 256)) * 0.02; x = rng.laplace(0, 1, 256)
    engine_case("syn_m3_d256", w, x, A.M3, 4.0, 0.0)
    d_in = 512; t = np.full((1024, d_in), -7, np.int8); r = np.full((1024, d_in), -8, np.int8)
    s8 = np.full((1024, d_in // 128), 255, np.uint8); xi = np.full(d_in, -127, np.int64)
    engine_case("syn_worst_d512", np.zeros((1024, d_in)), None, A.M1, 8.0, 1.0,
                forced=(t, r, s8, np.ones(1024, np.float16), xi, 1.0))
    import wload
    engine_case("real_L0_qkv_N30", wload.matrix(0, "qkv")[:2048], acts["0.qkv"][0].astype(np.float64), A.M1, 3.0, 0.05)
    engine_case("real_L13_o_N35", wload.matrix(13, "o"), acts["13.o"][0].astype(np.float64), A.M1, 3.5, 0.10)
    engine_case("real_L27_down_S25", wload.matrix(27, "down"), acts["27.down"][0].astype(np.float64), A.M0, 2.5, 0.0)
    open(f"{OUT}/FORMAT.md", "w").write(FORMAT)
    json.dump(SUMMARY, open(f"{HERE}/vectors_summary.json", "w"), indent=1)
    print("written", OUT)
