# KV260 platform estimate (5 Dec 2026, chat session; feeds A3.1)

Run it with `python3 estimate.py`. It writes `results.json`. Every output is an **estimate**.

**Inputs**
- Qwen3-0.6B shapes: 440.4 M linear-layer parameters and 155.6 M tied embedding (config.json).
- DDR4-2400 ×64 peak: 19.2 GB/s (K26 data sheet).
- Dense efficiency: 84.5 %, measured by Li et al. on a KV260 (arXiv 2502.10659).
- 4 AXI HP ports × 128 b × 250 MHz = 16 GB/s.
- Sparse-plan DRAM efficiency: from Run 3 (Ramulator 2.1, DDR4 ×64, bank-group map; simulated).
- Attention: 512-token context, INT8 KV.

**Results (estimate)**
- Qwen3-0.6B, weight streaming only:
  - dense INT4 + INT8 LM head: 42.1 tok/s;
  - BitSieve B = 2 + INT8 LM head: 57.9 tok/s;
  - BitSieve B = 2 + 4-bit-average LM head: 80.6 tok/s.
- Front-end exposure per group (B = 2):
  - serial (A3.0): 11–42 %;
  - pass 1 at 4 columns/cycle with pass 2 + plan overlapped (A3.1): 1.0–5.8 %.
- Attention at 512 context: 14.7 ms per token with a 16-MAC/cycle VU, 1.8 ms with 128 MAC/cycle.

**Caveats:** weight streaming only, no queueing model, and the HP-port latency is ignored. The cycle-level model (backlog) replaces these numbers.
