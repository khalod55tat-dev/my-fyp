| case group | n | inserts RTL (min/mean/max) | golden | reduce stall cycles RTL | golden | fill | heapify | sort (exposed) | delay of the last tile |
|---|---|---|---|---|---|---|---|---|---|
| S2.0 K=512 (normal) | 5 | 1286/1528.4/1662 | 1283/1525.2/1661 | 7943/9266.8/10214 | 8070/9226.2/9974 | 519.0 | 1104.0 | 5325.8 | 0/0.0/0 |
| S2.0 Gumbel K=128 | 5 | 429/528.0/592 | 420/522.2/579 | 1822/2215.2/2484 | 2320/2688.8/2977 | 135.0 | 298.2 | 1082.4 | 0/0.0/0 |
| N3.0 K=128 | 5 | 431/487.6/556 | 424/480.4/546 | 1841/2133.8/2352 | 2346/2601.8/2774 | 135.0 | 299.8 | 1080.0 | 0/0.0/0 |
| S2.0 K=512 back-to-back | 5 | 1286/1528.4/1662 | 1283/1525.2/1661 | 8310/9711.2/10689 | 8070/9226.2/9974 | 519.0 | 1104.0 | 5325.8 | — |

| fault | syn_asc128 | syn_equal64 | syn_ext16 | syn_rand512 |
|---|---|---|---|---|
| F1 | PASS | FAIL | FAIL | PASS |
| F2 | PASS | FAIL | PASS | PASS |
| F3 | FAIL | FAIL | FAIL | FAIL |
| F4 | PASS | FAIL | PASS | PASS |
| F5 | FAIL | FAIL | FAIL | FAIL |
| F6 | PASS | PASS | FAIL | FAIL |
| F7 | FAIL | PASS | FAIL | FAIL |

| synthetic / earlier vectors | K | rows | inserts | stall | fill end | heapify end | sort | result |
|---|---|---|---|---|---|---|---|---|
| syn_rand512 | 512 | 20000 | 1843 | 13247 | 519 | 1643 | 5310 | PASS |
| syn_asc512 | 512 | 8192 | 7680 | 75908 | 519 | 1321 | 5468 | PASS |
| syn_asc128 | 128 | 8192 | 8064 | 62638 | 135 | 361 | 1172 | PASS |
| syn_desc128 | 128 | 8192 | 0 | 409 | 135 | 448 | 1079 | PASS |
| syn_equal64 | 64 | 4096 | 0 | 201 | 71 | 224 | 481 | PASS |
| syn_ext2 | 2 | 3006 | 6 | 16 | 9 | 11 | 8 | PASS |
| syn_ext16 | 16 | 3006 | 56 | 150 | 23 | 52 | 92 | PASS |
| syn_few512 | 512 | 600 | 85 | 2209 | 519 | 1666 | 5302 | PASS |
| topk_real | 128 | 151936 | 477 | 2123 | 135 | 438 | 1076 | PASS |
| topk_ties | 16 | 4096 | 31 | 135 | 23 | 59 | 92 | PASS |
| topk_gumbel_real | 32 | 151936 | 85 | 276 | 39 | 106 | 211 | PASS |
