"""32 short chats, written by Qwen3-0.6B itself (sampled, T 0.7, top-p 0.8, top-k 20, at most 160 tokens), as calibration text -> work/run49/h_cal3.npy, chat49.json (about 5 min).
Prompts differ from the 8 test prompts of gen.json. Only the answer positions are kept: they are the only place where the end-of-answer word must be found."""
from texts49 import *
from gen import Gen
from capture49 import fp
PR = """What is the capital of Malaysia and what is it known for?|Write a short poem about rain in the city.|Give me three tips for better sleep.|How do I reverse a list in Python? Show one line of code.|Translate to French: The library closes at eight tonight.|What is 17 times 23? Show the steps.|List five fruits that are rich in vitamin C.|Write a polite email asking for a day off next Monday.|What does HTTP status 404 mean?|Explain photosynthesis to a child.|Write a SQL query that counts orders per customer.|Is a tomato a fruit or a vegetable? Answer in one sentence.|Name the planets of the solar system in order.|Convert 5 kilometres to miles.|Write a JSON object that describes a book with title, author and year.|Give two reasons to learn chess.|What is the difference between RAM and storage?|Write a haiku about the sea.|Who wrote Hamlet?|Suggest a name for a small coffee shop.|Write a C function that returns the larger of two integers.|How long should I boil an egg?|Fix the grammar: She do not likes going at school.|Make a markdown table with three animals and their habitats.|What is a hash table?|Write a bash command that finds all files larger than 100 MB.|Say hello in five languages.|Why is the sky blue?|Give a regular expression that matches an email address.|Summarise the story of Cinderella in two sentences.|What is the boiling point of water at sea level?|Write a unit test for a function add(a, b) in Python.""".split("|")
if __name__ == "__main__":
    from tokenizers import Tokenizer
    Q.load(f"{ROOT}/models/qwen3-0.6b"); tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); n = len(PR); G_ = Gen(n); G_.cs = Q.rope(1024); rng = np.random.default_rng(49); t0 = time.time(); end = {151645, 151643}
    ids = [np.array(tok.encode(f"<|im_start|>user\n{t}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n").ids) for t in PR]; out = [[] for _ in PR]
    def pick(z): t = np.argsort(-z)[:20]; p = np.exp((z[t] - z[t[0]]) / .7); p /= p.sum(); m = np.searchsorted(np.cumsum(p), .8) + 1; p = p[:m] / p[:m].sum(); return int(t[min(m - 1, np.searchsorted(np.cumsum(p), rng.random()))])
    z = G_.step(list(range(n)), ids); [out[i].append(pick(z[i])) for i in range(n)]; live = [i for i in range(n) if out[i][-1] not in end]
    for s in range(159):
        if not live: break
        z = G_.step(live, [np.array([out[i][-1]]) for i in live]); [out[i].append(pick(z[j])) for j, i in enumerate(live)]; live = [i for i in live if out[i][-1] not in end]
    print("chats", sum(map(len, out)), "tokens,", sum(o[-1] in end for o in out), "end by themselves", round(time.time() - t0), "s", flush=True); hs = []
    for i, o in zip(ids, out): s = np.r_[i, o[:-1]]; hs.append(fp(s[None], len(s))[0, len(i) - 1:])
    np.save(f"{W49}/h_cal3.npy", np.concatenate(hs)); json.dump([dict(prompt=p, answer=tok.decode(o)) for p, o in zip(PR, out)], open(f"{HERE}/chat49.json", "w"), indent=0); print(np.concatenate(hs).shape, round(time.time() - t0), "s")
