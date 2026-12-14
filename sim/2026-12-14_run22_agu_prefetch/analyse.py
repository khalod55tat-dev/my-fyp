#!/usr/bin/env python3
"""Run 22 analysis: AGU next-entry prefetch A/B/C, per-slice cycle attribution, bs_core (block 7 + top) timing.
Inputs (this folder): cycles.csv, attrib.csv (tb_engine), core_cycles.csv (tb_core), sv_results.txt, core_results.txt;
Run-21 reference: ../2026-12-13_run21_rtl_lanes/cycles.csv (same RTL with PF = 0, same seeds).
Outputs: analysis.json, tables.md.   All numbers are simulated (Icarus Verilog, RTL + behavioural AXI BFM)."""
import csv, json, os, re, statistics as st
H = os.path.dirname(os.path.abspath(__file__))
R21 = os.path.join(H, '..', '2026-12-13_run21_rtl_lanes', 'cycles.csv')
CAT = ['beat', 'lane_stall', 'in_flight', 'entry_pipe', 'window', 'plan', 'claim', 'finished']

def prof(lmin, lmax):
    return {('40', '160'): 'nominal', ('20', '300'): 'harsh', ('70', '70'): 'ideal'}.get((lmin, lmax), f'{lmin}-{lmax}')

def name(p):
    p = p.rstrip('/'); b = os.path.basename(p)
    return ('shift:' if '/real_shift/' in p or '/shift/' in p else '') + b

def group(n):
    for g in ('qkv', '.o.', 'gu', 'down', '_o_'):
        if g in n: return {'.o.': 'o', '_o_': 'o', 'gu': 'gate;up'}.get(g, g)
    return 'other'

# exact duplicate rows are dropped (one real case list was run twice by two overlapping jobs; Icarus runs are deterministic)
eng = [list(r) for r in dict.fromkeys(tuple(r) for r in csv.reader(open(os.path.join(H, 'cycles.csv'))))]
att = [list(r) for r in dict.fromkeys(tuple(r) for r in csv.reader(open(os.path.join(H, 'attrib.csv'))))]
out = {'labels': 'simulated: Icarus Verilog 12, RTL engine (blocks 3-6, or blocks 1-7 for bs_core) + Run-12 randomised AXI BFM; '
                  'inputs synthetic (Run-8 synthetic, relocated) and real (Qwen3-0.6B weights x real activations)'}

# ---------------- E1: prefetch A/B/C on the perf set (3 real Run-8 cases x profiles x seeds)
perf = {}
for r in eng:
    if '/run20/real' in r[0]: continue
    if 'real_L' not in r[0]: continue
    key = (name(r[0]), prof(r[5], r[6]), r[3])
    perf.setdefault(key, {})[int(r[1])] = int(r[10])
e1 = {}
for (case, pr, seed), d in perf.items():
    if not all(p in d for p in (0, 1, 2)): continue
    e = e1.setdefault(case, {}).setdefault(pr, {'n': 0, 'pf0': [], 'pf1': [], 'pf2': []})
    e['n'] += 1
    for p in (0, 1, 2): e[f'pf{p}'].append(d[p])
tab1 = []
for case, prs in e1.items():
    for pr, e in prs.items():
        m0, m1, m2 = (st.mean(e[f'pf{p}']) for p in (0, 1, 2))
        tab1.append({'case': case, 'profile': pr, 'runs': e['n'], 'cyc_pf0': m0, 'cyc_pf1': m1, 'cyc_pf2': m2,
                     'd_pf1_pct': 100 * (m1 - m0) / m0, 'd_pf2_pct': 100 * (m2 - m0) / m0})
out['E1_prefetch_perf'] = tab1

# ---------------- E2: attribution (perf set per PF; real set PF 1)
def attrow(r):
    v = list(map(int, r[7:15])); tot = sum(v)
    return {'case': name(r[0]), 'pf': int(r[1]), 'profile': prof(r[3], r[4]), 'cycles': int(r[6]),
            'slice_cycles': tot, **{c: v[i] for i, c in enumerate(CAT)}, 'ar_bubble': int(r[15]), 'ok': r[16]}
A = [attrow(r) for r in att]
# split 'finished' into the fixed tail (all 4 slices, last beat -> last y row) and end-of-matrix imbalance
lastb = {(name(r[0]), r[1], r[3], r[5], r[6]): (int(r[10]), int(r[13])) for r in eng}
for r, x in zip(att, A):
    k = (name(r[0]), r[1], r[2], r[3], r[4])
    if k in lastb:
        cyc, lb = lastb[k]; tail = min(x['finished'], 4 * (cyc - lb))
        x['tail'] = tail; x['imbalance'] = x['finished'] - tail
CAT2 = CAT[:-1] + ['imbalance', 'tail']
def share(rows):
    tot = sum(x['slice_cycles'] for x in rows)
    return {c: 100 * sum(x.get(c, 0) for x in rows) / tot for c in CAT2} | {'ar_bubble_per_kcyc': 1000 * sum(x['ar_bubble'] for x in rows) / tot,
                                                                 'runs': len(rows)}
e2 = {}
for pr in ('nominal', 'harsh', 'ideal'):
    for pf in (0, 1, 2):
        rows = [x for x in A if x['profile'] == pr and x['pf'] == pf and 'real_L' in x['case']]
        if rows: e2[f'perf_{pr}_pf{pf}'] = share(rows)
realA = [x for x in A if x['case'].startswith('en.') or x['case'].startswith('shift:en.')]
if realA:
    e2['real_nominal_pf1'] = share(realA)
    for g in ('qkv', 'o', 'gate;up', 'down'):
        rows = [x for x in realA if group(x['case']) == g]
        if rows: e2[f'real_{g}'] = share(rows)
out['E2_attribution_pct_of_slice_cycles'] = e2

# ---------------- E3: real set PF 1 vs Run-21 (PF 0), same vectors and seed 7
r21 = {}
if os.path.exists(R21):
    for r in csv.reader(open(R21)):
        if '/run20/real' in r[0] and r[2] == '7': r21[name(r[0])] = (int(r[9]), int(r[8]))  # cycles, beats
rows3 = []
for r in eng:
    if '/run20/real' in r[0] and r[1] == '1' and r[3] == '7':
        n = name(r[0]); cyc = int(r[10]); beats = int(r[9])
        if n in r21:
            rows3.append({'case': n, 'cyc_run21_pf0': r21[n][0], 'cyc_pf1': cyc, 'beats': beats,
                          'util_pf0': beats / (4 * r21[n][0]), 'util_pf1': beats / (4 * cyc), 'ok': r[-1]})
if rows3:
    out['E3_real_pf1_vs_run21'] = {
        'runs': len(rows3), 'pass': sum(x['ok'] == 'PASS' for x in rows3),
        'util_pf0_mean': st.mean(x['util_pf0'] for x in rows3), 'util_pf1_mean': st.mean(x['util_pf1'] for x in rows3),
        'cyc_ratio_mean': st.mean(x['cyc_pf1'] / x['cyc_run21_pf0'] for x in rows3),
        'cyc_ratio_min': min(x['cyc_pf1'] / x['cyc_run21_pf0'] for x in rows3),
        'cyc_ratio_max': max(x['cyc_pf1'] / x['cyc_run21_pf0'] for x in rows3)}
    out['E3_rows'] = rows3

# ---------------- E4: bs_core (descriptor -> y) on real matrices vs tb_engine (planner modelled, x preloaded)
cc = os.path.join(H, 'core_cycles.csv')
if os.path.exists(cc):
    C = [list(r) for r in dict.fromkeys(tuple(r) for r in csv.reader(open(cc)))]
    engr = {name(r[0]): int(r[10]) for r in eng if '/run20/real' in r[0] and r[1] == '1' and r[3] == '7'}
    rows4 = []
    for r in C:
        if r[3] != '0' or r[2] != '0': continue   # FAULT, FAULT_CTL
        n = name(r[0]); jobs = int(r[7])
        d = {'case': n, 'jobs': jobs, 'cyc': int(r[8]), 'first_tier': int(r[9]), 'first_plan': int(r[10]),
             'cyc_busy': int(r[11]), 'cyc_front': int(r[12]), 'beats': int(r[13]), 'txn': int(r[14]),
             'stall_dram': int(r[15]), 'stall_scale': int(r[16]), 'slice_idle': int(r[17]), 'ok': r[18]}
        if n in engr and jobs == 1: d['cyc_engine_tb'] = engr[n]
        rows4.append(d)
    real4 = [x for x in rows4 if 'cyc_engine_tb' in x]
    out['E4_core'] = {'runs': len(rows4), 'pass': sum(x['ok'] == 'PASS' for x in rows4)}
    if real4:
        out['E4_core'] |= {
            'real_runs': len(real4),
            'cyc_core_over_engine_mean': st.mean(x['cyc'] / x['cyc_engine_tb'] for x in real4),
            'cyc_core_minus_engine_mean': st.mean(x['cyc'] - x['cyc_engine_tb'] for x in real4),
            'cyc_core_minus_engine_min': min(x['cyc'] - x['cyc_engine_tb'] for x in real4),
            'cyc_core_minus_engine_max': max(x['cyc'] - x['cyc_engine_tb'] for x in real4),
            'front_pct_mean': st.mean(100 * x['cyc_front'] / x['cyc'] for x in real4),
            'slice_idle_pct_mean': st.mean(100 * x['slice_idle'] / (4 * x['cyc']) for x in real4),
            'stall_dram_pct_mean': st.mean(100 * x['stall_dram'] / (4 * x['cyc']) for x in real4),
            'util_mean': st.mean(x['beats'] / (4 * x['cyc']) for x in real4)}
    out['E4_rows'] = rows4

# ---------------- pass / fault counts
def cnt(fn, pat):
    if not os.path.exists(os.path.join(H, fn)): return None
    t = '\n'.join(dict.fromkeys(open(os.path.join(H, fn)).read().splitlines()))
    return {'PASS': len(re.findall(r'-> PASS', t)), 'FAIL': len(re.findall(r'-> FAIL', t)),
            'faults': re.findall(pat, t)}
out['sv_results'] = cnt('sv_results.txt', r'fault (\d+): .*-> (\w+)')
out['core_results'] = cnt('core_results.txt', r'core fault (\d+): .*-> (\w+)')
json.dump(out, open(os.path.join(H, 'analysis.json'), 'w'), indent=1)

# ---------------- tables.md
L = ['# Run 22 tables (simulated; Icarus Verilog 12 RTL + Run-12 AXI BFM)', '',
     '## E1 Prefetch A/B/C, perf set (mean cycles; same seeds per row)', '',
     '| case | profile | runs | PF 0 | PF 1 | PF 2 | PF 1 vs 0 | PF 2 vs 0 |', '|---|---|---|---|---|---|---|---|']
for x in sorted(tab1, key=lambda x: (x['case'], x['profile'])):
    L.append(f"| {x['case']} | {x['profile']} | {x['runs']} | {x['cyc_pf0']:.0f} | {x['cyc_pf1']:.0f} | {x['cyc_pf2']:.0f} | "
             f"{x['d_pf1_pct']:+.2f} % | {x['d_pf2_pct']:+.2f} % |")
L += ['', '## E2 Attribution of slice-cycles (% of 4 x cycles)', '',
      '| set | runs | ' + ' | '.join(CAT2) + ' | AR bubbles / k slice-cycles |', '|' + '---|' * (len(CAT2) + 3)]
for k, v in e2.items():
    L.append(f"| {k} | {v['runs']} | " + ' | '.join(f"{v[c]:.2f}" for c in CAT2) + f" | {v['ar_bubble_per_kcyc']:.2f} |")
if 'E3_real_pf1_vs_run21' in out:
    e = out['E3_real_pf1_vs_run21']
    L += ['', '## E3 Real set, PF 1 vs Run 21 (PF 0), seed 7', '',
          f"{e['pass']}/{e['runs']} PASS; port utilisation {e['util_pf0_mean']:.4f} -> {e['util_pf1_mean']:.4f}; "
          f"cycles PF1/PF0 mean {e['cyc_ratio_mean']:.4f} (min {e['cyc_ratio_min']:.4f}, max {e['cyc_ratio_max']:.4f})"]
if 'E4_core' in out:
    e = out['E4_core']
    L += ['', '## E4 bs_core (descriptor -> x -> y in the scratchpad)', '', json.dumps(e, indent=1)]
open(os.path.join(H, 'tables.md'), 'w').write('\n'.join(L) + '\n')
print('\n'.join(L))
