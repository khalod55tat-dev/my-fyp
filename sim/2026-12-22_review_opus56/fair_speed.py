"""Architecture review (Opus 5.6): split the 62.2 vs 38.1 tok/s headline into its two parts (tiering vs two-pass head).
Same models as Runs 9 / 11 / 17 (cycle-level engine, op-level VU, nominal DRAM); only the combinations are new. [sim]"""
import os, sys, json, numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.abspath(f"{HERE}/../.."); sys.path.insert(0,f"{ROOT}/model/cycle"); import bitsieve_vu as VU
F=250e6; E=lambda n: json.load(open(f"{ROOT}/sim/2026-12-08_run11_vu_token/engine_{n}.json"))["pfhf"]
h=json.load(open(f"{ROOT}/sim/2026-12-11_run17_head_screen/head_time.json"))["head"]["nominal"]
i8=json.load(open(f"{ROOT}/sim/2026-12-07_run10_lm_head/cycle_results.json"))["head"]["nominal"]["I8n"]["ms"]
FIX=dict(VU.VU_KV260,cmdq=True,tile_stream=True,kv_ports=4,kv_L_ns=300.0); out={}
for ctx in (128,512,2048):
    for lay in ("D4","N3.0","N3.5","S2.5"):
        for hd,ms,K in (("INT8 head",i8,0),("two-pass S2.0+512",h["S2.0"]["ms"],512)):
            r=[VU.token_time(e,dict(FIX,ctx=ctx,p2_K=K),head_cyc=ms*1e-3*F) for e in E(lay)]
            out[f"ctx{ctx}|{lay}|{hd}"]=F/float(np.mean([x[0] for x in r]))
for c in (128,512,2048):
    g=lambda l,hd: out[f"ctx{c}|{l}|{hd}"]; a,b,x,y=g("D4","INT8 head"),g("D4","two-pass S2.0+512"),g("N3.0","INT8 head"),g("N3.0","two-pass S2.0+512")
    print(f"ctx {c}: dense+INT8 {a:.1f}  dense+2pass {b:.1f}  N3.0+INT8 {x:.1f}  N3.0+2pass {y:.1f} | headline {y/a:.2f}x = head {b/a:.2f}x * tiering {y/b:.2f}x; N3.5 tiering {g('N3.5','two-pass S2.0+512')/b:.2f}x")
json.dump(out,open(f"{HERE}/fair_speed.json","w"),indent=1)
