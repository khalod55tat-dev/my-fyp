# BitSieve Run 11 · 2026-12-08 · AM · VU and inter-matrix time: the full decode-token time on the KV260

## Summary
- **First full-token time.** Engine (Run-9 cycle model, real Qwen3-0.6B plans) + VU passes + attention + KV append + firmware + LM head. The thesis point (N3.0 + two-pass head) runs at **57.9 tok/s at context 512**, against 38.1 for dense INT4 + INT8 head (**1.52×**) and 46.8 for dense INT4 + INT4 head (1.24×) [sim]. The engine-only figure of Run 10 was 64.8.
- **Design problem found.** A3.1 reads the KV cache through S_AXI_HPC0, one port at 4 GB/s. At context 512 attention then takes 7.5 ms per token (33 % of the token), and the thesis point falls to 42.8 tok/s [sim].
- **Fix adopted: KV stream mode.** The engine is idle during attention, so its 4 HP ports stream K and V into the VU at 64 B/cycle (mode 2 = STREAM, the code M2 left free). Attention drops to 1.9 ms and the token rises to 57.9 tok/s. The four smaller fixes together add only 2 % (descriptor prefetch, VU-filled histogram, tile-streamed VU work, command queue).
- **VU sizing confirmed: 128 INT8 MAC/cycle and 16 element lanes.** With INT8 KV and GQA 2, the 4 ports deliver exactly 128 MAC/cycle of work, so 256 MACs gain nothing and 64 MACs lose 9 % at context 512 [sim].
- **Honest limit.** BitSieve does not reduce KV bytes, so the speed-up shrinks with context: 1.57× at 128, 1.40× at 2048 and 1.30× at 4096 (vs dense INT4 + INT8 head) [sim]. A SparQ-style |q|-channel selection on the K cache would extend C1 to attention; it is added to the backlog.

## What I did
1. **Engine times per matrix.** I re-captured the Run-9 activations (8 decode tokens, 2 prompts; `sim/2026-12-07_run9_cycle_model/capture.py`). Then I ran the Run-9 cycle model per matrix for D4 / N3.0 / N3.5 / S2.5, in three engine variants (A3.1; descriptor prefetch; prefetch + VU-filled histogram). Script: `sim/2026-12-08_run11_vu_token/engine.py`. It reproduces Run 9 exactly: 14.59 / 11.59 / 13.29 / 9.85 ms of layers.
   - `model/cycle/bitsieve_cycle.py` gained two options, `desc_prefetch` and `hist_fused` (default off), and now returns the per-tile reduce end times.
2. **New VU and token model: `model/cycle/bitsieve_vu.py`** (op-level, one formula per pass). It covers:
   - every firmware step of A3 §7.4: RMSNorm, quantise, final y scale, q/k head norms, RoPE, KV append, attention (K stream + QK + exp, V stream + AV, normalise), residual adds, SiLU·mul, the final norm and the head pass 2;
   - the KV-stream bandwidth from port count, outstanding reads and latency;
   - PicoRV32 cost per command;
   - optionally, tile-streamed post-processing.
3. **Experiments** (`study.py` → `results.json`, `tables.md`; charts R11_2–R11_6):
   - E1: configurations, A3.1 vs fixed;
   - E2: the fix ladder;
   - E3: context 128–4096 for both KV paths;
   - E4: VU sizing (E × M);
   - E5: KV INT8 vs INT4 (time only);
   - E6: scratchpad peak;
   - E7: A7-Lite.
4. **Figures:** R11.1 (F6) and S4 v2 (F5 + F3-style histogram of a real Qwen3 activation, scanned by the golden model).
5. **Literature check** on decode attention and KV traffic (below).

## Results
**Full token, Qwen3-0.6B, context 512** [sim: cycle-level engine on real plans + op-level VU; parameters in `sim/2026-12-08_run11_vu_token/README.md`]

| Layers + head | engine only | A3.1 VU (KV via HPC0) | Run-11 VU |
|---|---|---|---|
| Dense INT4 + INT8 head | 40.9 | 30.9 | 38.1 |
| Dense INT4 + INT4 head | 51.1 | 36.4 | 46.8 |
| N3.0 + INT8 head | 46.6 | 34.1 | 43.0 |
| **N3.0 + two-pass head** | 64.8 | 42.8 | **57.9** |
| S2.5 + two-pass head | 73.1 | 46.2 | 64.4 |

Where the N3.0 token goes (17.3 ms), with the Run-11 VU:

| Part | Time |
|---|---|
| Engine layers | 11.35 ms |
| LM head | 3.84 ms |
| Attention | 1.90 ms |
| VU element-wise | 0.17 ms |
| Firmware | ≈ 0 |

![ladder](../../sim/2026-12-08_run11_vu_token/R11_2_ladder.png)

**Fix ladder** (cumulative, N3.0 + two-pass, tok/s):

| Step | tok/s |
|---|---|
| A3.1 | 42.8 |
| + descriptor prefetch | 42.8 |
| + VU-filled histogram | 43.2 |
| + tile-streamed VU | 43.5 |
| + command queue | 43.7 |
| **+ KV via the 4 HP ports** | **57.9** |

The dense baselines get the same VU, so the comparison stays fair: dense INT4 + INT8 head goes from 30.9 to 38.1.

![context](../../sim/2026-12-08_run11_vu_token/R11_3_context.png)

**Context sweep** (KV via 4 HP ports):

| Context | Attention (ms/token) | N3.0 + 2P (tok/s) | Dense INT4 + INT8 head (tok/s) | Speed-up |
|---|---|---|---|---|
| 128 | 0.50 | 63.0 | 40.2 | 1.57× |
| 512 | 1.90 | 57.9 | 38.1 | 1.52× |
| 1024 | 3.76 | 52.3 | 35.5 | 1.47× |
| 2048 | 7.49 | 43.8 | 31.4 | 1.40× |
| 4096 | 14.95 | 33.0 | 25.4 | 1.30× |

With KV via HPC0 (A3.1), the speed-up falls to 1.12× at 4096 [sim].

**VU sizing** (heat map R11_5): MAC count is what matters.

| Context | M = 32 | M = 64 | M = 128 | M = 256 |
|---|---|---|---|---|
| 512 (tok/s) | 44.0 | 52.4 | 57.9 | 57.9 |
| 2048 (tok/s) | 22.3 | 33.2 | 43.8 | 43.8 |

The element lanes E barely matter (E = 4 → 56.5; E = 64 → 58.3 at context 512).
- INT4 KV gains nothing at M = 128 (+0.2 %): the array is then MAC-bound.
- With M = 256 it gains +5.7 % at context 512 and +32 % at 4096 [sim, time only; accuracy not tested].

**Scratchpad** [est]:
- Buffering the scores of all heads needs 30 KB at context 512, 47 KB at 1024 and 142 KB at 4096.
- Online softmax in 256-position blocks stays at 29 KB at any context.
- The binding buffer is the gate;up output: 6144 × 4 B.

**A7-Lite** (Qwen3 for comparison, 16-MAC VU at 100 MHz):
- Attention is MAC-bound: 36.9 ms per token at context 512.
- N3.0 + INT8 head: 4.0 tok/s at context 512, 4.4 tok/s at 128.

**Caveats**
- The VU is an op-level model with [spec]/[est] parameters, not RTL. It ignores scratchpad port conflicts between the engine reduce and the VU.
- The HPC0 path is modelled at its full 4 GB/s. HPC traffic also crosses the CCI-400, so the A3.1 attention time is, if anything, optimistic.
- KV INT8 accuracy is assumed, not measured.
- Engine times come from 8 real tokens of 2 prompts (Run 9).
- Run-10 quality numbers are unchanged: this run is time only.

## Design changes (A3 edited: version line, §3, §3.1, §6.1, §6.4, §7.1, §7.4, §9, §11, §12; project and repo `docs/`)
- **KV stream mode (§3, §6.4, §7.1):** VU bulk reads (K/V streams, LM-head pass-2 rows) go through the engine's HP0…3.
  - A descriptor with mode = 2 (STREAM) reads a contiguous region split over the 4 slices, and the routers send its beats to a 64-B/cycle VU FIFO.
  - HPC0 keeps only small traffic: KV append writes and the norm γ vectors.
- **VU (§3.1):**
  - E = 16 element lanes, M = 128 INT8 MAC/cycle (confirmed);
  - a VU command queue (one command list per layer from the PicoRV32);
  - tile-streamed post-processing of qkv and gate;up outputs;
  - online softmax in 256-position blocks;
  - **scratchpad 32 → 64 KB**.
- **§6.1 option `hist_fused`:** the VU quantise pass fills the 15-bin histogram, so pass 1 leaves the critical path (−0.2 ms per token).
- **§7.4 firmware:** step 0 (command list), steps 1 and 3 updated. **§9:** full-token table and the context dependence.
- Rejected:
  - M = 256 with INT8 KV (no gain);
  - E > 16 (< 1 %).
- Datapath of the lanes unchanged.

## New in this run (papers)
- **SparQ Attention** (Ribar et al., ICML 2024). It takes the top-r components of |q|, fetches only those K dimensions to approximate the scores, then fetches full K/V for the top-k positions only. The paper reports up to 8× less attention data transfer.
  - Why it matters: this is BitSieve's C1 rule (per-token channel choice by activation magnitude) applied to the K cache, plus a two-pass refine like our LM head.
  - It is the natural way to stop the speed-up from shrinking with context. Added to BACKLOG.
  - https://arxiv.org/abs/2312.04985
- **Quest** (Tang et al., ICML 2024). It keeps per-page min/max keys and loads only the top-k KV pages for each query.
  - Why it matters: page-granular selection fits DRAM bursts better than per-position selection. It is the coarse-grained alternative for our KV stream.
  - https://arxiv.org/abs/2406.10774
- **PD-Swap** (Zhang et al., UC Irvine). BitNet 0.73B on a **KV260** with partial reconfiguration between prefill and decode.
  - In decode, attention is "the dominant bottleneck". The authors remap the 4 HP ports (2 for K, 2 for V) for ≈ 2× decode bandwidth: 27.8 tok/s at 128 tokens, ≈ 11.1 tok/s at 2048.
  - Why it matters: independent support, on the same board, for this run's KV-stream-mode decision and for the context dependence. It is also a KV260 baseline row.
  - https://arxiv.org/abs/2512.11550
- **FOSCAR** (Zhuang et al., Together AI / Univ. of Sydney). Decode attention over 2-/4-bit KV caches on H100/B200, with per-group scales and offsets folded into the matrix-product inputs/outputs; 2.3–3.4× over BF16 FlashInfer.
  - Why it matters: GPU-only, but the scale-folding idea is how an INT4 KV cache would avoid per-value rescaling in our VU (relevant only if M = 256).
  - https://arxiv.org/abs/2611.09722

<!-- FIGURES -->

## What I need from Khalid
- **Confirm the Run-11 spec changes before RTL starts** (A3 §12):
  - KV stream mode (the VU reads K/V and the pass-2 rows through the engine's 4 HP ports; descriptor mode 2 = STREAM);
  - scratchpad 64 KB;
  - VU command queue;
  - online softmax in 256-position blocks;
  - the optional VU-filled histogram.
- **Which context length the thesis quotes tok/s at.** I suggest 512 as the headline, with the 128–4096 sweep (R11.3) next to it, since the speed-up depends on it (1.57× → 1.30×).
- Still open from earlier runs (INPUTS.md): the Vivado version and SD card; the full WikiText-2 upload; confirming the Runs 8–10 spec changes and the two-pass head.

## Next steps
- **Next run (PM):** the top open BACKLOG item before RTL, **testbench upgrades**:
  - randomised AXI valid/ready back-pressure in the Run-8 testbenches;
  - a token-level vector case (one layer's 4 matrices chained through the VU ops of `bitsieve_vu.py`'s step list);
  - golden vectors for the new STREAM descriptor.
- Then: the two-pass head follow-ups (top-K tracker in the golden model).
- Solid redraw: **S6 replay → F4** next.
- Week-2 digest: Saturday 12 Dec, PM run.

## Sources
- SparQ Attention: https://arxiv.org/abs/2312.04985
- Quest: https://arxiv.org/abs/2406.10774
- PD-Swap (KV260): https://arxiv.org/abs/2512.11550
- FOSCAR: https://arxiv.org/abs/2611.09722
- Li et al., KV260 dense W4 decoder (16.2 GB/s sustained, used for the DRAM model): https://arxiv.org/abs/2502.10659
- Run-9 cycle model and Run-10 head results: repo `sim/2026-12-07_run9_cycle_model/`, `sim/2026-12-07_run10_lm_head/`
