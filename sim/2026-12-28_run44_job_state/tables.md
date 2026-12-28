# Run 44 tables

## E1: same job, different order (fwd / reversed / alone), per-job memory streams [sim]

| RTL variant | seed | jobs | jobs that differ | max difference |
|---|---|---|---|---|
| v0 Run 43 | 1 | 69 | 45 | 4.73 % |
| v0 Run 43 | 2 | 69 | 43 | 5.53 % |
| vD dispatcher rr cleared | 1 | 69 | 0 | 0.0 % |
| vD dispatcher rr cleared | 2 | 69 | 0 | 0.0 % |
| vP Plan RAM prr cleared | 1 | 69 | 45 | 4.73 % |
| vP Plan RAM prr cleared | 2 | 69 | 43 | 5.53 % |
| v2 both (Run 44) | 1 | 69 | 0 | 0.0 % |
| v2 both (Run 44) | 2 | 69 | 0 | 0.0 % |

v2 = Run-43 RTL with a PL reset before every job: 69 / 69 (seed 1), 69 / 69 (seed 2) jobs identical. vP identical to v0 in every job: {'1': True, '2': True}.
Fix vs v0 in list order: 68 / 138 jobs changed, mean -0.02 %, range -4.37 … 5.53 %.

## E2: exact cycle budget (1.00 × cycles_ref44.txt) on the Run-43 job set [sim]

| run | jobs | over | over at h 1 024 (false alarms) | over at h < 1 024 |
|---|---|---|---|---|
| ok_fwd | 69 | 0 | 0 | 0 |
| ok_rev | 69 | 0 | 0 | 0 |
| ok_ci | 12 | 0 | 0 | 0 |
| f17_fwd | 69 | 54 | 0 | 54 |
| f17_rev | 69 | 54 | 0 | 54 |

FAULT 17 overrun over the reference: {'min': 0.17, 'median': 4.16, 'max': 46.81, 'n_below_3pct': 22} (Run 43's 1.03 budget missed the 22 jobs below 3 %).
New reference vs Run-43 reference (same jobs, per-job streams): {'jobs': 69, 'changed': 44, 'mean_pct': -0.301, 'min_pct': -5.52, 'max_pct': 1.69}.

## Yosys [est]

    bs_dispatch_ord1_run43: LUT 473 FF 321 | Longest topological path in bs_dispatch (length=10):
    bs_dispatch_ord1_run44: LUT 491 FF 321 | Longest topological path in bs_dispatch (length=10):
