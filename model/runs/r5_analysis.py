"""Run 5 analysis: held-out (2-fold) gains of the per-matrix allocator, footprint-capped plans, ranking stability.
Reads results_run5_{A,B,J}.json; writes r5_summary.json and prints markdown tables."""
import json, numpy as np
import r5_holdout as H
D = H.load_all()
def kl(key, h): return D[key][f"kl_{h}"]
def t1(key, h): return D[key][f"top1_{h}"]
other = {"h0": "h1", "h1": "h0"}
UNI = {2.0: ["S2.0"], 2.5: ["S2.5"], 3.0: ["S3.0", "N3.0"], 3.5: ["S3.5", "N3.5"]}
S = {"budget": {}, "caps": {}, "stability": {}}
print("| B | best uniform (H0/H1) | type: in-sample → held-out | layer: in-sample → held-out | Run-4 style (fit all 24) layer |")
for B, us in UNI.items():
    # best uniform chosen per half (a uniform format has no fitted parameters)
    ub = {h: min(kl(f"U|{o}", h) for o in us) for h in ("h0", "h1")}
    row = {"uniform": ub}
    for kind in ("type", "layer"):
        ins = {h: kl(f"J|{kind}|{h}|B{B}|cap8.0", h) for h in ("h0", "h1")}
        ho = {h: kl(f"J|{kind}|{h}|B{B}|cap8.0", other[h]) for h in ("h0", "h1")}     # fitted on h, tested on the other half
        # held-out gain: plan fitted on h vs best uniform on the other half
        g = np.mean([ho[h] / ub[other[h]] - 1 for h in ("h0", "h1")])
        gi = np.mean([ins[h] / ub[h] - 1 for h in ("h0", "h1")])
        row[kind] = dict(insample=ins, heldout=ho, gain_heldout=float(g), gain_insample=float(gi),
                         top1_heldout=float(np.mean([t1(f"J|{kind}|{h}|B{B}|cap8.0", other[h]) for h in ("h0", "h1")])),
                         bits=D[f"J|{kind}|h0|B{B}|cap8.0"]["b"], store={h: D[f"J|{kind}|{h}|B{B}|cap8.0"]["store"] for h in ("h0", "h1")})
    row["all_layer"] = dict(kl_all=kl(f"J|layer|all|B{B}|cap8.0", "all"), kl_h0=kl(f"J|layer|all|B{B}|cap8.0", "h0"), kl_h1=kl(f"J|layer|all|B{B}|cap8.0", "h1"))
    row["uniform_top1"] = float(np.mean([max(t1(f"U|{o}", h) for o in us) for h in ("h0", "h1")]))
    S["budget"][B] = row
    f = lambda d: f"{d['h0']:.4f}/{d['h1']:.4f}"
    print(f"| {B} | {f(ub)} | {f(row['type']['insample'])} → {f(row['type']['heldout'])} ({row['type']['gain_heldout']*100:+.1f} %) "
          f"| {f(row['layer']['insample'])} → {f(row['layer']['heldout'])} ({row['layer']['gain_heldout']*100:+.1f} %; in-sample {row['layer']['gain_insample']*100:+.1f} %) "
          f"| {row['all_layer']['kl_all']:.4f} |")
print("\nfootprint caps (layer plans, fitted on one half, tested on the other)")
for B, caps in ((3.0, (4.0, 4.5, 5.0, 5.5, 6.0, 8.0)), (3.5, (4.0, 5.0, 8.0))):
    for c in caps:
        ks = {h: f"J|layer|{h}|B{B}|cap{c}" for h in ("h0", "h1")}
        ho = float(np.mean([kl(ks[h], other[h]) for h in ("h0", "h1")]))
        ins = float(np.mean([kl(ks[h], h) for h in ("h0", "h1")]))
        st = float(np.mean([D[ks[h]]["store"] for h in ("h0", "h1")])); b = float(np.mean([D[ks[h]]["b"] for h in ("h0", "h1")]))
        nn = float(np.mean([sum(1 for o in D[ks[h]]["assign"].values() if o.startswith("N")) for h in ("h0", "h1")]))
        S["caps"][f"{B}|{c}"] = dict(B=B, cap=c, heldout=ho, insample=ins, store=st, bits=b, n_nested=nn,
                                     top1=float(np.mean([t1(ks[h], other[h]) for h in ("h0", "h1")])))
        print(f"B={B} cap={c}: held-out KL {ho:.4f} (in-sample {ins:.4f}), stored {st:.2f} b/w, fetched {b:.3f} b/w, nested matrices {nn:.1f}/48")
# stability
A0 = []; A1 = []
for o in H.OPTS:
    for t in H.TY: A0.append(D[f"A|{H.SH[t]}|{o}"]["kl_h0"]); A1.append(D[f"A|{H.SH[t]}|{o}"]["kl_h1"])
P0 = []; P1 = []
for l in range(12):
    for t in H.TY: P0.append(D[f"B|{l}|{H.SH[t]}|S2.0"]["kl_h0"]); P1.append(D[f"B|{l}|{H.SH[t]}|S2.0"]["kl_h1"])
def spear(a, b):
    ra = np.argsort(np.argsort(a)); rb = np.argsort(np.argsort(b)); return float(np.corrcoef(ra, rb)[0, 1])
S["stability"] = dict(menu_spearman=spear(A0, A1), probe_spearman=spear(P0, P1),
                      menu_maxrel=float(np.max(np.abs(np.array(A0) / np.array(A1) - 1))),
                      probe_maxrel=float(np.max(np.abs(np.array(P0) / np.array(P1) - 1))))
agree = {}
for B in UNI:
    a0 = D[f"J|layer|h0|B{B}|cap8.0"]["assign"]; a1 = D[f"J|layer|h1|B{B}|cap8.0"]["assign"]
    agree[B] = sum(a0[k] == a1[k] for k in a0) / len(a0)
    t0 = D[f"J|type|h0|B{B}|cap8.0"]["assign"]; t1_ = D[f"J|type|h1|B{B}|cap8.0"]["assign"]
    agree[f"type{B}"] = sum(t0[k] == t1_[k] for k in t0) / 4
S["stability"]["plan_agreement"] = agree
S["probes"] = dict(h0=P0, h1=P1); S["menu"] = dict(h0=A0, h1=A1)
S["int4"] = {h: kl("U|I4", h) for h in ("h0", "h1", "all")}
S["uniform"] = {o: {h: kl(f"U|{o}", h) for h in ("h0", "h1", "all")} for o in ("S2.0", "S2.5", "S3.0", "N3.0", "S3.5", "N3.5", "I4", "N4.0")}
print("\nstability", json.dumps({k: v for k, v in S["stability"].items()}, indent=1))
print("INT4", S["int4"])
json.dump(S, open("r5_summary.json", "w"), indent=1)
