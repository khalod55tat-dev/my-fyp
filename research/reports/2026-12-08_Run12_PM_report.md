# BitSieve Run 12 · 2026-12-08 · PM · Pre-RTL verification kit: STREAM, top-K tracker, randomised AXI back-pressure

## Summary

- **The RTL now has a test bench to drop into.** A reusable AXI read-slave BFM for the 4 HP ports (random ARREADY, latency, RVALID gaps and RREADY, protocol checks, fault injection) drives clocked SystemVerilog testbenches for the 4-slice read path, the STREAM descriptor and the LM-head top-K tracker. The regression gives **138 PASS** in Icarus 12, bit-exact against the golden model, under every back-pressure profile. **All 7 planted faults FAIL**, as they should [sim].
- **Design error found in the top-K tracker (A3 §6.6).** The reduce output y_int is not the logit, because logit = s_x·S_i·y_int/16 with a per-row FP16 super-scale S_i. Ranking by y_int, as A3 says, puts the FP argmax outside the top-128 at 0.8 % of positions (2.7 % at K = 32) and raises two-pass KL by 21 % [meas, real Qwen3-0.6B head, 768 positions].
- **Fix adopted: one super-scale for the LM head's screen planes.** y_int then ranks exactly, so the tracker needs no S_i stream and no FP multiplier. The cost is +1.2 % weight error and +0.3 % KL (0.00731 vs 0.00729), with 100 % recall [meas]. A fallback fp32 key (fp32(y_int)·S_i) is also specified and matches the exact ranking on 768/768 positions.
- **Tracker sized on real screens:** 517 mean / 612 max replacements per token, not the ≈ 900 that A3 estimated. An 8-entry insert FIFO and ≤ 8-cycle heap inserts keep the reduce stalls (≤ 3.2 k cycles) inside one tile period [sim].
- **STREAM contract fixed:** read k goes to slice k mod 4, each slice has 2 × 256 B of staging, and the VU drains reads in order (cut-through). Efficiency is 0.88 / 0.91 / 0.91 of 64 B/cycle with 1 / 2 / 4 slots under random latency. Short streams lose to start-up latency, so one STREAM descriptor should cover a whole layer's K or V [sim].

## What I did
All code is in `sim/2026-12-08_run12_verif_kit/` (README gives the commands); the golden-model additions are in `model/golden/bitsieve_a3.py`.

1. **Golden model** (A3.1 model from Run 8, extended):
    - `agu16()`: the real 16-beat HP reads (A3 §6.3, Run 9 rule). It is cross-checked against the Run-8 `agu.hex` pieces of all 7 cases.
    - STREAM mode: `stream_descriptor()`, `stream_reads()`, `stream_fifo()` (descriptor mode 2, with the reorder contract).
    - top-K tracker: `topk_key()` (uniform-S key, or the fp32 fallback), `topk_reference()`, and a timed behavioural `topk_tracker()` (fill + heapify, 4-wide pre-filter, insert FIFO, heap service time). It equals the reference sort in every run.
2. **Real data** (`capture.py`, 38 s): FP Qwen3-0.6B final-norm h at 768 positions (every second position of WikiText-2 windows 24–31 and numpy code windows 4–7), and the layer-13 q/K/V of one window.
3. **LM-head ranking study** (`head_tracker.py`, about 2 min):
    - the real tied head quantised in the hardware scale format;
    - an N3.0 screen with the golden front-end on INT8 x, then INT8 refinement of the K rows;
    - four pass-1 rankings: E (exact S_i·y_int), F (fp32 key), N (y_int only, A3 as written), U (uniform super-scale head).
4. **Tracker timing** (`tracker_timing.py`): 16 real screens, K = 128 / 32, FIFO depth 4–32, heap insert 8 or 16 cycles, tiles 6 443 cycles apart (Run-10 N3.0 screen).
5. **Vectors** (`gen_vectors.py` → `vectors/`, format `vectors/FORMAT_RUN12.md`):
    - `engine_axi16/` for the 7 Run-8 cases;
    - `stream_syn` (37 reads, start not 4 KB aligned), `stream_realK` (real layer-13 K cache, INT8), `stream_long` (256 KB);
    - `topk_real` / `topk_real_rowS` (one real token, 151 936 rows);
    - `topk_ties` / `topk_ties_rowS` (heavy ties, ±2^35, the FP16 subnormal floor).
6. **SystemVerilog** (`sv/`):
    - the BFM `axi_rd_bfm.svh`;
    - `tb_engine_axi.sv` (clocked 4-slice read path with STALL_SCALE, forced-assignment mode);
    - `tb_stream_axi.sv` (staging + in-order VU drain);
    - `tb_topk.sv` (an independent key transform, tie rule and selection);
    - `run_sv.sh`, the regression (about 40 min on 1 CPU).
7. **Figures:** R12.1 (F6) and solid S6 redrawn in F4. Charts R12.2–R12.4.

## Results
**1. LM-head pass-1 ranking** [meas; real Qwen3-0.6B tied head, FP layers, N3.0 screen, INT8 refine of the K rows; 512 wiki + 256 code positions]

| Pass-1 ranking | KL K = 128 (wiki / code) | FP argmax missed, K = 128 / 32 | overlap with exact set |
|---|---|---|---|
| E exact S_i·y_int | 0.00729 (0.00868 / 0.00450) | 0 % / 0 % | 100 % |
| F fp32 key (fallback) | 0.00729 — identical to E | 0 % / 0 % | 100 % |
| N y_int only (A3 as written) | 0.00880 (+21 %) | 0.8 % / 2.7 % | 68 % |
| **U uniform super-scale (adopted)** | **0.00731 (+0.3 %)** | **0 % / 0 %** | 98 % |
| screen only (no pass 2) | 0.0277 | — | — |
| full INT8 head (64 positions) | 0.0045 | — | — |

- Why N fails: the row super-scales S_i differ by 1.9× (p99/p1) on this head, which is enough to reorder the candidates near the K-th place.
- Why U is cheap: one S for the whole matrix still leaves the per-(row, group) 8-bit s8 free. Only 0.4 % of s8 values fall below 16, none clamp at 1, and the weight error rises from 6.47e-5 to 6.55e-5 (relative energy) [meas].
- Caveat: the KL is for the head alone (FP layers); Run 10 showed that end-to-end KL is dominated by the layers.

**2. Tracker timing** [sim, behavioural model on 16 real screens; every run equals the reference sort]

| Setting (uniform-S key, K = 128) | candidates | replacements | reduce stall cycles / token (mean / max) |
|---|---|---|---|
| FIFO unbounded, 8-cycle insert | 1 174 | 517 / 612 | 0 (FIFO peaks at 896 entries) |
| FIFO 4 / 8 / 16 / 32, 8-cycle insert | 524–587 | 517 / 612 | ≈ 2 830 / ≤ 3 176 |
| FIFO 16, 16-cycle insert | 555 | 517 / 612 | 5 743 / 6 426 (close to a 6 443-cycle tile) |
| K = 32, FIFO 16 | 190 | 150 / 190 | 881 / 995 |

The replacements stop after about 20 of the 149 tiles (Figure R12.3a): Qwen3's high logits sit in low token ids, so the tracker is nearly idle for most of the head. The stalls all fall in the first tiles and stay below one tile period, so they are hidden behind the next tile's replay.

**3. Clocked AXI testbenches** [sim, Icarus 12; a randomised stress BFM, not a model of the KV260 PS/DDR]

| Test | Runs | Result |
|---|---|---|
| `tb_engine_axi`: 7 cases × {nominal, harsh} × 3 seeds + ideal + O = 4 | 56 | all PASS, bit-exact (AR list, beats, RLAST, acc, partial y, y) |
| `tb_stream_axi`: 3 cases × 2 profiles × 3 seeds + staging sweep | 78 | all PASS |
| `tb_topk`: 4 cases | 4 | all PASS |
| Planted faults (swap beats, flip a bit, early RLAST, wrong tie rule) | 7 | all FAIL (as required) |

- Engine port utilisation (real cases): ideal 90–96 %, nominal 81–87 %, harsh 38–41 %. **With 4 outstanding reads it falls to 41–45 % (nominal)**, which independently supports Run 9's 16-outstanding rule. The small synthetic cases (2 groups) only reach 48 % even when ideal, because 2 units cannot fill 4 slices.
- STREAM on 256 KB (words/cycle, 1.0 = 64 B/cycle):

| Staging slots per slice | 1 | 2 | 4 |
|---|---|---|---|
| fixed latency 280 ns | 0.98 | 0.98 | 0.98 |
| nominal (160–640 ns, light gaps) | 0.88 | 0.91 | 0.91 |
| nominal, VU ready 90 % | 0.83 | 0.87 | 0.86 |
| jitter 80–1 600 ns | 0.63 | 0.64 | 0.65 |

- Short streams pay the start-up latency: 16 KB (one kv head at context 128) reaches only 0.59–0.62 with the nominal profile.
- Real K-cache case: the INT8 K with an FP16 scale per (position, head) gives attention scores within 1.9 % of FP (max relative) [meas, one head].

![R12.2](../../sim/2026-12-08_run12_verif_kit/R12_2_head_ranking.png)

## Design changes
A3 was edited in these sections: version line, §4, §6.4, §6.6, §7.1, §8, §10, §11 and §12. The changes are in the project and in the repo `docs/`.

- **§4 / §8, LM-head rule:** one super-scale for the head's screen planes; the row-major pass-2 copy keeps its per-row S_i.
- **§6.6, tracker:**
    - key {y_int + 2^35, ~row}, so equal keys go to the lower row;
    - a fill phase plus one heapify (448 cycles);
    - a 4-wide pre-filter, an insert FIFO of 8, and a BRAM min-heap with ≤ 8 cycles per insert;
    - the fp32 key is kept as a documented fallback.
- **§6.4 / §7.1, STREAM:**
    - fields: w1 = n_reads (32 b), w2 = start (256-B aligned), w5[31:16] = VU consumer id;
    - read k → slice k mod 4;
    - 2 × 256 B staging per slice, with an in-order, cut-through drain;
    - one descriptor per layer's K (or V) for all kv heads.
- **§10:** the Run-12 kit and regression. **§11:** items 2 and 4 updated.
- **Rejected:** ranking y_int with per-row S_i (the A3.1 text); 16-cycle heap inserts; 1 staging slot.

## New in this run

- **Qrita** (Park, Kim, Cheung, Stoica; arXiv 2602.01518, 2026). Pivot-based top-k and top-p for GPUs: it truncates by a Gaussian sigma bound, then searches pivots. It is deterministic with duplicate values, and it is the default Triton sampler in vLLM. Why it matters: it confirms that sampling only needs a small candidate set and a well-defined tie rule. Our tracker defines both in hardware (lower row wins), so top-p can run on the VU over the 128 refined logits. https://arxiv.org/abs/2602.01518
- **SonicSampler** (Ponnusamy, Sahni, Wang, Dao; arXiv 2607.20475, May 2026). Fused sampling kernels with a **hierarchical two-stage top-k** that exploits the low entropy of LLM outputs (up to 10× faster than top-k baselines). Why it matters: it is independent support, on GPUs, for our two-stage head (cheap screen → small exact set). Our real data shows the same low-entropy effect: tracker inserts stop after about 20 tiles. https://arxiv.org/abs/2607.20475
- **GarageWorks** (Yoshii, Argonne; arXiv 2610.15925). One cocotb testbench runs unchanged in RTL simulation and on an FPGA (Alveo V80), through a small synthesizable AXI dispatcher. Why it matters: at Week-6 bring-up the Run-8/12 vector cases could run on the KV260 itself with the same scoreboard. Added to the backlog. https://arxiv.org/abs/2610.15925
- Re-used: CGRA4ML (randomised AXI back-pressure testbenches, https://arxiv.org/abs/2408.15561), which motivated this run's BFM.

<!-- FIGURES -->

## What I need from Khalid

- **Confirm the LM-head rule before RTL:** the head's screen planes use one super-scale for the whole matrix. The tracker then compares the 36-bit y_int directly, with no S_i stream and no FP multiplier. The fallback is an fp32 key with 4 FP multipliers and a 2 KB S_i read per tile.
- **Simulator choice** (still open from Run 8): the testbenches are plain SV-2012 and pass in Icarus 12. They should run as they are in xsim; please tell me if you will use xsim, VCS or Questa, and I will add a run script for it.
- Earlier open requests still stand (INPUTS.md): the Run-9/10/11 spec confirmations, the thesis context length, the full WikiText-2, and the Vivado version.

## Next steps

- **Next run (Run 13, 9 Dec AM):**
    - the two-pass head follow-ups: (a) sampling quality over the top-128 (top-p / temperature against the INT8 head), and (c) an A7-Lite head without the row copy;
    - a Verilator/GitHub-Actions CI job for `run_sv.sh` (short profile);
    - solid redraw: S8 programming model → F6.
- Before 12 Dec: bit-exact VU op formats (RMSNorm, quantise, RoPE, softmax block), so that a token-level vector case is possible.

## Sources

- Qrita: https://arxiv.org/abs/2602.01518
- SonicSampler: https://arxiv.org/abs/2607.20475
- GarageWorks: https://arxiv.org/abs/2610.15925
- CGRA4ML: https://arxiv.org/abs/2408.15561
- AMD Zynq UltraScale+ HP-port traffic shaping (issuing capability ≤ 16): https://xilinx-wiki.atlassian.net/wiki/spaces/A/pages/688128001/Traffic+Shaping+of+HP+Ports+on+Zynq+UltraScale
- Repo: https://github.com/khalod55tat-dev/my-fyp (folder `sim/2026-12-08_run12_verif_kit/`)
