# BitSieve Run 40 · 2026-12-26 · AM · NM3: architecture draft A4 (host side vs memory side, link packets)

## Summary
- Third near-memory item. Runs 38–39 put the engine and attention memory side and gave every rank / DIMM its own unit. This run decides **what else moves into the units, what crosses the host link and in which format, and where the plan is made**, and writes it down as the **A4 draft** (`docs/A4_BitSieve_NearMemory_Draft.md`).
- **The host keeps only what needs the whole vector** (RMSNorm, residual stream, the INT8 scale of x, the token pick). Each unit applies the final scale and returns **fp16**, runs **q/k norm, RoPE, KV append and attention for the heads whose rows it holds** (head-aligned qkv rows), and forms **SiLU(g)·u** (paired gate / up rows). One decoder layer becomes 4 round trips instead of 5.
- Link traffic per token falls **3.39 → 0.67 MB** (Qwen3-0.6B) and **13.0 → 2.7 MB** (Qwen3-8B). On the shared DDR4 channel this is worth only +6 % / +3 % at N = 8 (341.3 → 362.5 tok/s; no-link limit 369.5), but **+45 % on a 2 GB/s link** (226 → 328 tok/s) [sim].
- **fp16 on the link is free; INT8 is not.** On real Qwen3-0.6B, y as fp16 changes the FP model by KL 2·10⁻⁶; INT8 y raises KL by 25–37 % (one scale per unit slice) or 79–89 % (one scale per token) [meas].
- Rejected: splitting o / down by input columns (Megatron / LoL-PIM style; slower at N = 8 because N partials come back, and no quality gain), INT8 y, x unicast (−3 %), a plan made at the host (−0.4 %) [sim / meas].

## What I did
- Decisions (unattended): the top unchecked near-memory item is **NM3** (Run 39's next item); the open "narrow y on the link" and "rank broadcast" items are answered inside it. Saturday AM: the Week 3–4 digest belongs to tonight's PM run. Push check OK; no catch-up needed (Run 39 complete at 43fdc8d / 2d9851b). Solid-set redraw: none left (S1–S10 done by Run 15).
- E2 (`sim/2026-12-26_run40_nm3_a4/a4_packets.py`) [sim]: the Run-39 token model without link (cycle-level engine on real Qwen3-0.6B plans, Qwen3-4B / 8B with proxy activations, Run-11 VU, attention by kv head) + a new per-packet link model for five placements (P0 = Run 39 … P4, table below), N = 1–8, ctx 512 / 4096, link 2–64 GB/s × RTT 100 / 500 / 1 000 ns, x broadcast / unicast, plan in unit / from host. P0 reproduces Run 39 exactly (341.3 / 38.9 tok/s).
- E1 (`ynarrow.py`) [meas]: real Qwen3-0.6B (numpy model, FP weights + the A3 INT8 per-token activation quantiser at every linear input), y rounded to fp16 / bf16 / INT8 per unit slice / INT8 per token; Run-7 text, 8 wiki + 4 code windows, positions 4–127, KL to the FP model.
- E1c (`ydiag.py`) [meas]: the same formats without INT8 x, plus a control that perturbs y by fp32 last-bit noise only.
- E1b (`colsplit.py`) [meas]: N3.0 weights (Run-7 datapath), o / down split by input columns over 8 units with a per-slice INT8 scale and per-slice budget scan, partials summed in fp32 or fp16.
- `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → R40.2, R40.3; `tools/runs/r40_fig1.py` → R40.1 (F6).

Placements: **P0** Run 39 (y as 64-b words, host does every element-wise step, 5 round trips per layer) · **P1** + final scale in the unit, y / attention output fp16 · **P2** + head-aligned qkv rows (unit g holds q heads 2g, 2g+1, k head g, v head g; attention local; qkv y never crosses; 4 round trips) · **P3** + paired gate / up rows (SiLU·mul local, F instead of 2F values out) · **P4** = P3 with o / down split by input columns (2 round trips, N partials of H values summed at the host).

## Results

**Tokens per second, N3.0 + S2.0/K512 head, ctx 512, shared DDR4-channel link (16.2 GB/s, RTT 100 ns)** [sim; 4B / 8B proxy activations]

| model | N | P0 (Run 39) | P1 | P2 | P3 | P4 | no link | link MB per token P0 → P3 |
|---|---|---|---|---|---|---|---|---|
| Qwen3-0.6B | 1 | 61.4 | 61.9 | 62.0 | 62.0 | 62.1 | 62.2 | 3.31 → 0.61 |
| Qwen3-0.6B | 8 | 341.3 | 358.0 | 361.1 | **362.5** | 345.5 | 369.5 | 3.39 → 0.67 (P4 1.04) |
| Qwen3-4B | 8 | 67.3 | 69.3 | 69.5 | **69.7** | 67.6 | 70.4 | 10.45 → 2.12 (P4 3.22) |
| Qwen3-8B | 8 | 38.9 | 39.8 | 39.8 | **39.9** | 38.8 | 40.2 | 13.01 → 2.73 (P4 5.10) |

Round trips per token: 141 (P0, P1) → 113 (P2, P3) → 57 (P4) for Qwen3-0.6B. At ctx 4096, N = 8: Qwen3-0.6B 219.3 → 227.8 tok/s, Qwen3-8B 33.5 → 34.3.

**Link sweep, Qwen3-0.6B, N = 8: tok/s P0 / P3 / P4** [sim]

| link | RTT 100 ns | RTT 1 000 ns |
|---|---|---|
| 2 GB/s | 226 / **328** / 298 | 220 / **317** / 294 |
| 4 GB/s | 280 / 347 / 323 | 271 / 335 / 318 |
| 16.2 GB/s (DDR4 channel) | 341 / 362 / 345 | 327 / 350 / 339 |
| 64 GB/s | 361 / 367 / 351 | 345 / 353 / 345 |

Options at N = 8, P3 (Qwen3-0.6B): x broadcast + plan in unit 362.5 tok/s (0.67 MB); plan made at the host 361.1 (0.84 MB); x unicast 351.4 (2.08 MB) [sim].

**Link format on real Qwen3-0.6B** [meas; positions 4–127]

| variant | KL vs FP, wiki | KL vs FP, code | top-1 vs FP wiki / code |
|---|---|---|---|
| FP weights + INT8 x (A8), y fp32 | 0.0366 | 0.0270 | 90.2 / 93.3 % |
| + every y fp16 | 0.0323 | 0.0274 | 89.9 / 92.7 % |
| + every y bf16 | 0.0351 | 0.0247 | 89.8 / 92.7 % |
| + every y INT8, scale per unit slice | 0.0459 (+25 %) | 0.0370 (+37 %) | 88.5 / 91.7 % |
| + every y INT8, scale per token | 0.0655 (+79 %) | 0.0511 (+89 %) | 86.1 / 90.5 % |
| P3 crossings only (attention out, SiLU·mul, o / down y) fp16 | 0.0336 | 0.0289 | 88.6 / 92.1 % |
| P3 crossings only, INT8 per unit slice | 0.0390 | 0.0351 | 89.9 / 91.7 % |

Without INT8 x (FP model, 3 windows, E1c): y fp16 KL **2·10⁻⁶**, bf16 8·10⁻⁵, INT8 per unit slice 0.011. Control: perturbing y only by fp32 last-bit noise moves the A8 model by KL 0.033 against itself (fp16: 0.047). So the A8 forward amplifies any tiny change; the fp16 / bf16 differences in the table are inside that spread, while the INT8 losses are clearly above it.

**o / down split by input columns (P4), N3.0 weights** [meas]: KL wiki / code 0.239 / 0.234 (spec) → 0.258 / 0.235 (fp32 partials) and 0.248 / 0.254 (fp16 partials), i.e. +1 … +9 %; top-1 75.3–75.9 % / 77.0–80.2 %. No gain, and P4 is slower at N = 8 (345.5 vs 362.5 tok/s).

![R40.2](../../sim/2026-12-26_run40_nm3_a4/R40_2_a4_packets.png)

![R40.3](../../sim/2026-12-26_run40_nm3_a4/R40_3_a4_quality.png)

Caveats: the element-wise VU time is kept at the Run-11 host value in every placement (the moved steps run on 1/N of the data in each unit, so P2/P3 are conservative, but each unit then needs its own 16 element lanes); P4's engine time is taken from the row-slice runs (same bytes) [est]; 4B / 8B use proxy activations; the x rank broadcast assumes a buffer-chip command (not in JEDEC DDR4). The quality runs use FP weights (E1) so that only the link format differs; E1b uses N3.0 weights.

## Design changes
- **New `docs/A4_BitSieve_NearMemory_Draft.md` (draft 0)** [proposed]: system model (host + N rank units; KV260 = prototype of one unit + host), placement table, row assignment (row slices with tile height h; head-aligned qkv; paired gate / up), packets CMD / X / Y / ATT / HEAD, the 4-round-trip layer sequence, plan in every unit, rejected options, the RTL changes A4 needs, open questions.
- A3 (project and repo `docs/`): version line, new §9 "Run 40" table, §10 Run-40 kit, §11 item 9, §12 dated line. **No RTL change** in this run; the A4 RTL deltas are listed in A4 §7 (tile height h, final scale + fp16 Y writer, per-unit element lanes and attention, link port, toolflow packing).
- A result that contradicts an earlier assumption: Run 39 counted the attention output as fp32 and every y as a 64-b word; both are unnecessary (fp16 is free).

## New in this run
- **LoL-PIM** (Kwon et al., Hanyang / SK hynix / KAIST, arXiv 2412.20166): multi-node DRAM-PIM for long-context decode; QKV / FFN1 split by output dimension, **Proj / FFN2 by input dimension**, ping-pong I/O buffers that hide transfers (−28–44 % per operation). Why it matters: it is the counter-design to our row-only split; Run 40 tested it as P4 and found it does not pay at batch 1 with BitSieve's per-vector budget. https://arxiv.org/abs/2412.20166
- **Megatron-LM** (Shoeybi et al., arXiv 1909.08053): the column-parallel → row-parallel pattern (one all-reduce per MLP / attention block) that P4 copies. Why it matters: standard reference for tensor-parallel partitioning; our result explains why its "fewest synchronisations" choice is not the cheapest when the reduction partials cross a narrow host link. https://arxiv.org/abs/1909.08053
- **CD-PIM** (Lin et al., Nanjing Univ. / China Mobile, arXiv 2601.12298): LPDDR5 PIM for edge, low-batch LLMs; pseudo-banks, two INT8 units per bank at 400 MHz, input sub-vectors broadcast to the banks; 11.42× over a GPU-only Jetson baseline in Ramulator2. Why it matters: edge-class near-memory with the same "broadcast x, local GEMV" pattern; a related-work row for the edge framing. https://arxiv.org/abs/2601.12298
- **PUD-LLM** (Xu et al., arXiv 2611.02401, preprint): processing-using-DRAM for batch-1 decode; the host sends input bits as DRAM commands and **reduces partial sums on the CPU**; 1.41× over the PUD baseline. Why it matters: another design where the host does the reduction; contrast with A4, where units return finished fp16 rows. https://arxiv.org/abs/2611.02401
- Also seen, not used: a 3D-stacked NMP systolic-array design for decode (arXiv 2604.04253, preprint; abstract only, no host-interface detail). https://arxiv.org/abs/2604.04253

<!-- FIGURES -->

## What I need from Khalid
- Nothing new is blocking. Still open (INPUTS): Vivado OOC results; the thesis meaning of "near-memory" (A4 assumes rank-level units with a private rank data path, as RecNMP / L3: please confirm with Dr Arnidza); the speed-table split.

## Next steps
- Tonight (PM): **Week 3–4 digest** (Runs 21–40, diagrams, decisions, questions for Dr Arnidza, paper list).
- Next main item: **tile height h in the RTL** (A4 §7.1: descriptor field, AGU stride h/2 B, lanes / drain / reduce over h rows, golden model + vectors at h = 512 / 256 / 128), then the fp16 Y writer at the reduce output; NM4 link emulator after that.

## Sources
- LoL-PIM: https://arxiv.org/abs/2412.20166
- Megatron-LM: https://arxiv.org/abs/1909.08053
- CD-PIM: https://arxiv.org/abs/2601.12298
- PUD-LLM: https://arxiv.org/abs/2611.02401
- 3D-stacked NMP for decode: https://arxiv.org/abs/2604.04253
- RecNMP (rank-level NMP, the A4 hardware model; Run 39): https://arxiv.org/abs/1912.12953
- L3 DIMM-PIM (Run 38): https://arxiv.org/abs/2504.17584
- Repo: `sim/2026-12-26_run40_nm3_a4/`, `docs/A4_BitSieve_NearMemory_Draft.md`, `tools/runs/r40_fig1.py`
