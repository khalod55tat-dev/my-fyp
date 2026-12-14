# Cleaning up the Mess: Re-Evaluating the Real-System Modeling Accuracy of Ramulator 2.0

**Authors / venue / year:** F. Nisa Bostancı, Haocong Luo, Ataberk Olgun (co-primary authors), Maria Makeenkova, Geraldo F. de Oliveira, A. Giray Yağlıkçı, Onur Mutlu (SAFARI Research Group, ETH Zürich). arXiv 2510.15744, 2025, revised to v4. The artifact appendix refers to ISPASS 2026. The page I read does not state the venue directly. · **Link:** https://arxiv.org/html/2510.15744v4 · **Read from:** full text

## The problem

A simulator is only useful if its numbers look like a real machine's numbers. The **Mess** paper (Esmaili-Dokht et al., MICRO 2024) proposed a benchmark for comparing real and simulated memory systems. Its method plots **bandwidth–latency curves**: how long a memory read takes as the memory gets busier. It concluded that Ramulator 2.0, and DAMOV (the ZSim CPU simulator coupled to Ramulator), "poorly resemble the actual system performance".

This paper is a rebuttal by the Ramulator authors. They argue that the poor match came from configuration and usage mistakes in the Mess study, not from Ramulator itself. When Ramulator is configured correctly, they show it reaches the expected bandwidth and gives sensible latency curves. The paper matters because it teaches *how* simulator studies go wrong:
- a wrong channel width;
- unrealistic cache latency;
- measuring a different quantity in the simulator than on the real machine;
- reading the wrong statistic.

## Background you need

- **Bandwidth–latency curve (the "Mess" curve).** Run a background stream at rising intensity. At each intensity, measure the latency of separate, dependent "probe" reads. A **pointer chase** is the classic probe: each read's address comes from the previous read's data, so reads cannot overlap. When the background load is light, latency is flat. Near peak bandwidth it shoots up, which is the **knee**, because requests queue in the controller.
- **Theoretical and achievable bandwidth.** Theoretical peak = channels × transfer rate × bytes per transfer. **Refresh** steals some time (the banks are busy for tRFC once every tREFI), so the achievable maximum is lower than the theoretical peak.
- **DDR5 sub-channels.** A DDR5 module has two independent 32-bit channels. JEDEC, the standards body, treats each 32-bit half as a channel. If you count a 64-bit module as "one channel", you halve the channel count.
- **MSHR** (Miss Status Holding Register) is a cache structure that tracks outstanding misses. More MSHRs means more memory requests in flight. This is the CPU's version of your 16 outstanding AXI reads.
- **FR-FCFS** (First-Ready, First-Come-First-Served): the controller prefers ready requests, usually row hits, then older ones.
- **Read and write queues.** The controller buffers reads and writes separately and drains writes in batches.
- **Write-to-read forwarding.** If a read hits a pending write's address, the controller answers from the write queue. That makes the read artificially fast, so the authors disabled it to measure true DRAM latency.

## Key idea in one paragraph

The authors re-ran the Mess comparison and traced each mismatch to a cause:
- **Channel width:** DDR5 was modelled with the wrong channel width, so bandwidth was under-counted by about half.
- **Unrealistic CPU front end:** the cache latency was set very low and there were 1024 MSHRs per core, and these values had been edited directly into the source code without being disclosed.
- **Different quantity measured:** a different latency was measured in simulation (stream latency) than on hardware (pointer-chase latency under load).
- **Wrong statistic for DAMOV:** latency was read from a ZSim statistic that includes only the contention-free path, not DRAM time.

They built a clean frontend (a "Mess Request Generator") and fixed the configuration. Corrected Ramulator 2.0 then reaches **281.1 GB/s** against a computed achievable maximum of **281.2 GB/s** for 16 DDR5-4800 channels.

## How it works — architecture and microarchitecture

### 1. Audit of the Mess paper's Ramulator 2.0 setup
1. **Channel-width error.** The Mess scripts simulated one DDR5 channel and multiplied by 8 to represent 16 channels. They assumed a DDR5 channel is 64 bits wide. Ramulator 2.0's DDR5 channel is 32 bits, which the paper says is consistent with JEDEC. The result was half the bandwidth.
2. **Unrealistic cache latency and MSHRs.** The SimpleO3 CPU frontend had very low cache latency and 1024 MSHRs per core. This shrinks round-trip and queuing delay, which lowers the simulated latency. (The exact cache value was garbled in the text I read.)
3. **Undisclosed source edits.** These settings were changed in the C++ source, not in the paper or the configuration file.
4. **Inconsistent method.** On hardware, Mess measured pointer-chase latency under a concurrent stream. In simulation it measured stream latency. Those are different quantities.
5. **Reproducibility.** The source code and traces were missing from the artifact. They were uploaded after the authors asked; the page gives 18 July 2025.

### 2. Audit of the DAMOV (ZSim + Ramulator) setup
1. **Wrong statistic.** Latency was computed as `latGETnl / mGETs` from ZSim's L1-D statistics. In ZSim's "bound-weave" model that statistic includes only the contention-free latency, not simulated DRAM time. The paper reports the value was about 48 cycles, close to the 52-cycle contention-free path (about 25 ns at 2.1 GHz). That explains why Mess saw an almost fixed latency of "25 ns".
2. **Empty DRAM statistics.** All Ramulator statistics files in the Mess artifact were empty.
3. **Could not reproduce.** Sources and configuration were missing, and a hard-coded path pointed to a directory that does not exist. DAMOV asserts on channel counts that are not a power of 2, so Mess's 6-channel configuration could not run.

### 3. Corrected Ramulator 2.0 experiment
1. **Frontend: the Mess Request Generator.** This is a new frontend that talks directly to the memory controller, with no CPU model.
   - It issues *random* reads **one at a time**, like a pointer chase. These are the latency probes.
   - Alongside them it streams reads and writes at a set read ratio, from 0.5 to 1.0.
   - It sets the load by inserting **NOPs** (idle slots) between stream requests, swept from 1 to 10000.
2. **DRAM.** DDR5-4800AN, 16 channels of 32 bits, 1 rank, 8 bank groups × 4 banks.
3. **Controller.** FR-FCFS, all-bank refresh, 32-entry read and 32-entry write queues.
4. **Measurement.** 20K random reads per point. Only the random-read latency is recorded.
5. **Changes to upstream Ramulator 2.0.** The authors added DDR5-4800AN timings, disabled write-to-read forwarding, and added bandwidth statistics.

### 4. Corrected DAMOV experiment
1. **System.** 24 cores at 2.4 GHz. DDR4-2666T, 8 channels of 64 bits, 1 rank, 4 bank groups × 4 banks. Same scheduler and queue settings as above.
2. **Workload.** Mess's `stream_mpi`, run for 100 million instructions. NOPs swept from 1 to 750, read ratio from 50% to 100%.
3. **Measurement.** Read latency from Ramulator's own statistics, taken at the memory controller.
4. **Deviation.** 8 channels instead of 6, to avoid the power-of-2 assertion.

### 5. Standalone check (Appendix B)
They also ran standalone Ramulator, an older version, to separate DRAM limits from core-model limits.

## Worked example

These numbers come from the paper except where marked.
- The paper gives the 16-channel DDR5-4800 theoretical maximum as 307.2 GB/s (16 × 19.2 GB/s). *My arithmetic:* each 32-bit channel moves 4 B per transfer, and 4800 MT/s × 4 B = 19.2 GB/s.
- Refresh takes the achievable maximum down to **281.2 GB/s**. That is my arithmetic: 281.2 / 307.2 ≈ 91.5% of theoretical.
- The Mess paper's Ramulator run reached **126 GB/s**. The paper says an 8-channel DDR5-4800 system gives **153.6 GB/s**. 126 is about 82% of that 8-channel figure, *my arithmetic*. In other words, the simulator was doing its job for the system it had actually been configured as.
- Corrected Ramulator at 100% reads and NOP = 1 reaches **281.1 GB/s**, essentially the achievable maximum.

*Illustrative transfer to the KV260:* a single DDR4-2400 x64 channel has 19.2 GB/s theoretical. If refresh costs a similar fraction (about 8.5%; this is an assumption, since DDR4 tRFC and tREFI differ from DDR5), the achievable maximum is about 17.6 GB/s. Your 16 GB/s target would then be about 91% of what is achievable. That is plausible for long sequential reads but leaves little margin.

## Results the paper reports

- Mess paper's Ramulator 2.0 maximum simulated bandwidth: **126 GB/s**, against Mess's real-system maximum of **292 GB/s**.
- 8-channel DDR5-4800 maximum: **153.6 GB/s**. 16-channel theoretical: **307.2 GB/s**. 16-channel achievable, after refresh: **281.2 GB/s**.
- Corrected Ramulator 2.0 maximum achieved: **281.1 GB/s** (100% reads, NOP = 1).
- DDR4-2666T 8-channel (DAMOV configuration): **170.6 GB/s** theoretical, **164.2 GB/s** achievable. Standalone Ramulator maximum used bandwidth: **158.9 GB/s**.
- DAMOV latency in the Mess artifact: about **48 cycles**, close to the **52-cycle** contention-free path (about 25 ns at 2.1 GHz). The corrected latency is *not* constant.
- The paper gives **no percentage-error figures** before and after correction. The comparisons of curve shapes are in figures.

## Limitations and open questions

- **No new hardware measurements.** The paper relies on the Mess paper's real-system curves, so its real-world validation is indirect.
- **The corrected frontend bypasses the CPU and caches.** The simulated setup is cleaner than the real measurement, and only random-read latency is measured.
- **The DAMOV re-run is not like-for-like** (8 channels instead of 6, different timings). The remaining DAMOV bandwidth gap is *attributed* to workload and core-model effects, which is a hypothesis.
- **Conflict of interest.** The authors build Ramulator and DAMOV, and they acknowledge this.
- **Open question:** how accurately does Ramulator predict the *latency* seen through a real SoC interconnect? This paper shows bandwidth and curve shape at the controller only.

## What it means for BitSieve

- **Supports your methodology, with a warning.** Ramulator can reproduce the achievable bandwidth when it is configured honestly. For BitSieve, check and state:
  1. One DDR4 channel of **64 bits**. DDR4 is not split into 32-bit halves like DDR5, so do not copy DDR5 assumptions.
  2. The data rate, DDR4-2400.
  3. The refresh mode.
  4. The queue depths.
  5. That write-to-read forwarding is irrelevant, because BitSieve's weight reads are read-only.
- **Measure the same thing on both sides.** If you compare a Ramulator number with a KV260 measurement, measure the *same* quantity: for example, total weight-read throughput for the same 256-B burst stream. Mismatched latency definitions were the main error in Mess.
- **Separate DRAM latency from interconnect latency.** Ramulator reports latency at the controller. The PL sees that latency plus the HP port, the PS interconnect and the DDRC port arbiter. This is what your HP-port cycle model adds. Present it as "Ramulator (DRAM) + cycle model (HP path)" so that no one confuses the two, which is the DAMOV lesson.
- **Use the bandwidth–latency curve.** BitSieve's 16 outstanding reads per port only reach full bandwidth if latency stays below the knee. Show where 16 GB/s sits on a DDR4-2400 x64 curve.
- **The refresh ceiling matters.** The paper's 281.2/307.2 gap shows that refresh alone costs about 8.5% for that DDR5 setup (my arithmetic). Your 16/19.2 = 83% assumption must leave room for refresh plus HP-path overheads.
- **Reproducibility lesson.** Put your Ramulator configuration, any source edits and your traces in your appendix. The Mess dispute grew from edits that were not disclosed.

## Diagram

```mermaid
flowchart LR
  subgraph GEN["Mess Request Generator frontend"]
    P["Random probe reads<br/>one at a time"]
    S["Stream reads and writes<br/>read ratio 0.5 to 1.0"]
    N["NOP insertion<br/>sets load 1 to 10000"]
  end
  subgraph MC["Ramulator 2.0 controller"]
    RQ["Read queue 32 entries"]
    WQ["Write queue 32 entries"]
    FR["FR-FCFS scheduler<br/>all-bank refresh"]
  end
  subgraph DR["DRAM"]
    D5["DDR5-4800AN<br/>16 channels x 32 bit<br/>8 bank groups x 4 banks"]
  end
  OUT["Bandwidth-latency curve<br/>max 281.1 GB/s"]
  N --> S
  P -->|"latency probe"| RQ
  S -->|"reads"| RQ
  S -->|"writes"| WQ
  RQ --> FR
  WQ --> FR
  FR -->|"ACT PRE RD WR REF"| D5
  D5 -->|"probe latency and bandwidth"| OUT
```
