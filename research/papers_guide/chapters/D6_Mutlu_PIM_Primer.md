# A Modern Primer on Processing in Memory

**Authors / venue / year:** Onur Mutlu, Saugata Ghose, Juan Gómez-Luna, Rachata Ausavarungnirun (ETH Zürich, Carnegie Mellon, UIUC, KMUTNB). A tutorial paper and book chapter, arXiv 2012.03112. First posted in 2020 and revised through v5. The text I read does not name a venue. · **Link:** https://arxiv.org/html/2012.03112v5 · **Read from:** full text. The document is long (about 267,000 characters). I read the first two-thirds in detail: motivation, DRAM basics, processing-using-memory, processing-near-memory, case studies, commercial systems and the adoption challenges. The final third (late Section 8 and the references) was not read closely.

## The problem

In a normal computer, the processor computes and DRAM only stores. Every operand must travel over the narrow off-chip **memory channel** to the processor and back. The paper calls this the **processor-centric** design. It argues that moving the data now costs more than computing on it:
- The paper reports a DRAM access costs about **800×** the energy of a double-precision addition. It also cites **~115×** for a memory access versus an addition, from another source.
- The paper reports that data movement accounts for **40%** of energy in scientific applications and **35%** in mobile ones. In four common consumer workloads (Chrome, TensorFlow inference, VP9 video encode and decode) it is "more than **62%** of the entire system energy".
- DRAM scaling is uneven. From 1999 to 2017, the paper reports capacity improved about **128×**, bandwidth about **20×**, but row-cycle latency only about **30%**.
- In Google's data centres, close to **5%** of execution time goes to just `memset` and `memcopy`.

**Processing in memory (PIM)** means doing computation where the data lives, so less data crosses the channel. The paper is a tutorial on the two main ways to do that, and on why they are hard to adopt.

## Background you need

- **DRAM cell:** "A DRAM cell stores one bit of data in the form of charge in a capacitor."
- **Subarray and bank:** "Each bank is divided into multiple subarrays." A subarray is a grid of cells sharing a row of **sense amplifiers**.
- **Activate and precharge.**
  - **Activate (ACT)** connects one row of cells to the sense amplifiers. They sense and latch the whole row, often several KB across the chips of a rank. This latched row is the **row buffer**.
  - **Precharge (PRE)** disconnects the row and resets the bitlines for the next activate.
- **Internal vs external bandwidth.** Inside a bank an activate moves a whole row (thousands of bits) at once. The **memory channel** to the processor carries only 64 bits per transfer for DDR4 x64. That mismatch is what PIM tries to exploit.
- **3D-stacked memory** (HMC = Hybrid Memory Cube, HBM = High Bandwidth Memory) stacks DRAM dies on top of a **logic layer** and joins them with thousands of **TSVs** (through-silicon vias, vertical wires through the dies). The paper says "The TSVs provide much greater internal memory bandwidth than the narrow memory channel", and that the logic layer "is typically the bottommost layer of the chip, and is connected to the same TSVs as the memory layers".

## Key idea in one paragraph

There are two families of PIM, and they differ in **where the compute physically sits**.

**Processing-using-memory (PUM)** changes the DRAM array as little as possible and computes with its *analog* behaviour. In the paper's words, "PUM makes use of intrinsic properties and operational principles of the memory cells and cell arrays themselves". The compute sits in the **cell arrays, bitlines and sense amplifiers** of each subarray. RowClone copies a row by activating two rows back to back. Ambit computes AND, OR and NOT by activating three rows at once.

**Processing-near-memory (PNM)** "involves adding or integrating PIM logic (e.g., accelerators, simple processing cores, reconfigurable logic)" **close to or inside the memory**. The paper's Table 1 lists the places:
- the logic layer of 3D-stacked memory;
- silicon interposers;
- memory controllers;
- near-bank logic in memory chips;
- memory modules (the buffer chip on a DIMM);
- near caches;
- near storage.

In both families the defining feature is that the compute sees memory's **internal** bandwidth or sits on the memory's side of the narrow channel. The point is to avoid shipping everything over the external bus.

## How it works — architecture and microarchitecture

### 1. Processing-using-memory (compute in the array)
1. **RowClone (bulk copy).**
   - In Fast Parallel Mode, the controller activates the source row, so the whole row is latched in the row buffer.
   - It then activates the destination row in the same subarray while the sense amplifiers still drive the bitlines. The row buffer's contents are written into the destination row.
   - No data crosses the channel. The paper reports **11.6× lower latency and 74.4× lower energy** for a 4 KB copy, at about **0.01%** DRAM chip area overhead.
2. **Ambit (bulk bitwise operations).**
   - **Triple-row activation**: three rows are opened at once. Charge sharing on each bitline settles to the **majority** of the three bits.
   - Fixing one row to all 0s gives AND of the other two. Fixing it to all 1s gives OR.
   - NOT uses the sense amplifier's inverting side.
   - The paper reports throughput **44×** that of a Skylake CPU and **32×** that of a GTX 745 GPU, and **35×** lower energy than DDR3 for the bitwise operations.
3. **SIMDRAM** builds on RowClone and Ambit for general bit-serial arithmetic. The paper reports **2.0×** Ambit's throughput.
4. **GS-DRAM** (gather/scatter DRAM) does strided gathers inside DRAM. The paper reports **3×** on transactional databases.

### 2. Processing-near-memory (logic next to the array)
1. **The logic layer of 3D-stacked memory.** Simple cores or accelerators sit in the base die and reach the DRAM layers through TSVs. Section 7.3 says such units "can be directly connected to the DRAM layers with high-bandwidth (and low-latency) connections".
   - **Tesseract** (graph processing) puts simple in-order cores in each vault's logic layer, and they exchange messages. The paper reports **13.8×** average performance and **87%** average energy reduction.
2. **Function-level offload for consumer devices.** memcopy, memset and simple arithmetic go to a small core or fixed-function units. The paper reports energy savings averaging **55.4%** and execution time falling **54.2%**.
3. **GPU offload (TOM):** **30%** performance and **11%** energy improvement. A follow-up scheduler gave **42%** and **27%**.
4. **Instruction-level offload (PEI):** single-cache-block operations run on the host or in memory, whichever is better. The paper reports **47%** performance and **25%** energy gains over 10 workloads.
5. **Domain accelerators:**
   - GRIM-Filter (genomics): **3.65×**.
   - GenASM and SeGraM in the logic layer.
   - NATSA (time series): "up to **14.2×** (**9.9×** on average)" over a multicore CPU.

### 3. Real commercial PIM systems
- **UPMEM.** One small processor (DPU) per DRAM bank, "at a few hundred MHz". A full system has "**2560 DPUs** capable of operating on **160 GB** of DRAM memory". The paper finds it "fundamentally compute bound", and it beats GPUs on **10 of 16** PrIM benchmarks.
- **Samsung FIMDRAM / HBM-PIM.** A 16-lane FP16 SIMD unit sits **between two banks** inside HBM2.
- **Samsung AxDIMM.** An FPGA in the **DIMM buffer chip**, with one accelerator per rank.
- **SK hynix AiM.** GDDR6 with a processing unit **per bank**: 16 FP16 multipliers, an adder tree, an accumulator, and a 2 KB global buffer.
- **Alibaba HB-PNM.** A logic die **hybrid-bonded** onto a DRAM die.

### 4. Adoption challenges (Section 8)
- Programming models and compilers.
- Runtime decisions: what to offload and where the data goes.
- **Coherence** between the host caches and PIM. The paper reports CoNDA comes within **10.4%** performance and **4.4%** energy of zero-cost coherence.
- **Virtual memory**: page walks near memory. IMPICA improves pointer chasing by **92%, 29% and 18%** on three structures.
- **Security** (isolation, RowHammer, ECC).
- Benchmarks, simulators and real prototypes.

## Worked example

*Illustrative, with my numbers.* Suppose you need the bitwise AND of two 8 KB rows.
- **Processor-centric path.** Read 16 KB over a DDR4-2400 x64 channel at 19.2 GB/s, which is about 0.85 µs of bus time. Compute the AND on chip. Write 8 KB back, about 0.43 µs more. In total about 1.3 µs of channel time, and every byte crosses the off-chip wires, which is where the 800× energy ratio bites.
- **PUM (Ambit-style).** Copy the operands and a constant-0 row into special rows (RowClone), then do one triple-row activation. Activates take tens of nanoseconds each, and *zero bytes* cross the channel.
- **PNM (logic-layer) style.** The accelerator reads both rows through TSVs at internal bandwidth, then writes the result back. The external channel is again unused.

The difference between these is **where the AND gate sits**: in the bitlines (PUM), beside the banks or in the base die (PNM), or across the channel in the CPU or FPGA (conventional).

## Results the paper reports

All of the following are reported by the paper:
- **Cost of data movement:** about **800×** (DRAM access vs. double-precision add); **62%** of system energy in consumer workloads.
- **RowClone:** **11.6×** latency, **74.4×** energy (4 KB copy), about **0.01%** area.
- **Ambit:** **44×** vs Skylake, **32×** vs GTX 745, **35×** energy vs DDR3.
- **SIMDRAM:** **2.0×** Ambit.
- **Tesseract:** **13.8×** performance, **87%** energy reduction.
- **Consumer-workload offload:** **55.4%** energy, **54.2%** time.
- **PEI:** **47%** performance, **25%** energy.
- **NATSA:** up to **14.2×**, **9.9×** on average.
- **UPMEM:** **2560** DPUs, **160 GB**.
- **D-RaNGe:** tested on **282** LPDDR4 devices. **QUAC-TRNG:** **7664 bits** per **1940 ns** iteration on **136** DDR4 chips.

## Limitations and open questions

- Most results are from **simulation** or prototype studies by the authors' group. The commercial systems are described with few performance numbers.
- **PUM** works only on bulk, row-aligned data and simple operations. It also raises reliability and RowHammer concerns.
- **PNM** has limited area and power in the logic layer and DIMM buffer, and it needs new programming models.
- The paper gives **no numeric internal-versus-external bandwidth ratio** for HBM or HMC in the part I read. It only says "much greater".

## What it means for BitSieve

- **The "near-memory" claim needs care.** On the KV260, BitSieve's engine is in the PL. It reaches DRAM through the HP ports, the PS interconnect, the DDRC, and then the normal **external** 64-bit DDR4 channel. By this paper's definitions, that is **neither PUM** (no compute in the DRAM array) **nor PNM** (no logic in the DRAM die, the logic layer, the DIMM buffer, the interposer or the memory controller). It is a conventional, *processor-centric* accelerator that sits across the memory channel. It sees only external bandwidth: at most 19.2 GB/s, with a 16 GB/s target.
- **What BitSieve really does** is **reduce the bytes moved over the channel**, by fetching only the bits it needs. That is the *same goal* PIM pursues, which is cutting data movement, but reached through **data reduction**, not by moving compute. Safer wording for your thesis:
  - "memory-traffic-reducing accelerator";
  - "bandwidth-efficient, memory-bound accelerator";
  - "a near-memory-*inspired* design that cuts off-chip data movement".

  Avoid "near-memory accelerator" unless you define it differently and say so.
- **Arguments you can borrow.** The **800×** energy ratio and the **62%** data-movement share are strong, citable reasons why reducing DRAM bytes matters. They support BitSieve's motivation.
- **Bit-level ideas.** Ambit and SIMDRAM's bit-serial, row-wide operations are a conceptual cousin of bit-plane or bit-sieving schemes. They show that bit-level data layout can be organised around DRAM rows. If BitSieve stores weight bit-planes contiguously, cite this as related work on bit-serial, row-oriented layouts. Do not claim the same mechanism.
- **Where a true PNM version would sit.** An HBM logic layer, or an AxDIMM-style FPGA on the memory module. The Kria platform cannot do either. That is a good future-work sentence.

## Diagram

```mermaid
flowchart TB
  subgraph HOST["Processor-centric side"]
    CPU["CPU or FPGA accelerator<br/>BitSieve PL is here"]
    MC["Memory controller<br/>PNM option"]
  end
  CH["Narrow external memory channel<br/>64 bit DDR4"]
  subgraph MOD["Memory module or 3D stack"]
    BUF["DIMM buffer chip or logic layer<br/>PNM: AxDIMM, Tesseract"]
    subgraph CHIP["DRAM chip"]
      NB["Near-bank logic<br/>PNM: UPMEM DPU, HBM-PIM, AiM"]
      SA["Subarray sense amplifiers and bitlines<br/>PUM: RowClone, Ambit"]
    end
  end
  CPU -->|"AXI or load store"| MC
  MC -->|"DDR commands"| CH
  CH --> BUF
  BUF -->|"TSVs high internal bandwidth"| NB
  NB --> SA
```
