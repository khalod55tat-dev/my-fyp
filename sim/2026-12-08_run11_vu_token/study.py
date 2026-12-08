"""Run 11 step 2: whole decode-token time on the KV260 = engine (Run-9 cycle model, real Qwen3-0.6B plans, engine_*.json)
+ VU passes + attention/KV traffic + PicoRV32 firmware + LM head (model/cycle/bitsieve_vu.py, op-level) -> results.json.
E1 configurations at ctx 512: A3.1 as specified vs with all Run-11 fixes
E2 fix ladder (cumulative) for N3.0 + two-pass head and dense INT4 + INT8 head
E3 context sweep 128..4096, KV via HPC0 (A3.1) vs via the 4 engine HP ports
E4 VU sizing: element lanes E x MAC array M (ctx 512 and 2048)
E5 KV-cache precision (INT8 vs INT4), time only
E6 scratchpad peak vs context
E7 A7-Lite (Run-9 engine totals + an A7-Lite VU), Qwen3-0.6B for comparison only
usage (repo root): python3 sim/2026-12-08_run11_vu_token/study.py   (~10 s)"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/cycle"); import bitsieve_vu as V
F = 250e6
ENG = {p: json.load(open(f"{HERE}/engine_{p}.json")) for p in ("D4", "N3.0", "N3.5", "S2.5")}
H10 = json.load(open(f"{ROOT}/sim/2026-12-07_run10_lm_head/cycle_results.json"))["head"]["nominal"]
HEAD = {"INT8": (H10["I8n"]["ms"], 0), "INT4": (H10["I4"]["ms"], 0), "2P": (H10["N3.0"]["ms"], 128)}   # pass-1 ms, K
CONF = {"D4+INT8": ("D4", "INT8"), "D4+INT4": ("D4", "INT4"), "D4+2P": ("D4", "2P"), "N3.0+INT8": ("N3.0", "INT8"),
        "N3.0+2P": ("N3.0", "2P"), "N3.5+2P": ("N3.5", "2P"), "S2.5+2P": ("S2.5", "2P")}
A31 = dict(V.VU_KV260)                                                     # A3.1 as specified (HPC0, no overlaps)
FIX = dict(A31, cmdq=True, tile_stream=True, kv_ports=4, kv_L_ns=300.0)    # all Run-11 fixes (engine variant pfhf)
def tok(conf, v, ev="base"):
    pt, hd = CONF[conf]; ms_h, K = HEAD[hd]; vv = dict(v, p2_K=K); res = []
    for eng in ENG[pt][ev]:
        T, br = V.token_time(eng, vv, head_cyc=ms_h * 1e-3 * F); res.append((T, br))
    T = np.mean([r[0] for r in res]); br = {k: float(np.mean([r[1][k] for r in res])) / F * 1e3 for k in res[0][1]}
    return dict(ms=T / F * 1e3, tok_s=F / T, br_ms=br)
out = {"assumptions": {k: v for k, v in A31.items()}, "fix": {k: v for k, v in FIX.items()}}
# E1
out["E1"] = {c: dict(a31=tok(c, A31), fixed=tok(c, FIX, "pfhf"), engine_only_ms=float(np.mean(
    [sum(m["total"] for l in e for m in l.values()) for e in ENG[CONF[c][0]]["base"]])) / F * 1e3 + HEAD[CONF[c][1]][0]) for c in CONF}
# E2 ladder
lad = [("A3.1 as specified (VU on HPC0, firmware per command)", dict(), "base"),
       ("+ descriptor prefetch", dict(), "pf"), ("+ histogram filled by the VU quantise pass", dict(), "pfhf"),
       ("+ tile-streamed VU post-processing", dict(tile_stream=True), "pfhf"),
       ("+ VU command queue (firmware off the critical path)", dict(tile_stream=True, cmdq=True), "pfhf"),
       ("+ KV cache read through the 4 engine HP ports", dict(tile_stream=True, cmdq=True, kv_ports=4, kv_L_ns=300.0), "pfhf")]
out["E2"] = {c: [dict(step=n, **tok(c, dict(A31, **kw), ev)) for n, kw, ev in lad] for c in ("N3.0+2P", "D4+INT8", "D4+INT4")}
# E3 context sweep
CTX = [128, 256, 512, 1024, 2048, 4096]
out["E3"] = {path: {c: [tok(c, dict(FIX, ctx=L, **({} if path == "4HP" else dict(kv_ports=1, kv_L_ns=400.0))), "pfhf")["tok_s"]
                        for L in CTX] for c in ("D4+INT8", "D4+INT4", "N3.0+INT8", "N3.0+2P", "S2.5+2P")} for path in ("4HP", "HPC0")}
out["E3"]["ctx"] = CTX
out["E3"]["attn_ms_per_token"] = {path: [V.attention(dict(FIX, ctx=L, **({} if path == "4HP" else dict(kv_ports=1, kv_L_ns=400.0))))["total"] * 28 / F * 1e3 for L in CTX] for path in ("4HP", "HPC0")}
# E4 VU sizing
out["E4"] = {str(L): {f"E{E}_M{Mm}": tok("N3.0+2P", dict(FIX, E=E, M=Mm, ctx=L), "pfhf")["tok_s"]
                       for E in (4, 8, 16, 32, 64) for Mm in (32, 64, 128, 256)} for L in (512, 2048)}
# E5 KV precision
out["E5"] = {f"kv{b}_M{Mm}": [tok("N3.0+2P", dict(FIX, ctx=L, kv_bits=b, M=Mm), "pfhf")["tok_s"] for L in CTX] for b in (8, 4) for Mm in (128, 256)}
# E6 scratchpad
out["E6"] = {str(L): dict(buffered=V.scratchpad_bytes(dict(FIX, ctx=L)), online256=V.scratchpad_bytes(dict(FIX, ctx=L), online_block=256)) for L in CTX}
# E7 A7-Lite
r9 = json.load(open(f"{ROOT}/sim/2026-12-07_run9_cycle_model/results.json"))["E5"]
zero = [{g: dict(total=0.0, red_end=[0.0]) for g in ("qkv", "o", "gu", "down")} for _ in range(28)]
e7 = {}
for p in ("D4", "N3.0"):
    for L in (128, 512):
        vv = dict(V.VU_A7, ctx=L, p2_K=0); T, br = V.token_time(zero, vv)
        ms = r9[p]["ms"] + r9[p]["lm_int8_ms"] + T / vv["f"] * 1e3
        e7[f"{p}|ctx{L}"] = dict(engine_ms=r9[p]["ms"] + r9[p]["lm_int8_ms"], vu_ms=T / vv["f"] * 1e3, tok_s=1e3 / ms,
                                 attn_ms=br["attention"] / vv["f"] * 1e3, bound=V.attention(vv)["bound"])
out["E7"] = e7
out["per_layer_steps_us"] = {"a31": [(p, n, c / F * 1e6) for p, n, c, ts in V.vu_steps(A31)],
                            "fixed": [(p, n, c / F * 1e6) for p, n, c, ts in V.vu_steps(FIX)]}
json.dump(out, open(f"{HERE}/results.json", "w"), indent=1, default=float)
for c in CONF: print(c, {k: round(out["E1"][c][k]["tok_s"], 1) for k in ("a31", "fixed")}, round(out["E1"][c]["engine_only_ms"], 2))
for c, rows in out["E2"].items(): print(c, [round(r["tok_s"], 1) for r in rows])
print("ctx", CTX); [print(path, c, [round(x, 1) for x in v]) for path in ("4HP", "HPC0") for c, v in out["E3"][path].items()]
print(out["E3"]["attn_ms_per_token"]); print(out["E7"]); print(out["E1"]["N3.0+2P"]["a31"]["br_ms"], out["E1"]["N3.0+2P"]["fixed"]["br_ms"])
