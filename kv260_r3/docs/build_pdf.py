"""BitSieve_R3_Engineering_Report.pdf, printed from HTML with Chromium.   usage: python3 build_pdf.py <out.pdf>"""
import base64, csv, html, json, os, subprocess, sys
from pathlib import Path
H = Path(__file__).resolve().parent; F = H / "fig"
P = json.load(open(H / "../sim/predict.json")); CPU = json.load(open(H / "../host/cpu_us.json")); AB = json.load(open(H / "ablation.json"))
TRAF = {r[0]: r[1:] for r in csv.reader(open(H / "traffic.csv"))}
img = lambda n: f'<img src="data:image/png;base64,{base64.b64encode((F / (n + ".png")).read_bytes()).decode()}">'
fig = lambda n, cap: f"<figure>{img(n)}<figcaption>{cap}</figcaption></figure>"
def tab(head, rows, cls=""): return f'<table class="{cls}"><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"
code = lambda s: f"<pre>{html.escape(s.strip(chr(10)))}</pre>"
N = [0]
def dec(title, problem, options, choice, evidence, cost):
    N[0] += 1
    return f'<div class="dec"><h3>D{N[0]}. {title}</h3>' + tab(["", ""], [["Problem", problem], ["Options", options], ["Choice", f"<b>{choice[0]}</b> {choice[1]}"], ["Evidence", evidence], ["Price", cost]], "d") + "</div>"
name = {"plainD4": "D4", "plain27": "A5 2.7", "plain33": "A5 3.3"}
rows = []
for n, v in P["r3"]["100_1"].items():
    c, x, _ = n.split("_"); m = P["r2_board"]["100"][n]; b = int(TRAF[n][2])
    rows.append([f"{name[c]} #{x[1]}", TRAF[n][0], TRAF[n][1], f"{m:,.0f}", f"{v:,}", f"{m/v:.1f}x", f"{b/64/m:.0%} → {b/64/v:.0%}", f"{CPU['4'][n]:.0f}", f"{v/100:.1f}"])
B = f"""
<h1>BitSieve R3: a faster core for the KV260</h1>
<p class="sub">Engineering report on the analysis of the board results and the redesign, 31 December 2026<br>Prepared for Khalid Ahmed Elzubair Ahmed, FYP2, Universiti Teknologi Malaysia</p>

<h2>1. Summary</h2>
<p>The R2 design on the board computes correctly but is slower than four ARM threads: 687 µs against 339 µs at 100 MHz. The clock is not the reason. R2 uses 6 % of the data rate its four memory ports offer, and its host script adds 213 µs to every job.</p>
<p>R3 is a new data path behind R2's registers, weight files and output format. It needs 3,946 cycles where R2 needs 47,201, which is 12.0 times fewer, and uses 78 % of the port rate. A new C host path removes most of the 213 µs.</p>
{fig("c1_headline", "Chart 1. Time for one matrix (3,072 x 1,024 weights, one token). Geometric means of the nine board cases. R3 bars are predictions.")}
<p class="note"><b>What is proven and what is not.</b> Grey bars and the ARM line are measured on the board. The R3 core time is simulated, with a memory latency fitted to the board. The C host path is estimated at 20 µs. R3 has not been through Vivado and has not run on the board. In the text, [meas], [sim] and [est] mark which is which.</p>

<h2>2. Method: make the simulation agree with the board first</h2>
<p>Before changing anything, R2's own RTL was replayed in Verilator on the nine board jobs, with one free number: the time from a read request to its first data. If one number per clock explains all nine cases, the simulation can be trusted to show where the cycles go.</p>
{tab(["Clock", "Fitted read latency", "Largest error over nine cases"], [["50 MHz", "23 cycles", "0.6 %"], ["100 MHz", "30 cycles", "0.8 %"]], "num")}
<p>Two clocks give two equations, which separate the part that belongs to the logic from the part that belongs to the DRAM:</p>
{code("latency(f) = 16 cycles + 140 ns x f     (50 MHz: 23,  100: 30,  200: 44 expected)")}
<p>Every R3 number in this report uses this latency. For clocks above 100 MHz it is an extrapolation. The shared DDR is limited to 70 % of its 19.2 GB/s peak, which is an assumption.</p>

<h2>3. Where R2 spends its time</h2>
{fig("c2_r2_breakdown", "Chart 2. R2's cycles by activity [sim, matches the board within 0.8 %]. The two orange bars are more than half of the total.")}
<p>A 2-bit plane of one column is 256 bytes. The port delivers it in 16 cycles. R2 then needs 128 cycles to turn it into sums, because its decoder handles 8 weights per cycle, and only afterwards does it ask for the next plane. So the port is idle most of the time. Chart 3 shows this for one real job, cycle by cycle.</p>
{fig("c4_zoom", "Chart 3. 420 cycles of port 0 from the simulation traces (A5 2.7, input 2). In R3 the gap in the orange bar is the loading of the scales of the next group.")}
{fig("c3_whole_job", "Chart 4. The whole job, same time scale for both designs [sim].")}
<p><b>Would a higher clock have been enough?</b> No. Replayed with the latency expected at 200 MHz, R2 needs 51,083 cycles, or 255 µs, plus 213 µs of host time: 468 µs, still slower than the ARM's 339 µs. At 250 MHz it is 425 µs.</p>

<h2>4. The R3 design</h2>
<p>The rule behind R3 is that <b>every stage must keep up with the memory ports</b>. Four ports deliver 64 bytes per cycle. Each block is as wide as that requires, and no block waits for another to finish. Figure 1 shows the system and Figure 2 one slice; both are printed on full pages at the end.</p>
<ol>
<li><b>Front end.</b> The activations arrive packed at 9 bits. Sixteen per cycle are unpacked, sorted into 16 size bins, counted and stored. The cut is then found in 16 steps, and a second pass gives every column its number of planes.</li>
<li><b>Dealer.</b> The 3,072 columns form 24 groups of 128. A port that is free takes the next group.</li>
<li><b>Planner.</b> It sends the read requests of its group, up to 8 at once, and notes in a queue what each one is for.</li>
<li><b>Lanes.</b> Each arriving beat holds a 2-bit code for 64 rows. In the same cycle, 64 adders update 64 sums.</li>
<li><b>Drain.</b> When a group is complete, its 1,024 sums are multiplied by their scales and added into y, 8 rows per cycle, while the lanes already fill the second buffer.</li>
<li><b>Output.</b> The last group of each slice is added on its way out. Rows are packed to 37 bits and written in overlapping bursts.</li>
</ol>
<h3>Why a lane needs no multiplier</h3>
<p>The 2-bit code of a plane stands for one of four digits, and digit times activation is only a choice between two prepared values and a sign:</p>
{code('''
digit = 2 * code - 3        codes 0, 1, 2, 3 are the digits -3, -1, +1, +3
sum   = sum + digit * x * 4^(3 - plane)
''')}
<p>x and 3x are computed once per slice and shared by its 64 lanes. The same lanes serve the D4 format. Its 4-bit value m + 8 is stored as two planes, and the digits reproduce 32m + 16. Subtracting 16 times the sum of the activations of the group and halving the result gives exactly 16m, the value R2 uses.</p>

<h2>5. Finding the cut: a real example</h2>
<p>This is input 1 of the A5 2.7 case. The bin of an activation is about twice its base-2 logarithm. A column in bin b offers planes with the scores b, b − 3, b − 6 and b − 10. The budget is 27 · 3,072 / 20 = 4,147 planes. R2 computes the cost of all 17 possible cuts at once with 17 adders. R3 counts the bins and then lowers the cut one level per cycle, since each level adds only four counters:</p>
{code("planes(c) = planes(c+1) + H[c] + H[c+3] + H[c+6] + H[c+10]")}
{tab(["Cut", "8", "6", "4", "3", "2", "1", "0"], [["New planes at this level", "13", "19", "30", "51", "83", "436", "50"], ["Total so far", "23", "50", "112", "163", "246", "682", "<b>732</b>"]], "num")}
<p>The search ends at cut 0 with 732 planes, far below the 4,147 allowed. Column 47 has x = −127 (bin 13) and gets all 4 planes, column 365 has −7 (bin 5) and gets 2, and columns with ±1 get 1.</p>
<p class="note"><b>Important for the thesis.</b> In all nine board cases the budget never binds, because this layer's activations are mostly zero. The saving comes from skipping zeros and from the ladder (few planes for small activations), not from the 2.7 or 3.3 bit budget. The real use is 0.3 to 1.0 bits per weight. Do not present these cases as a test of the budget. Synthetic inputs where the budget does bind were added to the tests; there R3 is 7.5 to 11.9 times faster than R2 [sim].</p>

<h2>6. Design decisions</h2>
<p>Each decision lists what else was possible and the evidence for the choice. Cycle counts are geometric means of the nine cases at a latency of 30 cycles [sim]. For the ablations, one feature at a time was removed from the finished RTL (<code>sim/ablation.py</code>); Chart 5 collects the results.</p>
{dec("Keep every interface of R2", "A new core could need a new driver, new weight files and new reference data. A wrong answer could then come from any of them.", "(a) Use the shared-fetch engine in <code>my-fyp/rtl/sf</code>. (b) Clean new interface. (c) New data path behind R2's interface.", ("(c).", "Registers, checks, job states, image layout, x9 and y37 are unchanged."), "R2's stored vectors are the judge of R3, bit for bit. The engine in <code>rtl/sf</code> has 36-bit results and another weight layout, so its ideas were reused, not its files.", "R3 also keeps R2's limits: x and y share port 0, and y is 37 bits wide.")}
{dec("64 lanes per port", "R2 processes 8 weights per cycle while the port delivers 64.", "8, 16, 32 or 64 lanes per port.", ("64.", "It is the smallest number that never makes the port wait."), f"8 lanes: {AB['lanes']['8']:,} cycles, 16: {AB['lanes']['16']:,}, 32: {AB['lanes']['32']:,}, 64: {AB['lanes']['64']:,}. More than 64 cannot help, because no more data arrives.", "256 adders of 24 bits, about 6k to 12k LUT. Removing the decoders frees 25.7k LUT [meas, Vivado].")}
{dec("Up to 8 reads in flight per port", "With one read at a time, every plane costs the full memory latency.", "1, 2, 4, 8 or 16 open reads.", ("8.", "This covers 128 cycles of latency."), f"1 read: {AB['inflight']['1']:,} cycles, 2: {AB['inflight']['2']:,}, 4: {AB['inflight']['4']:,}, 8: {AB['inflight']['8']:,}. At the fitted latency 4 would be enough. If the DDR is busy and answers after 120 cycles, 4 reads need {AB['inflight_slow_ddr']['4']:,} cycles and 8 only {AB['inflight_slow_ddr']['8']:,}.", "A queue of 16 entries per port. The SmartConnect must also allow 8 open reads; the wrapper declares it.")}
{dec("Two sum buffers and a drain of 8 rows per cycle", "Between two groups R2 stops the lanes for 128 cycles of clearing and 1,024 cycles of scaling.", "One buffer; two buffers with 4 rows per cycle; two buffers with 8.", ("Two buffers, 8 rows.", "Nothing is cleared: the first plane of a group overwrites the old sums."), f"One buffer: {AB['one_bank']:,} cycles. Two with 4 rows: {AB['drain4']:,}. Two with 8 rows: {AB['r3']:,}. A group with only 5 planes fills in 144 cycles, so a drain of 256 cycles was too slow and one of 128 is not.", "32 DSP blocks in total instead of 12, and a second set of sums in LUT RAM.")}
{fig("c5_ablation", "Chart 5. Left: the effect of the lane count. Right: R3 with one feature weakened at a time.")}
{dec("Histogram instead of 17 parallel cost counters", "R2 handles one column per cycle, twice: 7,032 cycles before the first weight is read. Its critical path is also here (<code>q·d/20</code>, 27 logic levels, 9.1 ns).", "(a) R2's method, copied 16 times. (b) A sorter. (c) A histogram, then a search for the cut.", ("(c), 16 columns per cycle.", "The budget is a table with six entries, so there is no multiplier or divider."), "7,032 → 495 cycles for the same input. The chosen planes are identical in every test, ties included. 16 columns are 144 bits, just above the 128 bits that arrive, so a wider unit would not help.", "15 counters and 16 bin encoders. The cut search adds 16 cycles, which (a) would not need, but (a) needs 272 adders.")}
{dec("Free ports take the next group", "R2 gives group g to port g mod 4. When large activations collect in a few groups, three ports wait for the fourth. You had improved this by reordering the matrix.", "(a) Fixed map with a tuned layout. (b) Dynamic dealing. (c) Splitting groups across ports.", ("(b), switchable.", "Register 0x90 selects it. After reset the fixed map is active, so R2's per-port byte checks still hold."), f"Original layout, fixed map: {AB['natural_fixed']:,} cycles. Original layout, dynamic: {AB['natural_dynamic']:,}. Tuned layout, fixed: {AB['fixed_map']:,}. Dynamic dealing makes the tuned layout unnecessary, and it adapts to every input.", "Every slice stores the whole activation vector (block RAM), because it does not know which groups it will get.")}
{dec("Remove the compressed formats", "The escape and pool formats save bytes, but their decoder is the bottleneck and the largest block.", "(a) Widen the decoder eight times. (b) Plain formats only.", ("(b).", "Formats 1 and 3 are refused with error 2."), "Measured on the board: they save 1.4 to 6.9 % of the bytes and cost 7.5 to 150 % more core time. The decoders take 25,694 of 41,754 LUT.", "Up to 7 % more bytes from DRAM. This may be worth another look when the DDR is the limit, above 200 MHz.")}
{dec("Add the last group on the way out, and overlap the writes", "R2 finishes all sums, then reads them, then packs them, then writes one burst at a time.", "Keep the order and speed up each step, or merge the steps.", ("Merged.", "The four slices drain their last groups together, straight into the packer."), "2,473 cycles for writing in R2, about 340 in R3 including the last drain.", "All four slices must reach their last group before y starts. A slice with nothing left sends an empty group.")}
{dec("Keep 37-bit results", "36 bits would pack and store more easily.", "36 bits with a check, 37 bits, or fp16 with the scale applied in the engine.", ("37 bits for now.", "It is what the reference data contains."), "The largest possible result is 50,937,984,000. The limit of 36 signed bits is 34,359,738,367. The tests include sums of ±44,583,220,800.", "4,736 bytes per token go back to the host. fp16 would need 2,048 and is listed as a next step.")}
{dec("Aim for 100 MHz first, then 200, not 250", "A higher clock shortens the core time, but the DDR and the host do not follow.", "100, 150, 200 or 250 MHz.", ("100 as the first build, 200 as the goal.", ""), "Core: 39.5 µs at 100 MHz, 19.9 at 200, 18.2 at 250. At 250 MHz the four ports ask for 16 GB/s, more than the 13.4 GB/s assumed available.", "None. At 100 MHz R3 is already predicted to be 5.7 times faster than four ARM threads.")}

<h2>7. The host path</h2>
{fig("c7_host", "Chart 6. Host time per job. The upper bar is measured (fast_spin mode); it is the same at 50 and 100 MHz.")}
{dec("No cache flush", "109 µs per job go into flushing and invalidating a 4 MiB buffer.", "Flush only x and y; use the coherent HPC ports; or find out whether a flush is needed.", ("No flush, only a barrier.", ""), "<code>pynq.allocate()</code> asks for a non-cacheable buffer unless told otherwise (PYNQ 3.0.1, <code>xrt_device.py</code>). The zocl driver maps such a buffer as write-combined, but its sync call still walks through the whole range. The board agrees: reading y takes 118 ns per 16 bytes, which is the speed of uncached memory.", "Relies on the default of <code>allocate</code>. The bench compares every answer, so a wrong assumption would show up as a wrong result. If your PYNQ version differs, test the <code>nosync</code> mode first.")}
{dec("C for the launch, and a small cacheable buffer for y", "The launch through Python (two register writes, eight readbacks) takes 44 µs, and uncached reads of y take 35 µs.", "Faster Python; a kernel driver with interrupts; a small C library.", ("C library, polling, y cacheable.", "Only the job number and the checksum change between jobs."), "The C code was run against the simulated R3 core: 8 of 8 jobs exact. Its time of about 20 µs is an estimate. It includes packing x and unpacking y to 64-bit integers, so it does the same work as the ARM kernel.", "Polling keeps one ARM core busy for the 40 to 80 µs of a job. Sleeping is not an option at this scale: in your own test one short sleep added 130 µs.")}
<p>The C path also works with today's R2 bitstream. Expected at 100 MHz: 687 µs → about 577 µs without the flush, and about 490 µs with all changes. This can be tested today without Vivado.</p>

<h2>8. Results</h2>
{tab(["Case", "Non-zero x", "Planes", "R2 cycles [meas]", "R3 cycles [sim]", "Ratio", "Port use", "ARM 4T, µs", "R3 core, µs"], rows, "num small")}
<p>All at 100 MHz; # is the number of the input. Port use is the share of cycles × 64 bytes that carries data. The rest of R3's time is mainly reading x and finding the cut (about 330 cycles before the first weight arrives) and writing y (about 340 cycles).</p>
{fig("c6_clock", "Chart 7. R3 at different clocks. The core values are simulated, the host path adds an estimated 20 µs.")}
{tab(["Host included", "50 MHz", "100 MHz", "150 MHz", "200 MHz"], [["R3 with the C path [est]", "99 µs", "60 µs", "47 µs", "40 µs"], ["against 1 ARM thread (867 µs)", "8.8x", "14.5x", "18.5x", "21.6x"], ["<b>against 4 ARM threads (339 µs)</b>", "<b>3.4x</b>", "<b>5.7x</b>", "<b>7.3x</b>", "<b>8.4x</b>"]], "num")}
<h3>Several tokens per read</h3>
<p>As in R2, K can be 1, 2 or 4. The planes are read once and used by all K tokens. Four tokens in one A5 2.7 job take 7,871 cycles, against 13,434 for four single jobs: 1.71 times faster per token (D4: 1.65 times) [sim].</p>

<h2>9. Verification</h2>
{tab(["Check", "Result"], [
["92 cases: all stored vectors for K = 1 to 4, all three matrix shapes, budgets ending at 11 different levels, ties, the largest sums, empty inputs", "every depth, byte count and result bit equal to the reference"],
["Each case with both group maps and 8 memory behaviours: latency 0 to 80, random stalls up to 60 %, slow DDR, slow write address, unaligned buffers, 1 to 16 open reads", "1,472 of 1,472 runs pass"],
["17 injected errors, for example a bad checksum, a read error, a missing last beat or a timeout", "each gives the right error code"],
["16 bugs planted in the RTL one at a time", "all 16 found. The first version of the tests missed 4, so cases were added for budgets that end low, unaligned buffers and slow write addresses"],
["C host code on the simulated core", "8 of 8 jobs exact"],
["Python bench script on a fake engine", "72 of 72 jobs exact"]])}
<h3>Bugs found while building R3</h3>
<ul>
<li>The carry-in of the subtracting lanes was widened before it was inverted, so every negative digit was wrong by 2.</li>
<li>The 3x term lost its sign for negative x. The first small tests used only positive values and missed it; the real vectors found it.</li>
<li>Three constructs that Verilator accepts are not portable, such as a signal used before its declaration. They were rewritten, and the RTL now also reads cleanly in Icarus and Yosys. Vivado is stricter still, so expect a possible small fix there.</li>
</ul>

<h2>10. Size and timing</h2>
{tab(["K", "LUT, Yosys", "LUT, corrected", "Flip-flops", "BRAM18", "DSP"], [["R2, K = 1", "63k", "<b>37.7k [Vivado]</b>", "20.7k [Vivado]", "43", "18"], ["R3, K = 1", "45k to 51k", "about 27k to 31k", "28k", "66", "34"], ["R3, K = 2", "79k to 91k", "about 47k to 55k", "47k", "102", "66"], ["R3, K = 4", "145k to 170k", "about 87k to 100k", "85k", "200", "130"]], "num")}
<p>The K26 has 117k LUT, 288 BRAM18 and 1,248 DSP. Yosys gives R2 1.7 times more LUTs than Vivado does, while its flip-flop and block RAM counts are right. The corrected column divides by that factor and is rough. K = 4 may be too full to route, so K = 2 should come first.</p>
<p>R2's three slowest paths no longer exist: the budget multiplier, the decoder and its directory. That does not prove 200 MHz. The paths to watch in R3 are the 24-bit lane adder, the choice of the next column in the planner, and the 276-bit packer in the writer.</p>

<h2>11. Limits to state openly</h2>
<ul>
<li>One matrix of one layer was measured. A full token needs many matrices, attention and the vector steps, so 5.7x is not a tokens-per-second figure.</li>
<li>The nine cases have mostly zero activations and never reach the bit budget (section 5).</li>
<li>The KV260 stands in for logic beside the memory. The engine reads DRAM through the HP ports of the chip, not from inside a DRAM device.</li>
<li>Power is only a Vivado estimate for R2. There is no energy measurement.</li>
<li>If the SmartConnect allows fewer open reads than declared, R3 falls to about 5,300 cycles (2 reads) or 10,000 cycles (1 read). The new counters show this at once.</li>
</ul>

<h2>12. How to run it</h2>
<ol>
<li><b>Save the working state.</b> Copy the <code>BS37_100</code> folder. The 100 MHz bitstream is not in your recovery zip.</li>
<li><b>Today, without Vivado.</b> Copy <code>kv260_r3/host</code> into <code>BS37_K1_183348</code> as <code>r3_host</code>, then:
{code('''
python3 r3_host/r3_bench.py --selftest
sudo -E python3 r3_host/r3_bench.py --bit BS37_100/bs37_k1_100.bit
''')}</li>
<li><b>Vivado, core only.</b> This prints the clock the core can reach: {code("vivado -mode batch -source vivado/ooc_r3.tcl -tclargs 1 250")}</li>
<li><b>Vivado, bitstream.</b> First 100 MHz, then 150 and 200: {code("vivado -mode batch -source vivado/build_r3.tcl -tclargs bit 1 100")}</li>
<li><b>Board.</b> {code("sudo -E python3 r3_host/r3_bench.py --bit bs37_r3_k1_100.bit --r3")}</li>
</ol>
{tab(["What the bench shows", "Meaning"], [["about 3,950 cycles", "R3 works as predicted"], ["about 5,300 or 10,000 cycles, high <code>n_wait</code>", "the interconnect allows only 2 or 1 open reads"], ["high <code>n_push</code>", "data waits for the engine: the drain or the lanes are too slow"], ["wrong answers only in <code>nosync</code> or <code>c</code>", "the buffer is cached after all; go back to <code>old</code> and check the PYNQ version"]])}

<h2>13. Next steps</h2>
{tab(["Step", "Expected effect"], [["R3 in Vivado and on the board", "turns the predictions of this report into measurements"], ["x over four ports, y over two or three", "about 330 of 3,946 cycles [est]"], ["Start the next job while y leaves", "hides most of the first 330 cycles for matrices that share x, such as q, k and v"], ["fp16 results with the scale in the engine", "2.3 times fewer bytes back, no unpacking on the ARM"], ["K = 2, then K = 4", "up to 1.7 times per token [sim]"], ["A layer whose activations reach the budget", "the first real test of activation steering on the board"]])}

<h2>14. Files</h2>
{tab(["File", "Content", "Lines"], [["<code>rtl/bs_core.sv</code>", "registers, checks and job states from R2; connections; counters", "228"], ["<code>rtl/bs_select.sv</code>", "unpacking, bins, histogram, cut, planes per column", "149"], ["<code>rtl/bs_deal.sv</code>", "gives groups to ports", "50"], ["<code>rtl/bs_port.sv</code>", "AXI read port with 8 open reads", "60"], ["<code>rtl/bs_slice.sv</code>", "planner, lanes, sum buffers, drain", "253"], ["<code>rtl/bs_writer.sv</code>", "joins the slices, packs and writes y", "89"], ["<code>rtl/bitsieve_kv260.v</code>", "R2's top level, now declaring 8 open reads", "313"], ["<code>host/</code>", "C host path, board bench, ARM reference times", ""], ["<code>vivado/</code>", "build script and quick timing script", ""], ["<code>sim/</code>", "test bench, case generator, fault tests, ablations, predictions, logs", ""], ["<code>docs/</code>", "this report, its figures (editable .drawio) and the scripts that draw them", ""]])}
<p>The test cases are built from your <code>BitSieve_KV260_R2</code> archive. It contains model weights, so it is not repeated in the zip.</p>
<h3>Sources</h3>
<ul>
<li>Board results, R2 RTL and Vivado reports: <code>BitSieve_KV260_Engineering_Backup.pdf</code> and <code>BitSieve_KV260_Recovery.zip</code>.</li>
<li>PYNQ 3.0.1 source, <code>pynq/pl_server/xrt_device.py</code> (<code>cacheable=0</code>): <a href="https://pypi.org/project/pynq/3.0.1/">pypi.org/project/pynq/3.0.1</a></li>
<li>XRT zocl driver, <code>zocl_drv.c</code> (<code>dma_mmap_wc</code>) and <code>zocl_bo.c</code> (sync): <a href="https://github.com/Xilinx/XRT/tree/master/src/runtime_src/core/edge/drm/zocl/common">github.com/Xilinx/XRT</a>, commit 0a03693</li>
</ul>
<div class="land">{img("R3_1_System_F6")}</div>
<div class="land">{img("R3_2_Slice_F6")}</div>
"""
CSS = """@page{size:A4;margin:17mm 16mm 17mm 16mm}@page land{size:A4 landscape;margin:10mm 10mm 14mm 10mm}.land{page:land;break-before:page;text-align:center}.land img{max-width:277mm;max-height:182mm}
body{font-family:'Liberation Sans',Arial,sans-serif;font-size:11pt;line-height:1.42;color:#1c1c1c}h1{font-size:22pt;margin:0 0 4pt}h2{font-size:15pt;margin:19pt 0 6pt;color:#174a85;break-after:avoid}h3{font-size:11.8pt;margin:12pt 0 3pt;break-after:avoid}p{margin:5pt 0;orphans:3;widows:3}.sub{color:#555;margin-bottom:10pt}
table{border-collapse:collapse;width:100%;margin:7pt 0;font-size:10pt;break-inside:avoid}th{background:#e6eef8;text-align:left}th,td{border:.6pt solid #bcc5ce;padding:3.5pt 6pt;vertical-align:top}table.num td:not(:first-child),table.num th:not(:first-child){text-align:center}
table.small td{white-space:nowrap}table.d tr:first-child{display:none}table.d td:first-child{width:17mm;color:#174a85;font-weight:bold;background:#f5f8fc}.dec{break-inside:avoid}
figure{margin:9pt 0;text-align:center;break-inside:avoid}figure img{width:100%}figcaption{font-size:9.5pt;color:#555;margin-top:3pt}.note{background:#fdf2e9;border-left:3pt solid #f47230;padding:6pt 9pt;break-inside:avoid}pre{background:#f3f5f6;padding:6pt 9pt;font-size:9.4pt;break-inside:avoid;white-space:pre-wrap;margin:5pt 0}code{font-family:'Liberation Mono',monospace;font-size:9.4pt}a{color:#1b5fb0}li{margin:2.5pt 0}ul,ol{margin:5pt 0;padding-left:18pt}"""
out = os.path.abspath(sys.argv[1]); h = H / "_report.html"; h.write_text(f"<!doctype html><html lang=en><head><meta charset=utf-8><title>BitSieve R3: engineering report</title><style>{CSS}</style></head><body>{B}</body></html>")
js = f"""const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch();const p=await b.newPage();await p.goto('file://{h}');await p.pdf({{path:'{out}',preferCSSPageSize:true,printBackground:true,displayHeaderFooter:true,headerTemplate:'<span></span>',footerTemplate:'<div style="font-size:8px;width:100%;text-align:center;color:#777">BitSieve R3 engineering report, 31 December 2026 &nbsp; <span class="pageNumber"></span> / <span class="totalPages"></span></div>',tagged:true,outline:true}});await b.close()}})()"""
subprocess.run(["node", "-e", js], check=True, env=dict(os.environ, NODE_PATH="/opt/npm-tools/node_modules", PLAYWRIGHT_BROWSERS_PATH="/opt/pw-browsers")); os.remove(h); print(out)
