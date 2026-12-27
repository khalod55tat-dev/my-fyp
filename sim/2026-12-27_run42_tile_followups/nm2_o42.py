"""Run 42 E3: the Run-39 NM2 table (one BitSieve unit per rank / DIMM, row slices) redone with an explicit limit of
O outstanding reads per HP port and a range of HP read latencies (BACKLOG tile-height follow-up d).
Run 39 used O = 16 and L = 300 ns; Run 41's RTL showed that at h = 128 (4-beat column reads) 16 outstanding reads no
longer hide the BFM's latency. E2 (calib_bfm.py) checks that the engine model reproduces the RTL; here the same model in
DDR mode (= Run 39 exactly at O 16 / 300 ns, variant R39) is run with the bs_core dispatch order ORD 1 (E2 shows the model needs it to match the RTL) at O in {16, 32} x L in {300, 500, 600} ns.
Engine: nm2_engine.job (Run 39) with nm_cycle42 (DDR mode); token: nm2_token.token (Run 39) with the KV stream given the
same O and L. Qwen3-0.6B real plans (28 layers); Qwen3-8B shapes with proxy activations (7 sampled layers). [sim]
usage (repo root): python3 sim/2026-12-27_run42_tile_followups/nm2_o42.py -> nm2_o42.json"""
import os, sys, json, time
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
R39 = f"{ROOT}/sim/2026-12-25_run39_nm2_ranks"
sys.path.insert(0, HERE); sys.path.insert(0, R39)
import nm_cycle42 as N42
import nm2_engine as E39
E39.NC.sim_matrix_h = N42.sim_matrix_h            # DDR mode is identical to Run 39 (selftest); same call signature
M = E39.M
VARIANTS = {"R39": dict(O=16, L=300, ord=0)}            # = Run 39 exactly (dispatch in plan order)
VARIANTS.update({f"O{O}_L{L}": dict(O=O, L=L, ord=1) for O in (16, 32) for L in (300, 500, 600)})   # + ORD 1 (bs_core)
MODELS = ["Qwen3-0.6B", "Qwen3-8B"]; POINTS = ["N3.0", "D4"]; NS = [1, 8]


def job(a):
    name, point, N, var = a; v = VARIANTS[var]
    E39.CFGS[var] = M.cfg(pen_ns=E39.PEN, desc_prefetch=True, hist_fused=True, O=v["O"], L_ns=v["L"], ord=v["ord"])
    return a, E39.job((name, point, N, "row", var))[1]


if __name__ == "__main__":
    t0 = time.time(); out = {}
    jobs = [(n, p, N, var) for n in MODELS for p in POINTS for N in NS for var in VARIANTS]
    jobs.sort(key=lambda j: -E39.MODELS[j[0]]["H"] / j[2])
    with Pool(2) as pool:
        for i, (a, r) in enumerate(pool.imap_unordered(job, jobs)):
            out["|".join([a[0], a[1], str(a[2]), "row", a[3]])] = r; print(i + 1, len(jobs), a, round(time.time() - t0), flush=True)
    # token model (Run 39 nm2_token with this engine table); KV stream with the same O / L
    import nm2_token as T
    T.E = dict(models=E39.MODELS, results=out); T.MODELS = E39.MODELS
    rows = []
    for var, v in VARIANTS.items():
        T.FIX.update(kv_L_ns=v["L"], kv_O=v["O"])
        for name in MODELS:
            for point in POINTS:
                for N in NS:
                    for ctx in (512, 4096):
                        lk = None if N == 1 else T.DEFAULT_LINK
                        t = T.token(name, point, N, "row", var, ctx, lk)
                        lay = out[f"{name}|{point}|{N}|row|{var}"]["layers"]
                        hs = sorted({g["h"] for l in lay for g in l.values()})
                        rows.append(dict(var=var, O=v["O"], L=v["L"], ord=v["ord"], model=name, point=point, N=N, ctx=ctx,
                                         place="HOST" if N == 1 else "NM-serial", tok_s=t["tok_s"], ms=t["ms"],
                                         eng_layers_ms=t["eng_layers_ms"], br=t["br"], h_values=hs))
    json.dump(dict(variants=VARIANTS, rows=rows, engine={k: dict(head=v["head"], scale=v["scale"],
              layers=[{g: dict(cyc=x["cyc"], h=x["h"], ntu=x["ntu"], pu=x["pu"]) for g, x in l.items()} for l in v["layers"]])
              for k, v in out.items()}), open(f"{HERE}/nm2_o42.json", "w"))
    print("done", round(time.time() - t0), "s")
