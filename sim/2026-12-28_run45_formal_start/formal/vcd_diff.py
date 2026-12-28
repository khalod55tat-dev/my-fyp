#!/usr/bin/env python3
"""vcd_diff.py <job dir> : for a FAIL trace of a two-copy harness, print per step every register / wire whose value
differs between copy u_a and copy u_b (same hierarchical name), plus the copies' common inputs. Run 45."""
import sys, re, json
def parse(fn):
    ids, scope, vals, t, cur = {}, [], {}, 0, {}
    for line in open(fn):
        l = line.split()
        if not l: continue
        if l[0] == '$scope': scope.append(l[2])
        elif l[0] == '$upscope': scope.pop()
        elif l[0] == '$var': ids.setdefault(l[3], []).append('.'.join(scope[1:] + [l[4]]))
        elif l[0].startswith('#'):
            if cur: vals[t] = dict(cur)
            t = int(l[0][1:])
        elif l[0][0] == 'b': cur[l[1]] = l[0][1:]
        elif l[0][0] in '01xz': cur[l[0][1:]] = l[0][0]
    vals[t] = dict(cur)
    return ids, vals
ids, vals = parse(sys.argv[1] + '/engine_0/trace.vcd')
names = {n: i for i, ns in ids.items() for n in ns}
out = []
for t in sorted(vals):
    v = vals[t]; d = []
    for n, i in names.items():
        if n.startswith('u_a.'):
            m = 'u_b.' + n[4:]
            if m in names and v.get(i) != v.get(names[m]):
                d.append('%s: A=%s B=%s' % (n[4:], v.get(i), v.get(names[m])))
    tv = v.get(names.get('t'), '?')
    out.append('step t=%s: %s' % (int(tv, 2) if tv not in ('?',) else tv, '; '.join(sorted(d)) or '(equal)'))
print('\n'.join(out))
