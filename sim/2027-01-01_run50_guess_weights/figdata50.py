"""One real one-word-match pass for the figure: its words, and the planes of some columns (layer 13 qkv, FP activations) with the old and the new score. -> figdata50.json"""
from flow50 import *
from tokenizers import Tokenizer
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; tk = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); r = next(r for r in GEN if r["name"] == "qa_text" and r["mode"] == "greedy"); f = Flow([r], 4); hp, hr = W["embed"][f.pids], W["embed"][f.ids]
    P = passes(r, 4); full = r["prompt"] + r["out"]; dec = lambda t: tk.decode([int(t)])
    for n, (i, d, a, L) in enumerate(P):
        if L == 1 and len(d) == 3: print(n, repr(tk.decode(full[len(r["prompt"]) + i - 8:len(r["prompt"]) + i - 1])), "|", repr(dec(r["out"][i - 1])), [dec(t) for t in d], "used", a, "| real next:", [dec(t) for t in r["out"][i:i + 3]])
    pick = int(sys.argv[1]) if len(sys.argv) > 1 else None
    if pick is not None:
        for l in range(14):
            x1, x2 = urms(hp) * W[f"{l}.input_layernorm"], urms(hr) * W[f"{l}.input_layernorm"]
            if l == 13: break
            qp, qr = x1 @ W[f"{l}.qkv"], x2 @ W[f"{l}.qkv"]; hp, hr = hp + f.attn(l, qp, None) @ W[f"{l}.o"], hr + f.attn(l, qp, qr) @ W[f"{l}.o"]; g = W[f"{l}.post_attention_layernorm"]; hp, hr = hp + silu_mul((urms(hp) * g) @ W[f"{l}.gu"]) @ W[f"{l}.down"], hr + silu_mul((urms(hr) * g) @ W[f"{l}.gu"]) @ W[f"{l}.down"]
        s = f.start[pick]; xi = np.abs(actq(x2[s:s + 4], 9)[0]).astype(np.int64); st = np.array([0]); old = ladder_b(score_rows(xi, np.zeros(4, int), st)[0], [3.0], 20)[0]; new = ladder_b(score_rows(xi, np.array([0, 1, 1, 1]), st)[0], [3.0], 20)[0]
        i, d, a, L = P[pick]; j = max(range(1000), key=lambda j: (np.abs(old[j:j + 16].astype(int) - new[j:j + 16]) > 0).sum() * 2 + len(set(new[j:j + 16])) - abs(int(new[j:j + 16].sum()) - 48)); q = slice(j, j + 16)
        json.dump(dict(context=tk.decode(full[:len(r["prompt"]) + i - 1])[-40:], certain=dec(r["out"][i - 1]), guesses=[dec(t) for t in d], used=a, real=[dec(t) for t in r["out"][i:i + 3]], col0=j, x=xi[:, q].tolist(), old=old[q].tolist(), new=new[q].tolist(), changed=int((old != new).sum())), open(f"{HERE}/figdata50.json", "w"), indent=0); print(open(f"{HERE}/figdata50.json").read())
