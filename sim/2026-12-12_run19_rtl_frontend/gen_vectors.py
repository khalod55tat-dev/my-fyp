"""Run 19 step 2: test vectors for the first RTL blocks (rtl/bs_frontend.sv + rtl/bs_planner.sv), from the A3.1 golden
model (model/golden/bitsieve_a3.py: front_end, plan, plan_word).
Sets (vectors/<set>/, $readmemh; format in vectors/FORMAT_RUN19.md):
  ci        : the suite cases with d_in <= 512 (quick CI profile)
  suite     : the 44 Run-8 front-end cases (fe_suite) x 5 configurations (M1 th0, M1 th2, M0 th0, M0 th3, M3) = 220 cases
  run8      : the 7 Run-8 full-chain cases with their own descriptors (x.hex, desc.hex) -> checks plan.hex of Run 8 too
  real_mini : real Qwen3-0.6B activations, prompt 'en' last position, layers 0/13/27 x 4 groups x 4 points = 48 cases (in git)
  real      : real activations, 2 prompts x 2 positions x 112 matrices x 4 points = 1 792 cases (work/run19/vectors_real, git-ignored)
Consistency checks against the Run-8 files are asserted (golden tiers == fe_tiers.hex; golden plan == plan.hex).
usage (repo root): python3 sim/2026-12-12_run19_rtl_frontend/gen_vectors.py   (needs work/run19/acts.npz for the real sets)"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
R8 = f"{ROOT}/sim/2026-12-06_run8_golden_vectors/vectors"
POINTS = {"N3.0": (A.M1, 3.0, 0.05), "N3.5": (A.M1, 3.5, 0.10), "S2.5": (A.M0, 2.5, 0.0), "D4": (A.M3, 4.0, 0.0)}

def rd(path):
    return [int(l.split("//")[0], 16) for l in open(path) if l.split("//")[0].strip()]

def q8(x):
    sx = np.abs(x).max() / 127; return np.clip(np.round(x / sx), -127, 127).astype(np.int64)

def write_set(name, cases, outdir):
    """cases: list of dict(name, x (int array), mode, theta, N_hi, N_any)."""
    os.makedirs(outdir, exist_ok=True)
    C, X, TI, H, P, S, PL, meta = [], [], [], [], [], [], [], []
    for c in cases:
        x = np.asarray(c["x"], np.int64); d = len(x); assert d % 128 == 0
        fe = A.front_end(x, c["N_hi"], c["N_any"], c["mode"])
        ent = A.plan(fe["tiers"], c["mode"], c["theta"]); words = [A.plan_word(e) for e in ent]
        xoff, poff = len(X), len(PL)
        u = x & 0xFF
        for a in range(d // 4):
            X.append(int(u[4*a]) | int(u[4*a+1]) << 8 | int(u[4*a+2]) << 16 | int(u[4*a+3]) << 24)
            t = fe["tiers"][4*a:4*a+4]; TI.append(int(t[0]) | int(t[1]) << 2 | int(t[2]) << 4 | int(t[3]) << 6)
        H += [int(v) for v in fe["hist"]]; P += [int(v) for k in range(4) for v in fe["part"][k]]
        S += [int(v) for v in fe["scan"]]; PL += words
        C.append((len(words) << 128) | (poff << 96) | (xoff << 64) | (c["mode"] << 52) | (c["theta"] << 48) | (d << 32) | (c["N_hi"] << 16) | c["N_any"])
        meta.append(dict(name=c["name"], d_in=d, mode=c["mode"], theta=c["theta"], N_hi=c["N_hi"], N_any=c["N_any"], entries=len(words),
                         n_hi=int((fe["tiers"] == 2).sum()), n_sel=int((fe["tiers"] > 0).sum()), scan=[int(v) for v in fe["scan"]]))
    def wr(fn, vals, bits, cmt):
        nd = (bits + 3) // 4
        with open(f"{outdir}/{fn}", "w") as f:
            f.write(f"// {cmt}\n"); f.write("".join(f"{v:0{nd}x}\n" for v in vals))
    wr("cases.hex", C, 160, "per case: [159:128] n_entries [127:96] plan offset [95:64] x word offset [53:52] mode [50:48] theta [47:32] d_in [31:16] N_hi [15:0] N_any")
    wr("x.hex", X, 32, "x, 4 int8 columns per word (column 4a+k in byte k)")
    wr("tiers.hex", TI, 8, "expected tier word: column 4a+k in bits [2k+1:2k] (2 hi, 1 lo, 0 skip)")
    wr("hist.hex", H, 16, "expected histogram, 15 bins per case")
    wr("part.hex", P, 16, "expected partial histograms, 4 x 15 per case (column j -> partial j mod 4)")
    wr("scan.hex", S, 16, "expected scan per case: b_full_hi, r_hi, b_full_any, r_any")
    wr("plan.hex", PL, 32, "expected Plan RAM entries, concatenated in case order")
    json.dump(meta, open(f"{outdir}/cases.json", "w"), indent=0)
    return dict(set=name, cases=len(cases), words=len(X), entries=len(PL), max_entries=max(m["entries"] for m in meta))

summary = []
# ---- suite: Run-8 fe_suite x 5 configurations ----
fc, fx, ft = rd(f"{R8}/fe_suite/fe_cases.hex"), rd(f"{R8}/fe_suite/fe_x.hex"), rd(f"{R8}/fe_suite/fe_tiers.hex")
names = [c["name"] for c in json.load(open(f"{R8}/fe_suite/cases.json"))]
cases = []
for i, w in enumerate(fc):
    off, d, Nh, Na = w >> 48 & 0xFFFF, w >> 32 & 0xFFFF, w >> 16 & 0xFFFF, w & 0xFFFF
    x = np.array([v - 256 if v > 127 else v for v in fx[off:off + d]])
    t8 = A.front_end(x, Nh, Na, A.M1)["tiers"]; assert (t8 == np.array(ft[off:off + d])).all(), names[i]   # = Run 8
    for mode, th, tag in ((A.M1, 0, "M1t0"), (A.M1, 2, "M1t2"), (A.M0, 0, "M0t0"), (A.M0, 3, "M0t3"), (A.M3, 0, "M3")):
        cases.append(dict(name=f"{names[i]}_{tag}", x=x, mode=mode, theta=th, N_hi=Nh if mode == A.M1 else 0, N_any=Na))
summary.append(write_set("suite", cases, f"{HERE}/vectors/suite"))
summary.append(write_set("ci", [c for c in cases if len(c["x"]) <= 512], f"{HERE}/vectors/ci"))   # quick CI subset
# ---- run8: the 7 full-chain cases, own descriptors; check plan.hex ----
cases = []
for cn in sorted(os.listdir(R8)):
    if not os.path.exists(f"{R8}/{cn}/desc.hex"): continue
    dw = rd(f"{R8}/{cn}/desc.hex"); mode, th = dw[0] & 3, dw[0] >> 3 & 7; d = dw[1] & 0xFFFF
    Nh, Na = dw[7] & 0x1FFF, dw[7] >> 16 & 0x1FFF
    x = np.array([v - 256 if v > 127 else v for v in rd(f"{R8}/{cn}/x.hex")])[:d]
    fe = A.front_end(x, Nh, Na, mode); got = [A.plan_word(e) for e in A.plan(fe["tiers"], mode, th)]
    assert got == rd(f"{R8}/{cn}/plan.hex"), cn
    cases.append(dict(name=cn, x=x, mode=mode, theta=th, N_hi=Nh, N_any=Na))
summary.append(write_set("run8", cases, f"{HERE}/vectors/run8"))
# ---- real sets ----
AP = f"{ROOT}/work/run19/acts.npz"
if os.path.exists(AP):
    acts = np.load(AP); mini, full = [], []
    for key in acts.files:
        p, rest = key.split(".", 1); layer = int(rest.split(".")[0])
        for k in range(2):
            xi = q8(acts[key][k].astype(np.float64)); d = len(xi)
            for pn, (mode, B, rh) in POINTS.items():
                Nh, Na = A.budgets(mode, B, rh, d)
                c = dict(name=f"{key}.t{k}.{pn}", x=xi, mode=mode, theta=0, N_hi=Nh, N_any=Na)
                full.append(c)
                if p == "en" and k == 1 and layer in (0, 13, 27): mini.append(c)
    summary.append(write_set("real_mini", mini, f"{HERE}/vectors/real_mini"))
    summary.append(write_set("real", full, f"{ROOT}/work/run19/vectors_real"))
json.dump(summary, open(f"{HERE}/vectors_summary.json", "w"), indent=1); print(json.dumps(summary, indent=1))
