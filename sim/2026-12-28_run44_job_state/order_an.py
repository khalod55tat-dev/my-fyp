"""Run 44 E1 analysis: per variant and seed, compare each job's cycles across fwd / rev / alone (/ rst) -> order.json"""
import json, os, glob, itertools
D = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(D, 'order')
def rd(f): return {' '.join(l.split()[:2]): int(l.split()[2]) for l in open(f) if l.strip()}
res = {}
for v in ['0', 'D', 'P', '2']:
    for s in ['1', '2']:
        seqs = {q: rd(os.path.join(O, f'v{v}_s{s}_{q}.txt')) for q in ['fwd', 'rev', 'alone', 'rst'] if os.path.exists(os.path.join(O, f'v{v}_s{s}_{q}.txt'))}
        keys = sorted(seqs['fwd'])
        nd, mx, worst = 0, 0.0, None
        for k in keys:
            vals = [seqs[q][k] for q in seqs if q != 'rst']
            if len(set(vals)) > 1:
                nd += 1; r = (max(vals) - min(vals)) / min(vals)
                if r > mx: mx, worst = r, (k, {q: seqs[q][k] for q in seqs})
        rst_eq = None
        if 'rst' in seqs: rst_eq = sum(seqs['rst'][k] == seqs['alone'][k] for k in keys)
        res[f'v{v}_s{s}'] = dict(jobs=len(keys), differ=nd, max_rel=round(100 * mx, 2), worst=worst, rst_equals_alone=rst_eq)
        print(f'v{v} seed {s}: {nd:2d} / {len(keys)} jobs differ between fwd / rev / alone, max {100*mx:.2f} %', '' if rst_eq is None else f'; reset-per-job = alone in {rst_eq} / {len(keys)}', worst[0] if worst else '')
# effect of the fix on cycles (alone runs: v2 vs v0)
for s in ['1', '2']:
    a, b = rd(os.path.join(O, f'v0_s{s}_alone.txt')), rd(os.path.join(O, f'v2_s{s}_alone.txt'))
    d = [(b[k] - a[k]) / a[k] for k in a]
    res[f'fix_alone_s{s}'] = dict(changed=sum(x != 0 for x in d), jobs=len(d), min=round(100*min(d), 3), max=round(100*max(d), 3))
    print(f'seed {s}: v2 vs v0, jobs run alone: {sum(x != 0 for x in d)} / {len(d)} changed, {100*min(d):+.3f} … {100*max(d):+.3f} %')
json.dump(res, open(os.path.join(D, 'order.json'), 'w'), indent=1)
