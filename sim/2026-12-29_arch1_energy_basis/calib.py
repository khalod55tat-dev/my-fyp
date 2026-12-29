"""second moments -> work/arch1/moments.npz, and how concentrated the activation energy is in different bases (energy.json)
usage: python3 calib.py   (about 6 min, 3 GB)"""
from ebasis import *
if __name__ == "__main__":
    t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); ev, cal = texts(); print("calib", cal.shape, flush=True)
    S, n = collect(cal); np.savez(f"{WK}/moments.npz", **S); print("moments", n, "tokens", round(time.time() - t0), "s", flush=True)
