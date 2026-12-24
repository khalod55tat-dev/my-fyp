# This repo and the ChatGPT repo, compared (24 Dec 2026)

- **A** = this repo, `my-fyp`, at 4e268a4 (before today's changes).
- **B** = [`BitSieve-FPGA-LLM-Decoding`](https://github.com/khalod55tat-dev/BitSieve-FPGA-LLM-Decoding) at bf31e9b. It was only read; nothing in it was changed.

Everything below was checked in the code or by running it. Both projects are simulation only: neither has a Vivado, board or power result.

## Short answer

**B is the better-finished product; A covers more of the system.** B was ahead where it shows first: something you can put on a KV260, instructions that work, a README that says what is missing. A has the LM head, the RISC-V control, the accuracy studies and the speed model.

**This is not a fair test of the two AI models.** The engine inside B is A's own RTL: `projection/core/rtl` is A's Run-31 code (commit f8e2b3e) with three patches. B spent its time on the shell around it, A on new blocks. The difference is mostly what each was asked to do.

## Who is ahead

| Area | A | B |
|---|---|---|
| Matrix engine (normal descriptors) | same origin | same origin |
| LUT per lane block, same Yosys recipe [est] | 7 769 | 8 023 |
| LM head: top-K, Gumbel, refine | **yes, RTL + firmware** | no |
| RISC-V control (PicoRV32, PCPI) | **yes, runs real layers** | dropped |
| Accuracy on real Qwen3-0.6B, budgets, token-time model | **yes** | one small test (288 labels, `research/nmp/09`) |
| **Near-memory study: same engine at the host or at the memory** | **none** | **yes, 14 sessions, software only** |
| Vector unit, attention, KV cache in RTL | no | no |
| KV260 top with AXI-Lite, C driver, Vivado scripts | no | **yes** |
| Bus error handling | RRESP errors, no watchdog and no range check | **watchdog, DDR range, RID / RLAST checks, quarantine** |
| Fast simulation | Icarus, a real head takes 25 to 40 CPU-min | **Verilator, 76 jobs in under 3 min** |
| Reproduction | commands per study | **one command, pinned versions, checksums** |
| README | long, out of date | **short, states its limits** |
| CI | **4 parts with planted faults, all passing** | runs the old test set, not `projection/` |
| Repo hygiene | reports pile up in tables | two conflicting RTL trees, dated file names, patches and session logs |

I ran B's own regression in a copy: 76 of 76 jobs pass on both interfaces, plus its range and fault tests. Its claims hold in simulation.

## Limits of B worth knowing

- One matrix of at most 6 tiles per job, no tokens.
- After a timeout it stays in quarantine until something outside isolates and resets it, even if the late data arrives.
- Results are locked until the job succeeds, which is safe, but a rejected register access answers SLVERR. On the A53 that can kill the program or the kernel.
- Software must rewrite each descriptor for the buffer address (a helper does it).
- The descriptor check is one long combinational path.

## What this repo took over today

| Idea from B | What was done here |
|---|---|
| ARM-first board shell | `rtl/board/`, new code. It also runs the LM head and STREAM; recovers from a timeout without a reset if the data still arrives; adds the DDR base address in hardware; bad accesses are counted instead of answered with SLVERR; the descriptor check takes at most 24 short cycles |
| Host C API, board guide, Vivado and DC scripts | `sw/`, `fpga/`, `asic/`. The board program and the simulation use the same driver file |
| Verilator bench | `sim/2026-12-24_board_shell/`. The real LM head now takes about 6 s |
| Router memory without reset | 270 LUT / 790 FF to 45 / 182 per slice [est]. Extended to the dispatcher, front-end and refine unit: about 5 900 LUT and 6 200 FF less in total [est] |
| Width-clean RTL | 41 Verilator width warnings to 0, now checked in CI |
| Drain selector (tested in B, not adopted there) | `bs_lanes` 7 769 to 6 876 LUT per slice [est] |
| README that starts with the limits | rewritten |

All core changes give the same results and the same cycle counts as before.

## Not taken over

- **Shared adder of B:** A already has a pipelined one-adder lane (Run 33).
- **Read-enable and masking of the lane RAM:** saves energy only. Wait for a Vivado power number.
- **Skipping exact-zero activations:** it changes the fixed-budget rule and saves almost nothing at 3 b/w.
- **Dropping RISC-V:** the control path is part of the thesis contribution (C5).

## One result in B that matters for the thesis

`research/nmp` models where to put the engine. In that model, near-memory placement helps only when the link to the host is slower than about 7 GB/s; at 9.6 GB/s it is slightly slower. BitSieve on the KV260 sits beside the PS memory controller, so an examiner may ask what "near-memory" means here. Agree the wording with Dr Arnidza before the thesis chapter is written.

## Correction, 24 Dec 2026, evening

The first version of this page treated that study as a side note. It is more than that: near-memory processing is the goal of the project, and B is the only repo that tested it. The engine RTL is the same in both, so the difference is the research question, not the circuit. The order of work in `research/BACKLOG.md` now starts with near-memory placement.

## Suggestion

Keep developing in `my-fyp`. Keep B as a frozen reference and a second opinion. Two repos that both change the same engine will drift apart, and only one can go on the board.
