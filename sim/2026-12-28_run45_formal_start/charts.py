#!/usr/bin/env python3
"""charts.py -- Run 45: Figure R45.2 (result matrix of the two-copy start checks + depth reached). usage: python3 charts.py"""
import os, json
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
HERE = os.path.dirname(os.path.abspath(__file__))
A = json.load(open(os.path.join(HERE, 'analysis.json')))['jobs']
plt.rcParams.update({'font.family': 'Liberation Serif', 'font.size': 11})
TEAL, ORANGE, MAROON = '#1b8db6', '#f2603d', '#a0526e'
ROWS = [('dispatch_r43', 'bs_dispatch, Run-43 RTL (rr kept)'), ('dispatch', 'bs_dispatch ORD 0 (now)'),
        ('dispatch_ord', 'bs_dispatch ORD 1 (now)'), ('agu_r44', 'bs_agu, Run-44 RTL'), ('agu', 'bs_agu, Run 45 (tau cleared)'),
        ('agu_nc', 'bs_agu without start contract'), ('router', 'bs_router'), ('reduce', 'bs_reduce'),
        ('planner', 'bs_planner (G 8)'), ('smerge', 'bs_stream_merge'), ('ctrl', 'bs_ctrl (bs.cfg + bs.run)'), ('ctrl_c', 'bs_ctrl, engine events only in a job')]
COL = {'bug': MAROON, 'contract': ORANGE, 'unreach': '#f9cfa6', 'clean': '#cfe8f2'}
fig, (ax, bx) = plt.subplots(1, 2, figsize=(15, 6.4), gridspec_kw=dict(width_ratios=[1.35, 1]))
for i, (k, lab) in enumerate(ROWS):
    y = len(ROWS) - 1 - i
    ax.text(-0.05, y + 0.5, lab, ha='right', va='center', fontsize=11)
    for c, mode in enumerate(('free', 'hist')):
        r = A.get('ns_%s_%s' % (k, mode))
        if r is None:
            ax.add_patch(Rectangle((c, y), 1, 1, fc='#f2f2f2', ec='#999999')); ax.text(c + .5, y + .5, 'not run', ha='center', va='center', color='#777777', fontsize=10)
            continue
        hatch = '//' if r['status'] == 'BOUNDED' else None
        ax.add_patch(Rectangle((c, y), 1, 1, fc=COL[r['class']], ec='#333333', hatch=hatch, lw=0.8))
        if r['status'] == 'FAIL':
            t = 'FAIL at start+%d\n%s' % (r['after'], ', '.join(r['failed'][:2]))
        else:
            t = 'clean to start+%d%s' % (r['after'], '' if r['status'] == 'PASS' else '\n(time-out)')
        ax.text(c + .5, y + .5, t, ha='center', va='center', fontsize=9.5, color='white' if r['class'] == 'bug' else 'black',
                bbox=dict(fc='white', ec='none', alpha=0.8, pad=1) if hatch else None)
ax.set_xlim(-2.2, 2); ax.set_ylim(0, len(ROWS)); ax.axis('off')
ax.text(0.5, len(ROWS) + .15, 'FREE\n(any state)', ha='center', va='bottom', fontsize=11, weight='bold')
ax.text(1.5, len(ROWS) + .15, 'HIST\n(reset + 8 free cycles)', ha='center', va='bottom', fontsize=11, weight='bold')
for lab, col in (('state survives, reachable (fixed)', MAROON), ('needs the start contract (by design)', ORANGE),
                 ('FREE only: unreachable state', '#f9cfa6'), ('no violation (hatched: solver time-out)', '#cfe8f2')):
    ax.add_patch(Rectangle((0, 0), 0, 0, fc=col, ec='#333333', label=lab))
ax.legend(loc='upper center', bbox_to_anchor=(0.2, -0.01), ncol=2, fontsize=9.5, frameon=False)
ax.set_title('(a) Two copies, identical inputs after a common start: are all outputs equal? [formal, bounded]', fontsize=12, pad=46)
labs, dep, cols, hat = [], [], [], []
for k, lab in ROWS:
    for mode in ('free', 'hist'):
        r = A.get('ns_%s_%s' % (k, mode))
        if r is None: continue
        labs.append('%s %s' % (k, mode.upper())); dep.append(r['after']); cols.append(COL[r['class']]); hat.append('//' if r['status'] == 'BOUNDED' else '')
yy = range(len(labs))[::-1]
for y, d, c, h in zip(yy, dep, cols, hat):
    bx.barh(y, d, color=c, edgecolor='#333333', hatch=h, lw=0.8)
    bx.text(d + 0.3, y, str(d), va='center', fontsize=9)
bx.set_yticks(list(yy)); bx.set_yticklabels(labs, fontsize=9)
bx.set_xlabel('cycles after the start: violation found at / checked without violation up to')
bx.set_title('(b) Depth after the start edge', fontsize=12)
bx.spines[['top', 'right']].set_visible(False)
plt.tight_layout()
plt.savefig(os.path.join(HERE, 'R45_2_start_checks.png'), dpi=160)
print('ok')
