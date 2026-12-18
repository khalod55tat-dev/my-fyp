# BitSieve Run 30 · 2026-12-18 · AM — Gumbel CSRs in the CPU map + firmware LM-head runs

## Summary
- The Gumbel CSRs (GSEED, TOK, GSCALE, GSH, plus a read-only status word with rk_ok) are now registers in `rtl/bs_soc.sv` at 0x1100_0000. Until Run 29 they were tied off, so the SoC rejected every Gumbel descriptor.
- C firmware on the RTL PicoRV32 runs the LM-head pass 1 through the PCPI instructions in four ways: greedy, Gumbel with a new seed, Gumbel with only TOK changed, and N3.0 Gumbel. A fifth record, a Gumbel descriptor sent before any seed, is rejected as designed. Every result word matches the golden top-K (set and order) under 4 BFM settings [sim, synthetic].
- The real Qwen3-0.6B LM head (S2.0 screen, 149 tiles, 151 936 rows, prompt 'en' position 37) runs from firmware bit-exact: greedy K = 512 in 793 482 cycles and Gumbel T = 1 K = 128 in 788 812 cycles (3.17 / 3.16 ms per token at 250 MHz), the same as Run 29's bs_core-only testbench [sim, real].
- Firmware control costs 54–193 CPU cycles per head record, 0.7–3 % of a synthetic head and well under 0.1 % of the real 149-tile head [sim]. Writing TOK / GSCALE / GSH takes ≈ 60 cycles and a new seed ≈ 80 more. rk_ok was already set at the first poll.
- 7 / 7 planted faults are caught (4 CSR decode faults, 3 PCPI faults). CI: 65 positive / 56 negative checks, 0 unexpected. The CSR block costs ≈ +203 LUT / +136 FF [est, Yosys].

## What I did
Decision (unattended): I took the BACKLOG item named by Run 29 as the main item: the Gumbel CSRs in the bs_soc CPU map, plus a firmware head run, greedy and Gumbel, synthetic and real. VU pass 2 is next.

- **RTL:** in `rtl/bs_soc.sv`, a CSR block at 0x1100_0000 for the PicoRV32 (A3 §3 address map):

  | Offset | Register | Access | Notes |
  |---|---|---|---|
  | 0x00 | GSEED_LO | RW | |
  | 0x04 | GSEED_HI | RW | a write pulses `g_seed_load` one cycle later with {HI, LO}, which starts the Run-28 key schedule |
  | 0x08 | TOK[13:0] | RW | |
  | 0x0C | GSCALE[17:0] | RW | |
  | 0x10 | GSH[4:0] | RW | |
  | 0x14 | GSTAT {busy, err, seeded, rk_ok} | RO | |

  - CSR writes wait (mem_ready low) while the engine is busy, so the CSRs stay static during a head (A3 §6.6). Reads never wait.
  - New parameter `FAULT_CSR` 1–4 for the planted-fault tests.
  - No change to bs_core or any engine block.
- **Vectors:** `sim/2026-12-18_run30_soc_head/gen_head_soc.py`.
  - `syn`: regenerates the Run-29 synthetic heads with the same RNG and asserts that they reproduce the Run-29 topk.hex. It packs three of them into one DRAM image (S2.0 K 64 greedy, S2.0 K 16 Gumbel, N3.0 K 32 Gumbel with n_pad 1000) and builds a 6-record program, including a second Gumbel token with TOK + 1.
  - `real`: uses the Run-29 real cases ('en' position 37, S2.0, K 512 greedy and Gumbel T = 1 K 128). They were regenerated here with the Run-29 `gen_vectors.py real`.
- **Firmware:** `fw/main_head.c` (Run-24 start-up and link script). Per record it:
  - copies x into the scratchpad (standing in for the VU) and writes the descriptor;
  - for a new seed only: writes GSEED_LO, then GSEED_HI, and polls GSTAT.rk_ok (gives up after 1 000 polls);
  - writes TOK, GSCALE and GSH;
  - runs bs.cfg / bs.run / bs.wait;
  - reads bs.stat 2 / 5 / 11 / 12–15;
  - computes a check word over the K result words and sends a 16-word mailbox record.
- **Testbench:** `sv/tb_soc_head.sv`, with only the 4 HP ports modelled (Run-12 randomised AXI BFM). It checks:
  - every `sk_*` result word against the golden word for its descriptor (set, order, each word exactly once);
  - that no y-row write happens during a head descriptor;
  - the mailbox records against `expect.hex`;
  - that no CSR or scratchpad write happens while the engine is busy;
  - the end marker and that the CPU does not trap.
- **Scripts:** `sv/run_sv.sh syn|faults|real`; `analyse.py` and `charts.py` (→ `analysis.json`, `tables.md`, R30_2, R30_3); `synth/synth.sh` (Yosys estimate of the bs_soc glue before and after the change). CI: `scripts/ci_sv.sh` +1 positive / +2 negative.

## Results
Labels: cycle counts are [sim] (Icarus Verilog 12, RTL, Run-12 BFM). Inputs are synthetic (random weights) or real (Qwen3-0.6B tied head, Run-16 uniform-S planes, FP-model hidden state). Resources are [est] (Yosys 0.33, not Vivado).

**Regression [sim]**

| Run | Result |
|---|---|
| Synthetic program, nominal BFM, seeds 1 / 2 / 3 | PASS (79 249–79 272 cycles for 6 records) |
| Synthetic program, harsh BFM (ARREADY 50 %, RVALID 60 %, latency 20–300) | PASS (95 786 cycles) |
| Real S2.0 head (3 records: rejected, greedy K 512, Gumbel K 128), BFM seed 7 | PASS (1 677 552 cycles) | |
| FAULT_CSR 1: GSEED_HI does not start the key schedule | FAIL as intended (the Gumbel descriptors are rejected) |
| FAULT_CSR 2: TOK writes ignored | FAIL as intended (wrong keys) |
| FAULT_CSR 3: GSEED halves swapped | FAIL as intended (wrong keys) |
| FAULT_CSR 4: GSH write lands in GSCALE | FAIL as intended (wrong keys) |
| FAULT_PCPI 1–3 (Run 24) | FAIL as intended |

**Synthetic program, seed 3 [sim]** (full table in `tables.md`)

| Record | What | Status | Engine cycles (bs.run → bs.wait) | Control cycles (CSR + cfg/run) | Top row |
|---|---|---|---|---|---|
| 0 | Gumbel descriptor before GSEED | err + irq, 0 beats, JOBS 0 | 17 | 54 | – |
| 1 | S2.0 K 64 greedy | done, 12 672 beats | 7 801 | 54 | 1309 |
| 2 | new GSEED + TOK 1238, Gumbel K 16 | done | 6 306 | 193 | 2449 |
| 3 | TOK 1239 only | done | 6 258 | 114 | 2474 |
| 4 | N3.0 Gumbel K 32 (n_pad 1000) | done, 22 016 beats | 8 799 | 114 | 947 |
| 5 | greedy again, CSRs still set | done (same words as record 1) | 7 765 | 54 | 1309 |

**Real Qwen3-0.6B head from firmware, 'en' position 37, S2.0 [sim, real]**

| Record | What | Engine cycles | ms at 250 MHz | Beats / AXI reads | Inserts / candidates | Reduce held | Control cycles | Top row |
|---|---|---|---|---|---|---|---|---|
| R0 | Gumbel descriptor before GSEED | 13 (rejected) | – | 0 / 0 | – | – | 47 | – |
| R1 | greedy K 512 | 793 482 | 3.17 | 2 517 504 / 157 344 | 1 595 / 1 616 | 9 950 | 47 (0.006 %) | 311 |
| R2 | new GSEED + TOK 37 + GSCALE / GSH, Gumbel T = 1 K 128 | 788 812 | 3.16 | 2 517 504 / 157 344 | 527 / 548 | 2 484 | 198 (0.025 %) | 311 |

The beats, reads and inserts equal the golden values and the Run-29 bs_core testbench (793 437 / 789 029 cycles there; the difference is BFM timing). The top row of both modes is 311.

Findings:
1. The LM-head pass 1 is now under firmware control from end to end: the CPU sets the sampler state, starts the head and reads the tracker load. Nothing in the head path is tied off any more.
2. Changing TOK alone re-draws the noise; no re-seed is needed per token. On the stressed synthetic head the two top-16 sets share only 1 row, and both match the golden result bit for bit. A new seed costs about 80 extra cycles, and the 21-cycle key schedule finishes before the first status poll returns.
3. gumbel_en = 0 bypasses the noise even with non-zero CSRs (record 5 = record 1).
4. Caveats: the PS side (AXI-Lite view of the same registers, mailbox reader) is not built. The firmware copies x, which the VU will do in the real system. The real run checks one prompt position. Control cycles include 2 `rdcycle` reads and the firmware loop overhead (33 cycles).

![R30.2](../../sim/2026-12-18_run30_soc_head/R30_2_soc_head_timeline.png)
![R30.3](../../sim/2026-12-18_run30_soc_head/R30_3_soc_head_verif.png)

## Design changes
A3 edited in the project and in the repo `docs/`: version line, §3 address-map row 0x1100_0000, §7.1 Gumbel-CSR paragraph (Run 30), §7.4 step 7, §10 Run-30 kit, §11 item 4, §12.
- **0x1100_0000 CSR window for the PicoRV32:** GSEED_LO / GSEED_HI (key-schedule start on the HI write), TOK, GSCALE, GSH, GSTAT (read only). Writes wait while the engine is busy. The bs_core interface is unchanged.
- **Firmware order per token:** (new seed only) GSEED_LO → GSEED_HI → poll rk_ok; then TOK, GSCALE, GSH; then bs.cfg / bs.run / bs.wait.
- Nothing in the results contradicts the design.

## New in this run
- **PeakRDL-regblock (tool).** It compiles one SystemRDL register description into a SystemVerilog CSR block with an AXI4-Lite (or APB, Avalon, Wishbone) CPU interface. Why it matters: the 0x1100_0000 window will need two views, the PicoRV32 bus (done by hand this run) and the PS AXI-Lite port. Generating both from one description would rule out the address-decode faults this run planted by hand (CSR 2 / 4). Added to BACKLOG. https://github.com/SystemRDL/PeakRDL-regblock · https://peakrdl-regblock.readthedocs.io/
- **SLED (arXiv 2506.09397).** Speculative decoding for edge serving: Raspberry Pi and Jetson devices draft tokens, and one shared A100 server verifies them in batches (≈ 2.2× system throughput). Why it matters: it is related work for the self-speculative draft idea. The contrast is that BitSieve would draft and verify on the same board from the same planes, with no server. https://arxiv.org/abs/2506.09397
- **Verilator 5 timing support.** Verilator 5 accepts delays and event controls with `--timing`, so a testbench like `tb_soc_head` could move off Icarus. The real head runs take ≈ 20–25 CPU-minutes per head in Icarus. Added to BACKLOG as a speed item for the long real runs (Run 14 kept Icarus for CI). https://verilator.org/guide/latest/languages.html
- **BASIL (arXiv 2612.19859):** still not found by search after Runs 26–29, so it is not cited. The BACKLOG note is updated.

## Figures
<!-- FIGURES -->

## What I need from Khalid
Nothing blocking. For the 19–20 Dec merge: `rtl/bs_soc.sv` gained the 0x1100_0000 CSR block and the parameter `FAULT_CSR`; the Gumbel ports of bs_core are no longer tied off. If Astra's SoC uses 0x1100_0000 for something else, keep the offsets above (A3 §3) or tell me which map wins.

## Next steps
- VU pass 2 in RTL: K row reads through STREAM or `bs_refine_agu`, INT8 MACs, final scale, greedy / Gumbel pick, with golden `headspec.py`.
- The PS-side AXI-Lite view of the same CSRs (PeakRDL candidate).
- Week-3 digest on Sat 19 Dec PM.

## Sources
- PeakRDL-regblock: https://github.com/SystemRDL/PeakRDL-regblock · docs https://peakrdl-regblock.readthedocs.io/
- Li et al., "SLED: A Speculative LLM Decoding Framework for Efficient Edge Serving", arXiv 2506.09397: https://arxiv.org/abs/2506.09397
- Verilator input languages / timing: https://verilator.org/guide/latest/languages.html
- Beaulieu et al., Speck (ePrint 2013/404), the noise PRNG behind the CSRs: https://eprint.iacr.org/2013/404
- YosysHQ PicoRV32: https://github.com/YosysHQ/picorv32
