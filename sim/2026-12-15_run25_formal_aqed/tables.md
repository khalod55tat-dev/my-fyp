| job | block | check | expected | result | time (s) | depth / cex | failing assertion |
|---|---|---|---|---|---|---|---|
| fv_planner_sac | planner | SAC + completeness + RB, always ready (G = 8, 1-2 groups) | PASS | **PASS** | 31 | no violation to depth 44 |  |
| fv_planner_sac16 | planner | SAC + completeness + RB, always ready (G = 16, 1 group) | PASS | **PASS** | 31 | no violation to depth 56 |  |
| fv_planner_bp | planner | handshake + per-word SAC under free back-pressure | PASS | **PASS** | 416 | no violation to depth 32 |  |
| fv_planner_fc | planner | functional consistency, 2 copies, independent back-pressure | PASS | **BOUNDED** | 602 | no violation to depth 18 (timeout) |  |
| fv_planner_bp_pre | planner | Run-22 snapshot (before the Astra port), back-pressure | FAIL | **FAIL** | 4 | cex 14 cycles | `fv_planner.sv:188` if (dna != 0) begin assert(!p_valid_a); assert(!busy_a); end; `fv_planner.sv:220` assert(gecnt == nne); |
| fv_planner_f1 | planner | FAULT 1: theta merge applied to N1 runs | FAIL | **FAIL** | 4 | cex 14 cycles | `fv_planner.sv:207` assert((ghi & rmask) == rmask);                      // N1: hi columns |
| fv_planner_f2 | planner | FAULT 2: 'last' flag never set | FAIL | **FAIL** | 3 | cex 15 cycles | `fv_planner.sv:221` assert(lastcnt == ((nne != 0) ? 1 : 0)); |
| fv_planner_f3 | planner | FAULT 3: SC entry for an empty group | FAIL | **FAIL** | 3 | cex 13 cycles | `fv_planner.sv:230` if (done_a) assert((wa != 0 || fa) == (nne != 0)); |
| fv_dispatch_main | dispatcher | D1-D5 + RB (S = 4, MAXU = 32, 0-3 units, 1-3 tiles) | PASS | **PASS** | 40 | no violation to depth 48 |  |
| fv_dispatch_pre | dispatcher | Run-22 snapshot (no plan_empty input) | FAIL | **FAIL** | 37 | cex 48 cycles | `fv_dispatch.sv:158` if (cyc >= BOUND) assert(dn == 1); |
| fv_dispatch_f5 | dispatcher | FAULT 5: N0/N1 tile offset d_in*256 | FAIL | **FAIL** | 4 | cex 7 cycles | `fv_dispatch.sv:146` assert(g_noff == (tmul(g_tau, {16'd0, d_in}) << 9));   // tau * d_in * |
| fv_agu_main | AGU | A1-A5 + RB (OUT = 16, PF = 0, 1-2 units of 1-2 entries) | PASS | **BOUNDED** | 601 | no violation to depth 23 (timeout) |  |
| fv_agu_main20 | AGU | A1-A5, bases < 2^20 (faster solver, same logic) | PASS | **BOUNDED** | 602 | no violation to depth 23 (timeout) |  |
| fv_agu_f1 | AGU | FAULT 1: no 4 KB split | FAIL | **FAIL** | 4 | cex 9 cycles | `fv_agu.sv:164` assert({1'b0, araddr[11:0]} + {8'd0, nb, 4'd0} <= 13'd4096); |
| fv_agu_f2 | AGU | FAULT 2: N1 entries use the N0 base | FAIL | **FAIL** | 3 | cex 9 cycles | `fv_agu.sv:168` assert(araddr[31:0] == ea); |
| fv_agu_f3 | AGU | FAULT 3: unit_end tag on the entry's first read | FAIL | **FAIL** | 6 | cex 9 cycles | `fv_agu.sv:174` assert(tq_tag[25] == unit_last_read); |
