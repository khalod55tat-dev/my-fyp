"""How many columns carry 90 / 95 / 99 % of the output energy (sum_j E[x_j^2] ||w_j||^2), averaged over layers, per basis.
own = model basis; glob* = one rotation for the whole residual stream; seg7 = one per 4 layers; layer = one per matrix input."""
from ebasis import *
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); S = np.load(f"{WK}/moments.npz"); W = Q.W
    def gram(k):
        l, g = k.split("."); gn = W[f"{l}.input_layernorm" if g == "qkv" else f"{l}.post_attention_layernorm"]; A = W[k] * gn[:, None]; return A @ A.T
    keys = [f"{l}.{g}" for l in range(NL) for g in ("qkv", "gu")]; M = {k: gram(k) for k in keys}
    A = W["embed"] * W["norm"][None]; M["head"] = A.T @ A; keys.append("head"); nt = lambda X: X / np.trace(X)
    def ncol(k, R):
        e = np.einsum("ij,ik,kj->j", R, S[k], R, optimize=True) * np.einsum("ij,ik,kj->j", R, M[k], R, optimize=True); e = np.sort(np.maximum(e, 0))[::-1]; c = np.cumsum(e) / e.sum()
        return [int(np.searchsorted(c, p) + 1) for p in (.9, .95, .99)]
    B = {"own": lambda k: np.eye(H, dtype=F)}
    Sg = sum(nt(S[k]) for k in keys); Mg = sum(nt(M[k]) for k in keys); R0 = eig(Sg)[0]; B["glob_pca"] = lambda k: R0
    R1 = eig(Sg / 57 + Mg / 57)[0]; B["glob_S+W"] = lambda k: R1
    def seg(n, mix):
        out = {}
        for a in range(0, NL, n):
            ks = [k for k in keys if k != "head" and a <= int(k.split(".")[0]) < a + n]; X = sum(nt(S[k]) for k in ks) + mix * sum(nt(M[k]) for k in ks); R = eig(X)[0]
            for k in ks: out[k] = R
        out["head"] = eig(nt(S["head"]) + mix * nt(M["head"]))[0]; return out
    for n, mix, nm in ((7, 1, "seg4_S+W"), (4, 1, "seg7_S+W"), (1, 0, "layer_pca"), (1, 1, "layer_S+W")): X = seg(n, mix); B[nm] = lambda k, X=X: X[k]
    out = {}
    for nm, f in B.items():
        q = {k: ncol(k, f(k)) for k in keys}; mean = lambda g: [round(float(np.mean([q[k][i] for k in keys if k.endswith(g)]))) for i in range(3)]
        out[nm] = dict(qkv=mean("qkv"), gu=mean("gu"), head=q["head"]); print(f"{nm:10s} qkv {mean('qkv')} gu {mean('gu')} head {q['head']}  (of 1024 columns: 90 / 95 / 99 %)", flush=True)
    # o: per kv head 128 columns; down: 3072, no rotation
    r = {"own": [], "pca": []}
    for l in range(NL):
        Wo = W[f"{l}.o"]
        for g in range(NK):
            s = S[f"{l}.o.{g}"]; m = sum(Wo[(2 * g + i) * HD:(2 * g + i + 1) * HD] @ Wo[(2 * g + i) * HD:(2 * g + i + 1) * HD].T for i in (0, 1)); Rv = eig(nt(s) + nt(m))[0]
            for nm, R in (("own", np.eye(HD, dtype=F)), ("pca", Rv)):
                e = np.diag(R.T @ s @ R) * np.diag(R.T @ m @ R); r[nm].append(np.maximum(e, 0))
    for nm in r:
        E = np.array(r[nm]).reshape(NL, -1); c = np.cumsum(-np.sort(-E, 1), 1) / E.sum(1, keepdims=True); out[f"o_{nm}"] = [float(np.mean([(np.searchsorted(c[l], p) + 1) for l in range(NL)]) / (NK * HD)) for p in (.9, .95, .99)]; print("o", nm, "fraction of columns", np.round(out[f"o_{nm}"], 3))
    E = np.array([S[f"{l}.down"] * (W[f"{l}.down"] ** 2).sum(1) for l in range(NL)]); c = np.cumsum(-np.sort(-E, 1), 1) / E.sum(1, keepdims=True); out["down_own"] = [float(np.mean([(np.searchsorted(c[l], p) + 1) for l in range(NL)]) / FF) for p in (.9, .95, .99)]; print("down own fraction", np.round(out["down_own"], 3))
    json.dump(out, open(f"{HERE}/energy.json", "w"), indent=1)
