"""Run 44 charts -> R44_2_job_state.png: (a) per-job cycle spread across job orders, Run-43 RTL vs Run-44 RTL;
(b) FAULT 17 overrun per h<1024 job against the old 1.03 budget and the new exact budget."""
import os, json, re
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
D = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(D, 'order')
plt.rcParams.update({'font.family': 'Liberation Serif', 'font.size': 10})
TEAL, ORANGE, MAROON = '#1b8db6', '#f2603d', '#a0526e'
def rd(f): return {' '.join(l.split()[:2]): int(l.split()[2]) for l in open(f) if l.strip()}
def spread(v, s):
    q = [rd(os.path.join(O, f'v{v}_s{s}_{x}.txt')) for x in ['fwd', 'rev', 'alone']]
    return sorted((100 * (max(d[k] for d in q) - min(d[k] for d in q)) / min(d[k] for d in q) for k in q[0]), reverse=True)
A = json.load(open(os.path.join(D, 'analysis.json')))
fig, ax = plt.subplots(1, 2, figsize=(11, 3.9))
for s, hatch in (('1', '//'), ('2', '..')):
    y0 = spread('0', s); ax[0].bar([i + (0 if s == '1' else 0.42) for i in range(len(y0))], y0, 0.42, color='white', edgecolor=ORANGE, hatch=hatch, label=f'Run-43 RTL, seed {s}')
for s in '12':
    y2 = spread('2', s); ax[0].plot(range(len(y2)), y2, color=TEAL, lw=2, label=f'Run-44 RTL, seed {s}: 0 / 69' if s == '1' else None)
ax[0].set_xlabel('job (69 synthetic jobs, sorted)'); ax[0].set_ylabel('cycle spread across job orders (%)')
ax[0].set_title('(a) same job: list order / reversed / alone', fontsize=10); ax[0].legend(frameon=False, fontsize=8.5)
f = A['f17_per_job']; ks = sorted(f, key=lambda k: f[k]); v = [f[k] for k in ks]
cols = [MAROON if x < 3 else TEAL for x in v]
ax[1].bar(range(len(v)), v, color='white', edgecolor=cols, hatch='//')
ax[1].axhline(3, color=ORANGE, ls='--', lw=1.3); ax[1].text(0, 15, 'Run-43 budget 1.03 x (dashed):\njobs below it miss the fault', color=ORANGE, fontsize=8.5)
ax[1].axhline(0, color='black', lw=0.8); ax[1].set_yscale('symlog', linthresh=1)
ax[1].set_xlabel(f'FAULT 17 job, h < 1 024 (54, sorted); h 1 024: 0 / 15 over'); ax[1].set_ylabel('cycles over reference (%)')
ax[1].set_title('(b) exact budget catches 54 / 54, Run-43 1.03 x: 32 / 54', fontsize=10)
for a in ax: a.spines[['top', 'right']].set_visible(False)
fig.tight_layout(); fig.savefig(os.path.join(D, 'R44_2_job_state.png'), dpi=200); print('ok')
