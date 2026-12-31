# BitSieve R3 for the KV260

A faster core for the board design BS37 / R2 K1. Same pins, registers, image files (plain D4 and plain A5), x9 input and y37 output, so today's vectors and scripts still apply. R2's register bank and command checks are reused; the data path is new. 31 Dec 2026.

**Full explanation with every design decision: [`docs/BitSieve_R3_Engineering_Report.pdf`](docs/BitSieve_R3_Engineering_Report.pdf).**

**Revision 2, 31 Dec 2026:** merged with Khalid's R3P: read controls (register 0x90), the real QKV and O matrices, a check for damaged D4 weights (`bs_check_d4`), a Vivado `route` stage. R3P's data path was not merged: at the board's DDR latency R3 is 6.1x (down) and 3.8x (QKV, O) faster [sim].

| Geometric mean cycles, latency 30 [sim] | down (9 cases) | QKV and O (6 cases) |
|---|---|---|
| R2 | 47,416 | 148,946 |
| R3P | 24,062 | 55,021 |
| **R3** | **3,946** | **14,628** |
| R3, INT4, everything read | 25,795 | 17,428 |
| R3, INT4, zeros skipped | 4,880 | 16,793 |
| R3, A5 2.7, steered | 3,464 | 12,362 |

The last three rows run on the same hardware. They say nothing about accuracy.

**Status:** simulated only. R3 has not been through Vivado or on the board. R2 numbers marked [meas] are from the board capture of 31 Dec; R3 numbers are [sim] with a DDR latency fitted to that capture; host times of the new path are [est].

## Result

Geometric means of the nine board cases (Qwen3-0.6B layer 27 `down`, 3,072 x 1,024, one token), in µs. ARM kernel [meas]: 867 (1 thread), 339 (4 threads).

| | 50 MHz | 100 MHz | 150 MHz | 200 MHz |
|---|---|---|---|---|
| R2 core [meas] | 908 | 472 | | |
| **R3 core [sim]** | **78.5** | **39.5** | **26.5** | **19.9** |
| R2 with host, as measured [meas] | 1,122 | 687 | | |
| R3, today's host script [est] | 293 | 254 | 240 | 234 |
| **R3, C host path at about 20 µs [est]** | **99** | **60** | **47** | **40** |
| the last row against 4 ARM threads | 3.4x | 5.7x | 7.3x | 8.4x |

47,201 → 3,946 cycles at 100 MHz, 12.0x (8.7x to 13.9x per case). At 250 MHz four ports ask for 16 GB/s, more than the DDR is likely to give (19.2 GB/s peak, 70 % assumed), so 250 MHz gains little over 200 MHz: 18.2 µs.

## Where R2's cycles go

R2 replayed in Verilator with a read latency of 23 cycles at 50 MHz and 30 at 100 MHz matches all 18 measured medians within 0.8 % (`sim/predict.py`). Both clocks fit 16 PL cycles + 140 ns. Arithmetic average of the nine cases at 100 MHz:

| R2 phase | Cycles | R3 |
|---|---|---|
| Turning codes into sums, 8 weights per cycle per port | 17,415 | 64 weights per cycle: a 16-byte beat is used the cycle it arrives |
| Waiting for a plane, one read in flight, no overlap | 8,553 | 8 reads in flight per port, summing while the next planes arrive |
| Reading x and choosing planes, 1 column per cycle, twice | 7,032 | 16 per cycle, bin histogram, cut found in 16 steps: about 480 |
| Adding group sums into y, 1 row per cycle | 6,144 | 8 rows per cycle, two banks, so the next group fills meanwhile |
| Idle, other ports still busy | 2,658 | a free port takes the next group (`dyn = 1`) |
| Writing y, one burst at a time | 2,473 | packed while the last groups drain, 8 bursts in flight: about 340 |
| Skipping unused columns, clearing sums, scales, other | 3,800 | 16 columns looked at per cycle, no clearing pass |

R2's Vivado critical paths are gone by construction: the `q*d/20` divider is a table, the escape / pool decoder and its directory are removed (formats 1 and 3 return error 2; they saved 1.4 to 6.9 % bytes and cost 7.5 to 150 % time).

## Host overhead: 213 µs at any clock

| Step in `bs37_fast.py` [meas] | µs | Fix |
|---|---|---|
| Flush + invalidate | 109 | Not needed. `pynq.allocate` defaults to `cacheable=0`, and the zocl driver maps such a buffer write-combined (`dma_mmap_wc`): the ARM never caches it. A barrier is enough. The cost is per call (about 52 µs), not per byte: in `bs37_host` small ranges were not faster, so compact ranges do not help |
| Descriptor through Python, 8 readbacks | 44 | C: only the job number and CRC change |
| Reading y | 35 | Uncached reads, 16 bytes at a time. Put y in a small cacheable buffer |
| Polling | 19 | C polling |
| Preparing x | 5 | |

`host/bs_r3.c` does all of this and also packs x and unpacks y, so its time covers int16 in to int64 out like the ARM kernel. **It works with today's R2 bitstream too.**

## What to run

1. Today, no Vivado. In the `BS37_K1_183348` folder, with `host/` from here copied to `r3_host/` and R3P's `tests/sources` copied to `sources/`: `python3 r3_host/r3_bench.py --selftest --shapes sources`, then `sudo -E python3 r3_host/r3_bench.py --bit BS37_100/bs37_k1_100.bit --shapes sources`. Expect about 577 µs for `nosync` and about 490 for `c`.
2. Vivado, quick check: `vivado -mode batch -source vivado/ooc_r3.tcl -tclargs 1 250` prints the clock the core alone can reach.
3. Vivado bitstream: `vivado -mode batch -source vivado/build_r3.tcl -tclargs bit 1 100`, then 150 and 200. `route` instead of `bit` gives timing and size only.
4. Board: `sudo -E python3 r3_host/r3_bench.py --bit bs37_r3_k1_100.bit --r3 --shapes sources`. It also prints what steering saves on the board, next to 1 and 4 ARM threads.

If the cycles come out near 5,300 or 10,000 instead of 3,950, the interconnect allows only 2 or 1 reads in flight: check NUM_READ_OUTSTANDING on the SmartConnects.

## New registers

| Offset | | |
|---|---|---|
| 74 | R | 0x5233 (R3), reads in flight, revision |
| 78, 7C, 80 | R | Cycle when the depths were all chosen, when the first plane arrived, when y started to leave |
| 84 | R | Port-cycles spent waiting for DDR |
| 88 | R | Port-cycles in which data had to wait for the engine |
| 8C | R | Port-cycles with nothing requested |
| 90 | RW | Bit 0: 1 = dynamic group map, 0 = R2's fixed map (reset value; keeps R2's per-port byte counts). Bits 2:1: 0 steered, 1 all planes of the used columns, 2 everything; y is the same in all three |

Reading 74 to 90 on an R2 bitstream returns a bus error, hence the `--r3` switch.

## Several tokens per read

K = 2 and 4 are build options (`-tclargs bit 4 100`), as in R2. Four tokens in one job at 2.7 bits: 7,871 cycles against 13,434 for four single jobs, 1.71x; D4 1.65x [sim].

## Size

Yosys 0.72 (`Vivado` for R2 is 37.7k LUT, Yosys says 77k, so these are upper values): R3 K = 1 32k LUT, 66 BRAM18, 34 DSP; K = 2 54k; K = 4 96k. R3P K = 1: 24k LUT, 146 DSP. The K26 has 117k LUT.

## Checks

`sim/` needs the R2 archive (vectors and reference packer), which contains weights and stays outside git.

- 98 cases at K = 1, 2, 3, 4: stored vectors, real QKV and O matrices, all three matrix shapes, budgets that end at score 0 to 10, ties, the largest sums, empty inputs. Each in both group maps, eight memory settings and two read controls (latency 0 to 80, random stalls up to 60 %, slow DDR, slow write address, unaligned buffers): 1,960 runs, all bit-exact in depths, bytes read and y (`regression.txt`).
- 17 injected errors each return the right code, and image reuse works (`fault_codes.txt`), and 19 deliberate RTL bugs, all found (`faults.sh`, `faults.txt`).
- The C host code run against the simulated core; the Python script against a fake engine.
- Not checked: Vivado timing and area, SmartConnect behaviour, cache maintenance on the real A53.

```
python3 sim/cases.py <BitSieve_KV260_R2> <cases>
sim/build.sh r3 1 <obj_r3k1>;  LAT=30 BLAT=30 <obj_r3k1>/bench <cases> plain27_x2_map
PROBE=1 sim/build.sh r3 1 <obj>;  TRACE=r3.tr <obj>/bench ...        # cycle trace for docs/charts.py (saved ones in docs/traces/)
python3 sim/compare.py <cases> <obj_r2> <obj_r3p> <obj_r3k1>            # three designs and the read controls
python3 sim/ablation.py <cases> <obj_r3k1> <work>                    # one design choice removed at a time
sim/all.sh <cases> <obj_r3>;  sim/faults.sh <cases> <work>;  sim/driver_test.sh <obj_r3k1> 1 <cases> plain27_x2_map
```

`docs/diagrams.py` needs `tools/drawio` from the `my-fyp` repository.

**Note on the nine board cases:** their activations are mostly zero, so the 2.7 / 3.3 bit budget never binds. In QKV and O it does (2.70 and 3.30 bits per weight read).

## Next gains, not built

- x over four ports and y over two or three: about 330 of 3,946 cycles.
- Start the next job's x while y leaves, for matrices that share x (q / k / v, gate / up).
- y as fp16 with the scale applied in the engine (Run 46): 2.3x fewer bytes back and no 37-bit unpacking on the ARM.
