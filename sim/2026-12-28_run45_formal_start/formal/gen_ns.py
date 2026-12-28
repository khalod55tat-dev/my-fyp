#!/usr/bin/env python3
"""gen_ns.py -- Run 45 (2026-12-28 PM): generate two-copy "nothing survives a start" harnesses (SymbiYosys).

For a block X with a start input, the harness instantiates two copies A and B of the unchanged RTL and checks:

    if both copies receive `start` in the same cycle T0, satisfy the block's start contract at T0 (on outputs only),
    and receive identical inputs from T0 on, then every output is identical in every cycle after T0.

The state before T0 differs between the copies in one of two ways:
  FREE : no reset; every flip-flop and memory word of A and B starts with a free (unconstrained) value, start at
         cycle 0. Covers every history, but also unreachable states: a failure is a candidate, not yet a bug.
  HIST : both copies are reset at cycle 0 and then driven by *independent* free inputs (including earlier starts)
         for H cycles; the common start is at T0 = H. Only reachable states, but histories are at most H cycles long.
A failing assertion names an output that depends on state carried over from before the start (like Run 44's rr).

Usage: python3 gen_ns.py   (writes fv_ns_<name>.sv and ns_<name>.sby for every block in BLOCKS)
"""
import re, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RTL = os.path.normpath(os.path.join(HERE, '../../../rtl'))

# name: (module, source file(s) relative to rtl/ or to this folder, params, contract on outputs at T0 ($ = copy prefix),
#        gating {output: condition}, depth after start K, history H, extra dependencies)
BLOCKS = {
  # contract: none needed (the dispatcher accepts a start in any state)
  'dispatch':     dict(mod='bs_dispatch', files=['bs_dispatch.sv'], params=dict(S=4, MAXU=8, ORD=0),
                       contract='1', gate={'g_first': '$gnt != 0', 'g_tau': '$gnt != 0', 'g_noff': '$gnt != 0',
                                           'g_scoff': '$gnt != 0', 'n_units': '$plan_done'}),
  'dispatch_ord': dict(mod='bs_dispatch', files=['bs_dispatch.sv'], params=dict(S=4, MAXU=8, ORD=1),
                       contract='1', gate={'g_first': '$gnt != 0', 'g_tau': '$gnt != 0', 'g_noff': '$gnt != 0',
                                           'g_scoff': '$gnt != 0', 'n_units': '$plan_done'}),
  'dispatch_r43': dict(mod='bs_dispatch', files=['@bs_dispatch_r43.sv'], params=dict(S=4, MAXU=8, ORD=0),
                       contract='1', gate={'g_first': '$gnt != 0', 'g_tau': '$gnt != 0', 'g_noff': '$gnt != 0',
                                           'g_scoff': '$gnt != 0', 'n_units': '$plan_done'}),
  # AGU: bs_ctrl starts a matrix only when every slice is idle (no unit, no read outstanding)
  'agu':          dict(mod='bs_agu', files=['bs_agu.sv'], params=dict(OUT=4, PF=0), contract='$idle',
                       gate={'araddr': '$arvalid', 'arlen': '$arvalid', 'tq_tag': '$tq_push', 'pr_addr': '$pr_req'}),
  'agu_nc':       dict(mod='bs_agu', files=['bs_agu.sv'], params=dict(OUT=4, PF=0), contract='1',
                       gate={'araddr': '$arvalid', 'arlen': '$arvalid', 'tq_tag': '$tq_push', 'pr_addr': '$pr_req'}),
  'agu_r44':      dict(mod='bs_agu', files=['@bs_agu_r44.sv'], params=dict(OUT=4, PF=0), contract='$idle',
                       gate={'araddr': '$arvalid', 'arlen': '$arvalid', 'tq_tag': '$tq_push', 'pr_addr': '$pr_req'}),
  # bs_ctrl: a job = bs.cfg + bs.run while idle (bs.cfg clears the counters and the sticky err); descriptor fields
  # are compared from the start pulse on (A3 §6.7: fields valid from start), control outputs and counters always
  'ctrl':         dict(mod='bs_ctrl', files=['bs_ctrl.sv'], params=dict(S=4), contract='!$busy',
                       startports=['cmd_cfg', 'cmd_run'],
                       extra=['reg sa = 1\'b0; always @(posedge clk) if (post && oa_start) sa <= 1\'b1;',
                              'wire fv = sa || oa_start;'],
                       gate={k: 'fv' for k in ('mode', 'promo_en', 'theta', 'd_in', 'n_tiles', 'hs', 'n0_base', 'n1_base',
                             'sc_base', 'st_start', 'st_nreads', 'x_src', 'y_dst', 'n_hi', 'n_any', 'topk_en', 'log2k',
                             'gumbel_en', 'n_rows', 'refine_en')}),
  # bs_ctrl with the engine-side contract: engine events (beats, reads, plan writes, tiles, bus errors) only between
  # the controller's start pulse and its job_done (the engine is idle otherwise)
  'ctrl_c':       dict(mod='bs_ctrl', files=['bs_ctrl.sv'], params=dict(S=4), contract='!$busy',
                       startports=['cmd_cfg', 'cmd_run'],
                       extra=['reg sa = 1\'b0; always @(posedge clk) if (post && oa_start) sa <= 1\'b1;',
                              'wire fv = sa || oa_start;',
                              'reg ra = 1\'b0, rb = 1\'b0;',
                              'always @(posedge clk) begin if (oa_start) ra <= 1\'b1; else if (oa_job_done || !rst_n) ra <= 1\'b0;',
                              '  if (ob_start) rb <= 1\'b1; else if (ob_job_done || !rst_n) rb <= 1\'b0; end',
                              'always @* begin if (!ra) assume (a_ev_pw == 0 && a_ev_tile == 0 && a_ev_rbeat == 0 && a_ev_ar == 0 && a_ev_rerr == 0);',
                              '  if (!rb) assume (b_ev_pw == 0 && b_ev_tile == 0 && b_ev_rbeat == 0 && b_ev_ar == 0 && b_ev_rerr == 0); end'],
                       gate={k: 'fv' for k in ('mode', 'promo_en', 'theta', 'd_in', 'n_tiles', 'hs', 'n0_base', 'n1_base',
                             'sc_base', 'st_start', 'st_nreads', 'x_src', 'y_dst', 'n_hi', 'n_any', 'topk_en', 'log2k',
                             'gumbel_en', 'n_rows', 'refine_en')}),
  # router: no read outstanding at a start (no rready can be wanted); its FIFO is not cleared by start
  'router':       dict(mod='bs_router', files=['bs_router.sv'], params=dict(OUT=4), contract='!$rready && !$o_valid',
                       gate={'o_kind': '$o_valid', 'o_data': '$o_valid', 'o_pt': '$o_valid', 'o_col': '$o_valid',
                             'o_beat': '$o_valid', 'o_row': '$o_valid', 'o_tau': '$o_valid', 'o_gend': '$o_valid'}),
  # reduce: the previous matrix is finished (done) and its y queue drained
  'reduce':       dict(mod='bs_reduce', files=['bs_reduce.sv'], params=dict(S=4), contract='!$y_valid && !$rr_en', Q=3,
                       gate={'y_tau': '$y_valid', 'y_row': '$y_valid', 'y_data': '$y_valid', 'rr_addr': '$rr_en',
                             'rr_par': '$rr_en'}),
  # stream merge (STREAM mode reorder, A3 §6.4)
  'smerge':       dict(mod='bs_stream_merge', files=['bs_stream_merge.sv'], params=dict(S=4), contract='!$v_valid',
                       gate={'v_data': '$v_valid'}),
  # planner (front-end -> Plan RAM entries), G reduced as in Run 25
  'planner':      dict(mod='bs_planner', files=['bs_planner.sv'], params=dict(G=8), contract='!$busy',
                       gate={'p_word': '$p_valid'}),
}

def ev(expr, params):
    e = expr
    for k, v in sorted(params.items(), key=lambda kv: -len(kv[0])):
        e = re.sub(r'\b%s\b' % k, str(v), e)
    e = e.replace('$clog2', 'clog2')
    import math
    return int(eval(e, {'clog2': lambda x: max(1, math.ceil(math.log2(x)))}))

def ports(path, params):
    src = open(path).read()
    m = re.search(r'module\s+\w+\s*#\s*\((.*?)\)\s*\((.*?)\);', src, re.S)
    defaults = {}
    for pm in re.finditer(r'parameter\s+int\s+(\w+)\s*=\s*([^,\n/]+)', m.group(1)):
        defaults[pm.group(1)] = pm.group(2).strip()
    P = {}
    for k, v in defaults.items():
        P[k] = params.get(k, None)
        if P[k] is None:
            P[k] = ev(v, {kk: vv for kk, vv in P.items() if vv is not None})
    body = re.sub(r'//[^\n]*', '', m.group(2))
    out = []
    for decl in re.finditer(r'(input|output)\s+logic\s*(\[[^\]]+\])?\s*([^;]*?)(?=,\s*(?:input|output)\b|$)', body, re.S):
        d, rng, names = decl.group(1), decl.group(2), decl.group(3)
        w = 1
        if rng:
            hi, lo = rng[1:-1].split(':')
            w = ev(hi, P) - ev(lo, P) + 1
        for n in names.split(','):
            n = n.strip()
            if not n:
                continue
            n = n.split('=')[0].strip()
            out.append((d, n, w))
    return out, P

def gen(name, cfg, mode):
    files = [os.path.join(HERE, f[1:]) if f.startswith('@') else os.path.join(RTL, f) for f in cfg['files']]
    pl, P = ports(files[0], cfg['params'])
    sp = cfg.get('startports')            # blocks without a start input: these inputs are forced to 1 at T0
    ins = [(n, w) for d, n, w in pl if d == 'input' and n not in ('clk', 'rst_n', 'start')]
    outs = [(n, w) for d, n, w in pl if d == 'output']
    L = []
    L.append('// generated by gen_ns.py (Run 45): two-copy "nothing survives a start" harness, block %s, mode %s' % (name, mode))
    L.append('`timescale 1ns/1ps')
    L.append('module fv_ns_%s_%s #(parameter int H = 6) (input logic clk,' % (name, mode))
    decl = []
    for n, w in ins:
        for c in ('ha', 'hb', 'c'):
            decl.append('  input logic [%d:0] %s_%s' % (w - 1, c, n))
    decl.append('  input logic ha_start, hb_start')
    L.append(',\n'.join(decl) + ');')
    T0 = '0' if mode == 'free' else 'H'
    L.append('  localparam int T0 = %s;' % T0)
    L.append('  reg [7:0] t = 8\'d0;')
    L.append('  always @(posedge clk) if (t != 8\'hff) t <= t + 8\'d1;')
    L.append('  wire rst_n = %s;' % ("1'b1" if mode == 'free' else "(t != 8'd0)"))
    L.append('  wire pre = (t < T0), at = (t == T0), post = (t > T0);')
    for c in ('a', 'b'):
        for n, w in ins:
            if sp and n in sp:
                L.append('  wire [%d:0] %s_%s = at ? 1\'b1 : (pre ? h%s_%s : c_%s);' % (w - 1, c, n, c, n, n))
            else:
                L.append('  wire [%d:0] %s_%s = pre ? h%s_%s : c_%s;' % (w - 1, c, n, c, n, n))
        L.append('  wire %s_start = at ? 1\'b1 : (pre ? h%s_start : 1\'b0);' % (c, c))
        for n, w in outs:
            L.append('  wire [%d:0] o%s_%s;' % (w - 1, c, n))
        prm = ', '.join('.%s(%s)' % (k, v) for k, v in cfg['params'].items())
        conn = ['.clk(clk)', '.rst_n(rst_n)'] + ([] if sp else ['.start(%s_start)' % c])
        conn += ['.%s(%s_%s)' % (n, c, n) for n, w in ins]
        conn += ['.%s(o%s_%s)' % (n, c, n) for n, w in outs]
        L.append('  %s #(%s) u_%s (%s);' % (cfg['mod'], prm, c, ', '.join(conn)))
    ca = cfg['contract'].replace('$', 'oa_')
    cb = cfg['contract'].replace('$', 'ob_')
    Q = cfg.get('Q', 0) if mode == 'hist' else 0    # HIST: the contract holds for the Q cycles before the start too
    L.append('  always @* if (t <= T0 && t + %d >= T0) begin assume (%s); assume (%s); end' % (Q, ca, cb))
    for x in cfg.get('extra', []):
        L.append('  ' + x)
    L.append('  always @* if (post) begin')
    for n, w in outs:
        g = cfg['gate'].get(n)
        cond = ('(%s) && ' % g.replace('$', 'oa_')) if g else ''
        L.append('    if (%s1\'b1) ns_%s: assert (oa_%s == ob_%s);' % (cond, n, n, n))
    L.append('  end')
    L.append('endmodule')
    top = 'fv_ns_%s_%s' % (name, mode)
    open(os.path.join(HERE, top + '.sv'), 'w').write('\n'.join(L) + '\n')
    return top, files

def sby(name, cfg, depth_free=24, depth_hist=28, H=8):
    for mode in ('free', 'hist'):
        top, files = gen(name, cfg, mode)
        depth = depth_free if mode == 'free' else depth_hist
        rd = '\n'.join('read -formal %s' % os.path.basename(f) for f in files)
        fl = '\n'.join(os.path.relpath(f, HERE) for f in files)
        txt = f"""# Run 45: "nothing survives a start", block {name}, mode {mode} (generated by gen_ns.py)
[options]
mode bmc
aigsmt none
depth {depth}
timeout {cfg.get('timeout', 900)}

[engines]
abc bmc3

[script]
{rd}
read -formal {top}.sv
chparam -set H {H} {top}
prep -top {top}

[files]
{fl}
{top}.sv
"""
        open(os.path.join(HERE, 'ns_%s_%s.sby' % (name, mode)), 'w').write(txt)

if __name__ == '__main__':
    sel = sys.argv[1:] or list(BLOCKS)
    for n in sel:
        sby(n, BLOCKS[n])
        print('generated', n)
