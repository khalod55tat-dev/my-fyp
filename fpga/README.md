# KV260: from RTL to the first board run

**Status, 24 Dec 2026.** The scripts are written and pass a dry run in plain Tcl (`tclsh fpga/test/mock.tcl`). They have not run in Vivado, and nothing has run on the board. Expect small fixes on the first try; please push the reports or paste the error.

| File | Use |
|---|---|
| `ooc.tcl` | synthesis + route of one block, no board files needed |
| `kv260_bd.tcl` | complete project: PS, SmartConnects, `bs_kv260`, addresses, bitstream |
| `../sw/bs_board.c` | Linux program: DDR speed probe, then golden cases compared word by word |

## Step 1. Timing of the blocks (do this first)

```
vivado -mode batch -source fpga/ooc.tcl -tclargs bs_lanes 4.0
vivado -mode batch -source fpga/ooc.tcl -tclargs bs_planner 4.0
vivado -mode batch -source fpga/ooc.tcl -tclargs bs_refine 4.0
vivado -mode batch -source fpga/ooc.tcl -tclargs bs_kv260 4.0 route TOPK=0 REFINE=0
vivado -mode batch -source fpga/ooc.tcl -tclargs bs_kv260 4.0
```

Each run adds one line to `work/vivado/ooc.csv` and writes its reports next to it. 4.0 ns is the 250 MHz target. If a block misses it, `paths.rpt` names the path; the whole design also works at a slower clock (`mhz=200` in step 2), with less bandwidth.

What to look at: WNS, `util_hier.rpt` (four `bs_lanes` are most of the design), `logic_levels.rpt`, `ram.rpt` (x / tier RAM and scratchpad in BRAM, FIFOs in LUT RAM).

## Step 2. Block design and bitstream

Install the Kria KV260 board files (Vivado Store > Boards); they hold the DDR4 settings.

```
vivado -mode batch -source fpga/kv260_bd.tcl                    # project + validated block design
vivado -mode batch -source fpga/kv260_bd.tcl -tclargs build     # also bitsieve.bit, .xsa, .bif
```

Start small with `-tclargs build mhz=200 topk=0 refine=0` (normal matrices only). Registers are at `0xA000_0000`, 128 KB.

## Step 3. Load it under Linux

1. `bootgen -w -arch zynqmp -process_bitstream bin -image bitsieve.bif` in the project folder gives `bitsieve.bit.bin`.
2. Make the device-tree overlay from `bitsieve.xsa` (`createdts` in XSCT, then `dtc -@ -O dtb`). It must keep the `afi0` and `clocking0` nodes: they set the HP ports to 128 b and the PL clock. Without them reads can hang or the clock is wrong.
3. Copy `bitsieve.bit.bin`, `bitsieve.dtbo` and `shell.json` (`{"shell_type": "XRT_FLAT", "num_slots": "1"}`) to `/lib/firmware/xilinx/bitsieve/`, then `sudo xmutil unloadapp; sudo xmutil loadapp bitsieve`.
4. Load the [u-dma-buf](https://github.com/ikwzm/udmabuf) driver for a contiguous buffer: `sudo insmod u-dma-buf.ko udmabuf0=0x1000000`.

AMD's description of the same flow: [target files](https://xilinx.github.io/kria-apps-docs/creating_applications/2022.1/build/html/docs/target.html), [overlay](https://xilinx.github.io/kria-apps-docs/creating_applications/2022.1/build/html/docs/dtsi_dtbo_generation.html).

## Step 4. First run

```
gcc -O2 -std=gnu99 -o bs_board sw/bs_board.c
sudo ./bs_board -m 250 sim/2026-12-06_run8_golden_vectors/vectors/syn_m1_d256
sudo ./bs_board sim/2026-12-06_run8_golden_vectors/vectors/real_L0_qkv_N30 sim/2026-12-22_run32_refine_core/vectors/syn_rf_g16
```

Order of trust: the ID register answers; the DDR probe checksum is right (this also gives the **measured DDR bandwidth**, the number every speed estimate depends on); a small case; a real Qwen3 matrix; the LM head.

If a job fails the program prints the fault code. Codes 5 and 7 mean a bus port can no longer be trusted: reload the bitstream. A register read that hangs the board means the PL clock or reset is missing (step 3.2).

## What this first design does not do

The ARM cores start each job and copy x and the results over AXI-Lite, one 32-b word at a time. That is slow (a rough guess of 0.1 to 0.2 us per word: about 50 us for x, 300 us for 1 024 result rows) and only meant for checking results and measuring DDR bandwidth. The token rate needs the RISC-V system (`bs_soc`) and the vector unit in the PL. The cycle counts in the report exclude the copying.
