# BitSieve

**Activation-Steered Near-Memory Architecture for Bandwidth-Bound Large Language Model Decoding**

Final Year Project 2 · Universiti Teknologi Malaysia, Faculty of Electrical Engineering
Khalid Ahmed Elzubair Ahmed · Supervisor: Dr Arnidza Ramli

When a language model generates text one token at a time, every weight is read from DRAM once per token, so memory bandwidth sets the speed. BitSieve reads fewer weight bits: for each token it looks at the activation vector and decides, column by column, whether to read a weight column at 8 bits, at 4 bits, or not at all. The byte budget per token is fixed, so the speed is predictable.

![Target system on the KV260](diagrams/solid_v2/S1v2_SoC_KV260_F6.png)

*The target system. The status table below says which parts exist.*

## Status, 2 January 2027

| Part | State |
|---|---|
| Matrix engine (front-end, planner, 4 replay slices, 256 lanes, reduce) | RTL, bit-exact in simulation on real Qwen3-0.6B weights |
| Shared-fetch engine: one weight read for up to 4 tokens ([A5 draft](docs/A5_Shared_Fetch_Draft.md)) | RTL, bit-exact in simulation on real matrices; not in the board layer yet |
| LM head (screen, top-K, Gumbel noise, INT8 refine) | RTL, real 151 936-row head bit-exact in simulation |
| RISC-V control (PicoRV32, custom instructions, C firmware) | RTL, runs real layers in simulation |
| KV260 board layer (AXI-Lite, bus protection, C driver, Vivado scripts) | RTL and scripts, simulated only |
| Board run of the separate R2 design (one matrix, one token) | **measured**: 472 µs at 100 MHz without the host, 687 µs with it; ARM with 4 threads 339 µs |
| [`kv260_r3/`](kv260_r3/): faster core for that design | RTL, bit-exact in simulation; 12x fewer cycles [sim]. Vivado and board runs pending |
| Board run of Khalid's R4C design (same matrix, 150 MHz, 1 Jan 2027) | **measured**: core 26.41 µs, 59.97 µs for the full request; ARM with 4 threads 323 µs (5.4x) |
| [`kv260_r4/`](kv260_r4/): R4C plus read controls, to measure what steering saves | RTL, bit-exact in simulation; Vivado and board runs pending |
| Vivado timing and area of the blocks in `rtl/` | **not run yet** |
| Measured power | **not done yet** |
| Vector unit (attention, norms, softmax, KV cache) | number formats and golden model only, **no RTL** |
| ASIC flow | script for single blocks, not run |

So the hardware cannot generate a token by itself yet. The next step is R3 in Vivado and on the board: [`kv260_r3/README.md`](kv260_r3/README.md).

## Main results

[meas] = software on real weights, [sim] = simulation or cycle model, [est] = Yosys estimate.

**Quality, Qwen3-0.6B.** Reading 3 bits per weight with BitSieve gives a KL divergence of 0.216 to the full-precision model; dense INT4 at 4 bits gives 0.437 (WikiText-2 perplexity 38.4 and 48.5, full precision 32.5) [meas, [Run 6](research/reports/2026-12-05_Run6_PM_report.md)]. A finer INT4 format (group size 32, 4.25 bits) narrows the gap. In a second test it gives 0.354, the usual INT4 0.459 and BitSieve 0.247 [meas, [review](research/reports/2026-12-22_Review_Opus56.md)]. BitSieve reads 3 bits per weight but stores 8.

**These INT4 numbers are for plain rounding, a weak baseline.** With tuned codes on both sides and the first word kept exact, on 11 880 fresh predictions and the board's formats: 3.0 bits equals INT4 in quality (KL 0.095 and 0.101) at 1.19x its speed; 3.3 bits is 1.10x faster with 31 % less KL; 2.7 bits is 1.30x faster with 30 % more [meas, sim, [Run 52](research/reports/2027-01-02_Run52_AM_report.md)]. The plain codes of the board test: 2.7 bits 0.169, INT4 0.372.

**Speed, Qwen3-0.6B on the KV260, context 512** [sim, cycle model, assumed DDR efficiency]:

| Configuration | tok/s | Gain of the step |
|---|---|---|
| Dense INT4, INT8 head | 38.1 | |
| + two-pass LM head | 46.7 | 1.23x, helps any design |
| + column choice in the head | 52.4 | 1.12x |
| + column choice in the layers | **62.2** | 1.19x |

The column choice itself is worth **1.33x** (62.2 / 46.7). These numbers assume a vector unit that is not built and a DDR bandwidth that is not measured.

**One read, several tokens** (new, [A5 draft](docs/A5_Shared_Fetch_Draft.md)). Four tokens share one column choice and one byte budget. This needs 3.4 bits per weight for all four together, at slightly better quality than 3.0 bits for one token today (KL 0.176 and 0.206 on WikiText) [meas, [Run 47](research/reports/2026-12-29_Run47_PM_report.md)].

| Qwen3-0.6B, one DDR4 channel, context 512 [sim] | today | 4 tokens per read |
|---|---|---|
| Reading the prompt | 75 tok/s | **309** |
| Four users at once, total | 62 | **165** |
| One user, next tokens guessed from the text so far | 62 | **111** on average (72 for free writing, 155 for rewriting a text); **128** with the word-cluster LM head and the budget for guess passes, at today's quality |

**Against a tuned INT4 that shares its reads too** the column choice itself is worth less. At equal quality on one channel: 18 % with one token per pass, **14 % for one user with guessed tokens (120 against 106 tok/s)**, 3 % for a prompt, 1 % for four users. With 8 units the plain 4-bit read is 2 to 6 % faster [meas, sim, [Run 53](research/reports/2027-01-02_Run53_PM_report.md)]. The faster settings in the table have a higher KL than a tuned INT4. The engine has both modes.

The [word-cluster LM head](research/reports/2026-12-31_Run49_AM_report.md) reads about 100 to 165 of the 594 word tiles per pass. The words of the text so far mark tiles that must not be missed. The top word changes at 0.03 to 0.05 % of the positions, and the KL rises by 0.004 (four tokens per pass) to 0.013 (one) [meas]. For one user only.

In a pass with guesses, wrong guesses are thrown away. So such a pass needs 3.0 instead of 3.4 bits per weight, and guesses that are probably wrong count half in the column choice ([Run 50](research/reports/2027-01-01_Run50_AM_report.md)). KL per word on 16 real answers: 0.077, today's engine 0.078 [meas].

While the prompt is read, the early layers get more bits (4.6) than the late ones (2.2), and from layer 21 on only K and V are computed: 261 → 309 tok/s at the same or lower KL of the answer, on prompts up to 690 tokens ([Run 51](research/reports/2027-01-01_Run51_PM_report.md)).

![Shared-fetch engine](diagrams/daily/A5_1_Shared_Fetch_Engine_F6.png)

**Size** [est]: the engine with the LM head needs roughly 65 000 of the 117 000 LUT on the KV260, about 10 000 of them as LUT RAM. The four lane blocks are half of it. The vector unit still has to fit. Vivado will give the real number.

## Try it

```bash
# RTL lint, then the board-layer regression (about 3 min)
python3 -m pip install verilator==5.54.0
bash scripts/lint.sh
bash sim/2026-12-24_board_shell/run.sh quick

# shared-fetch engine, planted faults included (about 5 min)
bash sim/2026-12-29_arch1_rtl/sv/run.sh
bash sim/2026-12-30_run48_cluster_head/sv/run.sh

# golden-vector regression of the engine (Icarus Verilog), parts 1 to 5
sudo apt-get install iverilog
PART=2 bash scripts/ci_sv.sh

# model weights, only for the quality studies and the real LM-head vectors (1.5 GB)
bash scripts/get_qwen3.sh
```

## Where things are

| Folder | Content |
|---|---|
| [`docs/`](docs/) | [architecture specification A3](docs/A3_BitSieve_Architecture_Spec.md), [A4 several units](docs/A4_BitSieve_NearMemory_Draft.md), [A5 shared fetch](docs/A5_Shared_Fetch_Draft.md), glossary, [comparison with the ChatGPT repo](docs/COMPARISON_CHATGPT_REPO.md) |
| [`rtl/`](rtl/) | SystemVerilog; `rtl/board/` is the KV260 layer |
| [`sw/`](sw/) | C driver and board program |
| [`fpga/`](fpga/), [`asic/`](asic/) | Vivado and Design Compiler scripts |
| [`sim/`](sim/) | one folder per study: scripts, vectors, results |
| [`model/`](model/) | golden bit-exact model, accuracy models, cycle model |
| [`research/`](research/) | reports of each run, backlog, log |
| [`diagrams/`](diagrams/) | draw.io figures and PNGs |
| [`reports/`](reports/) | PDFs |

## How it works

1. **Choose.** A histogram of the activation magnitudes picks exactly the N largest columns for each precision. [S4](diagrams/solid_v2/S4v2_Tiering_KV260_F5.png)
2. **Store by bit plane.** Each weight is a 4-bit value plus a 4-bit residual in a separate place, so precision is just which planes are read. [S5](diagrams/solid_v2/S5v2_DRAM_Layout_KV260_F2.png)
3. **Plan once, replay per tile.** The choice becomes a list of DRAM bursts that is reused for every 1 024 rows. [S6](diagrams/solid_v2/S6v2_Replay_KV260_F4.png)
4. **Compute without multipliers.** Each lane selects 0, x, 2x or 3x, shifts and adds. Four DSPs per slice apply the group scales. [S7](diagrams/solid_v2/S7v2_Lane_Scale_F6.png)
5. **Control from RISC-V.** Four custom instructions and a 32-byte descriptor per matrix. [S8](diagrams/solid_v2/S8v2_ProgModel_KV260_F6.png)

## Claims of the thesis

| # | Claim |
|---|---|
| C1 | Per-token, per-column precision choice with an exact byte budget, made in hardware next to the memory controller |
| C2 | Nested {8, 4, skip} tiers without midpoint bias |
| C3 | Byte budgets per matrix, computed offline and carried in the descriptor |
| C4 | Plan once, replay per tile: DRAM time falls with the bytes read |
| C5 | Multiplier-free lanes, RISC-V control, hardware bandwidth counters |

Closest work, used as baselines: [GRINQH](https://arxiv.org/abs/2606.23419), [SpAx](https://arxiv.org/abs/2610.02598), [BitNest](https://arxiv.org/abs/2610.02800), [TEAL](https://arxiv.org/abs/2408.14690), [Any-Precision LLM](https://arxiv.org/abs/2402.10517), [MatQuant](https://arxiv.org/abs/2502.06786).

## Platform

AMD Kria KV260 (XCK26, 4 GB DDR4-2400, four 128-bit HP ports, 250 MHz target) · PicoRV32 · Synopsys flow for the ASIC part, no tape-out · Qwen3-0.6B, with GPT-2 124M for the early studies. The MicroPhase A7-Lite is a secondary board.
