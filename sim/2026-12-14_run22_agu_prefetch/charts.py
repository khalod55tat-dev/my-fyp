#!/usr/bin/env python3
"""Run 22 charts from analysis.json: R22_2 (cycle attribution + prefetch A/B/C), R22_3 (bs_core on real matrices).
Style: Liberation Serif, teal #1b8db6 / orange #f2603d / maroon #a0526e, hatched bars. All numbers simulated."""
import json, os
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__))
A = json.load(open(os.path.join(H, 'analysis.json')))
plt.rcParams.update({'font.family': 'Liberation Serif', 'font.size': 11})
T, O, M, G, L = '#1b8db6', '#f2603d', '#a0526e', '#7f7f7f', '#d9d9d9'
CAT = ['beat', 'lane_stall', 'in_flight', 'entry_pipe', 'window', 'plan', 'claim', 'imbalance', 'tail']
COL = {'beat': T, 'lane_stall': '#6b1030', 'in_flight': L, 'entry_pipe': O, 'window': '#1d8c2a', 'plan': '#fdf2c4',
       'claim': '#000000', 'imbalance': M, 'tail': '#f2d7d5'}
HAT = {'in_flight': '..', 'imbalance': '//', 'tail': 'xx', 'plan': '\\\\'}

# ---------------- R22_2
e2 = A['E2_attribution_pct_of_slice_cycles']
sets = [k for k in ('real_qkv', 'real_o', 'real_gate;up', 'real_down', 'real_nominal_pf1', 'perf_nominal_pf0', 'perf_nominal_pf1',
                    'perf_harsh_pf0', 'perf_harsh_pf1', 'perf_ideal_pf0', 'perf_ideal_pf1') if k in e2]
lab = {'real_qkv': 'real qkv', 'real_o': 'real o', 'real_gate;up': 'real gate;up', 'real_down': 'real down',
       'real_nominal_pf1': 'real, all (PF 1)', 'perf_nominal_pf0': 'Run-8 real, nominal, PF 0', 'perf_nominal_pf1': 'Run-8 real, nominal, PF 1',
       'perf_harsh_pf0': 'Run-8 real, harsh, PF 0', 'perf_harsh_pf1': 'Run-8 real, harsh, PF 1', 'perf_ideal_pf0': 'Run-8 real, ideal, PF 0',
       'perf_ideal_pf1': 'Run-8 real, ideal, PF 1'}
fig, ax = plt.subplots(1, 2, figsize=(14, 4.6), gridspec_kw={'width_ratios': [1.5, 1]})
for i, k in enumerate(sets):
    left = 0
    for c in CAT:
        v = e2[k].get(c, 0)
        if v <= 0: continue
        ax[0].barh(i, v, left=left, color=COL[c], hatch=HAT.get(c, ''), edgecolor='black', lw=0.4, label=c if i == 0 else None)
        if v > 3: ax[0].text(left + v / 2, i, f'{v:.1f}', ha='center', va='center', fontsize=8.5, color='white' if c in ('beat', 'imbalance') else 'black')
        left += v
ax[0].set_yticks(range(len(sets))); ax[0].set_yticklabels([f"{lab[k]} ({e2[k]['runs']})" for k in sets], fontsize=9.5)
ax[0].invert_yaxis(); ax[0].set_xlim(0, 100); ax[0].set_xlabel('% of slice-cycles (4 HP ports × matrix cycles) [sim]')
ax[0].set_title('(a) where every port cycle goes (RTL engine, tb attribution)')
h, l = ax[0].get_legend_handles_labels(); ax[0].legend(h, l, fontsize=8.5, ncol=5, loc='lower center', bbox_to_anchor=(0.5, -0.42), frameon=False)
# (b) prefetch A/B/C
e1 = sorted(A['E1_prefetch_perf'], key=lambda x: (x['profile'], x['case']))
xs = range(len(e1)); w = 0.38
ax[1].bar([x - w / 2 for x in xs], [x['d_pf1_pct'] for x in e1], w, color=T, hatch='//', edgecolor='black', lw=0.5, label='PF 1 prefetch')
ax[1].bar([x + w / 2 for x in xs], [x['d_pf2_pct'] for x in e1], w, color=O, hatch='..', edgecolor='black', lw=0.5, label='PF 2 prefetch + preload')
ax[1].axhline(0, color='black', lw=0.8)
ax[1].set_xticks(list(xs)); ax[1].set_xticklabels([f"{x['case'].split('_')[2]}\n{x['profile']}" for x in e1], fontsize=8.5, rotation=0)
ax[1].set_ylabel('matrix cycles vs PF 0 (%) [sim]'); ax[1].set_title('(b) AGU next-entry prefetch: cycle change')
ax[1].legend(fontsize=9, frameon=False); ax[1].grid(axis='y', color=L, lw=0.5)
lim = max(0.5, max(abs(x['d_pf1_pct']) for x in e1) * 1.4, max(abs(x['d_pf2_pct']) for x in e1) * 1.4); ax[1].set_ylim(-lim, lim)
fig.tight_layout(); fig.savefig(os.path.join(H, 'R22_2_attribution_prefetch.png'), dpi=160); plt.close(fig)

# ---------------- R22_3
rows = [x for x in A.get('E4_rows', []) if 'cyc_engine_tb' in x]
if rows:
    def g(n):
        for k, v in (('qkv', 'qkv'), ('.o.', 'o'), ('gu', 'gate;up'), ('down', 'down')):
            if k in n: return v
        return '?'
    order = ['qkv', 'o', 'gate;up', 'down']
    fig, ax = plt.subplots(1, 2, figsize=(14, 4.2))
    for j, gr in enumerate(order):
        rr = [x for x in rows if g(x['case']) == gr]
        if not rr: continue
        ax[0].scatter([j + (k - len(rr) / 2) * 0.03 for k in range(len(rr))], [x['cyc'] - x['cyc_engine_tb'] for x in rr], color=[T, O, M, G][j], s=22, edgecolor='black', lw=0.4)
        fr = [100 * x['cyc_front'] / x['cyc'] for x in rr]; si = [100 * x['slice_idle'] / (4 * x['cyc']) for x in rr]
        ax[1].bar(j - 0.2, sum(fr) / len(fr), 0.38, color=T, hatch='//', edgecolor='black', lw=0.5, label='exposed front-end (CYC_FRONT)' if j == 0 else None)
        ax[1].bar(j + 0.2, sum(si) / len(si), 0.38, color=M, hatch='..', edgecolor='black', lw=0.5, label='SLICE_IDLE (% of slice-cycles)' if j == 0 else None)
    ax[0].axhline(0, color='black', lw=0.8); ax[0].set_xticks(range(4)); ax[0].set_xticklabels(order)
    ax[0].set_ylabel('cycles: bs_core − tb_engine'); ax[0].set_title('(a) whole matrix from the descriptor vs engine-only testbench [sim]')
    ax[0].grid(axis='y', color=L, lw=0.5)
    ax[1].set_xticks(range(4)); ax[1].set_xticklabels(order); ax[1].set_ylabel('% of matrix (slice-) cycles'); ax[1].legend(fontsize=9, frameon=False)
    ax[1].set_title('(b) monitor counters read through bs.stat [sim, real Qwen3 matrices]'); ax[1].grid(axis='y', color=L, lw=0.5)
    fig.tight_layout(); fig.savefig(os.path.join(H, 'R22_3_core_real.png'), dpi=160); plt.close(fig)
print('charts ok')
