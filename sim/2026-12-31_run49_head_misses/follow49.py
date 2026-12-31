"""Which tiles usually follow a word? Offline table: the model sees only "\\n" + the word, and the tiles with the most probability are kept. Context-free, so one table serves every text:
8 tile numbers per word = 16 bytes, one DRAM beat per new token. Here it is made for the words that occur in the test texts (big, q, gen); the full table is the same job for 151 936 words.
usage: python3 follow49.py <head: clusters> -> work/run49/follow_<head>.npy (V, 16) tiles in falling order, -1 = not computed"""
from tables49 import *
from texts49 import attn, silu_mul
if __name__ == "__main__":
    hd = sys.argv[1]; t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; lab = np.load(f"{W49}/lab_{hd}.npy"); o = np.argsort(lab, kind="stable"); n = np.bincount(lab); st = np.cumsum(n) - n; Eo = W["embed"][o]
    R = json.load(open(f"{ROOT}/sim/2026-12-29_arch1_energy_basis/gen.json")); w = np.unique(np.concatenate([np.load(f"{W49}/ids_big.npy").ravel(), np.load(f"{W49}/ids_ev13.npy").ravel()] + [np.array(r["prompt"] + r["out"]) for r in R])); out = np.full((V, 16), -1, np.int16); print(len(w), "words", flush=True); cs = Q.rope(2)
    for i in range(0, len(w), 512):
        b = w[i:i + 512]; B = len(b); h = W["embed"][np.stack([np.full(B, 198), b], 1)].reshape(2 * B, H)
        for l in range(NL): h = h + attn((urms(h) * W[f"{l}.input_layernorm"]) @ W[f"{l}.qkv"], l, B, 2, cs) @ W[f"{l}.o"]; h = h + silu_mul((urms(h) * W[f"{l}.post_attention_layernorm"]) @ W[f"{l}.gu"]) @ W[f"{l}.down"]
        z = (urms(h[1::2]) * W["norm"]) @ Eo.T; p = np.add.reduceat(np.exp(z - z.max(1, keepdims=True)), st, 1); out[b] = np.argsort(-p, 1)[:, :16]
        if i % 2560 == 0: print(i, round(time.time() - t0), "s", flush=True)
    np.save(f"{W49}/follow_{hd}.npy", out)
