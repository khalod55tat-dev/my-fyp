"""Texts of Run 49, as token ids -> work/run49/*.npy, sources in texts49.json. Every file is used once.
  ev13  the 13 held-out windows of Runs 47 / 48, frozen (LOG.md, A3 and A4 as they were for Run 48), so later edits of our own files no longer change the test
  cal2  64 more calibration windows: 36 code (Python, Go, JavaScript, C), 28 notes (markdown / rst of other projects)
  big   40 more held-out windows from files that nothing else uses: 10 wiki, 16 code, 14 notes
usage: python3 texts49.py"""
import os, sys, json, glob, random, subprocess, hashlib, io
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(f"{HERE}/../2026-12-29_run47_column_order"))
from kl47 import *
HERE = os.path.dirname(os.path.abspath(__file__)); W49 = f"{ROOT}/work/run49"; os.makedirs(W49, exist_ok=True)
def ev13(tok):
    old = lambda p: tok.encode(subprocess.run(["git", "-C", ROOT, "show", f"ac93063^:{p}"], capture_output=True, text=True, check=True).stdout).ids
    a, cal = texts(); b = more(); a["tech0"] = np.array(old("research/LOG.md"))[4096:4608]; b["tech0"] = np.array(old("docs/A3_BitSieve_Architecture_Spec.md"))[4096:4608]; b["tech1"] = np.array(old("docs/A4_BitSieve_NearMemory_Draft.md"))[1024:1536]
    return np.stack([*a.values(), *b.values()]), list(a) + [f"{k}+" for k in b], cal
if __name__ == "__main__":
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); ids, names, cal = ev13(tok); np.save(f"{W49}/ids_ev13.npy", ids); np.save(f"{W49}/ids_cal1.npy", cal); json.dump(dict(names=names, ids=ids.tolist()), open(f"{HERE}/ev13_ids.json", "w"))
    r = random.Random(49); lib = os.path.dirname(os.__file__); go = sorted(glob.glob("/usr/local/go*/src")) [0]; big = lambda p: 9000 < os.path.getsize(p) < 200000
    used = {"argparse.py", "statistics.py", "_linalg.py", "core.py", "_function_base_impl.py", "textwrap.py"}
    def pool(pats, bad=()): f = sorted({p for q in pats for p in glob.glob(q, recursive=True) if big(p) and os.path.basename(p) not in used and not any(b in p for b in bad)}); r.shuffle(f); return iter(f)
    P = dict(py=pool([f"{lib}/*.py", f"{lib}/asyncio/*.py", f"{lib}/email/*.py", f"{lib}/unittest/*.py", f"{lib}/json/*.py"]), go=pool([f"{go}/net/http/*.go", f"{go}/strings/*.go", f"{go}/sort/*.go", f"{go}/encoding/*/*.go", f"{go}/container/*/*.go", f"{go}/os/*.go"], ("zerr", "tables")),
             js=pool(["/opt/npm-tools/node_modules/*/lib/*.js", "/opt/npm-tools/node_modules/*/lib/*/*.js"], ("min.js", "entities", "bundle")), c=pool([f"{lib}/dist-packages/numpy/**/*.h", "/usr/include/*.h"]),
             md=pool(["/opt/npm-tools/node_modules/*/*.md", f"{go}/cmd/compile/*.md", f"{go}/runtime/*.md", f"{go}/../doc/*.md", "/usr/local/share/systemc/doc/systemc/*.md", f"{lib}/dist-packages/*/METADATA", f"{lib}/dist-packages/*.dist-info/METADATA"], ("THIRD", "HISTORY", "CHANGELOG", "LICENSE")), rst=pool(["/usr/share/cmake-3.28/Help/manual/*.rst", "/usr/share/cmake-3.28/Help/guide/**/*.rst", "/usr/share/cmake-3.28/Help/policy/*.rst"]))
    src = {}; seen = set()
    def take(kind, n, tag):
        out = []
        while len(out) < n:
            p = next(P[kind]); b = open(p, "rb").read(); hsh = hashlib.sha256(b).hexdigest()
            if os.path.basename(p) in seen and kind in ("js", "md"): p_ok = os.path.basename(p).lower().startswith(("readme", "index", "metadata"))
            else: p_ok = True
            t = tok.encode(b.decode("utf-8", "ignore")[:60000]).ids
            if hsh in seen or not p_ok or len(t) < 1100: continue
            seen.update((hsh, os.path.basename(p))); s = r.randrange(200, len(t) - 712); out.append(t[s:s + 512]); src.setdefault(tag, []).append([kind, p, s, hsh[:16]])
        return out
    b = take("py", 6, "big") + take("go", 5, "big") + take("js", 4, "big") + take("c", 1, "big") + take("md", 9, "big") + take("rst", 5, "big"); w = np.array(tok.encode(open(f"{ROOT}/work/data/wikitext2_test_head.txt", encoding="utf-8").read()).ids); nw = min(10, (len(w) - 25600) // 512); b = [w[25600 + 512 * i:26112 + 512 * i] for i in range(nw)] + b; print("wiki windows left", nw, len(w))
    c = take("py", 16, "cal2") + take("go", 8, "cal2") + take("js", 8, "cal2") + take("c", 4, "cal2") + take("md", 18, "cal2") + take("rst", 10, "cal2")
    np.save(f"{W49}/ids_big.npy", np.array(b)); np.save(f"{W49}/ids_cal2.npy", np.array(c)); json.dump(dict(big_kinds=["wiki"] * nw + ["code"] * 16 + ["notes"] * 14, src=src), open(f"{HERE}/texts49.json", "w"), indent=0); print(np.array(b).shape, np.array(c).shape)
