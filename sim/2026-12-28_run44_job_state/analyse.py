"""Run 44 analysis -> analysis.json, tables.md. Inputs: order/ (order.sh), cycles_ref44.txt, exact_*.txt (budget.sh),
../2026-12-27_run43_board_hs/cycles_ref.txt (Run-43 reference, same jobs, old RTL), synth/synth_summary.txt."""
import json, os, re, statistics as st
D = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(D, 'order')
def rd(f): return {' '.join(l.split()[:2]): int(l.split()[2]) for l in open(f) if l.strip()}
A = {}
# E1 order independence
e1 = {}
for v in ['0', 'D', 'P', '2']:
    for s in ['1', '2']:
        seq = {q: rd(os.path.join(O, f'v{v}_s{s}_{q}.txt')) for q in ['fwd', 'rev', 'alone']}
        spread = {k: (max(seq[q][k] for q in seq) - min(seq[q][k] for q in seq)) / min(seq[q][k] for q in seq) for k in seq['fwd']}
        e1[f'v{v}_s{s}'] = dict(jobs=len(spread), differ=sum(x > 0 for x in spread.values()), max_pct=round(100 * max(spread.values()), 2),
                                mean_pct_of_differing=round(100 * st.mean([x for x in spread.values() if x > 0]), 2) if any(spread.values()) else 0.0)
    for s in ['1', '2']:
        pass
A['E1'] = e1
rst = {s: sum(rd(os.path.join(O, f'v0_s{s}_rst.txt'))[k] == rd(os.path.join(O, f'v2_s{s}_fwd.txt'))[k] for k in rd(os.path.join(O, f'v2_s{s}_fwd.txt'))) for s in '12'}
vp = {s: all(rd(os.path.join(O, f'v0_s{s}_{q}.txt')) == rd(os.path.join(O, f'vP_s{s}_{q}.txt')) for q in ['fwd', 'rev', 'alone']) for s in '12'}
A['v2_equals_reset_per_job'] = rst; A['vP_identical_to_v0'] = vp
# fix effect: v2 vs v0 in list order (both per-job streams)
eff = []
for s in '12':
    a, b = rd(os.path.join(O, f'v0_s{s}_fwd.txt')), rd(os.path.join(O, f'v2_s{s}_fwd.txt'))
    eff += [(b[k] - a[k]) / a[k] for k in a]
A['fix_vs_v0_fwd'] = dict(jobs=len(eff), changed=sum(x != 0 for x in eff), mean_pct=round(100 * st.mean(eff), 3), min_pct=round(100 * min(eff), 2), max_pct=round(100 * max(eff), 2))
# E2 exact budget
ref = rd(os.path.join(D, 'cycles_ref44.txt')); hs = lambda k: int(re.search(r'hs(\d)', k).group(1))
def over(f):
    o = {}
    for l in open(os.path.join(D, f)):
        m = re.search(r'CHECK FAILED: (\S+ \S+): (\d+) cycles, budget', l)
        if m: o[m[1]] = int(m[2])
    last = [l for l in open(os.path.join(D, f)) if l.startswith('cycle budget')][0].split()
    return o, int(last[2])
e2 = {}
for t in ['ok_fwd', 'ok_rev', 'ok_ci', 'f17_fwd', 'f17_rev']:
    o, n = over(f'exact_{t}.txt')
    e2[t] = dict(jobs=n, over=len(o), over_h1024=sum(hs(k) == 0 for k in o), over_hlt1024=sum(hs(k) > 0 for k in o))
f17 = {k: (c - ref[k]) / ref[k] for k, c in over('exact_f17_fwd.txt')[0].items()}
e2['f17_overrun_pct'] = dict(min=round(100 * min(f17.values()), 2), median=round(100 * st.median(f17.values()), 2), max=round(100 * max(f17.values()), 2),
                             n_below_3pct=sum(x < 0.03 for x in f17.values()))
e2['n_jobs_h1024'] = sum(hs(k) == 0 for k in ref); e2['n_jobs_hlt1024'] = sum(hs(k) > 0 for k in ref)
r43 = rd(os.path.join(D, '../2026-12-27_run43_board_hs/cycles_ref.txt'))
d = [(ref[k] - r43[k]) / r43[k] for k in ref if k in r43]
e2['ref44_vs_ref43'] = dict(jobs=len(d), changed=sum(x != 0 for x in d), mean_pct=round(100 * st.mean(d), 3), min_pct=round(100 * min(d), 2), max_pct=round(100 * max(d), 2))
A['E2'] = e2
A['f17_per_job'] = {k: round(100 * v, 2) for k, v in sorted(f17.items())}
A['synth'] = open(os.path.join(D, 'synth/synth_summary.txt')).read().strip().splitlines()
json.dump(A, open(os.path.join(D, 'analysis.json'), 'w'), indent=1)
T = ['# Run 44 tables', '', '## E1: same job, different order (fwd / reversed / alone), per-job memory streams [sim]', '',
     '| RTL variant | seed | jobs | jobs that differ | max difference |', '|---|---|---|---|---|']
names = {'0': 'v0 Run 43', 'D': 'vD dispatcher rr cleared', 'P': 'vP Plan RAM prr cleared', '2': 'v2 both (Run 44)'}
for k, v in e1.items(): T.append(f"| {names[k[1]]} | {k[-1]} | {v['jobs']} | {v['differ']} | {v['max_pct']} % |")
T += ['', f"v2 = Run-43 RTL with a PL reset before every job: {rst['1']} / 69 (seed 1), {rst['2']} / 69 (seed 2) jobs identical. vP identical to v0 in every job: {vp}.",
      f"Fix vs v0 in list order: {A['fix_vs_v0_fwd']['changed']} / {A['fix_vs_v0_fwd']['jobs']} jobs changed, mean {A['fix_vs_v0_fwd']['mean_pct']} %, range {A['fix_vs_v0_fwd']['min_pct']} … {A['fix_vs_v0_fwd']['max_pct']} %.", '',
      '## E2: exact cycle budget (1.00 × cycles_ref44.txt) on the Run-43 job set [sim]', '', '| run | jobs | over | over at h 1 024 (false alarms) | over at h < 1 024 |', '|---|---|---|---|---|']
for t in ['ok_fwd', 'ok_rev', 'ok_ci', 'f17_fwd', 'f17_rev']: v = e2[t]; T.append(f"| {t} | {v['jobs']} | {v['over']} | {v['over_h1024']} | {v['over_hlt1024']} |")
T += ['', f"FAULT 17 overrun over the reference: {e2['f17_overrun_pct']} (Run 43's 1.03 budget missed the {e2['f17_overrun_pct']['n_below_3pct']} jobs below 3 %).",
      f"New reference vs Run-43 reference (same jobs, per-job streams): {e2['ref44_vs_ref43']}.", '', '## Yosys [est]', ''] + ['    ' + l for l in A['synth']]
open(os.path.join(D, 'tables.md'), 'w').write('\n'.join(T) + '\n'); print('\n'.join(T))
