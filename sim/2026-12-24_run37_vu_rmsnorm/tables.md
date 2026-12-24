# Run 37 tables (bs_vu_norm)

| Job | n_vec x d | cycles [sim] | formula | Run-11 model |
|---|---|---|---|---|
| input / post-attention norm | 1 x 1 024 | 676 | 676 | 184 |
| q or k head norms | 8 x 128 | 305 | 305 | 440 (all 24 heads) |

| Per token (28 layers + final norm) | RMSNorm cycles | ms | tok/s at ctx 512 |
|---|---|---|---|
| Run-11 op-level model [sim] | 22,808 | 0.091 | 62.20 |
| RTL as built [sim cycles, est token] | 64,152 | 0.257 | 61.57 |
| RTL, SQ pass fused into the producer [est] | 29,592 | 0.118 | 62.10 |
