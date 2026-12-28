#!/usr/bin/env python3
"""analyse.py -- Run 45: collect the two-copy formal jobs (formal/run_*.log) into analysis.json and tables.md.
The first ns_agu_free job of run_all.log ran on the Run-44 AGU (before the tau fix) and is renamed ns_agu_r44_free.
usage: python3 analyse.py"""
import os, re, json, glob
HERE = os.path.dirname(os.path.abspath(__file__)); F = os.path.join(HERE, 'formal')
res = {}
for log in sorted(glob.glob(os.path.join(F, 'run_*.log'))):
    seen_agu = False
    for l in open(log):
        m = re.match(r'RESULT (\S+) (\S+) (\d+) ?(.*)', l.strip())
        if not m: continue
        job, st, sec, info = m.group(1), m.group(2), int(m.group(3)), m.group(4)
        if os.path.basename(log) == 'run_all.log' and job == 'ns_agu_free':
            job = 'ns_agu_r44_free'
        steps = re.search(r'steps=(\d+)', info); frames = re.search(r'frames=(\d+)', info)
        failed = sorted(set(x for x in re.findall(r'ns_[a-z_0-9]+', info) if not re.search(r'_(free|hist)$', x)))
        res[job] = dict(status=st, sec=sec, steps=int(steps.group(1)) if steps else None,
                        frames=int(frames.group(1)) if frames else None, failed=[x[3:] for x in failed])
H = 8
DEPTH = {'free': 24, 'hist': 28}
def after(job, r):
    """cycles after the start covered (BMC) or the step of the violation (relative to the start)"""
    mode = job.rsplit('_', 1)[1]; T0 = 0 if mode == 'free' else H
    if r['status'] == 'FAIL': return r['steps'] - 1 - T0
    k = r['frames'] if r['status'] == 'BOUNDED' else DEPTH[mode]
    return k - 1 - T0
# classification (written after reading every counterexample with formal/vcd_diff.py)
CLS = {
  'ns_dispatch_r43_free': ('bug', 'Run-43 bs_dispatch: rr not cleared (fixed in Run 44) → first grant to another slice'),
  'ns_dispatch_r43_hist': ('bug', 'same, reachable: a grant in the 8-cycle history moves rr'),
  'ns_agu_r44_free':      ('bug', 'Run-44 bs_agu: STREAM read tags carry the previous matrix tile index tau'),
  'ns_agu_r44_hist':      ('bug', 'same, reachable: a grant of tile 0x800 in the history, then a STREAM job'),
  'ns_agu_nc_free':       ('contract', 'without the start contract (slice idle) reads still outstanding change arvalid: by design'),
  'ns_router_free':       ('unreach', 'read / write pointers differ while the FIFO is empty (unreachable: wp − rp = cnt)'),
  'ns_reduce_free':       ('unreach', 'a reduce read still in the 2-stage sum pipeline at the start (contract: quiet ≥ 3 cycles)'),
  'ns_ctrl_free':         ('contract', 'BEATS_PLANNED (stat_data) took an engine event that arrived while idle, with the last job\'s planned beats pb'),
  'ns_ctrl_hist':         ('contract', 'same, reachable only if the engine reports plan writes / tiles while no job runs (it cannot): counters are totals by design'),
  'ns_ctrl_c_free':       ('unreach', 'fr_on (front-end-exposed flag) set while idle: CYC_FRONT keeps counting after bs.cfg (every job clears it in FLUSH)'),
  'ns_planner_free':      ('unreach', 'stale event register (bv) while idle: its V_MEND is applied after the start clears in the same cycle'),
}
for j, r in res.items():
    if j not in CLS:
        CLS[j] = ('clean', 'no violation' + (' (bounded)' if r['status'] == 'BOUNDED' else ''))
    r['class'], r['note'] = CLS[j]; r['after'] = after(j, r)
rows = []
for j in sorted(res):
    r = res[j]
    rows.append('| %s | %s | %s | %d | %s | %s |' % (j[3:], r['status'], (('violation at start + %d' % r['after']) if r['status'] == 'FAIL'
                else ('clean to start + %d' % r['after'])), r['sec'], ', '.join(r['failed']) or '–', r['note']))
md = ['# Run 45 tables: two-copy "nothing survives a start" checks [formal, bounded]', '',
      'FREE: free initial state, start at cycle 0. HIST: reset, independent free inputs for H = 8 cycles, common start at 8. '
      'Depth = BMC frames; "start + k" = cycles after the start edge.', '',
      '| job | result | depth | s | failing outputs | reading |', '|---|---|---|---|---|---|'] + rows
open(os.path.join(HERE, 'tables.md'), 'w').write('\n'.join(md) + '\n')
json.dump(dict(H=H, depth=DEPTH, jobs=res), open(os.path.join(HERE, 'analysis.json'), 'w'), indent=1)
print('\n'.join(md))
