"""Architecture review (Opus 5.6): two missing baselines for contribution C1, on real Qwen3-0.6B with the Run-7 harness.
 (a) dense INT4 RTN at group sizes 128 / 64 / 32 (bits per weight incl. 8-b scales: 4.06 / 4.125 / 4.25);
 (b) N3.0 / S3.0 with a STATIC column choice (same column counts, ranked by mean |x_int8| on the calibration windows)
     against the per-token hardware scan. LM head FP, INT8 per-token activations, 8 wiki + 4 code windows. [meas]"""
import os, sys, json, time, numpy as np
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.abspath(f"{HERE}/../..")
sys.path.insert(0,f"{ROOT}/sim/2026-12-06_run7_qwen3_perlayer"); import run7lib as L
from tokenizers import Tokenizer
Q=L.Q; Q.load(f"{ROOT}/models/qwen3-0.6b"); t0=time.time()
tk=Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
import numpy.lib._function_base_impl as fb
w=np.array(tk.encode(open(f"{ROOT}/work/data/wt_full.txt",encoding="utf-8").read()).ids); c=np.array(tk.encode(open(fb.__file__,encoding="utf-8").read()).ids)
seq=np.concatenate([w[:1024].reshape(8,128),c[:512].reshape(4,128)]); cal=w[1024:3072].reshape(16,128)
out={}; P=f"{HERE}/quality_baselines.json"
def rec(n,m): out[n]={k:round(v,4) for k,v in m.items()}; print(n,out[n],round(time.time()-t0),flush=True); json.dump(out,open(P,"w"),indent=1)
nll=L.build_ref(seq); rec("FP",{"ppl_wiki":float(np.exp(nll[:8].mean())),"ppl_code":float(np.exp(nll[8:].mean()))})
def evalfn(fn):
    old=L.make_linear; L.make_linear=lambda cfg: fn
    try: return L.metrics({})
    finally: L.make_linear=old
# calibration: mean |x_int8| per column and matrix group input
stat={}
def capt(x,w_,name):
    xi,_=L.actq(x); s=stat.setdefault(name,[0.0,0]); s[0]=s[0]+np.abs(xi[:]).sum(0); s[1]+=len(xi); return x@w_
for i in range(0,16,2): Q.hidden(cal[i:i+2],capt)
rank={n:np.argsort(-(s[0]/s[1]),kind="stable") for n,s in stat.items()}
def rtn(w_,g,bits=4):
    q=2**(bits-1)-1; din,dout=w_.shape; wg=w_.reshape(din//g,g,dout); s=np.abs(wg).max(1,keepdims=True)/q; s[s==0]=1e-8
    return (np.clip(np.round(wg/s),-q,q)*s).reshape(din,dout).astype(np.float32)
cache={}
def dense(g,bits):
    cache.clear()
    def f(x,w_,name):
        if name not in cache: cache[name]=rtn(w_,g,bits)
        xi,sx=L.actq(x); return (xi*sx).astype(np.float32)@cache[name]
    return f
def static(opt):
    ts,B,r=L.MENU[opt]
    def f(x,w_,name):
        xi,sx=L.actq(x); xh=(xi*sx).astype(np.float32); d=x.shape[1]; o=rank[name]; W4,W8=L.deq(name,w_,True)
        if ts=="T4S": n=o[:int(round(B/4*d))]; return xh[:,n]@W4[n]
        ff=B/(4+4*r); nh,na=int(round(r*ff*d)),int(round(ff*d)); return xh[:,o[:nh]]@W8[o[:nh]]+xh[:,o[nh:na]]@W4[o[nh:na]]
    return f
per=lambda opt: L.metrics(L.full({g:opt for g in L.GROUPS}))
rec("dense INT4 G128 (project baseline, 4.06 b/w)",per("I4")); rec("N3.0 per-token scan (project point)",per("N3.0"))
rec("N3.0 static columns",evalfn(static("N3.0"))); rec("S3.0 per-token scan",per("S3.0")); rec("S3.0 static columns",evalfn(static("S3.0")))
L.QC.clear()
rec("dense INT4 G64 (4.125 b/w)",evalfn(dense(64,4))); rec("dense INT4 G32 (4.25 b/w)",evalfn(dense(32,4))); rec("dense INT3 G32 (3.25 b/w)",evalfn(dense(32,3)))
