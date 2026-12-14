# A Benchmarking Platform for DDR4 Memory Performance in Data-Center-Class FPGAs

**Authors / venue / year:** Andrea Galimberti, Gabriele Montanaro, Andrea Motta, Davide Zoni (Politecnico di Milano, DEIB) and Federico Proverbio (E4 Computer Engineering). arXiv 2501.15582, 2025 (v2). The text I read does not name a venue. · **Link:** https://arxiv.org/html/2501.15582v2 · **Read from:** full text

## The problem

FPGAs (Field-Programmable Gate Arrays) in data centres accelerate memory-hungry work. Their real speed often depends on how fast the FPGA logic can reach external DDR4 memory, not on the logic itself. The numbers on the datasheet, for example "2400 MT/s", only give a theoretical peak. The bandwidth you actually get depends on:
- the access pattern (sequential or random);
- the burst length;
- the read/write mix;
- how the memory controller behaves.

The authors want a measurement platform that is easy to configure and that runs on the FPGA itself. They criticise earlier tools:
- **Shuhai** uses zero-valued data, supports only read-only or write-only sequential access, and needs a PCIe host plus an operating-system driver.
- **DRAM Bender** targets low-level chip testing and security (RowHammer), not system-level performance.

## Background you need

- **The DDR4 interface on an FPGA is soft IP.** On a Kintex UltraScale part, the memory controller and PHY (physical layer: the I/O circuits and timing training) are built from FPGA resources using AMD's UltraScale Memory IP (the paper cites the guide PG150). This is different from your KV260, where the DDR4 controller is a *hard* block in the PS (Processing System). The **PHY runs at 4× the AXI clock**. For DDR4-2400, the paper lists a PHY clock of 1200 MHz and an AXI clock of 300 MHz.
- **AXI4.** AXI is ARM's on-chip bus protocol. It has five channels: read address (AR), read data (R), write address (AW), write data (W) and write response (B).
- **AXI bursts.** One address handshake moves a *burst* of up to 256 beats. A **beat** is one data-bus-width transfer. Burst types are **FIXED** (same address every beat), **INCR** (incrementing addresses) and **WRAP** (wraps at a boundary). Longer bursts spread the address overhead and the DRAM activate overhead over more bytes.
- **Outstanding transactions.** A master can issue a new address before the previous burst's data returns. More requests in flight hide DRAM latency.
- **Sequential vs random.** Sequential addresses keep hitting the open DRAM row, which gives row hits. Random addresses keep needing PRECHARGE + ACTIVATE, which gives row conflicts. The paper puts it as "the effect of memory precharging".
- **Throughput** is useful bytes per second.

## Key idea in one paragraph

Put one small, configurable **AXI traffic generator** in front of each DDR4 channel's memory controller. Control everything from a PC over a simple UART link. Let the generator vary:
- the read/write mix;
- sequential or random addresses;
- the burst length (1 to 128 beats) and burst type;
- how aggressively it issues requests.

The generator writes non-zero data, can check what it reads back, and counts clock cycles per batch of transactions, which gives throughput. Because everything is on-chip and tiny, you can sweep many settings quickly. The cost is only a few hundred LUTs (look-up tables, the FPGA's basic logic cells) and flip-flops (FFs) per channel on top of the memory IP.

## How it works — architecture and microarchitecture

### 1. Hardware
- A Siemens **proFPGA quad motherboard** with an **XCKU115** module (AMD Kintex UltraScale 115, part xcku115-flvb2014-2e).
- Three proFPGA **DDR4 daughter boards**, giving up to three independent channels. Each board provides "2.5GB of DDR4-2400 memory". The parts are Micron EDY4016AABG chips, 0.5 GB each. The paper's reference list describes them as x16 DDR4. The paper never states the channel's data-bus width.

### 2. Per-channel datapath (their Fig. 1)
1. **Host controller.** It receives commands from a host PC over **UART**, configures each traffic generator, starts runs and sends back statistics. Size: 70 LUT, 116 FF.
2. **Traffic generator (TG), one per channel.** It drives all five AXI4 channels and supports:
   - **Addressing:** sequential or random.
   - **Burst length:** 1 to 128 beats. **Burst type:** FIXED, INCR or WRAP.
   - **Signalling mode:**
     - *Non-blocking* "mimics a generic AXI device by issuing new requests as soon as possible".
     - *Blocking* "delays new requests until all outstanding transactions are completed".
     - *Aggressive* "emulates a device always asserting the ready signal for immediate data transfers". This means the TG never stalls the data channels.
   - **Data:** non-zero data patterns, with optional checking of read data against earlier writes.
   - **Size:** 108 LUT, 268 FF.
3. **Memory interface.** A memory controller plus PHY, from AMD's UltraScale memory IP. The controller "buffers and reorders [requests] to boost performance while maintaining data integrity". It issues activate, CAS (column access) and precharge commands, and it runs periodic refresh. Size: 12,793 LUT, 17,173 FF, 25.5 BRAM, 3 DSP per channel.
4. **DDR4 devices** on the daughter board.

The triple-channel design totals 38,797 LUT, 52,457 FF, 76.5 BRAM and 9 DSP.

### 3. Configuration space (their Table I)
- **Design time:** number of channels, memory data rate, performance counters.
- **Run time:** read/write mix, sequential or random addressing, burst length and type, signalling mode, transaction batch length.

### 4. Measurement
- The TG counts **clock cycles** for each batch of reads, and separately for writes.
- Throughput comes from the bytes moved and the batch time. (The text phrases this as execution time divided by the number of transactions.)
- The paper says latency and refresh-related slowdown *can* be collected, but it reports no values for them.

### 5. Tools and clocks
- Vivado ML 2022.1 and proFPGA Builder.
- Data rates of 1600, 1866, 2133 and 2400 MT/s, with PHY/AXI clocks of 800/200, 933/233, 1067/267 and 1200/300 MHz.

## Worked example

**From the paper (Table IV, single channel, DDR4-1600, GB/s):**

| Operation | Burst length | Sequential | Random |
|---|---|---|---|
| Read | 1 beat | 3.08 | 0.56 |
| Read | 4 beats | 6.20 | 2.24 |
| Read | 32 beats | 6.27 | 6.08 |
| Read | 128 beats | 6.29 | 6.30 |
| Write | 1 beat | 3.03 | 0.42 |
| Write | 4 beats | 6.00 | 1.66 |
| Write | 32 beats | 6.03 | 5.79 |
| Write | 128 beats | 6.04 | 6.04 |

How to read it:
- **Random, single beat: 0.56 GB/s.** Almost every request pays precharge + activate, and only one beat of data is moved per address. Latency dominates. The paper notes random accesses are "more sensitive to latency than bandwidth".
- **Random, 32 beats: 6.08 GB/s.** The same activate cost is now spread over 32 beats, so random almost equals sequential.
- **Sequential saturates at about 6.3 GB/s by 4 beats.** Rows stay open, so longer bursts barely help.

*Illustrative link to BitSieve:* your 256-B reads are 16 beats of 16 bytes (128-bit HP port). That is between the paper's 4-beat and 32-beat rows. The table suggests that bursts of this size recover most of the bandwidth even when the addresses are scattered. A burst of 16 beats is still short enough that random placement could cost you something, so keep weight tiles contiguous.

## Results the paper reports

- The paper reports drops from sequential to random of **up to 5.5× for reads and 7.2× for writes** with single-beat transactions.
- **Burst-4** transactions give about **2× (sequential) and 4× (random)** speedup over single transactions.
- Random writes improve **3%** from burst 16 to burst 128 at DDR4-1600, and **24%** at DDR4-2400.
- Going from 1600 to 2400 MT/s gives **up to 50%** sequential improvement (**44% on average**), against a theoretical 50%. Random reads improve **7%** at burst 16 and **up to 32%** at burst 128.
- DDR4-2400 random reads: **0.62 GB/s** at length 1, **1.24 GB/s** at length 2.
- Peak mixed read/write sequential throughput: **7.99 GB/s** (DDR4-1600) and **12.02 GB/s** (DDR4-2400). The paper says mixed workloads reach higher throughput than pure reads or pure writes, but it does not explain why.
- Dual and triple channels are stated to give 2× and 3× single-channel throughput. No multi-channel data table is shown.
- No latency, efficiency-percentage or power figures are reported.

## Limitations and open questions

- **Channel width is not stated**, so we cannot compute the efficiency against peak ourselves. *If* the channel were 64 bits wide, the DDR4-1600 peak would be 12.8 GB/s, and 6.29 GB/s would be about 49%. The paper does not confirm the width, so treat that as a question, not a result.
- **The outstanding-transaction depth is not reported**, and neither are the controller settings: page policy, address mapping, or reorder depth.
- **Latency and refresh** are claimed as capabilities but are not measured.
- **One board and one IP**, a soft controller on Kintex UltraScale. Results will differ on a hard PS controller like the Zynq UltraScale+ DDRC.
- **Multi-channel scaling** is asserted rather than shown.
- **Open question:** why do mixed read/write workloads beat pure reads? A guess, which the paper does not make, is that the soft controller and the AXI read and write channels run in parallel. Do not cite that as the paper's explanation.

## What it means for BitSieve

- **Supports:** burst length is the main lever for random-ish traffic. BitSieve's 16-beat (256-B) reads sit in the region where the paper shows random access recovers most of the sequential throughput (4 → 32 beats). That supports reading weights in 256-B chunks rather than single beats.
- **Challenges the 16 GB/s figure.**
  - On this platform the paper's best DDR4-2400 *single-channel* result is **12.02 GB/s** (mixed) and less for pure reads.
  - Your 16 GB/s through one DDR4-2400 channel would need noticeably better efficiency than this soft-controller platform achieved. The channel width differs, the controller differs, and your KV260 has a hard DDRC and a 64-bit bus, so this is not a direct contradiction.
  - Use this paper to show *why* you must measure or simulate, not to claim 16 GB/s is impossible. In your thesis, state the width and controller difference explicitly.
- **Methodology idea.** The paper's TG is tiny (108 LUT, 268 FF). Putting a similar AXI read generator on HP0–HP3 of the KV260 would give you real bandwidth numbers to compare with your Ramulator and cycle-model predictions:
  1. Sweep burst length (1, 4, 16, 32), sequential vs random, and outstanding depth.
  2. Measure each HP port alone and all four together.
- **"Blocking" mode equals one outstanding batch.** The gap between blocking and non-blocking modes is the same effect as BitSieve's 16 outstanding reads: more requests in flight hide latency.
- **Not "near-memory".** Here the FPGA logic sits across a normal DDR4 channel from the DRAM. That is the same physical arrangement as BitSieve on the KV260 (see D6).

## Diagram

```mermaid
flowchart LR
  PC["Host PC"]
  subgraph FPGA["Kintex UltraScale XCKU115 FPGA"]
    HC["Host controller<br/>UART commands and stats"]
    TG["Traffic generator per channel<br/>seq or random, burst 1 to 128<br/>blocking, non-blocking, aggressive"]
    MC["Soft memory controller<br/>reorders, ACT CAS PRE, refresh"]
    PHY["DDR4 PHY<br/>4x AXI clock"]
  end
  subgraph MEM["DDR4 daughter board"]
    DR["DDR4 chips<br/>up to 2400 MT/s"]
  end
  PC -->|"UART"| HC
  HC -->|"configure and start"| TG
  TG -->|"AXI4 AR AW W"| MC
  MC -->|"AXI4 R B"| TG
  MC --> PHY
  PHY -->|"DDR4 commands and data"| DR
  TG -->|"cycle counts"| HC
```
