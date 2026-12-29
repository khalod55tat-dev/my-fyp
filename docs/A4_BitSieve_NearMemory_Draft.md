# BitSieve A4 draft: near-memory organisation (host side, memory side, packets)

**Status:** draft 0, 2026-12-26 (Run 40, BACKLOG NM3); §7 item 2 built 2026-12-29 (Run 46). Proposal by the daily run after Khalid's 24-Dec direction
(near-memory first); the thesis framing is Khalid's and Dr Arnidza's decision. A3 (`docs/A3_BitSieve_Architecture_Spec.md`)
stays the implementation baseline for the RTL that exists; A4 lists what changes around it. Evidence: Runs 38
(`sim/2026-12-25_run38_nm_placement/`), 39 (`sim/2026-12-25_run39_nm2_ranks/`), 40 (`sim/2026-12-26_run40_nm3_a4/`).
Labels as in A3: [sim], [meas], [est], [spec], [proposed].

> **29 Dec 2026:** the engine inside each unit may be replaced by the shared-fetch engine (one read for K tokens), see [A5](A5_Shared_Fetch_Draft.md). Its numbers for 8 units use the packets of this document with K times the payload.

## 1. System model
- One **host** (on the prototype: the KV260 PS plus a small VU in the PL; in general any SoC) and **N BitSieve units**,
  one per memory rank or DIMM. Each unit sits beside its rank (buffer-chip / rank-level near-memory processing, as RecNMP
  and L3) and has that rank's 64-b data path to itself. The host reaches all units over the shared channel (**host link**).
- On the KV260 there is one channel and one unit: the board is a prototype of **one unit plus the host**, and the NM4 link
  emulator (rate limit + byte counters on the weight path) stands in for the host link.
- Why several units: one unit behind one channel has no more bandwidth than the host on that channel (Run 38); with N
  rank units the token rate scales 5.5× (Qwen3-0.6B) to 7.2× (Qwen3-8B, proxy activations) at N = 8 [sim, Run 39].

## 2. What sits where
| | host side | memory side (each unit) |
|---|---|---|
| data | residual stream h (fp32, 1 × H), token ids, sampling state | its row slice of every weight matrix (A3 planes), its kv heads' KV cache, its tiles of the head screen and row copy, cos/sin rows |
| per matrix | INT8 quantiser q8 of x (§7.5), x broadcast | front-end + planner on the broadcast x (**plan made in every unit**), replay, lanes, reduce, **final scale (§7.5) → fp16** |
| attention | — | **head-aligned qkv**: q heads 2g, 2g+1, k head g, v head g of each kv group g it holds; q/k RMSNorm, RoPE, q8, KV append, attention (online softmax, §7.5) |
| MLP | — | **paired gate / up rows**: SiLU(g)·u in the unit |
| norms | RMSNorm input / post-attention / final (need the whole vector), residual add of o / down outputs | — |
| LM head | merge of the N·K refined logits (exact), greedy / Gumbel pick | its tiles of the S2.0 screen, top-K tracker + Gumbel noise, pass 2 of its own K rows |
| control | sequencer: command packets, tags, completion counts, error handling | A3 descriptor checks, bounds, counters (§7.1–7.3) |

Rule: a step goes memory side when its inputs are local to the unit (its rows, its heads); it stays at the host when it
needs the whole vector (RMSNorm, the q8 scale of x, the residual stream, the token pick).

## 3. Row assignment [proposed]
- Every matrix is split by **rows** (output dimension): unit u holds d_out / N rows, stored as tiles of height h ≤ 1 024
  (multiple of 64). Whole 1 024-row tiles dealt round robin leave 72 % of unit-time idle at N = 8 (Run 39).
- qkv: rows are assigned by kv group, not in plain order: with Qwen3 (16 q / 8 kv heads) and N = 8, unit g holds q rows
  of heads 2g, 2g+1, k rows of head g and v rows of head g (512 rows). The toolflow packs them contiguously in the unit's
  rank, so the descriptor still sees one row slice. N must divide n_kv (N ≤ 8 for Qwen3).
- gate;up: unit u holds the same rows i of gate and of up (toolflow packing), so it can form SiLU(g_i)·u_i.
- o, down: plain row slices (d_out = H). The column split (P4) was tested and rejected (§6).
- LM head: tiles of the S2.0 screen round robin; each unit keeps its local top-K.

## 4. Packets on the host link [proposed]
| packet | direction | size | contents |
|---|---|---|---|
| CMD | host → unit | 32 B per unit | A3 descriptor (§7.1) + unit id, row base, tile height h; up to 3 descriptors per round trip (qkv + attention chain) |
| X | host → all units | d + 4 B | INT8 x + fp32 s_x + tag; one **rank-broadcast** write (not in JEDEC DDR4: a buffer-chip command, as RecNMP); unicast costs −3 % at N = 8 |
| Y | unit → host | 2 B per row | fp16 y after the unit's final scale; header {tag, unit, row base} |
| ATT | unit → host | 2 B per value | fp16 attention output of the unit's q heads (input of o) |
| HEAD | unit → host | 8 B per row | K refine words {row u32, z fp32} |

One decoder layer = **4 round trips** (Qwen3-0.6B, N = 8; bytes for all units together):
1. X (H + 4 = 1 028 B) → qkv, q/k norm, RoPE, KV append, attention → ATT (2 × 2 048 = 4 096 B);
2. host q8 → X (2 052 B) → o → Y (2 048 B) → host residual add, RMSNorm, q8;
3. X (1 028 B) → gate;up, SiLU(g)·u → Y (2 × 3 072 = 6 144 B) → host q8;
4. X (3 076 B) → down → Y (2 048 B) → host residual add, next layer's RMSNorm.

Per token: 0.67 MB and 113 round trips (P3) instead of 3.39 MB and 141 (Run 39) [sim].

## 5. Plan location: in every unit [decided, Run 39 + 40]
Each unit runs the A3 front-end and planner on the broadcast x and keeps only its rows' part of the plan (the column
choice is per token and per input vector, identical in every unit, so units stay consistent without any exchange). A
plan made at the host would add 175 KB per token (Run 39 [meas]) and costs −0.4 % at N = 8 [sim, Run 40]. A per-unit
budget (column split) changes the C1 semantics and is rejected (§6).

## 6. Evidence and rejected options (Run 40)
| N = 8, ctx 512, 16.2 GB/s, RTT 100 ns [sim] | P0 (Run 39) | P1 fp16 y | P2 + head-aligned qkv | P3 + paired gate/up | P4 column-split o/down | no link |
|---|---|---|---|---|---|---|
| Qwen3-0.6B tok/s | 341.3 | 358.0 | 361.1 | **362.5** | 345.5 | 369.5 |
| link MB / round trips per token | 3.39 / 141 | 1.18 / 141 | 0.84 / 113 | **0.67 / 113** | 1.04 / 57 | – |
| Qwen3-8B tok/s [proxy act.] | 38.9 | 39.8 | 39.8 | **39.9** | 38.8 | 40.2 |

- At 2 GB/s (a narrow link): Qwen3-0.6B P0 226 → P3 328 tok/s (+45 %) [sim].
- **y as fp16** is free: FP model KL 2·10⁻⁶ (bf16 8·10⁻⁵); with INT8 x within the run-to-run spread [meas]. **INT8 y
  rejected**: +25 % / +37 % KL (one scale per unit slice), +79 % / +89 % (per token, also needs a global max) [meas].
- **P4 rejected:** o / down split by input columns saves the broadcast of their inputs but returns N partials of H values
  (slower at N = 8: 345.5 vs 362.5) and makes the INT8 scale and the budget scan per slice: KL +1 … +9 % (no gain) [meas].
- **x unicast** −3 %, **plan from the host** −0.4 % [sim]: broadcast and plan-in-unit kept.

## 7. Changes to the A3 RTL that A4 needs [proposed, not built]
1. ~~Tile height h as a descriptor field~~ **built in Run 41** (w6[27:26] = hs, h = 1024 >> hs; AGU column stride h/2 B,
   drain and reduce h/4 cycles; bit-exact at h 1 024–128 [sim], A3 §6.3 / §7.1). Still open: the row base of the unit's
   slice is today only the region base in the descriptor (per-unit images, item 5); at h 128 a KV260 unit with 16
   outstanding reads per HP port loses ≈ 7 % to short reads (Run 41: L13 o 15 293 vs 14 180 cycles, L0 qkv 29 003 vs 27 063 with 32 outstanding [sim]); a rank unit should allow ≥ 32 outstanding reads.
2. ~~Final scale (§7.5) and fp16 conversion at the reduce output, Y packet writer~~ **built in Run 46** (`rtl/bs_ywr.sv`, w0.y16_en[7]: S_i from an SS region after SC, s_x after x in the X packet, fp16 RNE with saturation at ±65 504, one 64-b word per 4 rows; bit-exact on synthetic and real Qwen3-0.6B cases [sim]; real outputs of all 112 matrices peak at 5 803 = 11× below the fp16 limit [meas]). Still open: the Y packet header {tag, unit, row base} belongs to the link port (item 4); Y16 in the board shell.
3. Per-unit element lanes (the 16 bs_vu_norm lanes are enough for 1/N of the q/k norms, RoPE, SiLU·mul and attention
   normalisation) and the attention unit (A3 §3.1, M = 128 MAC) per unit.
4. Link port: CMD / X intake, Y / ATT / HEAD writer, byte counters and a rate limit (NM4 on the KV260).
5. Toolflow: head-aligned qkv packing and gate / up row pairing per unit; per-unit DRAM images.
6. Host: q8 + RMSNorm + residual on the host VU, top-K merge, sequencer firmware.

## 8. Open questions
1. Is a rank-level unit with a private rank data path an acceptable hardware model for the thesis (INPUTS request 4)?
2. Rank broadcast of X: a buffer-chip command (assumed) or N unicast writes (−3 %).
3. Models with n_kv < N (e.g. 4 kv heads on 8 units): split a kv head's positions over two units (needs a softmax merge).
4. Whole-vector steps at the host serialise the round trips; fusing RMSNorm into the units needs one scalar all-reduce
   (Σh²) and one global max per x: 2 extra short round trips; not modelled.
