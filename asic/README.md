# ASIC scripts

`dc.tcl` synthesises one block with Design Compiler. It has not been run yet.

```
export BS_LIBS="/path/to/slow.db" BS_TOP=bs_router BS_PERIOD=4.0
dc_shell -f asic/dc.tcl            # reports in work/dc/<block>_<period>/
```

**Memories.** The RTL describes every RAM as an array, which Vivado maps to BRAM and LUT RAM. For silicon the big ones need SRAM macros from the library's memory compiler:

| Block | Memory |
|---|---|
| `bs_lanes` (x4) | x / tier RAM 4 x 1 024 x 10 b; partial-y RAM 8 x 256 x 36 b; accumulators 32 x 1 536 b; scales 4 x 32 x 128 b |
| `bs_replay` | plan RAM 4 128 x 32 b |
| `bs_topk` | tracker heap, 2 x 256 x 54 b |
| `bs_gumbel` | noise table, ROM 2 048 x 17 b |
| `bs_spad` | scratchpad 4 x 2 048 x 64 b, byte enables |

Until those exist, synthesise the blocks without a large RAM: `bs_router`, `bs_guard`, `bs_dcheck`, `bs_agu`, `bs_ctrl`.
