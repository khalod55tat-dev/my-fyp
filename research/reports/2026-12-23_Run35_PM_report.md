# BitSieve Run 35 · 2026-12-23 · PM · Review left-overs (a) + (b): the LM-head ready chain and the reduce sum

## Summary
- **The top-K tracker's ready no longer reaches the reduce in the same cycle.** The Gumbel noise unit (block 10) now runs without a stall: its 4 × 30-stage lanes advance every cycle, rows enter a 32-entry output FIFO, and a credit counter gives y_ready = (count < 32), which is one register bit. Before, one net `adv = !vld[29] || k_ready` enabled **8 607 flip-flop bits** and was also the reduce's y_ready; now the largest enable net in the unit has 336 loads (the key schedule, static while a head runs) [est, Yosys generic cells].
- **The reduce's 4-way 36-b sum no longer follows the partial-y read in the same cycle**: pair sums are registered (R2), the final add is one cycle later (R3), and the queue reserves a slot for both reads in flight. One beat per cycle is kept; +1 cycle per tile [sim].
- **Bit-exact everywhere:** 46 / 46 before/after runs PASS on both RTL versions (one-descriptor head, bs_core with scratchpad back-pressure, pass-1 head, chain testbench); Δ = **+2 cycles** with the deterministic BFM, −1.3 … +0.6 % where random BFM draws shift; the chain testbench with bursty input finishes **up to 144 cycles earlier** (the FIFO absorbs bursts) [sim].
- **Real Qwen3-0.6B head, Run-35 RTL:** greedy K 512 ('en' p37) row 311 ' to' in **798 706 cycles** (Run 32: 798 699), Gumbel K 128 T 0.7 row 311 in **790 699** (790 712); every tracker / refine / token word = golden [sim, real weights].
- New planted faults caught: bs_reduce FAULT 15 (R2 read not reserved) 4 / 4 runs with scratchpad back-pressure, bs_gumbel FAULT 7 (credit check off, FIFO overflow) 6 / 6. Full CI (4 parts) passes on the new RTL. Whether this buys 250 MHz is a Vivado question: Yosys LUT levels do not change (fanout is not in the estimate).

## What I did
Decision (unattended): the Run-34 next item, review left-overs (a) and (b) from the 22-Dec independent review (`research/reports/2026-12-22_Review_Opus56.md`, finding 4: "one combinational ready chain from bs_topk through bs_gumbel (enable of about 4 k flip-flops) back into bs_reduce; the 4-way 36-b sum directly after BRAM in bs_reduce"). Run number 35 (34 Run/Day headings in LOG.md + 1); 20:38 MYT → PM. Not a Saturday: no digest (Week 3–4 digest Sat 26 Dec PM).

1. **`rtl/bs_reduce.sv`** (block 6): R2 registers v0 + v1 and v2 + v3 (36 b, same wrap as before), R3 adds them into the 4-entry queue; issue rule used + a1 + a2 < 4 (a queue slot now lives 3 cycles, so a 4-entry queue still sustains one beat per cycle); `done` waits for a2. FAULT 15 = the read in R2 is not reserved.
2. **`rtl/bs_gumbel.sv`** (block 10): lanes with en = 1 (no enable net; plain shift-register LUTs), output FIFO 32 × 170 b {τ, row, 4 keys} written when vld[29], credit counter cnt = admitted − popped, y_ready = !cnt[5]. A row admitted in cycle t is counted for 31 cycles (stage 29 at t + 30, FIFO, pop at t + 31) ≤ 32 credits → full rate; latency 30 → 31. FAULT 7 redefined: credit check off (y_ready = 1), so a stalled tracker overflows the FIFO. Interfaces of both blocks unchanged.
3. **Before/after set** `sim/2026-12-23_run35_ready_chain/sv/run_cmp.sh`: the same 46 runs on the Run-35 RTL and on a `git worktree` of 3629fed (Run-34 RTL): tb_head2 (Run 32, one-descriptor head) 4 synthetic heads × 5 BFM settings incl. port-B ready 40 / 70 %; tb_core23 (Run 23) 2 matrices × scratchpad ready 100 / 70 / 30 % (+YBP); tb_head (Run 29) 4 heads × port-B 100 / 40 %; tb_gumbel_rtl (Run 28 chain) 2 cases × tracker result ready 100 / 60 / 20 % (`run_tgc.sh` adds input gaps 0 / 30 %, 12 cases per RTL).
4. **Real heads** `sv/run_real.sh`: `work/run32` regenerated with the Run-32 `gen_vectors.py real` (identical picks), tb_head2 with MAXW 2^24, greedy K 512 and Gumbel K 128 T 0.7 in parallel (≈ 70 min each on the shared 2 CPUs).
5. **Faults** `sv/run_faults.sh`; **Yosys** `synth/synth.sh` (synth_xilinx xcup per block, ltp depth per block and over a reduce → gumbel → topk wrapper `chain_top.sv`) and `synth/fanout.sh` + `fanout.py` (clock-enable loads per net from a JSON netlist, memories kept as $mem); CI `PART=1..4 bash scripts/ci_sv.sh` locally.
6. `analyse.py`, `charts.py`, `tools/runs/r35_fig1.py` (Figure R35.1, F6).

## Results
Labels: [sim] Icarus Verilog 12 with the Run-12 randomised AXI BFM; real = real Qwen3-0.6B weights (Run-16 uniform-S planes for the S2.0 screen, per-row-S INT8 copy for pass 2, FP-model hidden state); synthetic = committed Run-23/28/29/32 vectors; [est] Yosys 0.33, not Vivado; [meas] local CI wall time.

**Before (Run-34 RTL) vs after (Run-35 RTL), same runs [sim]**

| testbench | runs | PASS before / after | Δ cycles min / mean / max |
|---|---|---|---|
| tb_head2 (one-descriptor head, 4 heads × 5 BFM) | 20 | 20 / 20 | −31 / +7.4 / +202 |
| tb_core23 (bs_core, scratchpad ready 100 / 70 / 30 %) | 6 | 6 / 6 | −13 / +3.2 / +39 |
| tb_head (pass 1, port B 100 / 40 %) | 8 | 8 / 8 | −92 / −14.4 / +20 |
| tb_gumbel_rtl (chain, tracker ready 100 / 60 / 20 %, gaps 0 / 30 %) | 12 | 12 / 12 | −144 / −36 / +1 |

With the deterministic BFM (ideal ports, fixed latency 40) the change is exactly **+2 cycles** per head (one reduce stage on the last tile + one FIFO cycle). With random BFMs the AXI draws shift with the timing, so cycles move both ways (−1.27 … +0.59 % of a run). In the chain testbench, without input gaps the result is 0 / +1 cycle; with 30 % input gaps the new unit finishes 29–144 cycles earlier, because the old design stalled the whole pipeline while the tracker was busy and the FIFO now keeps accepting rows.

**Real Qwen3-0.6B head, prompt 'en' position 37, tb_head2 seed 7 [sim, real weights]**

| case | verdict | cycles (Run 35) | Run 32 | Δ | pass 2 | token |
|---|---|---|---|---|---|---|
| greedy, S2.0, K 512 | PASS | 798 706 (3.19 ms) | 798 699 | +7 | 10 595 | row 311 ' to' |
| Gumbel, S2.0, K 128, T 0.7 | PASS | 790 699 (3.16 ms) | 790 712 | −13 | 2 749 | row 311 |

**Planted faults [sim]:** bs_reduce FAULT 15 through tb_core23: PASS without back-pressure (2 / 2; the fault needs a stalled consumer), **FAIL with scratchpad ready 70 % and 30 % (4 / 4)**; bs_gumbel FAULT 7 through tb_gumbel_rtl: **FAIL in 6 / 6 runs** (even at tracker result ready 100 %, because heap inserts stall the tracker).

**Yosys 0.33 [est, not Vivado]**

| block | RTL | LUT | FF | SRL | RAM32M16 | RAMB36 | DSP | LUT levels |
|---|---|---|---|---|---|---|---|---|
| bs_reduce | Run 34 | 586 | 89 | 0 | 14 | 0 | 0 | 15 |
| bs_reduce | Run 35 | 595 | 402 | 0 | 14 | 0 | 0 | 14 |
| bs_gumbel | Run 34 | 5 799 | 4 115 | 170 | 0 | 4 | 4 | 16 |
| bs_gumbel | Run 35 | 5 709 | 4 133 | 170 | 13 | 4 | 4 | 16 |

Largest clock-enable net in bs_gumbel (generic cells, before SRL packing): **Run 34 `adv` = 8 607 FF bits** (9 029 of 9 030 FF bits have an enable); **Run 35: 336** (round-key shift register of the key schedule, constant during a head), 434 of 9 048 FF bits with any enable. The longest path over reduce → gumbel → topk stays 16 LUT levels (it is the noise unit's 39-b saturating add / the tracker's heap read, not the ready chain): a LUT-level count does not see fanout and routing delay, so **the timing benefit is a claim for Vivado to confirm**. The +313 FF in the reduce are the pair-sum registers.

**CI [meas, local, 2 CPUs]:** part 1 34 positive / 32 negative (347 s), part 2 19 / 2 (325 s), part 3 2 / 5 (2 995 s, shared CPUs), part 4 20 / 26 (624 s), 0 unexpected on the Run-35 RTL. New CI checks: part 2 + reduce FAULT 15 (negative), part 4 + chain testbench with input gaps 30 % and tracker ready 20 % (positive).

Caveats: Icarus cycle counts only; no Vivado timing; the 32-entry FIFO is a LUTRAM estimate (13 RAM32M16 in Yosys); FAULT 7's old meaning (a held key overwritten under the global stall) no longer exists and is replaced by the credit check.

## Design changes
A3 edited (project and repo `docs/`): version line, §6.6 new bullet "Ready chain and sum pipeline (Run 35)", §10 Run-35 kit, §12 dated line. RTL: `rtl/bs_reduce.sv` (R2 / R3, reservation, FAULT 15), `rtl/bs_gumbel.sv` (free-running pipeline + FIFO + credits, FAULT 7 redefined); `rtl/README.md`. Ports and outputs unchanged; head latency +2 cycles. Nothing contradicted the design; the change is a timing-risk fix the review asked for.

## New in this run
- **Guo, Lau, Chi, Wang, Yu, Chen, Zhang, Cong, "Analysis and Optimization of the Implicit Broadcasts in FPGA HLS to Improve Maximum Frequency" (DAC 2020).** Shows that HLS pipelines broadcast their stall / enable signal to every stage and that this high-fanout net limits Fmax; replacing the stall with a free-running pipeline plus an end-of-pipeline skid FIFO of depth N + 1 raised Fmax by 53 % on average over nine benchmarks (e.g. 120 → 253 MHz on a stencil, 195 → 299 MHz on a 512-wide vector product) at equal throughput. Why it matters: it is exactly the Run-35 change to bs_gumbel (our FIFO 32 ≥ 30 + 1), and gives the expected size of the effect for Khalid's Vivado run. https://www.csl.cornell.edu/~zhiruz/pdfs/hls-timing-dac2020.pdf
- **Murray & Betz, "Quantifying the Cost and Benefit of Latency Insensitive Communication on FPGAs" (FPGA 2014).** A naive latency-insensitive wrapper cut Fmax from 377 to 253 MHz on Stratix IV; one register after the "fire" logic recovered it to 348 MHz with small area. Why it matters: confirms that the place to register is the valid/ready decision, not the datapath, and that deeper FIFOs are cheap in FPGA memory. https://www.eecg.utoronto.ca/~kmurray/LI_cost/fpga2014_LI_cost.pdf
- **Carloni, "The Role of Back-Pressure in Implementing Latency-Insensitive Systems" (ENTCS 146, 2006).** Relay stations with a main and an auxiliary register let the stop signal be registered without losing data; queues of two suffice for full throughput on a link. Why it matters: the theory behind adding registered back-pressure between our blocks (bs_reduce queue, bs_gumbel FIFO) and the reference for the thesis's verification-of-elasticity argument. https://sld.cs.columbia.edu/pubs/carloni_fmgals05.pdf
- **Intel Hyperflex design handbook, "Flow control with skid buffers".** Recommends removing broadcast control signals with high fanout by pipelining them or by using almost-full / almost-empty FIFO status instead of a combinational ready. Why it matters: vendor guidance that matches the credit counter (our y_ready is a FIFO-level bit); AMD's AXI4-Stream register slice (PG085) is the Vivado building block if Khalid prefers IP. https://intel.com/content/www/us/en/docs/programmable/683353/23-4/flow-control-with-skid-buffers.html

<!-- FIGURES -->

## What I need from Khalid
Nothing blocking. (1) Vivado OOC remains the most useful input: `bs_lanes.sv`, then `bs_core.sv` (REFINE = 1, which now includes the Run-35 reduce and noise unit); please report worst negative slack and whether the bs_gumbel FIFO maps to LUTRAM. (2) The Run-33 speed-table framing question is still open. (3) For your Astra merge: `rtl/bs_reduce.sv` and `rtl/bs_gumbel.sv` change internally only (same ports; +1 cycle each; new FAULT 15 in bs_reduce, FAULT 7 in bs_gumbel changed meaning). For Dr Arnidza: the review's two timing risks in the LM-head stream are removed at +2 cycles per head and no output change on real Qwen3-0.6B data [sim]; the size of the frequency gain needs Vivado.

## Next steps
- Run 36: bs_refine timing (review finding 2 / BACKLOG): pipeline the single-cycle fp32 stage B (41 LUT levels [est]) and re-run the head regressions; then the bs_topk 13 → ≤ 10 levels item.
- Week 3–4 digest on Sat 26 Dec PM.
- Later: whole-token firmware trace once a faster simulator (Verilator) is in place.

## Sources
- Guo et al., DAC 2020: https://www.csl.cornell.edu/~zhiruz/pdfs/hls-timing-dac2020.pdf
- Murray & Betz, FPGA 2014: https://www.eecg.utoronto.ca/~kmurray/LI_cost/fpga2014_LI_cost.pdf
- Carloni, ENTCS 2006: https://sld.cs.columbia.edu/pubs/carloni_fmgals05.pdf
- Intel Hyperflex handbook, skid buffers: https://intel.com/content/www/us/en/docs/programmable/683353/23-4/flow-control-with-skid-buffers.html
- AMD PG085 AXI4-Stream infrastructure (register slice): https://docs.amd.com/r/en-US/pg085-axi4stream-infrastructure/Advanced-Properties
- Independent review 22 Dec: `research/reports/2026-12-22_Review_Opus56.md`; earlier runs reused: Run 23 (tb_core23), Run 28 (chain tb), Run 29 (tb_head), Run 32 (tb_head2, real vectors).
