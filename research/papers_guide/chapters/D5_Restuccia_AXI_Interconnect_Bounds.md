# Bounding Memory Access Times in Multi-Accelerator Architectures on FPGA SoCs

**Authors / venue / year:** Francesco Restuccia (UC San Diego), Marco Pagani, Alessandro Biondi, Mauro Marinoni, Giorgio Buttazzo (Scuola Superiore Sant'Anna, Pisa). The brief lists this as IEEE Transactions on Computers, 2023. The PDF I opened is the authors' preprint: its header reads only "Journal of X" and it gives no year. It extends the authors' ECRTS 2020 paper. · **Link:** https://retis.santannapisa.it/~a.biondi/papers/ToC22-intc.pdf · **Read from:** full text. The PDF was read through a summarising fetch; figure-only values are not reproduced.

*Note on scope:* the brief described this source as being about "PS/DRAM latency and interconnect". The paper's focus is the **PL-side AXI interconnect** (the tree of AXI SmartConnects between accelerators and an HP port). It treats the PS and the DRAM controller as a coarse fixed delay, which it profiles. The notes below keep to what the paper actually does.

## The problem

On an FPGA SoC (System-on-Chip), several hardware accelerators (HAs) in the PL often share one path to DRAM. They are joined by AXI interconnect blocks arranged in a **tree**, which ends at a single PS port such as HP0. Each interconnect **arbitrates**: when two accelerators want the bus, one waits.

For a real-time system you must prove every accelerator finishes before its deadline. That means bounding the *worst-case* time of every memory transaction, including the waiting caused by other accelerators. Earlier analyses were too pessimistic. They added up delays as if nothing overlapped, even though AXI interconnects are pipelined. This paper builds a tighter, more realistic model of how AXI transactions flow through a tree of interconnects. It then uses that model in a schedulability test.

## Background you need

- **AXI read transaction.** A master sends an address on the AR channel: the start address, the burst length B in beats and the beat size. The slave returns B beats on the R channel.
- **AXI write transaction.** The master sends an address (AW) and B data beats (W), and receives one write response (B channel).
- **Outstanding transactions (φ).** A master may issue up to φ addresses before the first data returns. The paper calls this φi per task, per channel.
- **Round-robin arbitration.** The interconnect grants masters in turn. The **granularity φI** is how many transactions a master may send per turn before the grant moves on.
- **Pipelining.** Address, data and response paths are registered pipelines. A transaction's propagation delay overlaps with other transactions in flight, so total time is *not* the sum of every hop for every transaction.
- **HP port and the PS.** The tree's root connects to a PS port, HP0 in the experiments. Beyond it, the PS interconnect and the DRAM controller serve requests. The paper says the PS DRAM controller has an AXI interface block that arbitrates and serves requests in order, followed by the DDR core. Since its internals are "largely undocumented", the paper models the whole PS side as one delay: **d_PS,read** for reads and **d_PS,write** for writes.
- **Response time** = time from when a job is released until it finishes. **Schedulable** means every task's worst-case response time ≤ its deadline.

## Key idea in one paragraph

Model each AXI interconnect as a set of per-channel round-robin arbiters with known **propagation delays** (address, data, write response) and **hold times**. Bound how much a transaction can be delayed by:
- **direct** interference (other masters on the same interconnect);
- **indirect** interference (masters on other branches that compete higher up the tree).

Take the minimum of several bounds: one from round-robin cycles, one from how many transactions can arrive within a time window, and one from outstanding-transaction limits. Because the interconnects are pipelined, each interfering transaction costs only its "occupancy" of the shared stage: for a read, `t_addr + d_PS,read + B·t_data`, not the full end-to-end delay. Sum these per level to get a response-time bound for each accelerator.

## How it works — architecture and microarchitecture

### 1. System model
1. **HW-tasks.** Each accelerator runs a periodic task τi with period Ti, compute time Ci and deadline Ti.
   - Each job issues **NR** reads and **NW** writes, each of burst length **B**.
   - It has at most **φi** outstanding transactions per channel.
   - No particular address pattern is assumed.
2. **Interconnect tree.** The accelerators' AXI ports connect to interconnects at different levels. The root interconnect drives one FPGA-PS port.
3. **Each interconnect** has:
   - per-channel round-robin arbiters with granularity φI;
   - propagation delays d_addr, d_data and d_bresp;
   - hold times t_addr, t_data and t_bresp, which are cycles per handshake or beat.
4. **The PS side** is one profiled delay: d_PS,read or d_PS,write.

### 2. The analysis (lemmas in order)
1. **Lemmas 1–2:** the time for a read or a write at tree level L with *no* contention.
2. **Lemmas 3–4:** **direct** interference per round-robin cycle.
3. **Lemmas 5–6:** **indirect, transitive** interference across levels.
4. **Lemma 7:** a bound from how many transactions others can issue within the task's period window.
5. **Lemma 8:** a bound from outstanding-transaction limits.
6. **Lemma 9:** take the minimum of these bounds.
7. **Lemma 10:** the pipelined cost of one interfering transaction:
   - read: `t_addr + d_PS,read + B·t_data`;
   - write: `t_addr + B·t_data + d_PS,write + t_bresp`.
8. **Algorithm 1 and Equation 4:** `R = C + NR·d_NoCont,read + NW·d_NoCont,write + interference`. The system is schedulable if R ≤ T for every task.

### 3. Experimental setup
- **Boards:** Zynq-7020 (PYNQ) and Zynq UltraScale+ **XCZU9EG (ZCU102)**. Only the UltraScale+ results are shown, because the authors say both behaved similarly.
- **FPGA clock 100 MHz**, Vivado 2020.2, Xilinx **AXI SmartConnect** interconnects.
- **"Greedy" HW-tasks:** traffic generators that issue transactions as fast as allowed.
- **Measurement:** a multi-channel timer and **ILA** (Integrated Logic Analyzer) traces, which give cycle-exact timestamps.

### 4. Profiled parameters (UltraScale+, 100 MHz PL cycles)
- SmartConnect: **d_addr = 12, d_data = 11, d_bresp = 9** cycles. Hold times t_addr = t_data = t_bresp = **1**.
- PS side, with no CPU memory load: **d_PS,read = 50, d_PS,write = 40** cycles.

## Worked example

**From the paper.** Flat network, four greedy tasks, bursts of 16 × 4 bytes:
- measured worst case: **read 190, write 160** cycles;
- this paper's bound: **291 / 253**;
- the earlier bound: **364 / 316**.

**Illustrative, my arithmetic, applying the paper's profiled numbers to BitSieve.** Take the paper's PS read delay, d_PS,read = 50 cycles at 100 MHz = **500 ns**. Add SmartConnect d_addr + d_data = 23 cycles = 230 ns if your path has one SmartConnect. That gives about 730 ns from AR issue to first data on an idle system. These values were measured on the ZCU102 at a 100 MHz PL clock with no CPU load, so they are not your KV260 numbers.

By **Little's law**, the bandwidth one port can sustain is at most *bytes in flight ÷ latency*:
- With 16 outstanding × 256 B = 4096 B in flight and 730 ns latency: 4096 B / 730 ns ≈ **5.6 GB/s per port**. That is above the 4 GB/s per port you need, so 16 outstanding reads would be *just about* enough even at this latency.
- With 8 outstanding: about 2.8 GB/s, which would **not** be enough.
- If contention doubles the latency to about 1.5 µs, 16 outstanding gives only about 2.7 GB/s per port.

The port's own data-width × clock limit also applies: a 128-bit port at 100 MHz moves only 1.6 GB/s. *A higher PL clock changes both numbers, so measure on your board.*

## Results the paper reports

- **Flat network (4 tasks):**
  - measured maximum: read **190**, write **160** cycles;
  - earlier bound (A): **364 / 316**;
  - new bound (B): **291 / 253**. The paper describes this as about a **20%** improvement.
- **Hierarchical network (3 interconnects, 4 tasks):**
  - measured maximum: read **350**, write **280**;
  - bound A: **866 / 756**;
  - bound B: **605 / 527**. The paper describes this as about a **30%** improvement.
- **ILA trace:** the first data word reached τ3 at cycle **274**, and the transaction completed at cycle **292**.
- **Pipelining:** sequential accounting gives **176** cycles of propagation, while the actual propagation was **44** cycles. The paper describes this as a **75%** reduction.
- **Synthetic schedulability study:**
  - 16 topologies, N ∈ {4, 8, 16, 24} tasks, M ∈ {1, 2, 4, 8} interconnects;
  - φi = 6, B = 16, φI = 1;
  - 50,000 task sets per bus-load point.

  Bound B beats A, and the gap grows with load. The exact ratios are only in a figure.
- No bandwidth figures are reported.

## Limitations and open questions

- **The PS and DRAM are a single profiled constant**, measured with no CPU memory load. Contention inside the PS interconnect and the DDRC is excluded. That is exactly the part D4 shows can matter (HP1/HP2 sharing P4).
- **Bounds remain pessimistic.** By my arithmetic they are about 1.5–1.6× the measured maximum for the flat case and 1.7–1.9× for the hierarchical case.
- **It assumes the interconnect pipeline never fills** and that all accelerators behave well.
- **100 MHz PL clock and SmartConnect only.** Different clocks or interconnect IP change the delays.
- **Open question:** how does d_PS,read grow with DRAM row conflicts, refresh and other masters? That would need a model like Ramulator (D1) coupled to this one.

## What it means for BitSieve

- **Supports your HP-port latency model.** The paper is a direct, measured precedent for modelling the PL-to-DRAM path as:
  1. a fixed PS delay;
  2. plus interconnect propagation;
  3. plus per-beat occupancy;
  4. plus arbitration waits.

  You can cite its profiled **d_PS,read = 50 cycles at 100 MHz** (no CPU load, ZCU102) as an independent reference point for the latency your cycle model assumes. Say clearly that it is a different board and clock.
- **Use the pipelined occupancy formula.** For BitSieve's 256-B reads on a 128-bit port, B = 16 beats, so one read occupies the shared data path for about `1 + 16` cycles plus the PS latency, and pipelining overlaps the latency. This matches the reasoning behind needing many outstanding reads.
- **Avoid deep interconnect trees.** The hierarchical case shows the worst case nearly doubling (190 → 350 cycles read) when a second level is added. If BitSieve connects each engine stream **directly** to its own HP port with no SmartConnect tree, you avoid this.
- **What it does not cover.** The DDRC port sharing (HP1/HP2 on P4, from D4) and DRAM row behaviour (D1/D2) are outside this model. Combine the three: Ramulator for the DRAM, D4's port mapping for the DDRC share, and this paper's style of model for the HP and interconnect latency.
- **Real-time angle.** If BitSieve must meet a per-token deadline, Equation 4's structure (compute + no-contention memory time + interference) is a clean template for a worst-case token-latency bound.

## Diagram

```mermaid
flowchart TB
  subgraph PL["PL at 100 MHz"]
    HA1["HW-task 1<br/>NR NW, burst B, phi outstanding"]
    HA2["HW-task 2"]
    HA3["HW-task 3"]
    HA4["HW-task 4"]
    IC1["SmartConnect level 2<br/>round-robin"]
    IC0["SmartConnect root<br/>d_addr 12, d_data 11 cycles"]
  end
  subgraph PS["PS"]
    HP["HP0 port"]
    PSD["PS interconnect plus DDRC<br/>modelled as d_PS read 50, write 40"]
  end
  subgraph MEM["DRAM"]
    DDR["DDR memory"]
  end
  HA1 --> IC1
  HA2 --> IC1
  IC1 -->|"indirect interference"| IC0
  HA3 -->|"direct interference"| IC0
  HA4 --> IC0
  IC0 -->|"AXI AR and R"| HP
  HP --> PSD
  PSD --> DDR
```
