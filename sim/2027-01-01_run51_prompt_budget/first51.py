"""The first word of a chat answer: the last prompt tokens (chat template) decide it, and it is the one word that depends on the prompt pass most. 24 chat prompts: the 8 of gen.json and 16 new short ones.
Only the last prompt token is scored; it runs alone at FB b/w (the whole engine is quantised). usage: python3 first51.py <FB> <variant> ...  -> first51.json"""
from prompt51 import *
ASK = ("What is the capital of Malaysia, and how many people live there?", "Translate into French: The train to the airport leaves at seven in the morning.", "Write a short poem about rain in the city.", "Is 221 a prime number? Explain your steps.", "Give me three names for a small bakery near a university.", "Fix the grammar: He don't has the keys because his sister take them yesterday.",
       "Write a SQL query that lists the ten customers with the highest total order value in 2025.", "What does this Python line do? print(sorted(set(x for row in grid for x in row)))", "A shop sells pens at 1.20 and notebooks at 3.50. I buy 5 pens and 2 notebooks. What do I pay?", "Write a polite email asking my supervisor to move our meeting from Monday to Wednesday.",
       "List the planets of the solar system from the largest to the smallest.", "Classify the mood of this review as positive, negative or mixed: The screen is beautiful, but the battery dies before lunch.", "Explain the difference between a latch and a flip-flop to a first-year student.", "Which is older, the Great Wall of China or the Pyramid of Giza?", "Turn this into a table with name, age and city: Ali is 23 and lives in Ipoh, Mei is 31 and lives in Penang, Ravi is 27 and lives in Melaka.", "Write a bash command that finds all log files larger than 10 MB and deletes those older than 30 days.")
class First(Set_):
    def __init__(f):
        from tokenizers import Tokenizer
        tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); P = [next(r for r in GEN if r["name"] == n)["prompt"] for n in dict.fromkeys(r["name"] for r in GEN)] + [tok.encode(f"<|im_start|>user\n{t}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n").ids for t in ASK]
        f._P = P; super().__init__("none", "fp")
def build(f):
    f.P = [np.array(p[:-1]) for p in f._P]; f.B = [(i, plain(len(p) - 1, [p[-1]], f"p{i}")) for i, p in enumerate(f._P)]
if __name__ == "__main__":
    FB = float(sys.argv[1]); load(); f = First(); z0 = np.zeros(f.NP, int); f.aB = np.full(len(f.start), FB); VS = [V_(s, f) for s in sys.argv[2:]]; k, R = run(f, VS, "pass"); p = f"{HERE}/first51.json"; o = json.load(open(p)) if os.path.exists(p) else {}; r0 = R[VS[0].name][0]; rng = np.random.default_rng(0)
    for v in VS:
        kl, t = R[v.name]; i = rng.integers(0, len(kl), (4000, len(kl))); q = kl[i].mean(1) / r0[i].mean(1); o[f"{v.name}|{FB}"] = dict(spec=v.spec, kl=kl.tolist(), same=t.tolist()); print(f"first word at {FB} b/w  {v.name:6s} KL {kl.mean():.3f} (old 8: {kl[:8].mean():.3f}, new 16: {kl[8:].mean():.3f}) median {np.median(kl):.3f} ratio {kl.mean() / r0.mean():.2f} [{np.percentile(q, 5):.2f}, {np.percentile(q, 95):.2f}] other top word {int((t == 0).sum())} / {len(kl)}", flush=True)
    json.dump(o, open(p, "w"), indent=0)
