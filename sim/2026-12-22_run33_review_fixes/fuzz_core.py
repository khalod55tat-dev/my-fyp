"""Run 33 copy of the review fuzz (sim/2026-12-22_review_opus56/fuzz_core.py; output path via FUZZ_OUT, work dir work/run33). Review (Opus 5.6): randomised end-to-end fuzz of rtl/bs_core.sv against the golden model.
Random d_in, tiles, mode (M0 / M1 / M3), budgets, theta, activation shape, AXI and scratchpad back-pressure, 1- or 2-descriptor chain.
usage (repo root): python3 sim/2026-12-22_review_opus56/fuzz_core.py <vvp binary> <n> [seed0]   -> fuzz_results.txt"""
import os, sys, re, subprocess, numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.abspath(f"{HERE}/../..")
src=open(f"{ROOT}/sim/2026-12-14_run23_astra_port/gen_vectors.py").read().split("rng = np.random.default_rng(1223)")[0]
g={"__file__":f"{ROOT}/sim/2026-12-14_run23_astra_port/gen_vectors.py"}; exec(src,g); A,case=g["A"],g["case"]
binp,n=sys.argv[1],int(sys.argv[2]); s0=int(sys.argv[3]) if len(sys.argv)>3 else 0
W=f"{ROOT}/work/run33/fuzz"; os.makedirs(W,exist_ok=True); bad=0; tag=os.path.basename(binp)
for i in range(s0,s0+n):
    r=np.random.default_rng(5600+i); d=128*int(r.integers(1,9)); nt=int(r.integers(1,4)); mode=[A.M0,A.M1,A.M1,A.M3][r.integers(4)]
    kind=["laplace","outlier","zero","const","sparse","uniform"][r.integers(6)]
    x={"laplace":r.laplace(0,25,d),"outlier":np.where(r.random(d)<.02,r.choice([-127,127],d),r.normal(0,3,d)),"zero":np.zeros(d),
       "const":np.full(d,int(r.integers(-127,128))),"sparse":np.where(r.random(d)<.15,r.integers(-127,128,d),0),"uniform":r.integers(-127,128,d)}[kind]
    x=np.clip(np.round(x),-127,127).astype(np.int64); Na=int(r.integers(1,d+1)); Nh=int(r.integers(0,Na+1)) if mode==A.M1 else 0
    if mode==A.M3: Na=d
    if r.random()<.1: Na=d; Nh=d if mode==A.M1 else 0
    th=int(r.integers(0,4)) if r.random()<.4 else 0
    sys.stdout=open(os.devnull,"w"); st=case(f"f{i}",1024*nt,d,mode,x,Nh,Na,theta=th,seed=i,outdir=W); sys.stdout=sys.__stdout__
    a=[f"+SEED={i+1}",f"+PAR={r.integers(25,101)}",f"+PRV={r.integers(30,101)}","+LMIN=10",f"+LMAX={r.integers(20,400)}",f"+YBP={r.integers(0,60)}"]+(["+CHAIN"] if r.random()<.5 else [])
    o=subprocess.run(["vvp","-n",binp,f"+CASE={W}/f{i}"]+a,capture_output=True,text=True).stdout
    l=[z for z in o.splitlines() if z.startswith("tb_core23 ") or "TIMEOUT" in z]; ok=bool(l) and l[-1].rstrip().endswith("PASS"); bad+=not ok
    open(os.environ.get("FUZZ_OUT",f"{HERE}/fuzz_results.txt"),"a").write(f"{tag} f{i} d_in {d} tiles {nt} mode {mode} N_hi {Nh} N_any {Na} theta {th} x {kind} entries {st['entries']} {' '.join(a)} -> {'PASS' if ok else 'FAIL'}\n")
    if not ok: print(i,o[-1200:],flush=True)
print(tag,"done",n,"bad",bad)
