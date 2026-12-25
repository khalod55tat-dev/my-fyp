"""Run 39 E2: Ramulator 2.1 check of one unit's DDR4 read stream at row-slice heights h = 1024 / 512 / 256 / 128
[sim, Ramulator 2.1 + real Qwen3-0.6B plans]. Does the Run-9 DRAM rule (bytes / (0.845 x peak) + 3.77 ns per run
start) still hold when a unit holds fewer rows (columns of h/2 B instead of 512 B)?
Stream: layer 0 / 13 / 27 matrices (qkv, o, gate;up, down) of token 0, one tile each, N3.0 and dense INT4, 64-B reads
in plan order; layout per tile: SC region (h B per group), N0 region, N1 region (h/2 B per column each, A3 §5).
DRAM: DDR4-2400R, 8 Gb x8 chips, 64-b channel = one rank's data path, FR-FCFS, open row, MOP4CLXOR map (Run 3's
best map for DDR4 x64), LoadStoreTrace front-end (keeps the queue full -> bandwidth-bound, latency not modelled).
Needs Ramulator 2.1 built in /home/claude/ram/ramulator2 (git clone + cmake; python package in its python/ folder).
usage (repo root): python3 sim/2026-12-25_run39_nm2_ranks/ram_check.py -> ram_check.json"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, HERE); import nm_cycle as NC
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run9_cycle_model"); import common as M
sys.path.insert(0, os.environ.get("RAMULATOR_PY", "/home/claude/ram/ramulator2/python"))
A = NC.A
PEN = json.load(open(f"{ROOT}/sim/2026-12-07_run9_cycle_model/calib.json"))["pen_ns"]
POINTS = {"N3.0": (A.M1, 3.0, 0.05), "D4": (A.M3, 4.0, 0.0)}
HS = [1024, 512, 256, 128]; LAYERS = [0, 13, 27]
WORK = f"{ROOT}/work/run39"; os.makedirs(WORK, exist_ok=True)


def stream(point, h):
    mode, B, rh = POINTS[point]; addrs = []; nbytes = 0; runs = 0; base = 0
    for l in LAYERS:
        for g in M.GROUPS:
            d_out, d_in = M.SHAPE[g]
            x = M.acts()[f"{l}.{g}"][0].astype(np.float64)
            xi = np.clip(np.round(x / (np.abs(x).max() / 127)), -127, 127).astype(np.int64)
            Nh, Na = A.budgets(mode, B, rh, d_in); t = A.front_end(xi, Nh, Na, mode)["tiers"]
            ng = d_in // A.G; reg = {A.REG_SC: base, A.REG_N0: base + ng * h, A.REG_N1: base + ng * h + d_in * h // 2}
            for e in A.plan(t, mode):
                if e[0] == A.REG_SC: a0, nb = reg[A.REG_SC] + e[1] * h, h
                else: a0, nb = reg[e[0]] + e[1] * h // 2, e[2] * h // 2
                addrs.append(np.arange(a0, a0 + nb, 64, dtype=np.int64)); nbytes += nb; runs += 1
            base += ng * h + 2 * d_in * h // 2; base = (base + 4095) // 4096 * 4096
    return np.concatenate(addrs), nbytes, runs


def ramulator(path):
    import ramulator as R
    fe = R.frontend.LoadStoreTrace(clock_ratio=1, path=path)
    d = R.dram.DDR4(org_preset="DDR4_8Gb_x8", timing_preset="DDR4_2400R", channel_width=64)
    c = R.controller.GenericDDR(dram=d, scheduler=R.scheduler.FRFCFS(), refresh_manager=R.refresh_manager.AllBank(),
                                row_policy=R.row_policy.Open(), addr_mapper=R.addr_mapper.MOP4CLXOR())
    m = R.memory_system.GenericDRAM(clock_ratio=1, controllers=[c], channel_mapper=R.channel_mapper.CacheLineInterleave())
    s = R.Simulation(fe, m); s.run(); st = s.stats["memory_system"]["controller"]
    return {k: st[k] for k in ("cycles", "num_read_reqs", "row_hits", "row_misses", "row_conflicts")}


if __name__ == "__main__":
    out = {}
    for p in POINTS:
        for h in HS:
            a, nb, runs = stream(p, h); path = f"{WORK}/trace_{p}_{h}.txt"
            with open(path, "w") as f: f.write("\n".join("LD " + s for s in map(str, a.tolist())) + "\n")
            r = ramulator(path); t_ns = r["cycles"] / 1.2           # DDR4-2400: 1.2 GHz command clock
            eff = nb / (t_ns * 19.2)                                 # fraction of 19.2 GB/s peak
            t_model = nb / (19.2 * 0.845) + runs * PEN               # Run-9 DRAM rule, ns
            out[f"{p}|{h}"] = dict(bytes=nb, runs=runs, reqs=len(a), ram_ns=t_ns, ram_eff=eff, model_ns=t_model,
                                   model_eff=nb / (t_model * 19.2), bytes_per_run=nb / runs, **r)
            print(p, h, nb, runs, round(eff, 4), round(nb / (t_model * 19.2), 4), flush=True)
            os.remove(path)
    json.dump(out, open(f"{HERE}/ram_check.json", "w"), indent=1)
