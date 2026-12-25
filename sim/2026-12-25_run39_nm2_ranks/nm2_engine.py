"""Run 39 E1: NM2 engine times, one BitSieve unit per rank / DIMM [sim, cycle-level engine on real Qwen3-0.6B plans].

Each of N units is a KV260-class engine (A3: 4 slices, 250 MHz, 16 outstanding 256-B reads per port) on its own rank /
DIMM data path (DDR4-2400 x64: 19.2 GB/s peak x 0.845 sustained, Run-9 calibrated run-start penalty, 300 ns latency).
Every unit gets the same x and the same plan (same columns), and owns a slice of the rows of every matrix.
Row policies:
  row  : each unit holds ceil(d_out / N) rows (64-row multiple) as n_t tiles of height h <= 1024; all units do the same
         work (balanced by construction; padding only). A column of a tile is h/2 B (2 planes), SC h B per group.
  tile : whole 1 024-row tiles, round robin; a unit runs ceil(n_tiles / N) tiles (o / down with 1 tile: 1 unit busy).
Because the units are independent and get identical (row) or ceil-sized (tile) work, the matrix time of N units = the
time of the busiest unit, which is simulated directly.
Models: Qwen3-0.6B (real activations, work/run9/acts.npz, all 28 layers) and Qwen3-4B / Qwen3-8B (shapes from the
Hugging Face config.json files; PROXY activations = 0.6B activations of the same group and token, concatenated over
consecutive layers and cut to d_in; 7 sampled layers, scaled to the layer count) -> labelled [sim, proxy activations].
LM head pass 1: S2.0 screen planned on a proxy input (layer-27 qkv-input activation, as Run 38), tiles round robin.
usage (repo root): python3 sim/2026-12-25_run39_nm2_ranks/nm2_engine.py [quick] -> nm2_engine.json"""
import os, sys, json, time, math, numpy as np
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, HERE); import nm_cycle as NC
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run9_cycle_model"); import common as M
A = NC.A
PEN = json.load(open(f"{ROOT}/sim/2026-12-07_run9_cycle_model/calib.json"))["pen_ns"]
CFGS = {"run9": M.cfg(pen_ns=PEN, desc_prefetch=True, hist_fused=True),     # Run-9 rule: 3.77 ns per run start
        "flat": M.cfg(pen_ns=0.0, desc_prefetch=True, hist_fused=True)}     # Ramulator check (E2): no run-start loss
MODELS = {   # H, nq, nkv, hd, F, layers, vocab
    "Qwen3-0.6B": dict(H=1024, nq=16, nkv=8, hd=128, F=3072, layers=28, vocab=151936),
    "Qwen3-4B": dict(H=2560, nq=32, nkv=8, hd=128, F=9728, layers=36, vocab=151936),
    "Qwen3-8B": dict(H=4096, nq=32, nkv=8, hd=128, F=12288, layers=36, vocab=151936)}
NS = [1, 2, 4, 8]; POLICIES = ["row", "tile"]; POINTS = {"N3.0": (A.M1, 3.0, 0.05), "D4": (A.M3, 4.0, 0.0)}
TOK = 0
SAMPLE = [0, 4, 9, 13, 18, 22, 27]
if len(sys.argv) > 1 and sys.argv[1] == "quick": MODELS = {"Qwen3-0.6B": MODELS["Qwen3-0.6B"]}; NS = [1, 8]


def shapes(m):
    return {"qkv": ((m["nq"] + 2 * m["nkv"]) * m["hd"], m["H"]), "o": (m["H"], m["nq"] * m["hd"]),
            "gu": (2 * m["F"], m["H"]), "down": (m["H"], m["F"])}


def x_for(name, l, g, d_in):
    a = M.acts(); base = round(l * 27 / (MODELS[name]["layers"] - 1)); parts = []; k = 0
    while sum(len(p) for p in parts) < d_in:
        parts.append(a[f"{(base + k) % 28}.{g}"][TOK].astype(np.float64)); k += 1
    return np.concatenate(parts)[:d_in]


def tiers(x, mode, B, rh):
    xi = np.clip(np.round(x / (np.abs(x).max() / 127)), -127, 127).astype(np.int64)
    Nh, Na = A.budgets(mode, B, rh, len(x)); return A.front_end(xi, Nh, Na, mode)["tiers"]


def split(d_out, N, policy):
    nt = math.ceil(d_out / 1024)
    if policy == "tile": return math.ceil(nt / N), 1024
    rows = math.ceil(d_out / N / 64) * 64; ntu = math.ceil(rows / 1024); h = math.ceil(rows / ntu / 64) * 64
    return ntu, h


def sim(t, mode, d_in, d_out, N, policy, CFG):
    ntu, h = split(d_out, N, policy); pg = NC.matrix_units_h(t, mode, h)
    r = NC.sim_matrix_h(pg, d_in, ntu, h, CFG)
    return dict(cyc=r["t_done"], red_end=r["red_end"], ntu=ntu, h=h, unit_bytes=ntu * NC.unit_bytes(pg),
                pu=r["port_util"], plan_entries=len(A.plan(t, mode)))


def job(args):
    name, point, N, policy, dr = args; CFG = CFGS[dr]; m = MODELS[name]; mode, B, rh = POINTS[point]; sh = shapes(m)
    layers = range(28) if name == "Qwen3-0.6B" else [round(s * (m["layers"] - 1) / 27) for s in SAMPLE]
    lay = []
    for l in layers:
        d = {}
        for g, (d_out, d_in) in sh.items():
            d[g] = sim(tiers(x_for(name, l, g, d_in), mode, B, rh), mode, d_in, d_out, N, policy, CFG)
        lay.append(d)
    # head pass 1: S2.0, tiles round robin (both policies; see README); proxy input
    hx = x_for(name, m["layers"] - 1, "qkv", m["H"]); th = tiers(hx, A.M0, 2.0, 0.0)
    head = sim(th, A.M0, m["H"], m["vocab"], N, "tile", CFG)
    return args, dict(layers=lay, head=head, scale=m["layers"] / len(lay))


if __name__ == "__main__":
    t0 = time.time()
    jobs = [(n, p, N, pol, dr) for n in MODELS for p in POINTS for N in NS for pol in POLICIES for dr in CFGS
            if not (N == 1 and pol == "tile")]
    jobs.sort(key=lambda j: -MODELS[j[0]]["H"] / j[2])
    out = {}
    with Pool(2) as pool:
        for i, (a, r) in enumerate(pool.imap_unordered(job, jobs)):
            out["|".join(map(str, a))] = r; print(i + 1, len(jobs), a, round(time.time() - t0), flush=True)
    for k in [k for k in out if "|1|row|" in k]: out[k.replace("|row|", "|tile|")] = out[k]
    json.dump(dict(models=MODELS, Ns=NS, policies=POLICIES, points=list(POINTS), dram_rules=list(CFGS), tok=TOK, results=out),
              open(f"{HERE}/nm2_engine.json", "w"))
    print("done", round(time.time() - t0), "s")
