# Astra → my-fyp port notes (for Run 23, one-time job)

Mirror of the project doc `claude/fyp2/daily/ASTRA_PORT_NOTES.md`.

Source: Khalid's handoff PDF "BitSieve A3.1 · Astra" (14 Dec 2026). Astra lives in a separate private repo `my-fyp-astra` (main b336510, branched from Run-21 commit 98eb840); the scheduled runs cannot read it. These notes carry everything needed from the PDF's diffs. Khalid's decision (14 Dec): **keep working on `my-fyp`, port the useful Astra fixes in the next run; he merges both repos himself at the weekend.** So keep changes clean, small and well documented (one commit per fix if practical) to ease his merge.

## Port these (correctness first), each with a failing test before the fix
1. **Plan RAM capacity.** Worst case = 32 groups × (1 SC + 64 N0 runs + 64 N1 runs) = **4 128** entries at d_in 4096 (alternating hi/skip). Current RAM = 4096 × 32 with 12-bit addresses → silent wrap. Fix: `PLAN_DEPTH = 4128`, 13-bit `pwa`, `pr_addr`, `g_first`, `cur`, unit table `ut[]`, `wcnt`; `p_ready = (pwa < PLAN_DEPTH)` (full rejects writes); `err |= p_valid && !p_ready`. Files: bs_replay, bs_dispatch, bs_agu. Test: synthetic max plan (d_in 4096, alternating hi/skip, M1) — Astra: 4 128 words, 2 tiles, 16 640 reads, 4 259 840 bytes. Fix A3 §6.2 ("analytic worst 24 × 129 = 3 096" is only for d_in 3072).
2. **Empty plan (every column skipped) hangs.** Planner: new output `empty` (pulse with done when no entry exists). Dispatcher: input `plan_empty` → `pdone<=1; active<=0; done<=1`, n_units = 0. Reduce must then emit correctly indexed **zero rows for every tile** without reads. Test: N_any = 0 descriptor (M0) through bs_core.
3. **Planner retires too early under back-pressure.** Add `finishing`: at V_MEND, if a pending word exists set `finishing`, hold `active/busy` until that last word is accepted (`p_valid && p_ready`), then `done`; `t_ready = active && !cfull && !finishing`. Test: hold p_ready low for 100 cycles on the final word; done must pulse once, after acceptance.
4. **y_ready back-pressure in bs_reduce.** Add input `y_ready`; reserve a slot at BRAM read issue: `rr_en = act && (used + {2'd0,a1}) < 4`; 4-entry queue of {τ, row, 144-b sum}; `y_valid = used != 0`; pop on `y_valid && y_ready`; done also needs `!y_valid`. Thread `y_ready` through bs_engine and bs_core (scratchpad port B: tie 1, but test with random ready). Test: random y_ready stalls, every row once and exact.
5. **Plan RAM read port → one enabled synchronous BRAM port.** Mux the granted AGU's address first (`read_index`), then `if (|pr_gnt) pr_data <= pram[read_index]` with no async reset on pr_data; `(* ram_style = "block" *)`. Astra: RAM64M8 325 → 0 (+9 RAMB18) in Yosys.
6. **Bus errors and descriptor checks (bs_ctrl).** Sticky `err` if any accepted R beat has RRESP ≠ 0 (add rresp input per port); responses still drain; discard results of an errored job. In DESC→START, reject d_in = 0, d_in > 4096, d_in not a multiple of 128, n_tiles 0 or > 4096, N_hi > N_any or N_any > d_in, bases not 16-B aligned; set err, done, no reads. (Astra expects N_hi = 0 for M0; our golden uses N_hi = N_any for M0 — keep OUR convention and document the difference.) Test: six invalid descriptors.

## Optional (keep off by default, document)
- **REUSE_X:** keep the last 40-b x word per slice, re-read only when the word index changes (start invalidates). Astra: 49 152 → 568 x-RAM reads on L0 qkv, same cycles. Energy-only; implement only if cheap on top of the Run-22 4-bank x RAM.
- **ZERO_ELIDE:** exact-zero x → physical skip after selection. Changes budget-exact semantics into a ceiling (C1). Do NOT port now; note in BACKLOG.
- `bs_refine_agu` (pass-2 row address source, 1 040-B stride, 65 beats → 5 INCR bursts): BACKLOG for the top-K/VU work.

## Thesis framing note (Khalid + Dr Arnidza decide, do not change on our own)
On the KV260 the engine is in the PL behind the PS DDR controller, not near-DRAM. Astra suggests "BitSieve — An Activation-Steered FPGA Accelerator for Reducing DDR Traffic in LLM Decoding". Mention in the report; no spec change.

## Prior-work rows Astra lists (add to BACKLOG related work if missing)
Mutlu et al. "A Modern Primer on Processing in Memory"; FPGA near-memory computing survey; AMD UG1085 PL–PS interfaces (HP1 + HP2 share XPI 4); FlightLLM; PowerInfer. Verify links before citing.
