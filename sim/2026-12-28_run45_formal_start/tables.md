# Run 45 tables: two-copy "nothing survives a start" checks [formal, bounded]

FREE: free initial state, start at cycle 0. HIST: reset, independent free inputs for H = 8 cycles, common start at 8. Depth = BMC frames; "start + k" = cycles after the start edge.

| job | result | depth | s | failing outputs | reading |
|---|---|---|---|---|---|
| agu_free | BOUNDED | clean to start + 20 | 600 | – | no violation (bounded) |
| agu_hist | PASS | clean to start + 19 | 252 | – | no violation |
| agu_nc_free | FAIL | violation at start + 1 | 3 | arvalid | without the start contract (slice idle) reads still outstanding change arvalid: by design |
| agu_r44_free | FAIL | violation at start + 1 | 3 | tq_tag | Run-44 bs_agu: STREAM read tags carry the previous matrix tile index tau |
| agu_r44_hist | FAIL | violation at start + 1 | 8 | tq_tag | same, reachable: a grant of tile 0x800 in the history, then a STREAM job |
| ctrl_c_free | FAIL | violation at start + 2 | 18 | stat_data | fr_on (front-end-exposed flag) set while idle: CYC_FRONT keeps counting after bs.cfg (every job clears it in FLUSH) |
| ctrl_c_hist | BOUNDED | clean to start + 16 | 601 | – | no violation (bounded) |
| ctrl_free | FAIL | violation at start + 2 | 8 | stat_data | BEATS_PLANNED (stat_data) took an engine event that arrived while idle, with the last job's planned beats pb |
| ctrl_hist | FAIL | violation at start + 2 | 10 | stat_data | same, reachable only if the engine reports plan writes / tiles while no job runs (it cannot): counters are totals by design |
| dispatch_free | BOUNDED | clean to start + 16 | 600 | – | no violation (bounded) |
| dispatch_hist | PASS | clean to start + 19 | 586 | – | no violation |
| dispatch_ord_free | BOUNDED | clean to start + 12 | 600 | – | no violation (bounded) |
| dispatch_r43_free | FAIL | violation at start + 3 | 3 | gnt | Run-43 bs_dispatch: rr not cleared (fixed in Run 44) → first grant to another slice |
| dispatch_r43_hist | FAIL | violation at start + 3 | 3 | gnt | same, reachable: a grant in the 8-cycle history moves rr |
| planner_free | FAIL | violation at start + 1 | 1 | busy, done, empty, t_ready | stale event register (bv) while idle: its V_MEND is applied after the start clears in the same cycle |
| planner_hist | BOUNDED | clean to start + 17 | 300 | – | no violation (bounded) |
| reduce_free | FAIL | violation at start + 1 | 4 | done | a reduce read still in the 2-stage sum pipeline at the start (contract: quiet ≥ 3 cycles) |
| reduce_hist | BOUNDED | clean to start + 17 | 600 | – | no violation (bounded) |
| router_free | FAIL | violation at start + 2 | 1 | err | read / write pointers differ while the FIFO is empty (unreachable: wp − rp = cnt) |
| router_hist | BOUNDED | clean to start + 10 | 600 | – | no violation (bounded) |
| smerge_free | BOUNDED | clean to start + 12 | 600 | – | no violation (bounded) |
| smerge_hist | BOUNDED | clean to start + 11 | 600 | – | no violation (bounded) |
