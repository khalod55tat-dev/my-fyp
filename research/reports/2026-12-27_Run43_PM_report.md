# BitSieve Run 43 · 2026-12-27 · PM · Tile height hs in the KV260 board layer

## Summary
- **The board shell now runs row slices.** Until this run, `rtl/board/bs_dcheck.sv` rejected any normal descriptor with w6 ≠ 0 and sized the image for 1 024-row tiles. As a result, the shell Vivado gets could not run what NM2 / A4 need from a rank unit, even though `bs_core` has supported the tile height h = 1024 >> hs since Run 41. The check now scales the image regions and the result region by h, and the host driver can set the field.
- **69 / 69 jobs are bit-exact through the whole board layer** in Verilator [sim]. The jobs are the 16 synthetic and 7 real Qwen3-0.6B Run-41 cases × three DDR-model timings, driven by the real C driver `sw/bitsieve.h`. At h = 1 024 the 30 board-shell jobs give cycle lines identical to the 24-Dec results, so the change costs nothing where hs = 0.
- **Real L13 o through the board layer** [sim, assumed DDR timings]: 14 187 / 13 744 / 13 557 / 13 449 cycles at h 1 024 / 512 / 256 / 128 with the fast memory model. With the harsh model, h 128 is +12 % over h 1 024 (25 786 vs 22 999). This is the Run-41 short-read effect, now seen at the board level.
- **Checks** [sim]:
    - `bs_dcheck` equals an independent C++ reference on 20 M random descriptors, 1.91 M of which are accepted with h < 1 024.
    - FAULT 16 (router ignores hs) gives wrong y in 54 / 54 h < 1 024 jobs.
    - A new shell fault 10 (descriptor check ignores hs) is caught 3 / 3.
    - FAULT 17, a performance-only fault, exceeds a 1.03 cycle budget in 33 / 54 jobs.
    - Yosys [est]: bs_dcheck 754 → 778 LUT, 13 → 13 LUT levels.
- **One open problem in the bench:** a job's cycle count depends by 1.5–5 % on the jobs run before it. The exact cycle budget, which catches FAULT 17 in 54 / 54 jobs, therefore gives 2 false alarms, so the CI budget uses 1.03.

## What I did
- **Main item.** The top unchecked near-memory BACKLOG item, "hs in the board layer" (Run-41 follow-up b). Sunday PM, so no digest this run; the Week 5 digest is due Sat 2 Jan PM.
- **Setup.** The push check was OK and no catch-up was needed (Run 42 is complete at b29c60b / 86d4fa5). Qwen3-0.6B was downloaded and sha256-checked, the Run-41 real vectors were regenerated into `work/run41/real` (git-ignored), and Verilator 5.054 and Yosys 0.33 were installed.

1. **RTL** (`rtl/board/bs_dcheck.sv`, `rtl/board/bs_shell.sv`):
    - hs = w6[27:26] for normal descriptors (0 for head / STREAM).
    - N0 / N1 region sizes are 512·d_in·n_tiles ≫ hs and the scale region is 8·d_in·n_tiles ≫ hs. Both shifts are registered in the D_SIZE state, so no variable shifter feeds the region table.
    - Result region = n_tiles·h words (19-bit end). The old n_tiles ≤ 8 rule is replaced by n_tiles ≤ 256 and y_dst + n_tiles·h ≤ 8 192.
    - A normal descriptor must keep w6[31:28] = 0 and w6[25:16] = 0 (n_pad is a head field).
    - New input `nohs` for the planted fault. BUILD register bit 18 (HS) tells the host that the bitstream accepts the field.
    - Decision (unattended): the field is advertised in BUILD instead of the ID register being changed, so old host programs keep working.
2. **Driver** (`sw/bitsieve.h`, `sw/bs_case.h`):
    - New: `bs_desc_height(w, hs)`, `bs_desc_rows(w)` and `BS_BUILD_HS`.
    - The case loader now takes n_rows = n_tiles·h, so Run-41 vector folders run unchanged on the board program.
3. **Bench** (`sim/2026-12-24_board_shell/`):
    - `cpp/dcheck.cpp`: the reference and the random generator now include hs. `NOHS=1` is a negative check.
    - `cpp/bench.cpp`:
        - x / y fall back to x at the scratchpad top and y at word 0 when the default pair would overlap or overrun. The L13 gate;up case at h 512 has 6 144 rows.
        - Cycle budget via `CYCREF` / `CYCOUT` / `CYCTOL`. Each job draws memory timings from its own stream (SEED, case, timing), and the model's port rotation is aligned.
        - Inj 10, and two new rejected descriptors: n_pad in a normal descriptor, and w6[28] set.
    - `build.sh shell_f<N>_<block>`: builds the shell with planted fault N of `rtl/<block>.sv` in a private copy of `rtl/`, because `bs_shell` does not pass FAULT parameters down.
    - CI `run.sh`: +4 hs cases, inj 10, and a 12-job cycle budget (`cycles_ref_ci.txt`).
4. **Study** (`sim/2026-12-27_run43_board_hs/`):
    - `run_hs.sh` modes: ref, budget, f16, inj, base, faults, dcheck.
    - Analysis and outputs: `synth/synth.sh`, `analyse.py` → `analysis.json` / `tables.md`, `charts.py` → `R43_2_board_hs.png`, and the CI quick run saved as `ci_quick.txt`.
5. **Diagram**: `tools/runs/r43_fig1.py` → `diagrams/daily/R43_1_Board_Layer_Tile_Height_F6.{drawio,png}`.

## Results

All numbers in this section are simulated (Verilator, SEED 1). The DDR timings are bench assumptions (fast 40–60 cycles; nominal 40–160 with 90 / 95 % ready / valid; harsh 20–300 with 50 / 60 %), not KV260 measurements.

### Real Qwen3-0.6B L13 o (N3.0, 1 024 × 2 048) on one engine, through the board layer
| h | fast | nominal | harsh | AXI reads | Icarus Run 41 (Run-12 BFM) |
|---|---|---|---|---|---|
| 1024 | 14 187 | 16 448 | 22 999 | 3 136 | 14 857 |
| 512 | 13 744 | 16 205 | 22 510 | 3 136 | 14 436 |
| 256 | 13 557 | 15 997 | 22 392 | 3 736 | 14 242 |
| 128 | 13 449 | 16 313 | 25 786 | 5 144 | 15 293 |

The trend matches Run 41: smaller tiles help down to h 256 (shorter drain / reduce tail). At h 128, single-column runs become 4-beat reads, and 16 outstanding reads no longer cover long latencies. The cost is small with the fast model and +15 % over h 256 with the harsh model. The absolute counts are not comparable with the Icarus column because the memory models differ.

### Verification
| check | result |
|---|---|
| Run-41 cases (16 synthetic + 7 real) × fast / nominal / harsh | **69 / 69 bit-exact**, engine counters = beats / reads seen on the bus |
| h 1 024 board-shell cases (10) × 3 timings | 30 / 30 PASS, cycle lines identical to 24 Dec |
| bus / host fault suite (+ 2 new bad w6 descriptors) | PASS (254 079 checks) |
| bs_dcheck vs C++ reference, 20 M random descriptors | 0 differences, ≤ 24 cycles, 11.5 M accepted (1.91 M with h < 1 024) |
| same, hs ignored in the RTL (NOHS) | 10.9 % wrong → the test sees the field |
| FAULT 16 (router ignores hs) | 54 / 54 h < 1 024 jobs wrong y; h 1 024 jobs PASS |
| shell fault 10 (descriptor check ignores hs) | 3 / 3 caught |
| FAULT 17 (drain always 256), budget 1.03 × reference | 33 / 54 h < 1 024 jobs over, 0 false alarms; results bit-exact |
| FAULT 17, exact budget | 54 / 54 over, but 2 h 1 024 jobs (harsh) also differ → not used |
| CI profile `run.sh quick` | board shell: PASS (10 / 10 planted faults caught, budget 0 / 12 over) |
| lint `scripts/lint.sh` | 0 warnings |

**Caveats.**

- FAULT 17 escapes the 1.03 budget on the large real matrices: its cost is one extra drain at the matrix end, which is 0.2–1.4 % of an o / qkv / gate;up job. It is caught on the synthetic cases and on L27 down (+10 %).
- A job's cycle count still depends on earlier jobs by 1.5–5 % with unchanged RTL. The cause was not found; the likely source is state kept between jobs, and it is listed in BACKLOG. Budgets are therefore only compared on identical job sequences.

### Area [est, Yosys 0.33, not Vivado]
bs_dcheck: 754 → 778 LUT, 426 → 445 FF, 13 → 13 LUT levels. `bs_core` is unchanged.

## Design changes
- A3 §7.1 w6 row: the board-shell check rules with hs, and BUILD bit 18.
- A3 §10: Run-43 kit. A3 §11 item 9: hs in the board layer marked done. A3 §12: Run-43 line. Updated in the project and in the repo `docs/`.
- No change to `bs_core` or the datapath. The board layer (`bs_dcheck`, `bs_shell` BUILD) and the driver gained the field, so a KV260 bitstream built from `fpga/` can run a rank unit's row slice with the simulation's host code.

## New in this run
- **Galimberti, Montanaro, Motta, Zoni, Proverbio: A Benchmarking Platform for DDR4 Memory Performance in Data-Center-Class FPGAs** ([arXiv 2501.15582](https://arxiv.org/abs/2501.15582)). Kintex UltraScale DDR4 benchmark. Single transactions reach about half of 4-beat-burst throughput (3.1 vs 6.2 GB/s sequential), and random single reads reach 0.56 GB/s against 6.3 GB/s for long bursts. Why it matters: it is independent evidence of the short-read penalty behind our h-128 slowdown, and a method template for the planned ILA latency measurement on the KV260 (BACKLOG "HP read latency on the board").
- **Samsung AXDIMM** (Hot Chips 33, 2021; [Tom's Hardware report](https://www.tomshardware.com/news/samsung-demos-in-memory-processing-for-hbm2-gddr6-axdimm-ddr4-and-lpddr5x-chips); paper: Ke et al., IEEE Micro 2022). The DIMM buffer chip does the processing; a 2-rank kit gave 1.8× performance and −42.6 % energy on a Facebook AI workload. Why it matters: a built example of the rank-level NMP hardware model that NM2 assumes (open request 4 to Khalid). The IEEE Micro paper still has to be read before its numbers are quoted.
- **Ai et al.: 3D-stacked NMP for LLM decoding with a reconfigurable systolic array** ([arXiv 2604.04253](https://arxiv.org/abs/2604.04253)). With stacked-DRAM bandwidth, many decode operators become compute-bound, so the logic-die compute decides: 2.91× vs Stratum. Why it matters: it is a counterpoint for A4. Our DDR4 rank units stay bandwidth-bound, but an HBM / 3D version of BitSieve would need more lanes per unit.
- **Duet (arXiv 2612.35933), closed.** Not found again by search. The only matching title is DuetServe ([arXiv 2511.04791](https://arxiv.org/abs/2511.04791)), which does GPU prefill / decode SM multiplexing (1.3× throughput) and is not relevant here; it is not cited.

## Figures
<!-- FIGURES -->

## What I need from Khalid
- Nothing new. The open requests are unchanged: the Vivado OOC run (`fpga/README.md` step 1; `bs_kv260` now includes the hs-capable shell) and the near-memory definition with Dr Arnidza.

## Next steps
- Next BACKLOG item: **HP read latency on the board.** It needs the KV260. Until then, prepare the measurement: a STREAM-probe variant that timestamps ARVALID → first RVALID per read, readable through the shell counters. The following item is the **fp16 Y writer** (A4 §7.2).
- Find the state that makes bench cycle counts depend on earlier jobs (new BACKLOG item), then switch the CI budget to exact equality.

## Sources
- Galimberti et al., A Benchmarking Platform for DDR4 Memory Performance in Data-Center-Class FPGAs: https://arxiv.org/abs/2501.15582
- Samsung AXDIMM at Hot Chips 33 (Tom's Hardware): https://www.tomshardware.com/news/samsung-demos-in-memory-processing-for-hbm2-gddr6-axdimm-ddr4-and-lpddr5x-chips
- Ai et al., 3D-stacked NMP / systolic array for LLM decoding: https://arxiv.org/abs/2604.04253
- DuetServe (checked, not relevant): https://arxiv.org/abs/2511.04791
- Run-41 tile height in the RTL: `sim/2026-12-26_run41_tile_height/`; board-layer bench: `sim/2026-12-24_board_shell/`
