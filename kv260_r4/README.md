# R4M: Khalid's R4C plus read controls

`rtl/` is Khalid's R4C core (from `BS37_R4T_ClockFix.zip`, 1 Jan 2027, the design measured at 150 MHz: core 26.41 µs, full request 59.97 µs) with one addition. R4C itself is R3 with a scale cache and a better group order; it had dropped R3's read controls. R4M puts them back, so that one bitstream can show what steering saves.

| Register 0x90 | |
|---|---|
| Bits 2:0 | as in R4C: 1 dynamic map, 2 scale reuse, 4 heavy groups first ("mode 7" = all) |
| **Bits 4:3** (new) | 0 steered, 1 every plane of the used columns, 2 every plane of every column. y is the same. 3 acts as 0 |

ID register 0x74: 0x52340802 (R4C: ...01). Changed files: `bs_core.sv`, `bs_slice.sv`.

**Status:** simulated only. No Vivado run, no board run.

## What the controls show [sim]
Cycles, mode 7, latency 30, repeated jobs, geometric mean of 3 real inputs (wiki, code, notes). Qwen3-0.6B matrices quantised here, not Khalid's weight files. `sim/modes.txt` has the bytes and the first jobs.

| | down (layer 27) | qkv (layer 13) | o (layer 13) |
|---|---|---|---|
| INT4, everything read | 25 414 | 17 203 | 17 148 |
| INT4, zeros skipped (D4 in mode 7) | 5 959 | 16 059 | 16 712 |
| 2.7 bits, steered | 4 640 | 12 702 | 12 738 |
| 3.3 bits, steered | 4 640 | 14 846 | 15 475 |
| **2.7 bits against INT4 with zeros skipped** | 1.28x | **1.26x** | **1.31x** |
| **3.3 bits against the same** | 1.28x | 1.08x | 1.08x |

- D4 in R4C already skips zero activations (`bs_select.sv`: 0 planes for x = 0, else 2). The board result D4 32.79 against 23.31 µs (1.41x) is therefore steering against a zero-skipping INT4.
- The dense INT4 read keeps the four ports 95 to 97 % busy. A separate packed INT4 reader on the same ports has the same bytes, so it could be at most about 5 % faster.
- Speed only. Quality of the same formats over the whole model (Run 52, 11 880 predictions, KL) [meas]: INT4 0.372, 2.7 bits 0.169, 3.3 bits 0.087. With tuned codes and an exact first word: INT4 0.101, 2.7 bits 0.131, 3.3 bits 0.070. Mean over whole layers: 2.7 bits 1.30x, 3.3 bits 1.10x faster than INT4 with zeros skipped [sim]. The codes do not change the cycles. `sim/2027-01-02_run52_board_quality/`

## Checks
- The test cases are made without the R2 archive (`sim/fmt.py`). On the 13 cases shared with Khalid's own simulation record (`sim/r4c_panel_r4_1.csv`) the unchanged R4C RTL gives the same cycles and bytes in all 13.
- Bits 4:3 = 0: R4M and R4C give identical output lines (cycles, bytes, counters) in 640 jobs, modes 0, 1, 5 and 7.
- 3 840 runs bit-exact in depths, bytes read and y: 40 cases, 3 controls, 4 modes, 4 memories (stalls, slow DDR, moved buffers) (`sim/regression.txt`). 5 planted bugs found (`sim/faults.txt`).
- `host/r4_bench.py`: self-test with a fake engine only (`sim/host_test.py`).

```
python3 sim/cases.py <cases> real            # needs models/ and work/arch1/acts.npz; without "real": synthetic only
sim/build.sh r3 1 <obj>;  sim/run.sh <cases> <obj>;  sim/faults.sh <cases> <work>;  python3 sim/modes.py <cases> <obj>
python3 vivado/pack.py BS37_R4M.zip          # the folder for C:\FPGA\R4M, see vivado/README.txt
```
