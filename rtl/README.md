# RTL

SystemVerilog 2012, active-low asynchronous reset, valid / ready between blocks. The specification is [A3](../docs/A3_BitSieve_Architecture_Spec.md). Every block has bit-exact tests against the golden model and `FAULT` parameters for planted faults (0 in a real build).

## Three tops

| Top | Use |
|---|---|
| `bs_core.sv` | the engine: descriptor in, results out, four AXI read channels |
| `bs_soc.sv` | RISC-V system: PicoRV32, firmware RAM, scratchpad, mailbox, `bs_core` |
| `board/bs_kv260.v` | KV260 bring-up: `bs_core` behind AXI-Lite, driven by the ARM cores |

The two systems use the same engine, descriptors and scratchpad map. The board layer comes first because it needs no firmware; `bs_soc` still lacks the bus guards and the DDR base address and should reuse `board/bs_guard.sv` for them.

## Blocks of `bs_core`

| File | Does | Spec |
|---|---|---|
| `bs_ctrl.sv` | descriptor fetch and check, job FSM, counters | §6.7, §7 |
| `bs_frontend.sv` | activation histogram, budget scan, tier per column | §6.1 |
| `bs_planner.sv` | tiers to burst list | §6.2 |
| `bs_replay.sv` with `bs_dispatch`, `bs_agu`, `bs_router`, `bs_stream_merge` | replays the list per tile on 4 ports, labels the returned beats; tile height h = 1024 >> hs (Run 41, w6[27:26]) | §6.3, §6.4 |
| `bs_lanes.sv` (x4) | 64 multiplier-free lanes, accumulators, scale drain | §6.5, §6.6 |
| `bs_reduce.sv` | adds the 4 slices, 4 rows per cycle | §6.6 |
| `bs_engine.sv` | wires replay, lanes and reduce together | |
| `bs_gumbel.sv`, `bs_topk.sv`, `bs_refine.sv` | LM head: noise, top-K tracker, INT8 second pass | §6.6 |
| `bs_ywr.sv` | fp16 Y writer (Run 46, w0.y16_en): loads per-row S_i, applies the final scale, writes fp16 rows (A4 Y packet) | §6.6, §7.5 |

`bs_vu_norm.sv` is the first vector-unit block (RMSNorm on 16 fp32 lanes, §3.1, §7.5); it is not yet wired into a top.

`bs_pcpi.sv` decodes the custom instructions for `bs_soc`. `third_party/picorv32.v` is unchanged.

## Shared-fetch engine, `rtl/sf/` (29 Dec 2026)

The next engine: one weight read serves K tokens ([A5 draft](../docs/A5_Shared_Fetch_Draft.md)). `bsf_engine` takes the x of K tokens as a stream and returns K output vectors. It has no descriptor and no board layer yet.

| File | Does |
|---|---|
| `bsf_frontend.sv` | joint score of the K tokens (`x_sh`: shift per token, guesses count less, Run 50), histogram, one cut, planes per column (0 to 4); `st2 = 1`: better steps for 2 to 4 tokens (Run 53) |
| `bsf_planner.sv` | one run list per bit plane |
| `bsf_fixplan.sv` | input `dense`: read list for all columns at 4 bits, no column choice (Run 53) |
| `bsf_lanes.sv` (x4) | K x 64 lanes, sums, drain; `LDSP = 1` puts the adders into DSP48E2 pairs |
| `bsf_engine.sv` | wires them to `bs_replay #(.SF(1))` and K x `bs_reduce`; `TL > 0` adds a tile list to the dispatcher |
| `bsf_tilesel.sv` | word-cluster LM head: distance of every tile, marks for tiles that the text makes likely (Run 49), histogram, one cut, tile list |
| `bsf_head.sv` | runs the engine twice: probe matrix, then the listed tiles (Run 48) |

`SF = 1` in `bs_replay`, `bs_dispatch`, `bs_agu` and `bs_router` means one plane per run; the default 0 leaves them unchanged. Tests: `sim/2026-12-29_arch1_rtl/`, head `sim/2026-12-30_run48_cluster_head/`.

## Board layer, `rtl/board/`

| File | Does |
|---|---|
| `bs_kv260.v` | plain Verilog top for Vivado IP Integrator, reset synchroniser |
| `bs_shell.sv` | registers (map in its header), job FSM, counter cross-check, fault handling |
| `bs_guard.sv` (x4) | per HP port: address window and DDR base, protocol checks, register slices, drain |
| `bs_dcheck.sv` | descriptor and DDR range check before a job starts |
| `bs_spad.sv` | 64 KB scratchpad, 4 banks |

What a fault does: a bad descriptor never starts. A bus error, timeout or abort ends the job with a code; outstanding reads are drained, the engine is reset, and the next job runs. A protocol violation or data that never arrives stops the shell until the PL is reset.

## Size and depth [est, Yosys 0.33, not Vivado]

| Block | LUT | FF | Memories | LUT levels |
|---|---|---|---|---|
| `bs_lanes` (each of 4) | 6 876 | 2 014 | 237 RAM32M16, 12 BRAM18 | 14 |
| `bs_refine` | 8 957 | 5 411 | 92 RAM32M16 | 20 |
| `bs_vu_norm` (VU, 70 DSP48E2) | 17 199 | 12 566 | 48 RAM32M16 | 12 |
| `bs_replay` with sub-blocks | 2 910 | 2 332 | 173 RAM32M16, 9 BRAM18 | 12 |
| `bs_topk` | 2 628 | 1 160 | 2 BRAM36 | 13 |
| `bs_ywr` (19 DSP48E2) | 4 168 | 2 078 | 8 BRAM36, 6 RAM32M16 | 21 (multipliers counted as LUTs) |
| `bs_frontend` | 2 623 | 1 182 | 4 RAM32M16 | 9 |
| `bs_planner` | 1 795 | 904 | | 17 |
| `bs_ctrl` | 1 250 | 907 | | 20 |
| `bs_reduce` | 591 | 402 | 14 RAM32M16 | 14 |
| `sf/bsf_lanes` K = 1 / 2 / 4 (each of 4) | 2 924 / 5 514 / 10 695 (3 570 / 6 807 / 13 278 without the hand-mapped adder) | 3 525 / 6 875 / 13 575 | 150 / 260 / 480 RAM32M16, 12 / 20 / 40 BRAM18 | |
| `sf/bsf_frontend` K = 4 | 1 500 | 873 | 2 BRAM18 | 8 |
| `sf/bsf_fixplan` | 50 | 20 | | 3 |
| `sf/bsf_planner` | 1 361 | 1 416 | | 15 |
| `sf/bsf_tilesel` K = 4 (16 DSP48E2) | 4 462 | 3 105 | 17 BRAM18, 64 LUTRAM cells | |
| `bs_gumbel` (Run 28 value) | about 5 800 | | 4 BRAM36 | |
| Board layer without `bs_core` | 2 942 | 2 978 | 49 RAM32M16, 16 BRAM36 | 13 |

The level count treats adders as LUT logic, so it is pessimistic where Vivado uses carry chains. `bs_refine`, `bs_ctrl` and `bs_planner` are the ones to look at first in Vivado.

## Checks

- `bash scripts/lint.sh`: no Verilator warnings on `bs_kv260` and `bs_soc`.
- `bash sim/2026-12-24_board_shell/run.sh quick`: engine + board layer, fast.
- `bash sim/2026-12-29_arch1_rtl/sv/run.sh`: shared-fetch engine, Verilator, planted faults.
- `PART=1..5 bash scripts/ci_sv.sh`: unit and system tests in Icarus, planted faults included.

Rules that keep it that way: write memories in an `always_ff` block without reset, or they become flip-flops; keep the lint at zero; add a planted fault with every new check. The build log of Runs 19 to 36 is in [`docs/history/`](../docs/history/rtl_README_runs19-36.md).
