# BitSieve Run 34 · 2026-12-23 · AM · Firmware runs of the one-descriptor LM head on bs_soc

## Summary
- **C firmware on the RTL PicoRV32 now runs the complete two-pass LM head as one hardware command** (screen of every row → top-K → INT8 refine → token): it writes the Gumbel CSRs and the four Run-32 pass-2 CSRs (RQ_BASE, RSC_BASE, RSX, RINVT), issues one `refine_en` descriptor, and reads the 2K + 2 result words [sim].
- **Real Qwen3-0.6B head from firmware, bit-exact:** greedy K 512 ('en', position 37) gives row 311 ' to' with z = 20.1245 in **798 321 CPU cycles from bs.run to the bs.wait return (3.19 ms at 250 MHz)**, pass 2 10 590 cycles; Gumbel K 128, T 0.7 (seed + TOK 37 written by the firmware) gives row 311 (score 29.6936) in 790 504 cycles (3.16 ms), pass 2 2 770 cycles [sim, real weights].
- **Synthetic 7-record program PASS** at seeds 1 and 2 (nominal BFM) and under the harsh BFM: a misaligned RQ_BASE and a result region one word past the scratchpad are both rejected (0 reads, 0 writes, JOBS 0); a K 256 result region ending exactly at the last scratchpad word is accepted [sim].
- **Planted faults in the four new CSR decodes: 4 / 4 caught (RQ_BASE ignored, RSC_BASE decoded onto RQ_BASE, RSX ignored, RINVT ignored; the RINVT fault passes the greedy records and fails only on the first Gumbel record, as it should)** [sim]. Firmware control per head record is 152–309 CPU cycles (real Gumbel record 209 + 22) (≤ 0.04 % of a real head) [sim].
- No functional RTL change (bs_soc gains verification-only FAULT_CSR 5–8); CI part 3 gains the synthetic program (+1 positive, +2 negative).

## What I did
Decision (unattended): the main item is the Run-32/33 next item (BACKLOG "Firmware run of the one-descriptor head"); all pre-RTL items are long done and RTL is in progress. Run number 34 (33 Run/Day headings in LOG.md + 1); 08:38 MYT → AM.

1. `sim/2026-12-23_run34_soc_refine/gen_soc_refine.py` builds firmware cases from the Run-32 golden vectors. Synthetic: the four Run-32 heads (`syn_rf_k64`, `syn_rf_g16`, `syn_rf_k256`, `syn_rf_g128`) packed at 8 MB offsets in one DDR image (pass-1 planes, Q region and scale region relocated together) and a 7-record program; real: the Run-32 'en' p37 cases (`work/run32`, regenerated this run with `sim/2026-12-22_run32_refine_core/gen_vectors.py real`, identical picks).
2. `fw/main_refine.c`: per record x + descriptor (refine_en), optional GSEED + rk_ok poll, TOK / GSCALE / GSH, the pass-2 CSRs by mask, bs.cfg / bs.run / bs.wait, monitor registers, then a check word over the K tracker + K refine + token words, the token row / score / z and the pass-2 cycle count → 16-word mailbox record.
3. `sv/tb_soc_refine.sv`: `rtl/bs_soc.sv` with only the 4 HP ports modelled (Run-12 randomised AXI BFM); checks every result word (tracker, refine, token) at its address, each exactly once, nothing written for rejected records, every mailbox field against `expect.hex`, no CPU scratchpad access / CSR write while busy, no trap, AXI protocol.
4. `rtl/bs_soc.sv`: FAULT_CSR 5 (RQ_BASE write ignored), 6 (RSC_BASE lands in RQ_BASE), 7 (RSX ignored), 8 (RINVT ignored). `scripts/ci_sv.sh` part 3: syn program seed 2 + FAULT_CSR 5 / 7.
5. `analyse.py`, `charts.py`, `tools/runs/r34_fig1.py` (Figure R34.1, F6).

## Results
All numbers are **[sim]** (Icarus Verilog 12, RTL), inputs synthetic (random weights + random pass-2 records) or real (Qwen3-0.6B tied head: Run-16 uniform-S planes for the S2.0 screen, per-row-S INT8 copy for pass 2, FP-model final hidden state). Golden = Run-32 vectors (A3.1 golden model).

| run | BFM | records | verdict |
|---|---|---|---|
| syn_s1 | nominal, seed 1 | 7 | PASS |
| syn_s2 | nominal, seed 2 | 7 | PASS |
| syn_harsh | harsh, seed 7 | 7 | PASS (bs.run → wait 16 133–26 247 cycles) |
| real_a | nominal, seed 7 | 2 (rejected + greedy K 512) | PASS |
| real_b | nominal, seed 7 | 1 (Gumbel K 128, T 0.7) | PASS |
| fault_csr5 / 6 / 7 / 8 | nominal, seed 1 | – | FAIL / FAIL / FAIL / FAIL (= caught) |

Synthetic program, seed 1 (every value = golden):

| rec | what | status | BEATS | AXI reads | token row | check word | bs.run → wait (cycles) |
|---|---|---|---|---|---|---|---|
| 0 | k64, RQ_BASE + 0x200 | 0x7 rejected | 0 | 0 | – | – | 13 |
| 1 | k64 greedy | done | 37 952 | 2 432 | 584 | ddde53b0 | 11 356 |
| 2 | g16 Gumbel T 0.7 (new seed) | done | 34 832 | 2 192 | 666 | 6f6a12a4 | 10 522 |
| 3 | k256 greedy, y_dst 7 678 | done | 50 432 | 3 392 | 566 | 24d10048 | 15 047 |
| 4 | k256, y_dst 7 679 | 0x7 rejected | 0 | 0 | – | – | 13 |
| 5 | g128 Gumbel T 1.5 | done | 59 008 | 3 808 | 720 | bbcb219b | 16 874 |
| 6 | k64 greedy, RINVT / Gumbel CSRs left set | done | 37 952 | 2 432 | 584 | ddde53b0 | 11 305 |

BEATS = pass-1 beats + 65 K, AXI reads = pass-1 reads + 5 K in every record, as in Run 32.

Real head from firmware vs the Run-32 bs_core testbench (same seed 7, nominal BFM; the firmware shifts the random draws, so ±0.1 % is noise):

| case | Run 32 bs_core tb (cycles) | Run 34 firmware bs.run → bs.wait | pass-2 cycles 32 / 34 | token |
|---|---|---|---|---|
| greedy K 512 | 798 699 | 798 321 | 10 595 / 10 590 | 311 ' to', z 20.1245 |
| Gumbel K 128, T 0.7 | 790 712 | 790 504 | 2 766 / 2 770 | 311 ' to', score 29.6936, z 20.1245 |

![timeline](../../sim/2026-12-23_run34_soc_refine/R34_2_soc_refine_timeline.png)

Control cost (CPU cycles, rdcycle) [sim]: 156 for a record that writes the four pass-2 CSRs (loop overhead included), 295 with a new seed + rk_ok (1 poll) + TOK / GSCALE / GSH, 216 with the Gumbel CSRs only, 138 with three pass-2 CSRs; bs.cfg + bs.run 14. A real head is ≈ 798 k cycles, so control is < 0.04 %.

![verification](../../sim/2026-12-23_run34_soc_refine/R34_3_soc_refine_verif.png)

Caveats: the BFM is the Run-12 randomised model, not the KV260 PS (HP latency on the board still to be measured); the VU is not RTL, so the firmware copies x (≈ 30 cycles per word, outside the timed bs.run → wait window); one real prompt only (the 'code' prompt passed in Run 32 at the bs_core level).

Note (firmware rule, no change): monitor registers 12–15 (TOPK_*) hold the last *accepted* head descriptor's values; after a rejected descriptor TOPK_INS still shows the previous run (record 4: 405), while counters 0–11 are 0. Firmware must use the status word, not TOPK_*, to detect a rejection.

## Design changes
None to the datapath or the interfaces. A3 edited: version line, §7.4 step 7 (Run-34 firmware sequence and the TOPK_* rule), §10 Run-34 kit, §11 item 4, §12 (project and repo `docs/`). `rtl/bs_soc.sv`: FAULT_CSR 5–8 (verification only).

## New in this run
- **SECDA-LLM** (Haris, Saha, Hu, Cano, Univ. Glasgow): an open platform that couples SystemC simulation, FPGA accelerator design and llama.cpp; KV260 accelerator for Q3_K × Q8_K MatMul + Softmax, up to 2.4× over the board's CPU (e.g. NanoMistral 6.17 → 12.04 tok/s, TinyLlama 0.86 → 2.06). Why it matters: a recent *KV260* row for the baseline table, and a CPU-offload design point (accelerator called from llama.cpp) to contrast with our firmware-driven engine that owns the whole token. https://eprints.gla.ac.uk/396791/
- **CHESSY** (Ruotolo et al., arXiv 2604.10093, Apr 2026): open-source coupling of a SystemC virtual platform with FPGA emulation of a RISC-V SoC, up to 2500× faster than RTL simulation. Why it matters: one real head through bs_soc costs ≈ 40 CPU-minutes in Icarus; for whole-token firmware runs (28 layers + head) an FPGA-in-the-loop flow like this (or Verilator) is the way to go before the board. https://arxiv.org/abs/2604.10093
- **SpeedLLM** (Wang et al., HPDC 2025, arXiv 2507.14139): U280 TinyLlama accelerator with a read-compute-write pipeline and operator fusion, up to 4.8× over its own unoptimised version. Why it matters: related-work row (HBM card, fusion-based), no activation-dependent byte reduction. https://arxiv.org/abs/2507.14139
- **Memory processing pipeline for disaggregated inference** (He, Ma, Sun, Cong, arXiv 2603.29002): offloads relevancy scoring + top-k retrieval to an Alveo U55C next to a GPU (1.04–2.2× speed-up). Why it matters: independent support for putting top-k selection in FPGA logic, as our tracker does on the reduce stream. https://arxiv.org/abs/2603.29002

<!-- FIGURES -->

## What I need from Khalid
Nothing blocking. (1) Vivado OOC on `rtl/bs_lanes.sv` and `rtl/bs_core.sv` (REFINE = 1) remains the most useful input. (2) The speed-table framing question from Run 33 is still open (decide with Dr Arnidza). (3) For your Astra merge: Run 34 adds FAULT_CSR values 5–8 to `rtl/bs_soc.sv` only (default 0, no functional change). For Dr Arnidza: C firmware on the RTL RISC-V core now runs the whole LM head (151 936-row screen, top-512, INT8 refine, token) as one command, bit-exact on real Qwen3-0.6B data, 3.19 ms per token, with ≤ 309 CPU cycles of control [sim].

## Next steps
- Run 35: review left-over (a)/(b): register the bs_topk → bs_gumbel → bs_reduce ready chain and the reduce's 4-way sum (timing), with the Run-29/32 head regressions; then bs_refine fp32 pipelining.
- Week 3–4 digest on Sat 26 Dec PM.
- Later: a whole-token firmware trace (28 layers + one-descriptor head) once a faster simulator (Verilator) is in place.

## Sources
- SECDA-LLM: https://eprints.gla.ac.uk/396791/ (PDF https://eprints.gla.ac.uk/396791/2/396791.pdf)
- CHESSY: https://arxiv.org/abs/2604.10093
- SpeedLLM: https://arxiv.org/abs/2507.14139
- He et al., memory processing pipeline: https://arxiv.org/abs/2603.29002
- Earlier runs reused: Run 30 (firmware head flow), Run 32 (one-descriptor head, vectors), Run 33 (bounds check); PicoRV32 https://github.com/YosysHQ/picorv32
