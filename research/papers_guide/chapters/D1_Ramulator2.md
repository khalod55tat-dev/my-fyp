# Ramulator 2.0: A Modern, Modular, and Extensible DRAM Simulator (with Ramulator 2.1: A Composable Memory System Simulator for Modern DRAM Systems)

**Authors / venue / year:** Ramulator 2.0: Haocong Luo, Yahya Can Tuğrul, F. Nisa Bostancı, Ataberk Olgun, A. Giray Yağlıkçı, Onur Mutlu (SAFARI Research Group, ETH Zürich), arXiv 2308.11030, 2023. The version I read does not name a venue. Ramulator 2.1: Haocong Luo, F. Nisa Bostancı, Ataberk Olgun, Maria Makeenkova, Ziad Malik, Ipek Akdeniz, Onur Mutlu (SAFARI, ETH Zürich), arXiv 2606.13844, 2026. Its errata mention an "ICS 26 workshop version". · **Link:** https://arxiv.org/html/2308.11030v1 and https://arxiv.org/pdf/2606.13844 · **Read from:** full text, both papers. Both are short papers, so they say little about controller internals. The notes below flag where I fill in general background that the papers do not state.

## The problem

A **DRAM simulator** is a program that models, cycle by cycle, what a memory controller and its DRAM chips do with a stream of memory requests. It tells you each request's latency and the bandwidth the system achieves. Architects use one when they want to try a new idea, such as a new scheduler, a new DRAM standard or a RowHammer defence, before anyone builds hardware.

The Ramulator 2.0 paper argues that older simulators make "intrusive" changes hard, meaning changes to the controller or the DRAM device itself:
- **USIMM** does not separate the DRAM specification from the controller.
- **Ramulator 1.0** couples the two through C++ templates.
- **DRAMsim2 and DRAMsim3** put every standard into one C++ class.

Ramulator 1.0 also needs long C++ code to describe timing rules. The paper reports that a single DDR4 constraint (tCCD_L) takes "eight full lines of C++ code". New standards (DDR5, LPDDR5, HBM3, GDDR6, and later HBM4, LPDDR6, GDDR7) arrive quickly, so the authors want a simulator where adding a standard or a controller feature is small, local work. Ramulator 2.1 pushes this further. It makes the controller *composable* and lets you write DRAM standards in Python.

## Background you need

**DRAM organisation, from largest to smallest.** Ramulator 2.0 uses this hierarchy: **channel → rank → bank group → bank → row → column**.
- A **channel** is one independent command bus plus data bus to the controller. Your KV260 has one 64-bit (x64) DDR4 channel. Peak bandwidth = transfer rate × bus width = 2400 MT/s × 8 bytes = 19.2 GB/s.
- A **rank** is a set of chips that answer together and fill the full bus width.
- A **bank** is an independent array inside each chip. DDR4 groups banks into **bank groups**: commands to *different* groups can follow each other faster than commands within the same group. That is why DDR4 has two column-to-column delays, tCCD_S (short) and tCCD_L (long).
- A **row** (also called a *page*, typically 1–2 KB per chip) is what one activation reads into the bank's **row buffer**, which is a row of **sense amplifiers**.
- A **column** address selects data inside the open row. One read command returns a **burst**: in DDR4 that is BL8, 8 transfers × 8 bytes = 64 bytes on an x64 bus.

**Commands.**
- **ACT** (activate) opens a row.
- **RD/WR** read or write columns of the open row.
- **PRE** (precharge) closes the row. **PREab** closes all banks.
- **REF** refreshes. DRAM cells leak, so every row must be recharged periodically, and the banks are unavailable during refresh.

**Row hit, miss and conflict.**
- **Row hit:** the needed row is already open. Only RD is needed, so it is the cheapest case.
- **Row miss (closed bank):** the controller must ACT, then RD.
- **Row conflict:** a *different* row is open. The controller must PRE, then ACT, then RD, so it is the most expensive case.

**Timing parameters** are minimum gaps between commands:
- **tRCD:** ACT to RD/WR.
- **CL:** RD to first data.
- **tRP:** PRE to the next ACT.
- **tRAS:** ACT to PRE.
- **tFAW:** at most four ACTs in this window.
- **tRFC:** how long a refresh blocks the banks.
- **tREFI:** how often refresh happens.

The paper's own example is "nRCD" between ACT and RD/WR at bank level. In these papers the "n" prefix means the value is counted in clock cycles.

**Scheduling.** The controller holds requests in queues and picks one each cycle. The classic policy is **FR-FCFS** (First-Ready, First-Come-First-Served): serve requests that are *ready* first (usually row hits), and break ties by age. The Ramulator 2.0 paper does not name its scheduler, but the companion paper D2 says its Ramulator 2.0 setup used FR-FCFS.

**Address mapping** decides which address bits pick channel, bank, row and column. A good mapping spreads a stream over banks and keeps consecutive bytes in one open row.

## Key idea in one paragraph

Ramulator 2.0 splits the simulator into small **components**. Each component has an abstract **interface**, such as "a scheduler" or "an address mapper", and one or more **implementations**. Implementations register themselves by name, so a human-readable configuration file can choose and wire them without any boilerplate code. A DRAM standard is described as *data*: its hierarchy, its commands, which level each command acts on, and timing rules written as "from command X to command Y at level Z, wait N cycles". Small reusable **lambda functions** describe what each command does to the state and what it needs first. Ramulator 2.1 keeps this design and adds three things:
- a common controller base class whose scheduling workflow features can modify by passing in **filtering predicates**;
- a way to write standards in **Python**, which is translated to C++;
- unit tests and a command-trace visualiser.

## How it works — architecture and microarchitecture

### 1. The request path in Ramulator 2.0 (as the paper describes it)
1. **Frontend.** Requests are either parsed from a trace file or generated by another simulator such as gem5. Each request is a read or write to an address, plus a callback.
2. **Address mapper.** It translates the flat address into a vector of indices: channel, rank, bank group, bank, row, column.
3. **Request buffers in the controller.** The request enters the controller's queues. The paper says requests are "enqueued in the request buffers of the DRAM controller".
4. **Refresh manager.** Each controller tick, the refresh manager runs. It can "enqueue high-priority maintenance requests (e.g., refreshes)" back into the controller.
5. **Request scheduler.** The controller asks the scheduler for the best request. The scheduler "consults the DRAM device model to decode the best DRAM command to issue". For a read to a closed bank, the command actually issuable *now* is ACT, not RD. This translation, from what the request wants to what must happen first, is the "prerequisite" logic.
6. **Issue.** The controller issues the command. The device model updates its state (for example, the bank is now open on row R) and its timing tables (for example, no RD to this bank for nRCD cycles).
7. **Completion.** When the final command (RD or WR) is issued and its latency has elapsed, the request's **callback** tells the frontend the data is back.
8. **Plugins.** Controller plugins see every issued command through one hook, `update(DRAM_CMD, ADDR)`. They can inject urgent requests through `priority_enqueue()`. The paper uses this hook for trace recorders and RowHammer mitigations.

### 2. How a DRAM standard is described
- **Hierarchy and commands** are lists of string names, such as `channel, rank, bankgroup, bank, row, column` and `ACT, PRE, PREab, RD, WR, REF`. The names are turned into integers at compile time, so they cost nothing at run time.
- **Command-to-level mapping** says each command's scope. ACT acts on a bank, PREab on a rank, and so on.
- **Timing constraints** are written as permutations of "preceding command → following command, at level, latency = V(name)". Example: ACT → RD/WR at bank level with latency nRCD. The paper reports that the key DDR4 timings take 32 lines in Ramulator 2.0 versus 82 in Ramulator 1.0, which it calls a 61% reduction.
- **Lambda library.** Prerequisites and side effects are small templated functions shared across standards. The paper's example is `RequireAllBanksClosed`, which returns PREab if any bank is open. It is reused by DDR5, LPDDR5, GDDR6 and HBM3 with one line per standard.
- **Standards supported (2.0):** DDR3, DDR4, DDR5, LPDDR5, GDDR6, HBM, HBM2, HBM3.

### 3. Validation in 2.0
The authors check Ramulator 2.0's DRAM command trace against **Micron's DDR4 Verilog model**. Micron is a DRAM maker, and this model flags any timing violation. They use eight streaming and eight random synthetic traces at several intensities. The paper reports "no timing or state transition violations". This shows the simulator obeys DDR4 *rules*. It does **not** show that its latency or bandwidth matches a real computer. That second question is the subject of D2.

### 4. What Ramulator 2.1 adds
1. **A composable controller.** A common abstract controller base class holds "a high-level memory request scheduling workflow". Subclasses add features by passing **filtering predicates**, which are small lambdas that remove candidate commands. Examples:
   - **Parallel row/column command issue** for HBM3/4 and GDDR7: the base workflow runs twice per cycle, once allowed to pick only row commands and once only column commands.
   - **Split ACT-1/ACT-2** for LPDDR5/6: only requests that already issued ACT-1 may issue ACT-2, within a deadline t_AAD.
   - **Data-clock synchronisation** (WCK for LPDDR5/6, RCK for GDDR7): the model injects sync commands as prerequisites.
   - **BlockHammer and PRAC** controllers, which are RowHammer protections that defer unsafe ACTs.
2. **Python standards and configuration.** Standards are written as Python dictionaries and lists, and Python proxy classes are generated for every C++ component. A tool can export YAML so that other simulators can use the same model. Listing 1 adds a new Victim Row Refresh (VRR) command to DDR5 in 18 lines of Python.
3. **Testing.**
   - *Unit tests* (pytest): each test builds a device, issues commands and probes internal state at given cycles (prerequisite, timing_OK, ready, row_hit, row_open). For example, a DDR4 RD stays blocked until ACT and nRCD are satisfied.
   - *System tests:* **latency–throughput curves**. A traffic generator issues streaming requests at a chosen interval to set the load. It also sends random "probe" reads one at a time, and "a probe request is issued only after the previous probe request completes". The probe latency is plotted against the achieved bandwidth.
4. **A visualiser.** A web tool shows bus utilisation and the command timeline, either from a trace file or from a live run.

## Worked example

*Illustrative. These are my numbers, using typical DDR4-2400 speed-bin values, not values from the paper.* Take DDR4-2400 x64. The clock is 1200 MHz, so 1 cycle = 0.833 ns. Assume CL = tRCD = tRP = 16 cycles, about 13.3 ns each.

- **One 256-byte AXI read** is 4 DRAM bursts of 64 B (BL8). Each burst occupies the data bus for 4 clock cycles (8 transfers, double data rate). So the data time is 16 cycles = 13.3 ns, and 256 B / 13.3 ns = 19.2 GB/s. That is the peak.
- **Row hit stream.** Sixteen 256-B reads to the same open row: after the first data arrives, the controller can issue RDs back to back. The bus is nearly always busy, so throughput is close to 19.2 GB/s. In a real system refresh steals some of that (D2 shows this for DDR5).
- **Row conflict on every request** (bad address mapping, one bank). Each 256-B read needs PRE + ACT + RD. That is about tRP + tRCD + CL = 48 cycles = 40 ns before data, plus 13.3 ns of data. If nothing overlaps, throughput is about 256 B / 53.3 ns ≈ 4.8 GB/s, a quarter of peak.
- **Conflicts spread over 16 banks.** The controller can overlap ACTs in other banks while one bank transfers data, limited by tRRD and tFAW. Throughput climbs back toward peak. This is why the address mapping and the scheduler (FR-FCFS reordering) matter so much, and why Ramulator models them.

## Results the paper reports

- **Speed (Ramulator 2.0, Table I).** Five million requests per trace, read:write = 4:1, ten runs. The paper reports average throughput of:

  | Simulator | Random traces (requests/s) | Streaming traces (requests/s) |
  |---|---|---|
  | Ramulator 2.0 | 98.8K | 190.8K |
  | Ramulator 1.0 | 84.7K | 156.7K |
  | DRAMsim3 | 96.7K | 132.3K |
  | DRAMsim2 | 96.3K | 92.8K |
  | USIMM | 12.3K | 159.7K |

  The paper summarises Ramulator 2.0 as "comparably fast (and even faster)" than the others.
- **Correctness:** "no timing or state transition violations" against Micron's DDR4 Verilog model.
- **Code size (2.0):** DDR4 key timings take 32 lines versus 82 in 1.0, a 61% reduction.
- **RowHammer case study (2.0).**
  - Setup: six mitigations (PARA, an idealised TWiCe, Graphene, Hydra, Randomized Row-Swap, and an ideal refresh-based scheme) are written as plugins on the same unmodified controller. The RowHammer threshold is swept from 5000 down to 10 over 25 four-core SPEC mixes.
  - Findings: all mechanisms except the ideal one show significant overhead as the threshold falls. Below a threshold of 50, Randomized Row-Swap cannot make progress. The paper concludes existing mitigations do not scale below a threshold of 50. The per-mechanism numbers are only in a figure, so I did not copy them.
- **Code size (2.1, Table 1).** Lines to describe a standard, 2.0 C++ versus 2.1 Python:
  - DDR4: 354 → 161 (54.5% fewer).
  - DDR5: 402 → 132 (67.2% fewer).
  - DDR5-VRR: 445 → 18 (96.0% fewer).
  - Total: 3,199 → 1,079 (66.3% fewer).
- **2.1 validation.** The paper reports that for all standards the simulated system reaches theoretical peak throughput and shows the expected "knee" shape in the latency–throughput curve. This is a qualitative check. No comparison against real hardware is given in 2.1.

## Limitations and open questions

- **Rule-correct is not the same as system-accurate.** Checking against Micron's model proves that legal command sequences are produced. It does not prove that the latency a CPU or FPGA sees matches reality, because real systems add interconnect, PHY and controller queueing that Ramulator does not model.
- **The papers say little about scheduler and row-policy details.** Which FR-FCFS variant, write-drain rules and open- or closed-page policy you get depends on the configuration you choose. You must state your own configuration in your thesis.
- **2.1's validation is qualitative.** The curve has the right shape and reaches peak, but there are no error percentages against hardware.
- **Not a model of a Xilinx controller.** Ramulator models a generic JEDEC-compliant controller. The Zynq UltraScale+ DDRC (a Synopsys uMCTL2, see D4) has its own port arbiter, queue (CAM) sizes, traffic classes and a reorder limit that Ramulator does not include.
- **Speed figures** are for synthetic traces on the authors' machine.

## What it means for BitSieve

- **Supports:** Ramulator gives you JEDEC-legal DDR4 timing (tRCD, tRP, tCCD_S/L, tFAW, refresh), so the DRAM *device* side of your bandwidth numbers rests on a tool that was checked against Micron's model. Cite that check (2.0) and the peak-throughput and knee curves (2.1) when you defend your methodology.
- **Gap to explain in your thesis:** Ramulator stops at the controller's front door. Your 16 GB/s claim also depends on:
  - the 4 HP ports and their FIFOs (AFI);
  - the DDRC port arbiter, where HP1 and HP2 share one DDRC port (D4);
  - the PS interconnect latency, which is the reason you have a separate HP-port latency cycle model (D5).

  Say clearly that Ramulator covers the DRAM device and a generic controller, and that your cycle model covers the HP path.
- **Configure to match the KV260.** Use one DDR4-2400 x64 channel, with ranks, bank groups and banks set to the K26 SOM's memory parts. Choose an address mapping that keeps your 256-B weight reads in open rows. Report the read ratio (BitSieve is almost pure read), the scheduler, and the refresh mode. With pure sequential reads you should expect simulated bandwidth near peak, minus refresh.
- **Sanity-check your 16/19.2 ≈ 83% efficiency figure (my arithmetic, not from the paper).** Use a 2.1-style latency–throughput sweep: run your 256-B read stream at rising intensity and check where the knee sits. If your design point sits past the knee, latency rises sharply, and your 16 outstanding reads per port may not hide it.
- **The plugin hook** (`update(cmd, addr)`) is a clean way to count row hits, misses and conflicts for BitSieve's access pattern without changing the controller.

## Diagram

```mermaid
flowchart LR
  subgraph FE["Frontend"]
    T["Trace file or gem5<br/>read or write plus address"]
  end
  subgraph CTRL["Memory controller"]
    AM["Address mapper<br/>channel rank bankgroup bank row column"]
    Q["Request buffers<br/>read write priority"]
    RM["Refresh manager<br/>enqueues REF"]
    SCH["Scheduler<br/>picks best request"]
    PL["Plugins<br/>update cmd addr"]
  end
  subgraph DEV["DRAM device model"]
    SPEC["Spec: levels commands timings<br/>lambdas for prerequisites"]
    ST["Bank state and timing tables"]
  end
  T -->|"request"| AM
  AM --> Q
  RM -->|"priority request"| Q
  Q --> SCH
  SCH -->|"ask prerequisite: ACT, PRE or RD"| SPEC
  SPEC --> ST
  SCH -->|"issue command"| ST
  SCH --> PL
  ST -->|"callback when data done"| T
```
