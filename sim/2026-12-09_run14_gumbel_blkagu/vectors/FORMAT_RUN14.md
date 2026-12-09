# Run 14 vector formats ($readmemh, one value per line, hex, MSB first)

Golden functions: `model/golden/bitsieve_a3.py` (Run 14 section). Generator: `../gen_vectors.py`.

## gnu_speck/ — Speck32/64 (Beaulieu et al. 2013)
| File | Width | Content |
|---|---|---|
| `speck.hex` | 128 | [127:64] key {l2, l1, l0, k0}, [63:32] plaintext {x, y}, [31:0] ciphertext {x, y}. Line 0 = the published test vector (1918 1110 0908 0100 / 6574 694c → a868 42f2) |

## gnu_rom/ — segmented Gumbel ROM (b = 6)
| `rom.hex` | 17 | 2 048 entries, index (s ≪ 6) \| m; value = round(−ln(−ln u_mid)·2^11), two's complement 17 b |

## gnu_real/, gnu_edge/ — noise unit per row
| File | Width | Content |
|---|---|---|
| `params.hex` | 64 | GSEED |
| `rows.hex` | 100 | [97:84] TOK, [81:64] row, [61:44] GSCALE, [40:36] GSH, [35:0] y_int (int36) |
| `exp.hex` | 144 | [143:112] v = Speck ciphertext {x, y}, [110:96] ROM index, [92:76] g (int17), [75:36] n (int40), [35:0] key = sat36(y_int + n) |
Index: s = leading ones of v (31 if ≥ 31), m = the 6 bits after the first zero (missing bits = 0).
n = (g·GSCALE + 2^(GSH−1)) >>> GSH (no rounding term when GSH = 0).
gnu_real = rows 0 … 16 383 of a real Qwen3-0.6B screen (position 384, FP layers, T = 1, TOK 7); gnu_edge = 4 096 synthetic rows
(random TOK/row/GSCALE/GSH, 256 rows within 2^20 of each 36-b limit, 64 rows with GSCALE = 2^18 − 1, 32 rows with GSH = 0).

## topk_gumbel_real/ — Run-12 tracker format (FORMAT_RUN12.md) on Gumbel keys
`y.hex` = key of all 151 936 rows (int36 in 48 b), `topk.hex` = K = 32 entries {row[57:40], ok[39:0]}; `expected.json` has the
golden tracker timing and the VU token (equals the full-INT8-head Gumbel sample with the same g).

## blk_syn/, blk_real/ — block refine
| File | Width | Content |
|---|---|---|
| `desc.hex` | 32 | descriptor w0…w7 (mode M1, blk_en = w0[31], N_hi = N_any = d_in, w6 = list offset 0x200) |
| `list.hex` | 32 | word 0 = n_blocks, then the block ids (row ≫ 6), ascending |
| `x.hex` | 8 | x (int8) per column |
| `reads.hex` | 40 | expected reads in issue order: [39:8] byte address, [7:4] beats, [3:0] kind (0 s8, 1 P0, 2 P1, 3 R0, 4 R1) |
| `y.hex` | 48 | y_int of the 64 rows of each data block (block-major), int36 sign-extended |
| `ddr.hex` | 128 | (blk_syn) the whole DRAM image, one 16-B word per line (byte 0 in bits [7:0]) |
| `beats.hex` | 128 | (blk_real) the data of every beat of the first 4 blocks, in read order |
blk_syn: synthetic 2 048 × 256 M1 matrix (2 tiles), blocks {0, 5, 17, 31}. blk_real: the real head layout (149 tiles,
uniform-S planes), the 23 blocks of the real top-32 rows of topk_gumbel_real; addresses for all 23, y for the first 4.
