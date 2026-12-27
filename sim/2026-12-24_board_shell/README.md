# KV260 board layer in Verilator (24 Dec 2026)

Tests `rtl/board/` (AXI-Lite shell, bus guards, descriptor check, scratchpad) around the unchanged `bs_core`, driven by the real host driver `sw/bitsieve.h`. The DDR is a model of four AXI4 read ports.

```
python3 -m pip install verilator==5.54.0
bash sim/2026-12-24_board_shell/run.sh          # 4 seeds, about 4 min with the builds -> results.txt
bash sim/2026-12-24_board_shell/run.sh quick    # 1 seed (CI)
```

## Results [sim]

| Test | Result |
|---|---|
| 10 golden cases (6 matrices, 3 of them real Qwen3; 4 LM heads) x 3 memory timings x 4 seeds | bit-exact, engine counters = beats and reads seen on the bus |
| 2 of these cases x 3 timings and the DDR probe through `bs_kv260.v`, the top Vivado gets, x 4 seeds | same |
| Real Qwen3-0.6B LM head, 151 936 rows, 4 cases (`real_head.txt`) | bit-exact, same token as the golden model |
| Bus faults on each port: RRESP error, late data, abort, illegal address | right fault code, next job correct without a reset |
| Early / missing RLAST, wrong RID, stray beat, lost data | quarantine, START refused, correct again after a reset |
| 13 bad descriptors, ranges and windows | rejected; no read issued |
| Host mistakes during a job (writes, reads, second START, wrong ACK) | ignored and counted exactly, result still right |
| `bs_dcheck` alone, 20 M random descriptors against a C++ reference | 0 differences, at most 24 cycles |
| 9 planted RTL faults | all caught |
| Run 43: tile height h < 1 024 (w6[27:26]): the 16 synthetic + 7 real Run-41 cases x 3 timings (`sim/2026-12-27_run43_board_hs/`) | 69 / 69 bit-exact; h 1 024 cycles unchanged; fault 10 (check ignores hs) caught; 12-job cycle budget (`cycles_ref_ci.txt`, 1.03 x) in `run.sh` |

**Speed of the simulation.** The real LM head takes about 6 s here. In Icarus the same head takes 25 to 40 CPU-minutes (notes of Runs 32 to 36), so long real cases are now cheap.

**Cost of the board layer.** The bus guards change the cycle count by less than 1 % on real matrices and the LM head, and by up to 2 % on the smallest case (`build.sh bypass` replaces them by wires). Without `bs_core` the layer is about 2 940 LUT, 2 980 FF and 16 BRAM36 (the scratchpad), with at most 13 LUT levels [est, Yosys 0.33].

**DDR probe.** A STREAM job reads a block and returns only its checksum. In the model it reaches 63.5 of 64 bytes per cycle; on the board the same job measures the real DDR bandwidth.

## Memory timings used

| Name | Read latency (cycles) | ARREADY / RVALID | DDR limit |
|---|---|---|---|
| fast | 40 to 60 | always | 64 B per cycle |
| nominal | 40 to 160 | 90 % / 95 % | 54 B per cycle |
| harsh | 20 to 300 | 50 % / 60 % | 40 B per cycle |

These are assumptions, not KV260 measurements. Cycle counts are not comparable with the Icarus runs, which use another memory model.

## Files

`sv/` bench tops, `cpp/bench.cpp` host + DDR model + tests, `cpp/dcheck.cpp` random descriptors, `build.sh`, `run.sh`, `results.txt` (last full run). The real head needs `python3 sim/2026-12-22_run32_refine_core/gen_vectors.py real` first, then from `rtl/`: `../sim/2026-12-24_board_shell/obj_shell/bench head ../work/run32/<case> ../work/run32/img_S2/ddr.hex`.
