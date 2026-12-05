<div style="background:#0d6f8c;color:#fff;padding:16px 18px;margin-bottom:10px">
<div style="font-size:11pt">FYP2 · Khalid Ahmed Elzubair Ahmed · UTM FKE · supervisor Dr Arnidza Ramli</div>
<div style="font-size:28pt;font-weight:bold;margin-top:6px">BitSieve: everything so far</div>
<div style="font-size:13pt;margin-top:4px">Activation-Steered Near-Memory Architecture for Bandwidth-Bound Large Language Model Decoding</div>
<div style="font-size:11pt;margin-top:6px">29 November – 5 December 2026 · compiled 5 December 2026</div>
</div>

## Contents
| Part | What | Pages |
|---|---|---|
| Cover | This index, the build order for next week, the research digest and open requests | 1–2 |
| A | **Solid architecture set S1–S10** (new): SoC, data movement, engine, tiering, layout, plan/replay, lane, programming model, toolflow, byte budget | 3–13 |
| B | **A3 architecture specification** (new): the implementation baseline, consolidating A2 + Day 1 – Run 4 | 14–19 |
| C | Day-1 report (29 Nov), in full | 20–28 |
| App. | History: the A2 figure set (Arch1–2, Ckt1–5) and the first proposal (Fig 1–7), both superseded | 29–43 |

The PDF has bookmarks for every part. Every number is labelled **[meas]** (measured in software on real weights), **[sim]** (simulated) or **[est]** (estimate).

## Build order for next week (suggestion)
1. **Front-end** (S4): abs → log-bin → histogram → scan → tier map. Check it against `budget_masks_hw()` on golden vectors.
2. **Planner, coalescer and Plan RAM** (S6): compare the entry list with the golden `plan()`.
3. **Replay AGU + 4 KB splitter + AXI read master** (S5, S6), tested against an AXI memory model in VCS.
4. **Router, operand bus, 64 lanes and the scale stage** (S7). The first unit test is S7(c).
5. **FSM, descriptor fetch, PCPI unit and monitor counters** (S3, S8).
6. **SoC on the A7-Lite** (S1) with the MIG. Week-6 board tests: STREAM bandwidth, t_issue → Θ, the address map and the dense INT4 baseline.

The VU starts as firmware (slow but correct) for SmolLM2-135M bring-up; the hardware VU comes after the engine works.

## Research digest (details in each run's PDF and in the project LOG)
| Run | Date | Topic | Key result | Design change |
|---|---|---|---|---|
| Day 1 | 29 Nov | Real-weight validation on GPT-2 124M | The offset-binary midpoint tier was biased and broke GPT-2 [sim, real weights] | INT4 sign-magnitude; an operand table replaces the fold unit; LM head ≥ 8-bit |
| Day 2 | 30 Nov | Tier sets at equal bytes | Nested {8,4,skip} at 4.0 b: KL 0.037 vs 0.115 for dense INT4 [sim] | New mode M1 (N0 + residual N1); {4,2,skip} demoted |
| Run 3 | 4 Dec | DRAM validation with Ramulator 2.1 on real burst plans | DDR3 ×16: time = bytes, so B = 2 → 2.00×. DDR4 ×64: B = 2 → 1.90× [sim] | Θ = 0 by default; N1 stored in a separate region; C = 256 B confirmed; MIG address-map fairness rule |
| Run 4 | 5 Dec | Per-matrix byte budgets | −27 % KL at 2 b; the 3.0 b plan matches dense-INT4 quality, i.e. 25 % fewer bytes [meas, in-sample] | Per-matrix descriptor {mode, N_hi/d, N_any/d}; C1 reworded after GRINQH |
| A3 | 5 Dec | Consolidated specification + solid set | The LM head is 41 % of the bytes per token at INT8 [est] | LM-head study promoted to the top speed lever |

**Per-run PDFs already sent:**
- `BitSieve_Day1_2026-11-29.pdf` (Part C)
- `BitSieve_Day2_2026-11-30.pdf`
- `BitSieve_Run3_2026-12-04_PM.pdf`
- `BitSieve_Run4_2026-12-05_AM.pdf`

Tonight's 20:38 run builds the **Week-1 digest** with every run's diagrams and the full paper list. Research now runs **twice daily, at 08:38 and 20:38 MYT**.

## What I need from you
1. **The GitHub repo and the release URLs** for Qwen3-0.6B, SmolLM2-135M and WikiText-2. I will add them to INPUTS.md, then push the project files and models.
2. **The A7-Lite MIG settings** from the vendor example: DDR3 data rate and address map.
3. **Is a KV260 available?** The nested mode on Qwen3-0.6B needs more than 512 MB.
4. **Read the GRINQH abstract** (main prior art for C1) before meeting Dr Arnidza: https://arxiv.org/abs/2606.23419
