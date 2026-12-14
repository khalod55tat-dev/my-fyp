import re, glob, os, base64, markdown, html
H = os.path.dirname(os.path.abspath(__file__)); ROOT = '/home/claude/my-fyp'
def b64(p): return 'data:image/png;base64,' + base64.b64encode(open(p, 'rb').read()).decode()
GROUPS = {
 'A': ('Closest prior art: deciding what to fetch and at which precision',
       'These designs, like BitSieve, decide per weight channel or column how many bits to bring from memory, or store weights so that a lower precision can be read as a prefix of a higher one. They are the papers a reviewer will hold against contributions C1 (budget-exact per-token tiering) and C2 (nested residual planes). Read them first.'),
 'B': ('FPGA LLM decode accelerators: the baselines',
       'Complete FPGA designs for LLM inference, most on the same Kria KV260 board. They show how others split the work between the ARM processing system (PS) and the programmable logic (PL), how they use the AXI HP ports, and what tokens per second a dense design reaches. BitSieve must be compared with them on equal board, clock, ports and precision.'),
 'C': ('Compute datapaths and accelerator cores',
       'How other designs build the arithmetic: lookup tables instead of multipliers, bit-slice processing, vector-quantised codebooks, reconfigurable systolic arrays and HLS libraries. Compare each with BitSieve\'s operand-broadcast lanes ({0, x, 2x, 3x}), the 4-DSP scale stage and the vector unit.'),
 'D': ('Memory system and platform',
       'BitSieve is memory-bound: its speed comes from moving fewer DRAM bytes. These sources explain how DRAM and the Zynq UltraScale+ memory path really behave (banks, rows, bursts, controller ports, AXI latency and QoS), how to simulate it, and what "near-memory" means. They decide which of BitSieve\'s bandwidth assumptions hold on the board.'),
 'E': ('Hardware units and kernels',
       'Algorithms and their hardware or kernel mappings behind specific BitSieve blocks: online softmax and base-2 softmax (VU attention), histogram top-K (front-end, KV selection), fused Gumbel sampling (LM head), work-centric decomposition (end-of-matrix imbalance), parallel prefix (planner), counter-based random numbers (Gumbel noise unit) and KV-cache traffic reduction (long contexts).'),
}
files = sorted(glob.glob(os.path.join(H, '[A-E][0-9]*.md')))
def title_of(t): return re.search(r'^# (.+)$', t, re.M).group(1).strip()
def readfrom(t):
    m = re.search(r'\*\*Read from:\*\*\s*([^\n]+)', t); s = m.group(1) if m else ''
    return 'full text' + (' (partial)' if re.search(r'cut|partial|first', s[:200]) else '') if s.lower().startswith('full') else s[:60]
css = """@page{size:A4;margin:16mm 15mm 16mm 15mm} body{font-family:'Liberation Serif',serif;font-size:10.6pt;line-height:1.42;color:#141414}
h1{font-size:19pt;color:#0d4f6c;border-bottom:2px solid #1b8db6;padding-bottom:5px;margin-top:0} h2{font-size:13pt;color:#0d4f6c;margin:14px 0 4px}
h3{font-size:11.2pt;color:#a0526e;margin:10px 0 3px} p{margin:4px 0 6px} ul,ol{margin:3px 0 6px 0;padding-left:20px} li{margin:1px 0}
table{border-collapse:collapse;font-size:9pt;margin:6px 0;width:100%} th,td{border:1px solid #bbb;padding:3px 5px;vertical-align:top} th{background:#e8f3f8}
code{font-family:'Liberation Mono',monospace;font-size:8.8pt;background:#f3f3f3;padding:0 2px} pre{background:#f5f5f5;padding:6px;font-size:8.4pt;white-space:pre-wrap;border-left:3px solid #1b8db6}
a{color:#1b8db6;word-break:break-all} .paper{page-break-before:always} .fig{text-align:center;margin:10px 0;page-break-inside:avoid} .fig img{max-width:100%;max-height:200mm}
.cap{font-size:9.2pt;color:#444;text-align:left;margin-top:3px} .meta{font-size:9.4pt;background:#f2f8fb;border-left:3px solid #1b8db6;padding:5px 8px;margin:6px 0}
.cover{text-align:left;padding-top:60mm} .cover h1{font-size:28pt;border:none} .sub{font-size:14pt;color:#1b8db6} .group{page-break-before:always;padding-top:30mm}
.group h1{font-size:24pt} .tag{display:inline-block;background:#1b8db6;color:#fff;padding:1px 8px;border-radius:3px;font-size:10pt;margin-bottom:6px}
.toc td{border:none;border-bottom:1px solid #e3e3e3} .note{font-size:9.6pt;color:#555}"""
out = []
out.append(f"""<div class='cover'><div class='tag'>BitSieve · FYP2 study guide</div><h1>The architecture and microarchitecture papers behind BitSieve</h1>
<p class='sub'>A detailed, paper-by-paper explanation: the problem, the background, how the hardware works, a worked example, the reported results, the limits, and what each one means for BitSieve</p>
<p style='margin-top:20mm'>Prepared for Khalid Ahmed Elzubair Ahmed · UTM Electrical Engineering · supervisor Dr Arnidza Ramli<br/>14 December 2026 · {len(files)} papers in 5 groups</p></div>""")
# how to read
rows = ''.join(f"<tr><td>{os.path.basename(f)[:2]}</td><td>{html.escape(title_of(open(f).read()))}</td><td>{html.escape(readfrom(open(f).read()))}</td></tr>" for f in files)
out.append(f"""<div class='paper'><h1>How to use this guide</h1>
<p>Each chapter explains one paper (a few cover two or three closely related papers) in the same order: <b>the problem</b>, <b>background you need</b>, <b>the key idea</b>, <b>how it works</b> (the architecture and microarchitecture walk-through, the longest part), <b>a worked example</b>, <b>the results the paper reports</b>, <b>limitations</b> and <b>what it means for BitSieve</b>. Each ends with a block diagram of the design.</p>
<p><b>Honesty rules used throughout.</b> Every number in "Results" is one the paper itself reports. Worked examples marked <i>illustrative</i> use made-up numbers to show the mechanism. The diagrams are redrawn from each paper's text; they are <i>not</i> the authors' own figures, so check the paper's figures before you reproduce one in the thesis. Where a source could only be read in part, the chapter says so. Many papers are 2025–2026 preprints: check their publication status before citing.</p>
<p><b>Suggested reading order.</b> Start with the BitSieve recap and the map on the next pages, then group A (closest prior art), group D chapters 4 and 6 (HP-port sharing and the "near-memory" question, both relevant to the thesis title), then group B (baselines). Groups C and E can be read per block, when you work on the lanes, VU, planner or LM head.</p>
<h2>Papers covered and how they were read</h2><table class='toc'><tr><th>#</th><th>Paper</th><th>Read from</th></tr>{rows}</table></div>""")
# BitSieve recap
out.append(f"""<div class='paper'><h1>BitSieve in one page (the reference point for every comparison)</h1>
<p>BitSieve is an FPGA engine for batch-1 LLM decoding on a Kria KV260. For every token and every matrix it (1) reads the INT8 activation vector x, (2) builds a 15-bin log histogram of |x| and scans it to choose, under an <b>exact byte budget</b>, which input columns are <i>hi</i> (8-bit: base planes P0, P1 + residual planes R0, R1), <i>lo</i> (4-bit: P0, P1 only) or <i>skip</i>, (3) turns those choices into a plan of DRAM burst runs over a bit-plane weight layout, and (4) replays the plan for every 1 024-row tile on 4 slices. Each slice owns one AXI HP port (16-beat, 256-B reads, 16 outstanding) and 64 multiplier-free lanes that pick an operand from a broadcast bus {{0, x, 2x, 3x}} with a 2-bit weight code and accumulate into 24-bit words. 4 DSPs per slice apply the 8-bit group scales, and a 4-way reduce adds the slices' partial outputs. A vector unit (VU) does norms, attention with online softmax, and the two-pass LM head's refinement; a top-K tracker and a Gumbel noise unit sit on the reduce output.</p>
<div class='fig'><img src='{b64(ROOT + "/diagrams/solid_v2/S1v2_SoC_KV260_F6.png")}'/><p class='cap'>BitSieve SoC on the KV260 (format F6, from the research runs): PS DDR4 reached through 4 HP ports, the engine's front-end, 4 replay slices and the VU in the PL.</p></div></div>
<div class='paper'><div class='fig'><img src='{b64(ROOT + "/diagrams/solid_v2/S3v2_Engine_KV260_F6.png")}'/><p class='cap'>BitSieve engine (format F6): shared front-end (histogram, scan, tier map, planner), Plan RAM, 4 replay slices with AGU, router, lanes and scale DSPs, and the reduce.</p></div>
<h2>Terms used in the comparisons</h2><ul>
<li><b>Memory-bound decode:</b> at batch 1 each weight is used once per token, so time ≈ bytes read ÷ bandwidth; saving bytes saves time.</li>
<li><b>Bit-plane layout:</b> the bits of many weights stored together by bit position, so a reader can fetch only the high bits.</li>
<li><b>Budget-exact:</b> the number of columns at each precision is fixed per token by the descriptor, so the bytes per token are known in advance.</li>
<li><b>PS / PL:</b> processing system (ARM cores and DDR controller) / programmable logic (the FPGA fabric) of a Zynq UltraScale+ device.</li>
<li><b>AXI HP port:</b> a 128-bit high-performance port from the PL into the PS memory system; the KV260 engine uses HP0–HP3.</li></ul></div>""")
out.append(f"""<div class='paper'><h1>Map of the papers</h1><p>Where each group connects to BitSieve. The arrows name the BitSieve blocks each group informs.</p>
<div class='fig'><img src='{b64(H + "/mmd/MAP.png")}'/></div></div>""")
fig = 0; cur = None
for f in files:
    g = os.path.basename(f)[0]; t = open(f).read()
    if g != cur:
        cur = g; gt, gd = GROUPS[g]
        out.append(f"<div class='group'><div class='tag'>Group {g}</div><h1>{gt}</h1><p style='font-size:12pt'>{gd}</p></div>")
    name = os.path.basename(f)[:-3]; png = os.path.join(H, 'mmd', name + '.png'); tt = title_of(t)
    t = re.sub(r'```mermaid\n.*?```', '@@FIG@@', t, flags=re.S)
    t = re.sub(r'^# .+\n', '', t, count=1, flags=re.M)
    body = markdown.markdown(t, extensions=['tables', 'fenced_code', 'sane_lists'])
    body = re.sub(r'<p>(<strong>Authors / venue / year:</strong>.*?)</p>', r"<div class='meta'>\1</div>", body, count=1, flags=re.S)
    cap = f"<p class='cap'>Figure {name[:2]}. {html.escape(tt)}: architecture / dataflow, redrawn from the paper's text (not the authors' figure).</p>"
    figh = f"<div class='fig'><img src='{b64(png)}'/>{cap}</div>"
    body = body.replace('<p>@@FIG@@</p>', figh).replace('@@FIG@@', figh)
    out.append(f"<div class='paper'><div class='tag'>{name[:2]}</div><h1>{html.escape(tt)}</h1>{body}</div>")
doc = f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{''.join(out)}</body></html>"
open(os.path.join(H, 'guide.html'), 'w').write(doc); print('html', len(doc) // 1024, 'KB')
