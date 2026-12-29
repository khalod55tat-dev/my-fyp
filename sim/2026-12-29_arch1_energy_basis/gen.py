"""Real outputs of Qwen3-0.6B (FP32) for 8 everyday prompts, greedy and sampled (T 0.7, top-p 0.8, top-k 20, the model card's
non-thinking setting), 256 tokens each -> gen.json. Used to replay draft acceptance: with one random number per position the output
does not depend on the drafts, so any drafter can be scored offline and exactly."""
from ebasis import *
import inspect
def prompts():
    wiki = open(f"{ROOT}/work/data/wikitext2_test_head.txt", encoding="utf-8").read(); p = wiki[60000:62600]
    import textwrap; code = inspect.getsource(textwrap.shorten) + "\n" + inspect.getsource(textwrap.dedent)[:900]
    mail = "Hi team, the lab booking for Tuesday 14:00 moved to Thursday 10:30 in room P19a. Please bring the KV260 board, the USB cable and the SD card with the new image. Aisha brings the power meter. Omar cannot come, so Lina takes the notes. We need the first power numbers before Friday 17:00."
    return [("summarise", f"Summarise this text in five sentences.\n\n{p}"), ("rewrite", f"Correct the punctuation of this text and return the full text.\n\n{p[:1100]}"),
            ("code_edit", f"Add type hints to both functions and return the full code.\n\n```python\n{code}\n```"), ("code_new", "Write a Python class for a bounded FIFO queue with push, pop, peek, is_empty and is_full, then a short test for every method."),
            ("extract", f"Extract every date, time, room, person and item from this message as JSON.\n\n{mail}"), ("qa_text", f"Answer from the text only: who is the text about and what happened? Quote the sentences you use.\n\n{p[:1500]}"),
            ("explain", "Explain in simple words why reading memory costs more energy than adding two numbers in a chip."), ("chat", "I have three days in Johor Bahru. Suggest a plan with food, nature and one museum.")]
class Gen:
    def __init__(s, n): s.K = [[None] * NL for _ in range(n)]; s.V = [[None] * NL for _ in range(n)]
    def step(s, seqs, toks):
        """toks: list of token arrays (one per sequence id in seqs); returns the hidden state of the last token of each"""
        W = Q.W; ln = [len(t) for t in toks]; off = np.cumsum([0] + ln); h = W["embed"][np.concatenate(toks)]
        for l in range(NL):
            y = (urms(h) * W[f"{l}.input_layernorm"]) @ W[f"{l}.qkv"]; out = np.empty((len(h), 2048), F)
            for i, q in enumerate(seqs):
                a, b = off[i], off[i + 1]; T = b - a; p0 = 0 if s.K[q][l] is None else s.K[q][l].shape[1]; cos, sin = s.cs[0][p0:p0 + T], s.cs[1][p0:p0 + T]
                qq = Q._rot(Q.rms(y[a:b, :2048].reshape(T, NQ, HD), W[f"{l}.self_attn.q_norm"]).transpose(1, 0, 2)[None], cos, sin)[0]; k = Q._rot(Q.rms(y[a:b, 2048:3072].reshape(T, NK, HD), W[f"{l}.self_attn.k_norm"]).transpose(1, 0, 2)[None], cos, sin)[0]; v = y[a:b, 3072:].reshape(T, NK, HD).transpose(1, 0, 2)
                if p0: k = np.concatenate([s.K[q][l], k], 1); v = np.concatenate([s.V[q][l], v], 1)
                s.K[q][l], s.V[q][l] = k, v; A = qq @ np.repeat(k, 2, 0).transpose(0, 2, 1) / np.sqrt(HD); M = p0 + T
                if T > 1: A = A + np.triu(np.full((T, M), -1e30, F), p0 + 1)
                A = np.exp(A - A.max(-1, keepdims=True)); A /= A.sum(-1, keepdims=True); out[a:b] = (A.astype(F) @ np.repeat(v, 2, 0)).transpose(1, 0, 2).reshape(T, 2048)
            h = h + out @ W[f"{l}.o"]; h = h + silu_mul((urms(h) * W[f"{l}.post_attention_layernorm"]) @ W[f"{l}.gu"]) @ W[f"{l}.down"]
        return (urms(h[off[1:] - 1]) * W["norm"]) @ W["embed"].T
if __name__ == "__main__":
    from tokenizers import Tokenizer
    Q.load(f"{ROOT}/models/qwen3-0.6b"); tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); P = prompts(); n = len(P); NT = 256; G_ = Gen(2 * n); r = Q.rope(4096); G_.cs = r; rng = np.random.default_rng(29); t0 = time.time()
    ids = [np.array(tok.encode(f"<|im_start|>user\n{t}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n").ids) for _, t in P]; outs = [[] for _ in range(2 * n)]; end = {151645, 151643}
    def pick(z, i):
        if i < n: return int(z.argmax())
        t = np.argsort(-z)[:20]; p = np.exp((z[t] - z[t[0]]) / 0.7); p /= p.sum(); c = np.cumsum(p); m = np.searchsorted(c, .8) + 1; p = p[:m] / p[:m].sum(); return int(t[min(m - 1, np.searchsorted(np.cumsum(p), rng.random()))])
    for i in range(n):
        z = G_.step([i], [ids[i]])[0]
        G_.K[n + i] = list(G_.K[i]); G_.V[n + i] = list(G_.V[i]); outs[i].append(pick(z, i)); outs[n + i].append(pick(z, n + i))
    print("prefill", [len(x) for x in ids], round(time.time() - t0), "s", flush=True); live = [i for i in range(2 * n) if outs[i][-1] not in end]
    for s in range(NT - 1):
        if not live: break
        z = G_.step(live, [np.array([outs[i][-1]]) for i in live])
        for j, i in enumerate(live): outs[i].append(pick(z[j], i))
        live = [i for i in live if outs[i][-1] not in end]
    json.dump([dict(name=P[i % n][0], mode="greedy" if i < n else "sampled", prompt=ids[i % n].tolist(), out=outs[i]) for i in range(2 * n)], open(f"{HERE}/gen.json", "w"))
    print(round(time.time() - t0), "s"); [print("---", P[i % n][0], "greedy" if i < n else "sampled", len(outs[i]), repr(tok.decode(outs[i])[:160])) for i in range(2 * n)]
