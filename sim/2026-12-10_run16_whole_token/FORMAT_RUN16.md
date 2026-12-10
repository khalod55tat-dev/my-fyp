# Run 16 vector format (whole-token case)

`vectors/tokA_L<l>_p4/`: one decoder layer of the whole token, exactly the Run-15 token format
(`sim/2026-12-10_run15_vu_formats/vectors/FORMAT_RUN15.md`) with P = 4 (context 5, one online-softmax block).
`h_in.hex` of layer l+1 equals `h2.hex` of layer l; `h2.hex` of layer 27 equals `tokA_head/h_last.hex`.
Read with `tb_vu.sv` compiled with `-Ptb_vu.P=4`, plusargs `+CASE=<dir> +SFU=<run15>/vectors/sfu +KSM=1`.

`vectors/tokA_head/` ($readmemh, one value per line after a comment line):

| File | Width | Content |
|---|---|---|
| `h_last.hex` | 32 | fp32 h after layer 27 (1024) |
| `g_norm.hex` | 32 | fp32 gamma of the final RMSNorm |
| `hn.hex` | 32 | final RMSNorm output (§7.5 rmsnorm) |
| `xq.hex` / `sx.hex` | 8 / 32 | q8 of hn: int8 x (1024) and fp32 s_x |
| `tiers.hex` | 4 | screen tier map (2 hi, 1 lo, 0 skip), N3.0 budgets N_hi 37, N_any 731 |
| `y.hex` | 48 | screen reduce output y_int per row (int36 sign-extended), rows 0 … 151 935 (Run-12 `topk_*` format) |
| `topk.hex` | 64 | expected tracker output, K = 128, sorted by {ok, ~row} descending: [57:40] row, [39:0] ok = y_int + 2^35 |
| `q8rows.hex` | 8 | row-major INT8 copy q = 16t + r of the 128 rows, [k][1024], in tracker order |
| `s8rows.hex` | 8 | s8 per (row, group) of the 128 rows, [k][8] |
| `Srows.hex` | 16 | per-row FP16 S_i |
| `y2.hex` | 64 | pass-2 y_int = Σ_g s8_g Σ_j q_j x_j (int64) |
| `z.hex` | 32 | refined logits fp32(y2)·((s_x·2⁻⁴)·S_i) |
| `token.hex` | 32 | greedy token id: max z, ties → lower row id |

Checks: `tb_topk.sv +CASE=tokA_head +K=128 +MODE=u` (screen → tracker); `tb_vu.sv +HEAD=tokA_head` (rmsnorm_final,
q8_head, s_x_head, pass2_y_int, pass2_logit, greedy_token). `MANIFEST_sha256.json` holds the sha256 of every file of all
28 layer directories and the head (1 414 files) so that regenerated directories can be checked.
