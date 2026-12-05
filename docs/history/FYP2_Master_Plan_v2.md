# FYP2 Master Plan (v2): RISC-V SoC LLM Accelerator, FPGA to ASIC (GDS)

**Author:** Khalid Ahmed Elzubair Ahmed (UTM, FKE) · **Supervisor:** Dr. Jeevan
**Start:** 5 Nov 2026 · **Duration:** ~22 weeks (confirm the official FYP2 submission date)
**Prototype:** MicroPhase A7-Lite (XC7A35T, 512 MB DDR3). Ask the lab about a Kria KV260 / ZCU10x for final results
**ASIC:** Synopsys (VCS → DC → ICC2 → PrimeTime) through to GDSII, no tape-out
**Working thesis title:** *Design and ASIC Implementation of a Scalable RISC-V-Based Accelerator for Efficient Low-Bit LLM Inference*

> ⚠️ = known time sink · ✅ = gate (must pass before moving on)

---

## Part A — Understanding (Weeks 1–3)

### A1. LLM & Transformer fundamentals (Week 1)
- Tokens, embeddings, decoder-only transformer, attention (MHA/GQA), FFN (SwiGLU), RMSNorm, RoPE, LM head, sampling
- Prefill vs decode, KV cache
- Quantization basics: INT8/INT4, scales, groups, outliers
- Variants: MoE, Mamba/SSM, hybrids, and what all of them share
- **Hands-on:** run Qwen3-0.6B / SmolLM2 in PyTorch and llama.cpp; write a NumPy forward pass of one transformer layer that matches PyTorch
- ✅ Gate: you can explain one decode step end to end, and your NumPy layer matches PyTorch

### A2. LLMs on hardware & bottlenecks (Week 2)
- How CPUs/GPUs/accelerators execute LLMs: GEMM vs GEMV, data movement, memory hierarchy
- Roofline model; arithmetic intensity of each op
- **Hands-on:** analytical bytes/FLOPs per token for the model zoo; roofline on A7-Lite, a scaled ASIC config and a reference GPU
- Bottleneck list: weight streaming, KV cache, LM head, nonlinear ops, outliers
- ✅ Gate: bottleneck report with numbers; target bottleneck chosen

### A3. Literature review (Weeks 2–4)
- Focus: papers solving **the same bottleneck** (memory-bound low-bit decode) or directly useful to us
- Categories: quantization algorithms · low-bit/mixed-precision PEs · LUT-based GEMM · bit-serial · near-memory/PIM · weight compression/decompression · edge LLM accelerators (FPGA/ASIC) · RISC-V + accelerator SoCs · Mamba accelerators
- Also look for **open-source accelerators** usable as comparison baselines
- Output: comparison matrix (technique · where it acts · bit-width · accuracy · HW cost · platform · models · open-source?) and the gap statement
- ✅ Gate: gap + contribution approved by supervisor

---

## Part B — Requirements & Specifications (Weeks 4–5)

### B1. System requirements (what "good enough" means)
| Category | Example requirement (finalize with data from A2) |
|---|---|
| Functional | Runs ≥ 5 models end to end (dense, MoE-projected, Mamba) with correct output vs golden model |
| Performance | ≥ X× decode tok/s vs INT8 accelerator baseline; ≥ Y× vs pure RISC-V |
| Accuracy | ≤ Z% perplexity loss vs FP16 |
| Efficiency | Energy/token, effective bandwidth (GB/s) reported |
| FPGA | Fits XC7A35T with SoC; Fmax ≥ 100 MHz target |
| ASIC | Timing met at target freq; area/power reported; DRC/LVS clean GDS |
| Scalability | Tile count, array size, bit-widths parameterized; config via descriptors |
| Generality | Same bitstream runs all models in the zoo |

### B2. Leading technique candidate (confirm after A3)
Near-memory low-bit weight decoder on the DRAM → engine stream path (raises effective bandwidth, general across all linear layers and model families).

---

## Part C — Methodology: Design (Weeks 5–12)

### C1. System architecture (Week 5–6)
- Top-level SoC: RISC-V core, AXI4 interconnect, DDR3 (MIG), DMA, weight-stream path (★), matrix engine tiles, vector/special-function unit, buffers, perf counters, UART/GbE
- Memory map, data flow per layer, descriptor/command format, tiling strategy, KV cache layout
- **Python performance model** (cycle-approximate)
- Diagrams: SoC block diagram, dataflow diagram, memory map (thesis figures)

### C2. Microarchitecture & block specs (Week 6–7)
- One spec per block: function, interface, parameters, pipeline stages, FSMs, timing diagrams, register map, corner cases
- Microarchitecture diagrams per block (thesis figures)
- ✅ Gate: specs frozen before RTL

### C3. Golden model (Week 6–7, parallel)
- Bit-exact Python model of the full datapath and technique
- Generates test vectors for every block
- Accuracy evaluation across the model zoo

### C4. RTL (Weeks 8–12)
Order: weight-stream decoder ★ → matrix tile → vector unit → DMA/AXI/buffers → controller/descriptors → SoC integration (RISC-V + MIG)
- SystemVerilog, fully parameterized, vendor primitives wrapped (BRAM/DSP/SRAM) for FPGA ↔ ASIC portability
- Lint clean

### C5. Verification (Weeks 8–14, alongside RTL)
| Tier | Content | Status |
|---|---|---|
| **Tier 1 (mandatory)** | Self-checking SV testbenches per block driven by golden vectors; SVA on interfaces; directed + random tests; integration test (one full layer) | Required |
| **Tier 2 (target)** | UVM environment for key blocks (decoder, matrix tile): agents, scoreboard vs golden model, functional coverage, coverage closure report | Supervisor expects it, so do it if time allows |
| Verification plan doc | Features → tests → coverage items | Write early (cheap, strong thesis content) |

### C6. Software stack (Weeks 8–13, parallel)
- Model converter (HF → packed weights + descriptors)
- Bare-metal C firmware on RISC-V
- **Pure RISC-V LLM inference** (baseline)
- Host app: tokenizer, UART/GbE I/O, timing logs

---

## Part D — FPGA Prototype & Evaluation (Weeks 6, 12–17)

### D1. ⚠️ Early de-risk (Week 6)
MIG/DDR3 bring-up and **measured bandwidth** on the A7-Lite.

### D2. Bring-up
1. Pure RISC-V running inference (SmolLM2-135M) → **baseline B0**
2. Accelerator integrated → one GEMV → one layer → full model
3. Qwen3-0.6B (INT4 / our format)

### D3. Comparisons
| # | Configuration |
|---|---|
| B0 | Pure RISC-V |
| B1 | RISC-V + accelerator, INT8 (dequant-then-MAC style) |
| B2 | RISC-V + accelerator, INT4 group-wise |
| B3 | Alternative architecture(s): open-source published accelerator **or** small-scale rebuild (mixed-precision PE / bit-serial / LUT). Decide at this point |
| **Ours** | RISC-V + accelerator + proposed technique |
Plus a literature comparison table (other papers' reported numbers, normalized where possible)

### D4. Generality
Run the model zoo; models that don't fit on FPGA → software accuracy + validated performance-model projection.

**Metrics:** tok/s, time-to-first-token, energy/token, effective bandwidth, perplexity, LUT/FF/DSP/BRAM, Fmax.
- ✅ Gate: requirements in B1 met (or documented why not)

---

## Part E — ASIC Implementation to GDS (Weeks 16–20)

- Confirm PDK/library (e.g., SAED 32/28) and ⚠️ **SRAM macro availability**
- Flow: VCS (RTL/gate-level sim) → **DC** (synthesis, constraints) → **ICC2** (floorplan, power plan, placement, CTS, routing) → **PrimeTime** (STA with SPEF, power) → DRC/LVS → **GDSII**
- Formality equivalence check if licensed
- Deliverables: area/power/timing reports, **layout screenshots** (floorplan, placement, CTS, routed, final GDS), tile-scaling sweep (synthesis-level), projected performance for large models
- Physical-design requirements: setup/hold met at target freq, no DRC/LVS violations, utilization target, IR-drop check if available
- ✅ Gate: clean GDS + signoff reports

---

## Part F — Thesis (Weeks 18–22, but write continuously)

Conventional UTM structure (per Thesis Guideline):
1. **Introduction:** background, problem statement, objectives, scope, contributions
2. **Literature Review:** LLM inference, bottlenecks, comparison matrix of accelerators, gap
3. **Methodology:** requirements, architecture, microarchitecture, golden model, RTL, verification plan, software, FPGA and ASIC flows
4. **Results & Discussion:** FPGA results, architecture comparisons, generality across models, ASIC PPA, physical design, scaling, limitations
5. **Conclusion & Future Work**

**Figures to produce (start collecting from Week 1):** roofline, bottleneck breakdown, SoC block diagram, microarchitecture diagrams, dataflow/timing diagrams, verification environment diagram, coverage results, FPGA utilization, comparison charts, accuracy vs bits, scaling curves, layout screenshots.

**Lessons from FYP1:** fix every key number once and reuse it consistently; label every metric precisely; more diagrams, fewer paragraphs.

---

## Part G — Paper (after thesis, outline from Week 12)

- Venue to decide with supervisor (ISCAS, APCCAS, AICAS, ICECS, ISOCC, IEEE Access, TCAS-II brief)
- Core claim in one sentence; results from Parts D and E

---

## Timeline

| Week | Work |
|---|---|
| 1 | A1 fundamentals |
| 2 | A2 bottlenecks (+ start A3) |
| 2–4 | A3 literature review |
| 4–5 | B requirements + technique |
| 5–7 | C1–C3 architecture, microarchitecture, golden model |
| 6 | ⚠️ D1 DDR3 bandwidth test |
| 8–12 | C4 RTL |
| 8–14 | C5 verification (Tier 1, then Tier 2) · C6 software |
| 12–17 | D FPGA bring-up, comparisons, generality |
| 16–20 | E ASIC to GDS |
| 18–22 | F thesis (continuous) → G paper |

## ⚠️ Time sinks
1. MIG/DDR3 bring-up · 2. End-to-end LLM on FPGA (every op must work) · 3. Pure RISC-V baseline is very slow, so use SmolLM2-135M · 4. XC7A35T fitting SoC + accelerator · 5. UVM environment · 6. Building comparison architectures · 7. SRAM macros in ASIC flow · 8. P&R iterations to close timing

---

## Week 1 (starting today)
- [ ] Day 1: Transformer architecture end to end (embedding → layers → LM head), attention math
- [ ] Day 2: Prefill vs decode, KV cache, GQA, SwiGLU, RMSNorm, RoPE
- [ ] Day 3: Install PyTorch + Transformers; run SmolLM2-135M and Qwen3-0.6B; print layer shapes
- [ ] Day 4: Quantization basics (INT8/INT4, scales, groups, outliers)
- [ ] Day 5–6: NumPy forward pass of one decoder layer, matched to PyTorch
- [ ] Day 7: Summary notes + questions → start A2
