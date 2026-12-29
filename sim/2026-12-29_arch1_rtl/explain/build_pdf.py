"""A5_Shared_Fetch_Explained.pdf: the detailed explanation, printed from HTML with Chromium. usage: python3 build_pdf.py <out.pdf>"""
import base64, os, subprocess, sys, html
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../../.."); D = f"{ROOT}/diagrams/daily"
img = lambda p, w="100%": f'<img style="width:{w}" src="data:image/png;base64,{base64.b64encode(open(p, "rb").read()).decode()}">'
fig = lambda p, cap, w="100%": f'<figure>{img(p, w)}<figcaption>{cap}</figcaption></figure>'
ch = lambda n: f"{HERE}/charts/{n}.png"
def tab(head, rows, cls=""): return f'<table class="{cls}"><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"
code = lambda s: f"<pre>{html.escape(s.strip(chr(10)))}</pre>"
def link(a, t): return f'<a href="https://arxiv.org/abs/{a}">{t}</a>'
B = f"""
<h1>Shared-fetch BitSieve, explained</h1>
<p class="sub">One weight read for up to four tokens. Architecture step of 29 December 2026.<br>Prepared for Khalid Ahmed Elzubair Ahmed, FYP2, Universiti Teknologi Malaysia</p>

<h2>1. The result</h2>
<p>Until now BitSieve read the weights again for every token. The new engine reads them once and uses them for up to four tokens. Activation steering stays the core: the activations still decide, column by column, how many bits of each weight are read. The difference is that the four tokens decide together. "Today" below means the engine before this step.</p>
{tab(["Qwen3-0.6B, one DDR4 channel, context 512", "Today", "New, 4 tokens per read"], [["Reading the prompt", "75 tok/s", "<b>255 tok/s</b>"], ["Four users at once, total", "62 tok/s", "<b>163 tok/s</b>"], ["One user, average of 8 kinds of task", "62 tok/s", "<b>109 tok/s</b>"], ["Bits read per weight", "3.0 for one token", "<b>3.5 for all four</b>"], ["Distance to the full-precision model (KL, lower is better)", "0.206", "<b>0.178</b>"], ["LUTs of one lane block", "6 882 for one token", "5 514 for two, 10 695 for four"]])}
<p class="note"><b>How solid are these numbers?</b> Quality is measured in software on the real weights. Speed comes from a cycle model that was checked against the RTL. Size is a Yosys estimate. Nothing has run in Vivado or on the KV260 yet, and the engine has no controller, LM head or board connection yet.</p>

<h2>2. Why the old way reached its limit</h2>
<p>For each token the engine must read weights from DRAM, and DRAM is slow. On one DDR4 channel this takes 87 % of the time of a token. The arithmetic is not the problem.</p>
{fig(ch("C4_time_per_pass"), "Chart 1. Where the time goes [simulated]. A pass for four tokens takes only 16 % longer than today's pass for one.", "88%")}
<p>So there are two ways to get faster: read fewer bits per token, or use each read more often. The first way was tried hard (section 7). At equal quality, one token still needs about 2.7 bits per weight instead of 3.0. That is only 10 % less. The second way gives much more.</p>
{fig(ch("C2_bits_per_token"), "Chart 2. Weight bits per token at the quality of today's engine [measured]. Four tokens per read need 3.4 times fewer bits each.")}

<h2>3. The idea</h2>
<h3>Why simple sharing fails</h3>
<p>Different tokens need different columns. In the example below, each of four tokens skips 293 of 1 024 columns. If one read has to serve all four, it must contain every column that any of them needs, and only 19 columns can still be skipped.</p>
{fig(D + "/A5_2_Why_The_Ladder_F1.png", "Figure 1. Real data from Qwen3-0.6B, layer 13.")}
<h3>The precision ladder</h3>
<p>The answer is to stop deciding only between "read" and "skip". A column that matters a little gets a few bits. The steps are:</p>
<ol>
<li><b>Score.</b> For each column, add up the size of the activation over the four tokens.</li>
<li><b>Sort into bins.</b> Two bins per factor of two. This needs no sorting hardware, only a histogram.</li>
<li><b>Find one threshold, the cut.</b> Columns below the cut are skipped. Up to 2 bins above it they get 2 bits, from 3 bins above 4 bits, from 6 bins 6 bits, from 10 bins 8 bits. The cut is as low as the byte budget allows.</li>
<li><b>Use the rest of the budget.</b> Bits that are left over go to the columns that just missed a step.</li>
</ol>
<p>So the number of bytes is still fixed before the read starts, as in the original BitSieve. The hardware finds one number, the cut, and everything else follows from it.</p>
<h3>Worked example, real numbers</h3>
<p>Five columns of the same matrix. The budget is 3.5 bits per weight, and the scan finds the cut at bin 7.</p>
{tab(["Column", "Activation of token 0, 1, 2, 3", "Score", "Bin", "Bits read"], [["203", "−4, 1, 0, −1", "6", "5", "skip"], ["202", "−1, −6, −5, −4", "16", "8", "2"], ["201", "0, −2, 20, 17", "39", "10", "4"], ["224", "19, 27, −6, −13", "65", "12", "4 + 2 left over = 6"], ["277", "182, 94, 66, 23", "365", "16", "6 + 2 left over = 8"]], "num")}
<p>Over all 1 024 columns: 26 skipped, 322 at 2 bits, 568 at 4, 98 at 6 and 10 at 8. That is exactly 3.5 bits per weight.</p>
<h3>A weight code that can stop anywhere</h3>
<p>Reading only the first 2 bits of a weight must give a useful value. The old code could not do that: its first 2 bits meant "0 or ±5.5", and every test of a 2-bit tier failed. The new code gives each bit the meaning +1 or −1 times its place value. Whatever number of bits is read, the result is the middle of the remaining range.</p>
{tab(["Weight 37.4 (in steps of the scale), stored as 10100101", "Value used", "Error"], [["2 bits: 10", "32", "5.4"], ["4 bits: 1010", "40", "2.6"], ["6 bits: 101001", "38", "0.6"], ["8 bits: 10100101", "37.5", "0.1"]], "num")}
<h3>Where four tokens come from</h3>
{tab(["Situation", "The four tokens are", "Limit"], [["Reading the prompt", "four neighbouring words of the prompt", "none, always works"], ["Several users or answers", "one word of each", "different texts share a little less: 3.6 bits instead of 3.5"], ["One user", "the next word plus up to three guesses", "helps only when guesses are right"]])}
<p>The guesses need no second model. The engine looks for the last words earlier in the text and proposes what followed there. Wrong guesses are thrown away, so they cost time but do not enter the answer. One detail for the viva: the column choice depends on all tokens of a pass, so the exact numbers of a token change slightly with its neighbours. The quality figures in section 4 include this effect.</p>

<h2>4. Quality</h2>
{fig(ch("C1_quality_vs_bits"), "Chart 3. Average of three WikiText passages [measured]. New points use the number formats of the hardware.")}
{tab(["", "Bits per weight", "Wiki", "Code", "Notes"], [["Today, 1 token", "3.0", "0.206", "0.201", "0.176"], ["New, 1 token", "2.7", "0.191", "0.199", "0.148"], ["New, 2 tokens", "3.2", "0.190", "0.215", "0.156"], ["<b>New, 4 tokens</b>", "<b>3.5</b>", "<b>0.178</b>", "<b>0.185</b>", "<b>0.159</b>"], ["New, 8 tokens", "3.7", "0.180", "0.210", "0.146"], ["Today's rule, 4 tokens", "3.5", "0.360", "0.314", "0.267"], ["Plain INT4", "4.0", "0.498", "0.356", "0.361"]], "num")}
<p><b>KL</b> measures how far the word probabilities move away from those of the full-precision model; 0 means identical. The test texts were not used to tune anything. They are small (five passages of 512 tokens) and the model is small, so a larger test is on the list.</p>
<p class="note"><b>A weak point to know before the viva.</b> A plain INT4 design could share its reads too. Against that, steering reads 33 % fewer bits with one token but only 12 % fewer with four. With four tokens the main advantage of steering is quality (0.178 against 0.498), and most of the extra speed comes from sharing.</p>

<h2>5. Speed</h2>
<p>A pass for four tokens takes 18.6 ms on one channel. The three cases follow from that:</p>
<ul>
<li><b>Prompt:</b> the LM head is not needed, so a pass takes 15.7 ms. 4 / 15.7 ms = 255 tok/s.</li>
<li><b>Four users:</b> each user has a separate KV cache, which must be read separately, and the budget is 3.6 bits. This gives 163 tok/s in total, 41 for each user.</li>
<li><b>One user:</b> the real model wrote 16 answers (8 prompts, 3 582 tokens), and the guessing was replayed on them. A pass produced 1.89 tokens on average and took 17.4 ms. This gives 109 tok/s.</li>
</ul>
{fig(ch("C3_one_user_by_task"), "Chart 4. One user, by task [simulated]. The gain is large when the answer repeats parts of the text, and small for free writing.")}
{tab(["With 8 near-memory units (A4 organisation)", "Today", "New, 4 tokens"], [["Reading the prompt", "419 tok/s", "1 071 tok/s"], ["One user", "362 tok/s", "520 tok/s"]])}
<p>With 8 units the weights are no longer the main limit. The vector steps at the host then take 1.2 of 4.2 ms.</p>
<p><b>Is the speed model right?</b> It was compared with the RTL on 12 real cases. On the large matrices the model is 0 to 6 % slower than the RTL. On small matrices with scattered columns it is 12 to 28 % slower. So the numbers above are on the careful side. The model still assumes a DDR efficiency and a vector unit that are not measured or built.</p>

<h2>6. The hardware</h2>
{fig(D + "/A5_1_Shared_Fetch_Engine_F6.png", "Figure 2. The engine. Orange blocks are the new decision logic. Both figures are on full pages at the end.")}
<h3>Front-end: <code>bsf_frontend.sv</code></h3>
<p>The activations of the four tokens arrive once, 4 columns per cycle, while the vector unit writes them. The block computes the score and the bin, stores the bin, and counts it in a histogram. Then the scan moves the cut down one bin per cycle. Because the four steps have fixed distances, the cost of the next lower cut is always the sum of four histogram entries:</p>
{code('''
planes(c) = planes(c+1) + H[c] + H[c+3] + H[c+6] + H[c+10]
stop before planes(c) > budget
''')}
<p>The scan takes at most about 22 cycles. Afterwards the block sends out the number of 2-bit planes (0 to 4) for each column.</p>
<h3>Planner: <code>bsf_planner.sv</code></h3>
<p>It turns "planes per column" into bursts. In DRAM the weights are stored plane by plane: first the top 2 bits of all columns, then the next 2 bits, and so on. Neighbouring columns that need the same plane become one burst. The dispatcher, address units and routers are the existing ones, with one new mode (<code>SF = 1</code>). With <code>SF = 0</code> they behave as before, and all old tests still pass on that version.</p>
<h3>Lanes: <code>bsf_lanes.sv</code></h3>
<p>One weight beat holds 2 bits of 64 rows. It goes to all four tokens at the same time. Two bits can only mean −3, −1, +1 or +3, so a lane needs no multiplier. It selects x or 3x, changes the sign if needed, and adds:</p>
{code('''
sum[token][row] = sum[token][row] + (±1 or ±3) * x[token] * 4^(3 - plane)
''')}
<p>Tokens share everything except the arithmetic: the read, the address path, the scale buffer and the control exist once. Only operands, sums, scale multipliers and output buffers exist per token. With 9-bit activations the sums can never overflow 24 bits (128 × 255 × 255 &lt; 2<sup>23</sup>).</p>
<h3>Engine: <code>bsf_engine.sv</code></h3>
{tab(["Port group", "Meaning"], [["<code>d_in, n_tiles, hs, budget, *_base</code>", "size of the matrix, tile height, planes allowed, addresses in DRAM"], ["<code>x_valid / x_ready / x_data</code>", "activations, 4 columns × 4 tokens × 9 bits per beat"], ["<code>ar*, r*</code>", "4 AXI read ports, 128 bits, at most 16 open reads each"], ["<code>y_valid / y_ready / y_data</code>", "results, 4 rows × 4 tokens per beat"]])}
<p>K (tokens per read) is a parameter: 1, 2 or 4. If a pass has fewer tokens, the unused ones get x = 0 and change nothing.</p>

<h2>7. What was tried and dropped</h2>
{tab(["Idea", "Hope", "What came out"], [
["Rotate the activations so that few columns carry most of the signal (" + link("2507.01299", "LaRoSA") + ", " + link("2611.20549", "RoShift") + ")", "far fewer columns to read", "90 % of the energy does move from 753 to 183 columns. But 4-bit weights get worse in the rotated form. Net gain 6 to 15 % on one matrix type, about nothing on another. Not worth one extra matrix per layer."],
["Subtract the average activation", "35 to 70 % of the input energy is the same for every token", "no quality gain once the ladder is used"],
["Guess tokens with a cheaper pass of the same weights", "no second model needed", "quality drops fast: KL doubles for every half bit removed. Judged from the KL, not measured further."],
["Old skip rule with four tokens", "no new hardware", "KL 0.360 against 0.206 today"]])}

<h2>8. How it was checked</h2>
<ul>
<li>A golden model in Python (<code>model/golden/bitsieve_sf.py</code>) computes the exact expected result.</li>
<li>The test bench compares every plan entry, every read and every output of every token.</li>
<li>71 runs, 0 errors: 10 small constructed cases and 12 cases from real Qwen3 matrices, with a friendly memory and with a hostile one (random delays up to 300 cycles, random pauses).</li>
<li>12 faults were built in on purpose. The committed tests catch all 12.</li>
<li>One real bug was found this way while optimising: the drain read a word that does not exist at the end of each block. The faulty version failed on 7 of the 13 four-token cases.</li>
<li>The GitHub checks now include this engine.</li>
</ul>

<h2>9. RTL optimisation</h2>
{fig(ch("C5_lane_size"), "Chart 5. Size of one lane block [Yosys estimate]. The engine has four of them.")}
{tab(["Step", "What changed"], [
["1", "The zero for a fresh sum became a register reset. It no longer costs a LUT per bit."],
["2", "Select, change sign and add now fit one LUT per bit on the carry chain."],
["3", "The \"fresh\" flag is computed one cycle earlier and registered, so one signal serves all lanes."],
["4", "Both output buffers share one adder."],
["5", "The sums had a second memory copy only for the drain. The drain now borrows the main read port 15 cycles per block, about 0.4 % of the time, and the copy is gone (LUT RAM for one token: 232 → 150 cells)."]])}
<p>The smaller number of each pair in the chart assumes a hand mapping of step 2. A SAT check proved it equal to the RTL, but Vivado has to show whether it finds the same mapping.</p>
{tab(["Whole matrix engine [estimate]", "LUT", "LUT used as RAM"], [["Today, 1 token", "about 36 000", "about 9 000"], ["New, 2 tokens", "30 000 to 35 000", "about 10 000"], ["New, 4 tokens", "52 000 to 62 000", "about 17 000"]], "num")}
<p>The KV260 has 117 000 LUTs, and the LM head, board layer and vector unit also need space. Two tokens fit comfortably. Four tokens will be tight. If LUTs run out, the adders can move into 512 of the 1 248 DSP blocks (<code>LDSP = 1</code>, already tested).</p>

<h2>10. What is not done</h2>
<ol>
<li>Sort the columns by how often they are read, so that bursts get longer. This costs no hardware.</li>
<li>Controller and LM head for four tokens, then the board layer.</li>
<li>Vivado timing and area, then a run on the KV260.</li>
<li>Start reading before the scan has finished. This helps most with 8 units.</li>
<li>Tests with more text and with a larger model.</li>
<li>A wider search before claiming that the idea is new.</li>
</ol>
<p><b>Question for Dr Arnidza:</b> should the main claim of the thesis be steering for one token, or steering shared by several tokens? Proposal: the second, with the first as the baseline.</p>

<h2>11. Related work</h2>
{tab(["Work", "What it does", "Difference"], [
[link("2511.04477", "SpQt"), "skips weight columns on personal devices", "one token at a time; it lists batches as future work"],
[link("2505.14884", "Polar Sparsity"), "shows that the union of active neurons grows with the batch", "switches to skipping attention heads instead"],
[link("2610.02598", "SpAx"), "three levels per column: full, approximate, skip", "one token, weights offloaded from a GPU"],
[link("2508.07227", "LP-Spec"), "speculative decoding in LPDDR memory", "shares the read, but reads all weights"],
[link("2612.09494", "BitAcc"), "near-memory DDR5 for ternary models", "needs changed DRAM chips and a ternary model"],
['<a href="https://github.com/apoorvumang/prompt-lookup-decoding">Prompt lookup</a>', "guesses tokens from the text itself", "software only; the one-user case uses this idea"]])}

<h2>12. Words used here</h2>
{tab(["Word", "Meaning"], [["Column", "all weights that are multiplied by the same activation. If the activation is small, the column matters little."], ["Plane", "2 bits of every weight in a column. A weight has 4 planes."], ["Pass", "one trip through the whole model"], ["Budget", "planes allowed per matrix, fixed before the read"], ["LM head", "the last matrix, which gives a score to each of the 151 936 words"], ["KV cache", "stored results of earlier tokens, needed for attention"], ["K", "number of tokens that share a read"]])}
<div class="land">{img(D + "/A5_2_Why_The_Ladder_F1.png", "auto")}</div>
<div class="land">{img(D + "/A5_1_Shared_Fetch_Engine_F6.png", "auto")}</div>
"""
CSS = """@page{size:A4;margin:17mm 16mm 17mm 16mm}@page land{size:A4 landscape;margin:10mm 10mm 14mm 10mm}.land{page:land;break-before:page;text-align:center}.land img{max-width:277mm;max-height:182mm}body{font-family:'Liberation Sans',Arial,sans-serif;font-size:10.6pt;line-height:1.45;color:#1c1c1c}h1{font-size:23pt;margin:0 0 4pt}h2{font-size:15pt;margin:20pt 0 6pt;color:#0d4f68;break-after:avoid}h3{font-size:11.5pt;margin:12pt 0 3pt;break-after:avoid}p{margin:5pt 0}.sub{color:#555;margin-bottom:10pt}
table{border-collapse:collapse;width:100%;margin:8pt 0;font-size:9.6pt;break-inside:avoid}th{background:#e4f0f5;text-align:left}th,td{border:.6pt solid #b9c4c9;padding:4pt 6pt;vertical-align:top}table.num td:not(:first-child),table.num th:not(:first-child){text-align:center}
figure{margin:9pt 0;text-align:center;break-inside:avoid}figcaption{font-size:9pt;color:#555;margin-top:3pt}.note{background:#fdf2e9;border-left:3pt solid #f2603d;padding:6pt 9pt;break-inside:avoid}pre{background:#f3f5f6;padding:7pt 9pt;font-size:9.2pt;break-inside:avoid;white-space:pre-wrap}code{font-family:'Liberation Mono',monospace;font-size:9pt}a{color:#0d6f8c}li{margin:2.5pt 0}ul,ol{margin:5pt 0;padding-left:18pt}"""
import re; B = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", "\u00a0", B)
out = os.path.abspath(sys.argv[1]); h = f"{HERE}/_explain.html"; open(h, "w").write(f"<!doctype html><html lang=en><head><meta charset=utf-8><title>Shared-fetch BitSieve, explained</title><style>{CSS}</style></head><body>{B}</body></html>")
js = f"""const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch();const p=await b.newPage();await p.goto('file://{h}');await p.pdf({{path:'{out}',preferCSSPageSize:true,printBackground:true,displayHeaderFooter:true,headerTemplate:'<span></span>',footerTemplate:'<div style="font-size:8px;width:100%;text-align:center;color:#777">Shared-fetch BitSieve, 29 December 2026 &nbsp; <span class="pageNumber"></span> / <span class="totalPages"></span></div>',tagged:true,outline:true}});await b.close()}})()"""
subprocess.run(["node", "-e", js], check=True, env=dict(os.environ, NODE_PATH="/opt/npm-tools/node_modules", PLAYWRIGHT_BROWSERS_PATH="/opt/pw-browsers")); os.remove(h); print(out)
