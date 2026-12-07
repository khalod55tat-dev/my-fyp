"""Run 10 step 2: LM-head study on real Qwen3-0.6B weights and real final hidden states (capture.py).

Reference = FP layers + FP head (log-probs). Every variant applies the BitSieve datapath rules to the tied head (headlib.py).
Layer configs: FP layers (isolates the head), N3.0 layers (thesis point), D4 layers (dense INT4 baseline).
Head variants (x = INT8 per token unless FP):
  FP, A8 (INT8 x, FP W), I8n (nested INT8 = t + r/16, all columns hi; today's A3 head), I4 (dense INT4),
  Hot<k>   : I4 + a STATIC keep-list of k columns at 8 b (columns most often in the per-token top-k on calibration windows 8-23)
  Dyn<p>   : I4 + the per-token top p % columns at 8 b (hardware scan, no skip)    [M1 with N_any = d]
  N3.0..N5.0, S2.0..S3.5 : the layer menu applied to the head (M1 nested / M0 {4,skip})
  2P:<screen>+K : two-pass head. Pass 1 = <screen> over all 151 936 rows; pass 2 recomputes the top-K rows of pass 1 at
                  nested INT8 (I8n) from a row-major INT8 copy (q = 16t + r, 1 B/w) and replaces their logits.
Metrics per set (wiki eval 40 windows, code 12 windows; positions 16, 18, ..., 126):
  KL(P_ref || P_var) in nats, top-1 agreement with the reference argmax, PPL on the true next token,
  for 2P also recall = P(reference argmax is in the pass-1 top-K).
usage (repo root): python3 sim/2026-12-07_run10_lm_head/head.py  -> results.json   (~25-35 min on 2 CPUs)"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import headlib as H
ROOT = H.ROOT; POS = np.arange(16, 127, 2); CH = 112
t0 = time.time(); log = lambda *a: print(round(time.time() - t0), *a, flush=True)

W = H.load_embed(); W4, dW, qst = H.quant_rows(W); log("embed + quant", qst)
WT, W4T, dWT = (np.ascontiguousarray(a.T) for a in (W, W4, dW)); del W, W4, dW

hp = {c: np.load(f"{ROOT}/work/run10/h_{c}.npz") for c in ("FP", "N3.0", "D4")}
# ---- hidden-state statistics + static hot-column list from the calibration windows (wiki 8-23, FP layers)
win = list(hp["FP"]["wiki_win"]); cal = [win.index(w) for w in range(8, 24)]
hc = hp["FP"]["wiki_h"][cal][:, 16:].reshape(-1, H.D); xi, _ = H.actq(hc); v = np.abs(xi)
rms = np.sqrt((hc ** 2).mean(1)); mx = np.abs(hc).max(1)
meanabs = np.abs(hc).mean(0); order = np.argsort(-meanabs)
stats = dict(tokens=int(len(hc)), max_over_rms_median=float(np.median(mx / rms)), max_over_rms_p99=float(np.percentile(mx / rms, 99)),
             top_channels_meanabs=[int(c) for c in order[:8]], top_channel_meanabs_ratio=float(meanabs[order[0]] / np.median(meanabs)),
             energy_share_top16=float((hc[:, order[:16]] ** 2).sum() / (hc ** 2).sum()),
             int8_zero_frac=float((xi == 0).mean()), kurtosis_median=float(np.median(((hc - hc.mean(1, keepdims=True)) ** 4).mean(1) / hc.var(1) ** 2)))
HOT = {}
for k in (16, 64, 128):
    (m,) = H.scan(v, (k,)); freq = m.mean(0); HOT[k] = np.argsort(-freq)[:k]
    stats[f"hot{k}_coverage"] = float(np.take_along_axis(m, np.broadcast_to(HOT[k], (len(m), k)), 1).sum() / m.sum())
log("stats", stats)

SCREENS = ("I4", "S3.0", "S2.5", "S2.0", "N3.0"); KS = (8, 32, 128, 512)
FULL = ["FP", "A8", "I8n", "I4", "Hot16", "Hot64", "Hot128", "Dyn6.25", "Dyn12.5", "Dyn25",
        "N3.0", "N3.5", "N4.0", "N5.0", "S2.0", "S2.5", "S3.0", "S3.5"] + [f"2P:{s}+{k}" for s in SCREENS for k in KS]
SUB = ["FP", "I8n", "I4", "Hot64", "Dyn12.5", "N4.0", "S3.0", "S2.5"] + [f"2P:{s}+{k}" for s in ("I4", "S3.0", "S2.5") for k in KS]
VARS = {"FP": FULL, "N3.0": FULL, "D4": SUB}

def lsm(z):
    z = z - z.max(-1, keepdims=True); return z - np.log(np.exp(z).sum(-1, keepdims=True))

def variants(h, names):
    xi, sx = H.actq(h); xh = (xi * sx).astype(np.float32); v = np.abs(xi); out = {}
    need = set(names)
    if "FP" in need: out["FP"] = h @ WT
    if "A8" in need: out["A8"] = xh @ WT
    L4 = xh @ W4T; Ld = xh @ dWT; out["I4"] = L4; out["I8n"] = L4 + Ld
    for k in (16, 64, 128):
        if f"Hot{k}" in need:
            m = np.zeros(H.D, np.float32); m[HOT[k]] = 1; out[f"Hot{k}"] = L4 + (xh * m) @ dWT
    for p in (6.25, 12.5, 25):
        if f"Dyn{p:g}" in need:
            (m,) = H.scan(v, (int(round(p / 100 * H.D)),)); out[f"Dyn{p:g}"] = L4 + (xh * m) @ dWT
    for o in H.MENU:
        if o in need or any(n.startswith(f"2P:{o}+") for n in need):
            mh, ma = H.masks(xi, o); z = (xh * ma) @ W4T
            if mh.any(): z += (xh * mh) @ dWT
            out[o] = z
    return out

def two_pass(out, n, cache):
    s, K = n[3:].split("+"); K = int(K); Ls = out[s]
    if s not in cache: cache[s] = np.argpartition(-Ls, max(KS), axis=1)[:, :max(KS)]
    # top-K of pass 1 = the K largest among the cached top-512 candidates
    c = cache[s]; cv = np.take_along_axis(Ls, c, 1); idx = np.take_along_axis(c, np.argpartition(-cv, K - 1, axis=1)[:, :K], 1)
    z = Ls.copy(); np.put_along_axis(z, idx, np.take_along_axis(out["I8n"], idx, 1), 1); return z, idx

acc = {}
def add(key, kl, t1, nll, rec=None):
    a = acc.setdefault(key, dict(kl=0.0, t1=0.0, nll=0.0, n=0, rec=0.0)); a["kl"] += kl.sum(); a["t1"] += t1.sum(); a["nll"] += nll.sum(); a["n"] += len(kl)
    if rec is not None: a["rec"] += rec.sum()

for sname in ("wiki", "code"):
    hf = hp["FP"][f"{sname}_h"]; ids = hp["FP"][f"{sname}_ids"]
    keep = [i for i, w in enumerate(hp["FP"][f"{sname}_win"]) if sname == "code" or not (8 <= w < 24)]
    assert list(hp["N3.0"][f"{sname}_win"]) == [hp["FP"][f"{sname}_win"][i] for i in keep]
    href = hf[keep][:, POS].reshape(-1, H.D); tgt = ids[keep][:, POS + 1].reshape(-1)
    hq = {c: hp[c][f"{sname}_h"][:, POS].reshape(-1, H.D) for c in ("N3.0", "D4")}; hq["FP"] = href
    for c0 in range(0, len(href), CH):
        sl = slice(c0, c0 + CH); lref = lsm(href[sl] @ WT); pref = np.exp(lref); aref = lref.argmax(1)
        for cfg in ("FP", "N3.0", "D4"):
            out = variants(hq[cfg][sl], VARS[cfg]); cache = {}
            for n in VARS[cfg]:
                z, idx = two_pass(out, n, cache) if n.startswith("2P:") else (out[n], None)
                lz = lsm(z); kl = (pref * (lref - lz)).sum(1); t1 = (lz.argmax(1) == aref).astype(float)
                nll = -lz[np.arange(len(lz)), tgt[sl]]
                rec = (idx == aref[:, None]).any(1).astype(float) if idx is not None else None
                add(f"{cfg}|{n}|{sname}", kl, t1, nll, rec); del lz
            del out
        log(sname, c0, len(href))

import pickle; pickle.dump(acc, open(f"{ROOT}/work/run10/acc.pkl", "wb"))
res = {}
for k, a in acc.items():
    res[k] = dict(kl=float(a["kl"] / a["n"]), top1=float(a["t1"] / a["n"]), ppl=float(np.exp(a["nll"] / a["n"])), n=int(a["n"]))
    if k.split("|")[1].startswith("2P:"): res[k]["recall"] = float(a["rec"] / a["n"])
json.dump(dict(quant=qst, hstats=stats, hot={k: [int(c) for c in v] for k, v in HOT.items()}, positions="16..126 step 2",
               results=res), open(f"{HERE}/results.json", "w"), indent=1, default=float)
log("done")
