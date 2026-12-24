"""Run 37: cycle analysis of bs_vu_norm and what it means for the token time.

Inputs: sv_results_icarus.txt / sv_results_verilator.txt (JOB lines of the FAULT-0 runs, cycles start -> done [sim]),
model/cycle/bitsieve_vu.py (Run-11 op-level VU model). Outputs: analysis.json, tables.md.
Token baseline: 62.2 tok/s at context 512 (Run 17, [sim] cycle model, VU op-level). Deltas are [est]: measured RTL cycles of
the RMSNorm jobs replace the Run-11 model's RMSNorm cycles, everything else unchanged, VU not overlapped with the engine.
usage (repo root): python3 sim/2026-12-24_run37_vu_rmsnorm/analyse.py
"""
import json, os, re, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, "../.."))
sys.path.insert(0, os.path.join(R, "model/cycle"))
import bitsieve_vu as bv

F = 250e6; TOK0 = 62.2; LAYERS = 28


def jobs(path):
    out = {}; case = None; cur = []
    for l in open(path):
        m = re.match(r"JOB (\d+) n_vec (\d+) nbeat (\d+) cycles (\d+)", l)
        if m: cur.append(tuple(int(x) for x in m.groups()[1:])); continue
        m = re.match(r"(PASS|FAIL) vectors/(\S+):.*\(FAULT (\d+)\)", l)
        if m:
            if m.group(3) == "0": out[m.group(2)] = dict(verdict=m.group(1), jobs=cur)
            cur = []
    return out


def formula(nv, nb): return 8 * nb + nv * nb + 89 + 11 * nv          # fitted on two real shapes, checked on all jobs


if __name__ == "__main__":
    ji = jobs(os.path.join(H, "sv_results_icarus.txt")); jv = jobs(os.path.join(H, "sv_results_verilator.txt"))
    same = all(ji[c]["jobs"] == jv[c]["jobs"] for c in ji)
    alljobs = [j for c in ji for j in ji[c]["jobs"]]
    err = [c - formula(nv, nb) for nv, nb, c in alljobs]
    real = ji["real"]["jobs"]
    big = [c for nv, nb, c in real if nv == 1][0]; heads = [c for nv, nb, c in real if nv == 8][0]
    layer_rtl = 2 * big + 3 * heads                                       # input norm, post-attn norm, q (2 jobs), k
    v = bv.VU_KV260; m = bv.QWEN3
    model_big = bv.passes(m["H"], 2, v, red=True); model_heads = bv.passes((m["nq"] + m["nkv"]) * m["hd"], 2, v, red=True)
    layer_model = 2 * model_big + model_heads
    final_model = bv.passes(m["H"], 3, v, red=True) - bv.passes(m["H"], 1, v)   # final norm without its quantise pass
    sq = lambda nb: 8 * nb                                                # SQ issue cycles of one job
    fused_big = big - sq(64); fused_heads = heads - sq(8)                 # SQ pass fused into the producing pass [est]
    layer_fused = 2 * fused_big + 3 * fused_heads
    tok_cyc = F / TOK0
    res = {}
    for name, lay, fin in (("model_run11", layer_model, final_model), ("rtl_standalone", layer_rtl, big), ("rtl_fused_sq", layer_fused, fused_big)):
        cyc = LAYERS * lay + fin
        res[name] = dict(per_layer=int(lay), per_token=int(cyc), ms=cyc / F * 1e3)
    for name in ("rtl_standalone", "rtl_fused_sq"):
        d = res[name]["per_token"] - res["model_run11"]["per_token"]
        res[name]["delta_cycles"] = int(d); res[name]["tok_s"] = F / (tok_cyc + d)
        res[name]["share_of_token"] = res[name]["per_token"] / (tok_cyc + d)
    out = dict(icarus_eq_verilator=same, verdicts={c: (ji[c]["verdict"], jv[c]["verdict"]) for c in ji},
               n_jobs=len(alljobs), formula="8*nbeat + n_vec*nbeat + 89 + 11*n_vec", formula_err_max=int(np.max(np.abs(err))),
               real_job_cycles=dict(d1024_one_vector=big, d128_eight_heads=heads),
               model_job_cycles=dict(d1024=int(model_big), heads24=int(model_heads)),
               bus_bound_one_vector=2 * 64, token=res,
               order=json.load(open(os.path.join(H, "order.json"))))
    json.dump(out, open(os.path.join(H, "analysis.json"), "w"), indent=1)
    t = ["# Run 37 tables (bs_vu_norm)", "",
         "| Job | n_vec x d | cycles [sim] | formula | Run-11 model |", "|---|---|---|---|---|",
         f"| input / post-attention norm | 1 x 1 024 | {big} | {formula(1, 64)} | {int(model_big)} |",
         f"| q or k head norms | 8 x 128 | {heads} | {formula(8, 8)} | {int(model_heads)} (all 24 heads) |", "",
         "| Per token (28 layers + final norm) | RMSNorm cycles | ms | tok/s at ctx 512 |", "|---|---|---|---|"]
    for name, lab in (("model_run11", "Run-11 op-level model [sim]"), ("rtl_standalone", "RTL as built [sim cycles, est token]"),
                      ("rtl_fused_sq", "RTL, SQ pass fused into the producer [est]")):
        r = res[name]; t.append(f"| {lab} | {r['per_token']:,} | {r['ms']:.3f} | {r.get('tok_s', TOK0):.2f} |")
    open(os.path.join(H, "tables.md"), "w").write("\n".join(t) + "\n")
    print(json.dumps(out, indent=1)[:2500])
