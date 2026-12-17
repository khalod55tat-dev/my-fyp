# BitSieve Run 29 · 2026-12-17 · PM · LM-head pass 1 through `bs_core` (top-K tracker + Gumbel noise unit integrated)

## Summary
- The LM-head pass 1 now runs **as one descriptor in RTL**: x in the scratchpad → front-end → planner → 4 replay slices on the HP ports → lanes → reduce → Gumbel noise unit (block 10) → top-K tracker (block 9) → K result words in the scratchpad. This was the Run-28 "next item".
- **Three real full-head runs are bit-exact** (Qwen3-0.6B tied head, 149 tiles, 151 936 rows): S2.0 K = 512 on two prompts and S2.0 + Gumbel T = 1 K = 128. Every result word equals the golden top-K (set and order) [sim, real weights]. A fourth case (N3.0 screen, K = 128) was started with too small a testbench memory (its 157 MB image did not fit) and is being rerun; it is not counted here.
- S2.0 pass 1 takes **≈ 793 k cycles = 3.17 ms per token at 250 MHz** under the Run-12 BFM (ARREADY 70 %, RVALID 80 %, latency 40–160), between the Run-17 cycle model's nominal 2.63 ms and pessimistic 3.56 ms [sim]. The noise unit adds 30 cycles and the sorted output 5.3 k cycles (K = 512).
- New descriptor field **n_pad = w6[31:16]** (chain pointer w6[15:0]); 9 new descriptor checks; START waits for rk_ok; RUN waits for the tracker; monitor registers 12–15 show the tracker load. 16 synthetic runs pass, 9 / 9 invalid descriptors are rejected, faults F4/F5/F6/F8 are caught. F7 (no rk_ok wait) cannot be observed: the wait is only a safety interlock.

## What I did (repo paths)
- RTL: `rtl/bs_ctrl.sv` (head fields, checks, START / RUN conditions, faults 5–7), `rtl/bs_core.sv` (TOPK parameter, y-stream switch, `bs_gumbel` + `bs_topk` instances, new `sk_*` result port, Gumbel CSR ports, registers 12–15, faults 4 and 8), `rtl/bs_soc.sv` (stores the result words; Gumbel CSRs tied off). Build scripts of Runs 22–24 now also compile blocks 9–10 (old testbenches unchanged, still pass in CI).
- Simulation: `sim/2026-12-17_run29_head_core/` — `gen_vectors.py` (4 synthetic head cases with large garbage rows in the padding, so an unmasked pad would win; 4 real full-head cases + two DDR images rebuilt in `work/run29/`; the N3.0 case needs MAXW = 2^24), `sv/tb_head.sv` (bs_core + Run-12 AXI BFM; checks tier words, every Plan RAM write, no port-B y write, the K result words, the counters and irq; `+BAD=1..9`, `+SBR`, `+PREWAIT`), `sv/run_sv.sh` (syn / bad / faults / real), `analyse.py`, `charts.py`, `synth/synth.sh`.
- CI: `scripts/ci_sv.sh` +4 positive / +4 negative checks.
- Decision (unattended): the full 149-tile head was simulated in Icarus (≈ 20 CPU-minutes per run) instead of a cut-down head, because only the full head gives a real pass-1 time and the real tracker load. Image size 79 MB (S2.0) / 157 MB (N3.0) → testbench memory parameter MAXW = 2^24 (my first N3.0 run used 2^23, so the image was cut off and the run never finished; killed after 59 CPU-minutes and restarted).

## Results
Real LM-head pass 1 through bs_core [sim, Icarus 12, real Qwen3-0.6B, Run-16 uniform-S planes, FP-model final hidden state; seed 7]:

| case | K | Gumbel | beats (= golden) | port util. | last y | done | pass-1 ms | after last y | inserts (RTL / golden index-order) | reduce held |
|---|---|---|---|---|---|---|---|---|---|---|
| en p37, S2.0 | 512 | no | 2,517,504 | 79 % | 788,068 | 793,437 | 3.17 | 5,369 | 1,595 / 1,588 | 9,950 |
| code p35, S2.0 | 512 | no | 2,517,504 | 79 % | 788,205 | 793,551 | 3.17 | 5,346 | 1,503 / 1,505 | 10,118 |
| en p37, S2.0 + Gumbel T 1 | 128 | yes | 2,517,504 | 79 % | 787,907 | 789,029 | 3.16 | 1,122 | 527 / 524 | 2,484 |

- 'en' S2.0 result words 0–4: rows 311 ' to', 504 ' from', 553 ' by', 1119 ' into', 4566 ' via' (y_int 4 771 728 … 4 127 872); Gumbel (TOK 37): ' to', ' in', ' daily', ' by' …; 'code': ' values', ' (', ' sum', ' float', ' int'.
- The RTL insert counts equal Run 27/28 (`bs_topk` alone on golden keys in reduce order): 1 595 (en K 512), 527 (Gumbel; Run 28 range 429–592). The golden behavioural tracker (index order) gives 1 588 / 1 505 / 524: rows arrive in a different order in the reduce, as noted in Run 27.
- The reduce is held for 2.5–10 k cycles per token by the tracker, all in the first tiles; the last tile is never delayed (the time after the last y is the noise latency + the sorted output only).
- Synthetic [sim]: 16 / 16 runs pass (2 seeds nominal, harsh BFM latency 100–400 with port-B ready 40 %, port-B 70 % + testbench rk_ok wait). Faults: F4 no noise, F5 n_pad ignored, F6 RUN ends before the tracker, F8 result address + 1 all FAIL as intended; F7 (START does not wait for rk_ok) passes in both Gumbel cases — the first reduce beat reaches the noise unit thousands of cycles after the 21-cycle key schedule finishes, so the wait never matters in practice. Invalid descriptors B1–B9 all rejected (err + irq, no read, no write, JOBS 0).
- Yosys [est, not Vivado]: bs_ctrl ≈ 1 149 LUT / 906 FF (Run 28 version in the same recipe 1 251 LUT / 899 FF: the mapping varies by ±100 LUT; no measurable cost), 20 LUT levels (64-b counters, as before).

Caveats: the BFM's random back-pressure is harsher than the "nominal" DRAM of the Run-9/17 cycle model, so 3.17 ms is not a board number; the pass-1 hidden state comes from the FP model (FP layers), as in Runs 27–28; Vivado utilisation / timing of the integrated core is still not available.

## Design changes
- A3 §6.6 (new "In bs_core (Run 29)" bullet), §6.7 (RUN waits for the tracker), §7.1 (**w6[31:16] = n_pad**, w6[15:0] = chain; head-field checks), §7.3 (registers 12–15), §10 (Run-29 kit), §11 item 4, §12 — project and repo `docs/`.
- No change to blocks 1–6, 9, 10. The new port `sk_*` and the Gumbel CSR inputs are additions; existing testbenches leave them unconnected.
- Not done (next): CPU mapping of the Gumbel CSRs in `bs_soc` (AXI-Lite / memory map 0x1100_0000), so firmware can run a Gumbel head.

## New in this run
- **TeLLMe (Qiao et al., UC Irvine, arXiv 2504.16266, 2025)** — ternary 0.7B LLM on the same KV260 at up to 9.5 tok/s; the LM head is run by **reusing the decode attention hardware** and sampling is not described. Contrast for the thesis: BitSieve runs the head on the weight engine itself with a budgeted screen and a hardware top-K / Gumbel sampler. https://arxiv.org/abs/2504.16266
- **HADES (Yang, Jin, Xu, UIUC, arXiv 2412.19925)** — Verilog unit that only does the accept / reject / resample step of speculative decoding from buffered logits; the authors note verification is 2–10 % of end-to-end time. Related-work row for "sampling in hardware" next to DART / FlashSampling; supports keeping our sampler small. https://arxiv.org/abs/2412.19925
- **Compiler-assisted speculative sampling on an edge SoC (Ruiz y Mesa et al., TU Dresden / NXP, arXiv 2602.08060)** — cost model deciding when draft/target partitioning across CPU/GPU pays (up to 1.68× on an i.MX95); greedy only. Background for the self-speculative idea in BACKLOG (draft = S2.0 plan). https://arxiv.org/abs/2602.08060
- BASIL (2612.19859) still could not be found by search; left unverified.

## Figures
- Figure R29.1 (format F6): `diagrams/daily/R29_1_Head_Pass1_in_bs_core_F6.{drawio,png}` (embeds R29_2 and R29_3).
- Figure R29.2 (chart): `sim/2026-12-17_run29_head_core/R29_2_head_core_timeline.png`.
- Figure R29.3 (chart): `sim/2026-12-17_run29_head_core/R29_3_head_core_verif.png`.
- Solid redraw: none left (S1–S10 done by Run 15).

<!-- FIGURES -->

## What I need from Khalid
- Nothing blocking. For the 19–20 Dec merge: `rtl/bs_core.sv` has new ports (`sk_we/sk_addr/sk_wdata`, `g_seed/g_seed_load/g_rk_ok/g_tok/g_scale/g_sh`) and parameters (TOPK, LK, ROM_FILE); `bs_ctrl.sv` reads the chain pointer from w6[15:0] only. Any Astra code that builds descriptors must keep w6[31:16] = 0 for non-head descriptors.
- If you run Vivado: `bs_core.sv` with TOPK = 1 now includes blocks 9–10 (+≈ 8.4 k LUT, 6 RAMB36, 4 DSP [est, Runs 27–28]); put `bs_gumbel_rom.hex` next to the sources or set ROM_FILE.

## Next steps
- Finish the N3.0 K = 128 full-head run (restarted with MAXW = 2^24); if it completes after this report, its line goes into `sv_results.txt` and the LOG entry.
- Gumbel CSRs (GSEED/TOK/GSCALE/GSH) in the `bs_soc` CPU map and a firmware head run (greedy and Gumbel) through PicoRV32; then VU pass 2 (row-copy reads via STREAM) as the next RTL block.
- Week-3 digest on Saturday 19 Dec (PM run).

## Sources
- Qiao et al., TeLLMe, arXiv 2504.16266 — https://arxiv.org/abs/2504.16266
- Yang, Jin, Xu, HADES, arXiv 2412.19925 — https://arxiv.org/abs/2412.19925
- Ruiz y Mesa et al., Compiler-Assisted Speculative Sampling on Heterogeneous Edge Devices, arXiv 2602.08060 — https://arxiv.org/abs/2602.08060
- Earlier runs' references for the tracker and noise unit: Speck (ePrint 2013/404), Kool et al. Gumbel-top-k (arXiv 1903.06059), Run-27 / Run-28 reports.
