"""Run 17 step 1: capture the head inputs of the COMPLETE A3 decode path (all blocks at spec, as Run-16 E3) once, so that
many LM-head screens can be scored on the same h without re-running the 28 layers.
Spec path: N3.0 engine (hardware weight format, Run-15 fp32-emulated integer GEMV) + §7.5 VU + K smoothing alpha 1.
Text = Run-15/16 windows (WikiText-2 tokens 3072-4607 as 3 x 512, numpy source tokens 0-511).
Writes work/run17/<window>_{hn,hf}.npy (git-ignored): hn = VU final RMSNorm of the spec h (fp32, the head input),
hf = FP-model final normed hidden (reference logits = hf @ E^T).
usage (repo root): python3 sim/2026-12-11_run17_head_screen/capture.py   (~12 min, ~4.5 GB)"""
import sys, os, time, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
R15 = f"{ROOT}/sim/2026-12-10_run15_vu_formats"; sys.path.insert(0, R15)
import hwlin as H, importlib.util as IU
S15 = IU.module_from_spec(IU.spec_from_file_location('study15', f'{R15}/study.py')); S15.__spec__.loader.exec_module(S15)
from hwlin import Q, V
OUT = f"{ROOT}/work/run17"

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); Q.load(f"{ROOT}/models/qwen3-0.6b"); S15.ksm(1.0); V.set_format("fp32", ksm=True)
    info = {}
    for name, ids in S15.windows():
        t0 = time.time(); hf = Q.hidden(ids[None])[0]
        with np.errstate(all="ignore"): h, _ = H.hidden_spec(ids, H.lin_spec)
        hn = V.rmsnorm(h, Q.W["norm"])
        np.save(f"{OUT}/{name}_hn.npy", hn.astype(np.float32)); np.save(f"{OUT}/{name}_hf.npy", hf.astype(np.float32))
        np.save(f"{OUT}/{name}_ids.npy", np.asarray(ids)); info[name] = dict(n=int(len(ids)), sec=round(time.time() - t0))
        print(name, info[name], flush=True)
    info["numpy"] = np.__version__
    json.dump(info, open(f"{HERE}/capture_info.json", "w"), indent=1)
