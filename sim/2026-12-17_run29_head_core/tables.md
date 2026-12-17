## Real LM-head pass 1 through bs_core [sim, Icarus, Run-12 BFM ARREADY 70 % / RVALID 80 % / latency 40-160, seed 7]

| case | K | Gumbel | beats | AXI reads | port util | last y (cycles) | last key | done | engine ms | pass-1 ms | exposed after last y | inserts (RTL / golden) | reduce stall | result |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| real_en_p37_S2_K512 | 512 | 0 | 2,517,504 | 157,344 | 79 % | 788,068 | 788,098 | 793,437 | 3.15 | 3.17 | 5,369 | 1,595 / 1,588 | 9,950 | PASS |
| real_code_p35_S2_K512 | 512 | 0 | 2,517,504 | 157,344 | 79 % | 788,205 | 788,235 | 793,551 | 3.15 | 3.17 | 5,346 | 1,503 / 1,505 | 10,118 | PASS |
| real_en_p37_S2G_K128 | 128 | 1 | 2,517,504 | 157,344 | 79 % | 787,907 | 787,937 | 789,029 | 3.15 | 3.16 | 1,122 | 527 / 524 | 2,484 | PASS |

## Synthetic regression [sim]

| case | seed | BFM latency | port-B ready % | K | Gumbel | done | inserts | result |
|---|---|---|---|---|---|---|---|---|
| syn_s2_k64 | 3 | 40-160 | 100 | 64 | 0 | 8,750 | 223 | PASS |
| syn_s2_k64 | 5 | 40-160 | 100 | 64 | 0 | 8,705 | 223 | PASS |
| syn_s2_k64 | 7 | 100-400 | 40 | 64 | 0 | 14,880 | 223 | PASS |
| syn_s2_k64 | 9 | 40-160 | 70 | 64 | 0 | 8,648 | 223 | PASS |
| syn_s2_g16 | 3 | 40-160 | 100 | 16 | 1 | 7,174 | 78 | PASS |
| syn_s2_g16 | 5 | 40-160 | 100 | 16 | 1 | 7,233 | 78 | PASS |
| syn_s2_g16 | 7 | 100-400 | 40 | 16 | 1 | 13,066 | 78 | PASS |
| syn_s2_g16 | 9 | 40-160 | 70 | 16 | 1 | 7,264 | 78 | PASS |
| syn_n3_k128 | 3 | 40-160 | 100 | 128 | 0 | 9,971 | 355 | PASS |
| syn_n3_k128 | 5 | 40-160 | 100 | 128 | 0 | 9,894 | 355 | PASS |
| syn_n3_k128 | 7 | 100-400 | 40 | 128 | 0 | 18,045 | 355 | PASS |
| syn_n3_k128 | 9 | 40-160 | 70 | 128 | 0 | 9,986 | 355 | PASS |
| syn_n3_g32 | 3 | 40-160 | 100 | 32 | 1 | 10,180 | 102 | PASS |
| syn_n3_g32 | 5 | 40-160 | 100 | 32 | 1 | 10,211 | 102 | PASS |
| syn_n3_g32 | 7 | 100-400 | 40 | 32 | 1 | 19,512 | 102 | PASS |
| syn_n3_g32 | 9 | 40-160 | 70 | 32 | 1 | 10,230 | 102 | PASS |

## Planted faults (must FAIL) and rejected descriptors (must PASS)

| fault | case | result |
|---|---|---|
| FAULT_CTL 4 | syn_s2_g16 | FAIL |
| FAULT_CTL 4 | syn_n3_g32 | FAIL |
| FAULT_CTL 5 | syn_s2_k64 | FAIL |
| FAULT_CTL 5 | syn_n3_g32 | FAIL |
| FAULT_CTL 6 | syn_s2_k64 | FAIL |
| FAULT_CTL 6 | syn_n3_k128 | FAIL |
| FAULT_CTL 7 | syn_s2_g16 | PASS |
| FAULT_CTL 7 | syn_n3_g32 | PASS |
| FAULT_CTL 8 | syn_s2_k64 | FAIL |
| FAULT_CTL 8 | syn_s2_g16 | FAIL |
| BAD 1 | syn_s2_g16 | PASS (err 1, irq 1, reads 0, writes 0) |
| BAD 2 | syn_s2_g16 | PASS (err 1, irq 1, reads 0, writes 0) |
| BAD 3 | syn_s2_g16 | PASS (err 1, irq 1, reads 0, writes 0) |
| BAD 4 | syn_s2_g16 | PASS (err 1, irq 1, reads 0, writes 0) |
| BAD 5 | syn_s2_g16 | PASS (err 1, irq 1, reads 0, writes 0) |
| BAD 6 | syn_s2_g16 | PASS (err 1, irq 1, reads 0, writes 0) |
| BAD 7 | syn_s2_g16 | PASS (err 1, irq 1, reads 0, writes 0) |
| BAD 8 | syn_s2_g16 | PASS (err 1, irq 1, reads 0, writes 0) |
| BAD 9 | syn_s2_g16 | PASS (err 1, irq 1, reads 0, writes 0) |

## Yosys [est]

{"bs_ctrl": {"LUT": 1149, "FF": 906, "levels": 20}, "bs_ctrl_r28": {"LUT": 1251, "FF": 899, "levels": 20}}
