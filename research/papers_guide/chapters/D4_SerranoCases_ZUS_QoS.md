# Leveraging Hardware QoS to Control Contention in the Xilinx Zynq UltraScale+ MPSoC

**Authors / venue / year:** Alejandro Serrano-Cases, Juan M. Reina, Jaume Abella, Enrico Mezzetti, Francisco J. Cazorla (Barcelona Supercomputing Center and Maspatechnologies). 33rd Euromicro Conference on Real-Time Systems (ECRTS 2021), LIPIcs vol. 196, paper 3. · **Link:** https://drops.dagstuhl.de/opus/volltexte/2021/13934/pdf/LIPIcs-ECRTS-2021-3.pdf · **Read from:** full text. The PDF was read through a summarising fetch, so exact figure values are given only where the text states them.

## The problem

The Zynq UltraScale+ MPSoC (ZUS+) has several processors and the FPGA fabric (PL, Programmable Logic) all sharing **one DDR memory**:
- the **APU** (Application Processing Unit: four Arm Cortex-A53 cores);
- the **RPU** (Real-time Processing Unit: two Cortex-R5 cores);
- PL accelerators.

When they run together they **contend**: one master's traffic delays another's. In a real-time system you must bound that delay. In an accelerator you want to know how much bandwidth each port really gets.

The chip has many **QoS (Quality of Service)** knobs spread over its interconnect. The paper cites "over 30" QoS points and "millions" of configurations. The documentation is thin. The authors set out to discover by experiment how each mechanism behaves, which ones conflict, and how to combine them to protect important tasks.

## Background you need

- **AXI masters and slaves.** A master (CPU, accelerator) issues read and write requests. A slave (memory controller) answers them. An **interconnect** routes and arbitrates between them.
- **HP ports.** PL accelerators reach DDR through **HP0–HP3** (High-Performance AXI slave ports into the PS). There are also HPC ports (cache-coherent) and others.
- **DDRC.** The DDR memory controller in the PS. The paper identifies it as a **Synopsys uMCTL2** with **six AXI ports, P0–P5**. Each port has its own queue into a shared **port arbiter**, which picks requests to place into the controller's command queue, called the **CAM** (content-addressable memory).
- **The interconnect IP** is Arm NIC-400 (switches), QoS-400 (regulators), QVN-400 (virtual networks) and CCI-400 (the cache-coherent interconnect in front of the APU).
- **AXI QoS signals (AxQOS).** A 4-bit priority on each request, 0–15, where a higher value means higher priority. A "QoS relay" can overwrite a master's value.
- **QoS-400 dynamic regulation.** Three kinds:
  - **Outstanding-transaction limits:** cap how many reads, writes, or both can be in flight.
  - **Transaction-rate regulation:** set by Average, Burstiness and Peak parameters.
  - **Transaction-latency regulation.**
- **DDRC traffic classes.**
  - Reads: **HPR** (high-priority read), **LPR** (low-priority read), **VPR** (variable-priority read).
  - Writes: **NPW** (normal) and **VPW** (variable).
  - "Variable" requests behave as low priority until a **timeout** expires, then they are promoted.
  - Port types are **V** (video), **LL** (low-latency) and **BE** (best-effort).
- **Contention slowdown** = execution time with co-runners ÷ execution time alone.

## Key idea in one paragraph

Treat the ZUS+ memory path as a chain of QoS points: the master's AxQOS, then the QoS-400 regulators at interconnect ports, then the CCI-400, then the DDRC port arbiter and traffic classes. Measure each point empirically with synthetic traffic from PL **AXI Traffic Generators (ATGs)** and CPU benchmarks. Note the incompatibilities. For example, dynamic rate and latency regulation conflicts with DDRC QoS, so they disable it. Then use the remaining, compatible knobs to give chosen masters a predictable share of DDR bandwidth.

A key discovery for anyone using the PL is the **port mapping**: "HP0 (mem. port P3), HP1-HP2 (P4), & HP3 (P5)". **HP1 and HP2 share one DDRC port.**

## How it works — architecture and microarchitecture

### 1. Platform
- Xilinx **ZCU102** board with a Zynq UltraScale+ EG MPSoC.
- **Bare-metal**: only the Xilinx first-stage boot loader (FSBL, Vitis 2019.2), no operating system. This removes OS noise from the measurements.

### 2. The memory path (as the paper describes it)
1. **APU (4 × A53)** → CCI-400 → DDRC ports **P1 and P2**. By default the CCI spreads accesses evenly over P1 and P2 (their Table 4). Settings "ForceP1" and "ForceP2" pin all requests to one port.
2. **RPU (2 × R5)** → its own path. The paper says "APU1/RPU1 share memory port P1".
3. **PL HP ports** → AFI FIFOs (AXI FIFO interfaces) → NIC-400 switches → DDRC:
   - **HP0 → P3.** It shares a switch with the DisplayPort.
   - **HP1 and HP2 → P4.** One shared DDRC port.
   - **HP3 → P5.** It shares a switch with the FPD DMA engine.
4. **DDRC port arbiter.**
   - Reads are preferred "while there are VPR expired or there are reads and no expired VPW". Writes go when there are no reads.
   - Ties at the bottom tier are broken by **round-robin**.
   - Ports are **throttled** by CAM occupancy, and ports can be flagged **urgent**.
   - **Port aging is not enabled.**
   - **Command reordering is limited to 4.**
   - The paper mentions **starvation** risk for bandwidth-heavy PL ATGs.

### 3. QoS points (their Table 2)
- QoS-400 regulators sit at HP0–HP3, the APU, HPC0–HPC1 and the RPUs.
- Points 2 and 3 "prioritize requests from PL ports HP1 and HP2".
- Points 12–14 are at the HP0, HP1–HP2 and HP3 paths into the DDRC.

### 4. Which mechanisms they keep
- **Static AxQOS:** kept. This is the main lever.
- **Outstanding-transaction limits (range 4–16):** kept, but with limited benefit. The R5 has only 1 access in flight and the A53 up to 3 loads, so capping them rarely binds.
- **Rate and latency regulation:** **disabled**, incompatible with DDRC QoS (they call this "INCOMP1").
- **QVN, CCI read-queue control and the urgent flag:** disabled, because of unclear or conflicting behaviour.
- **CAM thresholds and timeouts:** tuned. For example, VPR requests are promoted after a **1024-cycle** timeout in one experiment.

### 5. Experiments
1. **PL bandwidth sharing (their Fig. 6).** ATGs on HP ports, 1–3 ATGs per port, all saturating. The authors vary the AxQOS values on the ports.
2. **CPU traffic classes (their Fig. 5).** Four A53 read benchmarks over P1/P2 with HPR and VPR classes.
3. **OCM contention (their Fig. 7).** OCM is the on-chip memory. APU and RPU reads and writes to it.
4. **Case study.** R5 and A53 kernels (matrix multiply, matrix transpose, ReLU, I2C, vector multiply-add) run with PL interference.
   - Workload sets WRKLD1 and WRKLD2.
   - Over **30,000 QoS setups**, with 60+ registers configured.
   - A setup is "accepted" if every task meets its slowdown budget. "VeryTight" means 80%.

## Worked example

**From the paper (Fig. 6, as described in text).** Three PL ports saturate DDR with QoS (0,0,0,0) on (HP0, HP1, HP2, HP3):
- HP0 and HP3 each get about **1/3** of the PL bandwidth.
- HP1 and HP2 each get about **1/6**, "as they share the same port to memory (P4)".

*My explanation:* the DDRC arbiter round-robins over *DDRC ports*, not HP ports. P3, P4 and P5 each get about one third. P4's third is then split between HP1 and HP2.

With QoS (3,7,7,3), HP1+HP2 get more bandwidth, and each of the two contending ports gets "~35%".

*Illustrative, applied to BitSieve with all four HP ports reading flat-out and equal QoS.* Suppose the DDRC delivers 16 GB/s in total to the PL ports (your assumption, not the paper's), and the paper's 1/3–1/6 pattern applies with all four HP ports active:
- HP0 ≈ 5.3 GB/s and HP3 ≈ 5.3 GB/s;
- HP1 ≈ 2.7 GB/s and HP2 ≈ 2.7 GB/s.

If your engine splits weights evenly over the 4 ports (4 GB/s each), HP1 and HP2 become the bottleneck. The whole engine then waits for the slowest ports, and the effective total is about 4 × 2.7 ≈ 10.7 GB/s instead of 16. Fixes:
- give the HP1 and HP2 streams **proportionally less data**, or
- raise their AxQOS, or
- use only HP0, HP3 and one of HP1/HP2.

The paper does not report the four-ports-equal case directly, so you need to measure it.

## Results the paper reports

- The default CCI routing splits APU accesses evenly between P1 and P2. ForceP1 and ForceP2 send everything to one port (Table 4).
- **PL sharing:** about 1/3 for HP0 and HP3, and **1/6 for HP1 and HP2** with QoS (0,0,0,0). About **35%** each for the two favoured contending ports under (3,7,7,3).
- **CPU classes:** APU1–2 (HPR) keep high relative performance. APU3–4 (VPR) get priority only when their **1024-cycle** timeout expires.
- **OCM:**
  - APU read slowdown is at most **1.03×**.
  - APU write slowdown is **1.5×** with both RPUs active, **1.3×** with RPU1 or RPU2 raised, and **1.0×** with QoS (0,0,7). RPU1 and RPU2 then slow down **1.2×** and **1.05×**.
- **Case-study acceptance ratios (WRKLD1, VeryTight 80%):**
  - about **30%** for RPU1;
  - **26%** for RPU1–APU1;
  - **1.3%** for RPU1–RPU2;
  - **1.1%** for all four cores;
  - **0.003%** for PL1 with SWP1.

  For WRKLD2 (VT-M-L), SWP1 and SWP1+SWP2 acceptance is **64.5% and 2.7%**, versus **5.4% and 0%** for WRKLD1.
- No absolute GB/s or latency numbers are given in the text I read. The ATG burst length, data width and outstanding depth are not stated.

## Limitations and open questions

- **ZCU102 (ZU9EG), not the KV260 (K26 SOM).** The PS architecture is the same family, but confirm the HP-to-DDRC port mapping for your device in the Xilinx/AMD technical reference manual, UG1085.
- **Bare-metal, synthetic ATG traffic.** No Linux, no PetaLinux drivers, no real accelerator.
- **Relative shares, not absolute bandwidth.** You cannot read "GB/s per HP port" from this paper.
- **Many mechanisms were disabled** as incompatible or unclear. The paper's own complaint is that the technical reference manual should document them better.
- **All four A53 cores share one CCI-to-DDRC route** (their LIMIT01), so per-core QoS needs a routing workaround.

## What it means for BitSieve

- **Directly challenges an even 4 × 4 GB/s split.** If BitSieve assumes each HP port gets one quarter of 16 GB/s, this paper predicts that HP1 and HP2 will each get *less* than HP0 and HP3 under default QoS, because **HP1 and HP2 share DDRC port P4**. Your cycle model should either:
  1. model HP1+HP2 as one shared DDRC port, or
  2. justify a QoS setting that rebalances them.

  This is probably the single most important practical finding for your design.
- **Tools you can use:**
  - Set **AxQOS** on your HP masters. It is a 4-bit field on AR/AW that you drive from the PL.
  - Program the **QoS-400 outstanding-transaction limits**, range 4–16, which matches your 16 outstanding reads.
  - Program the **DDRC port types** (LL, BE, V).
  - Note that the authors disabled rate regulation because it conflicts with DDRC QoS. Don't rely on it.
- **Contention with Linux.** On the KV260 the A53s run Linux and use P1/P2. Under load they compete with BitSieve at the DDRC. The paper shows that traffic-class choices (HPR/VPR) and AxQOS change who wins. Mention this risk, and keep the CPU quiet during inference measurements.
- **The reorder limit of 4 and the CAM throttling** in the DDRC are details Ramulator does not model (D1). This is another reason to label Ramulator results as an upper bound on DRAM-side efficiency.

## Diagram

```mermaid
flowchart LR
  subgraph PL["PL - BitSieve engine"]
    HP0["HP0 port"]
    HP1["HP1 port"]
    HP2["HP2 port"]
    HP3["HP3 port"]
  end
  subgraph PS["PS interconnect"]
    APU["APU 4x A53<br/>via CCI-400"]
    SW4["Shared path to P4<br/>HP1 plus HP2"]
    subgraph DDRC["DDRC uMCTL2"]
      P12["Ports P1 P2<br/>APU"]
      P3["Port P3"]
      P4["Port P4"]
      P5["Port P5"]
      ARB["Port arbiter<br/>QoS classes, round-robin<br/>reorder limit 4"]
    end
  end
  subgraph MEM["DRAM"]
    DDR["DDR4"]
  end
  APU --> P12
  HP0 -->|"AXI read QoS"| P3
  HP1 --> SW4
  HP2 --> SW4
  SW4 -->|"shared"| P4
  HP3 -->|"AXI read QoS"| P5
  P12 --> ARB
  P3 --> ARB
  P4 --> ARB
  P5 --> ARB
  ARB -->|"DDR commands"| DDR
```
