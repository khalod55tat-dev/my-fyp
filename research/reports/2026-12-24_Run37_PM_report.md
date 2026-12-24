# BitSieve Run 37 · 2026-12-24 · PM · First vector-unit RTL block: RMSNorm on 16 fp32 lanes (`rtl/bs_vu_norm.sv`)

## Summary
- The vector unit (VU) has its first RTL block. `rtl/bs_vu_norm.sv` computes the A3 §7.5 RMSNorm bit-exactly on 16 fp32 lanes. It reuses the Run-36 `bs_fp_mul` / `bs_fp_add` operators. Each job handles 1 to 8 vectors of up to 1 024 elements.
- Verification [sim]: 65 jobs (edge cases, 45 random jobs, 15 real Qwen3-0.6B norms from layers 0 / 13 / 27) pass in both **Icarus Verilog and Verilator**. Every y beat is bit-exact and written exactly once. The 5 planted faults are caught in all 4 cases on both simulators (24 / 24 verdicts as expected).
- Cycles [sim]: 676 for a 1 × 1 024 norm and 305 for 8 head norms of 128. The formula 8·nbeat + n_vec·nbeat + 89 + 11·n_vec matches all 65 jobs exactly. Per token this is **64 152 cycles, against 22 808 in the Run-11 model**: 62.2 → 61.6 tok/s at ctx 512 [est].
- Cause: the A3 lane-ordered sum has a strict left-to-right chain, and the fp32 adder takes 7 cycles, so a single vector gets only one beat per 8 cycles. Fusing the sum of squares into the residual add that produces h removes most of this without a spec change: 29 592 cycles, 62.1 tok/s [est]. The sum order itself does not matter numerically [meas].
- Area [est, Yosys]: about 17 200 LUT, 12 600 FF, 70 DSP48E2 and 48 RAM32M16, with 12 LUT levels. The first version was 29 500 LUT. Changing the accumulators to per-lane LUT RAMs and making the tree operand a 4:1 multiplexer cut 12 300 LUT. The 16 lanes are the VU's element datapath, and RoPE, SiLU·mul, the residual add and the final scale will reuse them.

## What I did
- Decision (unattended): the BACKLOG now opens with the "order of work from 24 Dec" from Khalid's chat session. Its first item, Vivado results, has no input yet, because `work/vivado/ooc.csv` has not been pushed. So I took the second item, VU RTL first block (fp32 lane operators + RMSNorm, Verilator from the start). The Run-36 next item (depth audit) is deferred. Today is not a Saturday, so there is no digest; the Week 3–4 digest is due Sat 26 Dec PM.
- The INPUTS one-time job is done: the repo versions of A3, BACKLOG and LOG (with this run's edits) were copied to the project, and the job section was removed.
- RTL `rtl/bs_vu_norm.sv` (new). A job runs four phases:
    - SQ: each lane adds h·h into its own sum of vector s. Issue slots repeat every 8 cycles, one slot per vector, because a lane can only add the next beat of a vector after its previous sum is written back. The read-to-write-back distance is 11 cycles: read at t, fmul input at t+1, fadd input at t+4, write-back at t+11.
    - TREE: four halving levels (8-4-2-1) on the lane adders.
    - SCAL: a scalar pipeline (2 fmul, 1 fadd and a 256 × 32-b rsqrt ROM) computes t = ss·inv_d, a = t + ε, r0 (ROM and exponent shift), then one Newton step.
    - OUT: y = (h·r)·g at one beat per cycle. g is read 3 cycles after h.
    - Accumulators: 16 LUT RAMs of 8 × 32 b, written without reset.
    - Planted faults: FAULT 1 to 5.
    - The ROM table is generated from the golden model (`gen_rom.py`).
- Simulation: `sim/2026-12-24_run37_vu_rmsnorm/` contains:
    - `gen_vectors.py`: the 4 cases. The golden output is asserted equal to the stored Run-15 x / x2 / qn / kn.
    - `sv/tb_vu_norm.sv`: one testbench for Icarus and Verilator.
    - `sv/run_sv.sh`: runs the regression on either simulator, with or without the planted faults.
    - `order.py`: sum-order numerics.
    - `analyse.py`: cycle formula and token time.
    - `charts.py`.
    - `synth/synth.sh` and `synth/hier.sh`: Yosys runs.
- CI: Icarus part 5 gets +2 positive and +2 negative checks (`scripts/ci_sv.sh`). The GitHub Actions Verilator job gets a new step that runs the Verilator regression with faults. `bash scripts/lint.sh` stays at 0 warnings, and the new block also lints clean on its own.
- Environment: I installed Icarus, Yosys and Verilator 5.054 and fetched the draw.io viewer. I did not run the GPT-2 download of `daily_setup.sh` or `get_qwen3.sh`, because the real vectors come from the committed Run-15 files and no weights are needed.

## Results

| Job | n_vec × d | cycles [sim] | Run-11 model |
|---|---|---|---|
| input / post-attention norm | 1 × 1 024 | 676 (SQ 525, TREE 36, SCAL 42, OUT 73) | 184 |
| q or k head norms | 8 × 128 | 305 (SQ 77, TREE 64, SCAL 91, OUT 73) | 440 for all 24 heads |

| Per token (28 layers + final norm) | RMSNorm cycles | ms | tok/s, ctx 512 |
|---|---|---|---|
| Run-11 op-level model [sim] | 22 808 | 0.091 | 62.20 |
| RTL as built [sim cycles, est token] | 64 152 | 0.257 | 61.57 |
| RTL, SQ fused into the residual add [est] | 29 592 | 0.118 | 62.10 |

- **Verification [sim]:**
    - syn_edge: 5 jobs, 187 beats. Covers zeros, −0, squares that underflow to zero, values of 1e17, an outlier of −3.1e4, d = 16, ε = 1e-5, and strides.
    - syn_rand1 / syn_rand2: 22 + 23 jobs, 3 112 beats.
    - real: 15 jobs, 960 beats.
    - All PASS in both simulators, with identical cycle counts.
    - FAULT 1 to 5 FAIL in every case on both simulators. F4 (stale accumulator) has different error counts in the two simulators, because the uninitialised RAM is X in Icarus and 0 in Verilator. F3 (ε missing) shows up on real data, in 640 of 960 beats.
- **Sum order [meas]:** on the 6 real d = 1 024 inputs, both orders give the same maximum relative error of ss against float64, 7.6·10⁻⁸. A 16 × 8 interleaved order (one beat per cycle for a single vector) gives the same. On 2 000 random vectors the maximum is 2.5·10⁻⁷ for the A3 order and 1.7·10⁻⁷ for the interleaved order. y differs by at most 5 ulp, and the error against float64 is dominated by rsqrt (3–6·10⁻⁶) in both cases. Changing the order would therefore only buy speed, and it would break the Run-15/16 bit-exact vectors.
- **Yosys [est, not Vivado]:**
    - First version: 29 500 LUT. The accumulator array was mapped to 4 096 flip-flops with 128:1 multiplexers.
    - Final: 17 199 LUT, 12 566 FF, 70 DSP48E2, 48 RAM32M16, 747 SRL16E, 12 LUT levels (with the 24 × 24 products as DSPs).
    - Per-module split: 17 bs_fp_add at about 635 LUT each (≈ 10.8 k), 34 bs_fp_mul at about 134 LUT each (≈ 4.6 k), and glue of about 3.4 k LUT.
    - Together with the engine and the LM head (≈ 65 k LUT, README), the KV260 would be at about 70 % of its 117 k LUT with only this VU block.
- **Caveats:**
    - The vector memory in the testbench is ideal: 1-cycle reads, no back-pressure.
    - The fused-SQ number is an estimate. That block does not exist yet.
    - Token deltas assume that the VU is not overlapped with the engine, as in the Run-11 model.
    - The Run-11 model's E = 16 lanes at "1 pass = d/16 + 16 cycles" was too optimistic for reductions. Its other element passes (scale, RoPE, SiLU) have no loop-carried sum, so they should hold.

## Design changes
A3 edits (version line, §3.1 new "Run 37" bullet, §7.5 RTL note, §10 Run-37 kit, §11 item 5, §12) in the project and in repo `docs/`:
- **New block 12 (VU) `bs_vu_norm`:** RMSNorm on 16 fp32 lanes with the §7.5 operators. The job interface is n_vec ≤ 8, nbeat ≤ 64, bases, strides, inv_d and ε. The cycle formula is the one above.
- **Rule for the next VU blocks [spec, proposed]:** a sum with the A3 lane order must not be a separate pass over a single vector. It must be accumulated where its input is produced: Σh² in the residual-add pass, Σp in the softmax pass. Alternatively, it must interleave at least 8 independent vectors. The §7.5 number rules are unchanged.

## New in this run
- **LightningRMS** (Sür & Öztürk, GLSVLSI 2026): a mixed-precision RMSNorm accelerator on a Kintex UltraScale+ at 385 MHz, with fp32 accumulation, ping-pong FSMs and a fast inverse square root. It sustains 13.8 elements per cycle and agrees with an fp32 reference to ≤ 1 BF16 ulp. It is the closest RMSNorm hardware row for the thesis. Its ping-pong idea (accumulate the next vector while normalising the current one) would also hide our SQ phase for back-to-back norms. https://research.sabanciuniv.edu/id/eprint/54340/
- **Paidimarri, Cevrero, Brisk & Ienne** (FCCM 2009): fp32 multiply-accumulate with single-cycle accumulation on a Stratix III, using a carry-save, non-normalised "base-32" accumulator (221–263 MHz). It shows the price of single-cycle fp accumulation: the result is not IEEE-rounded. That is why we keep the IEEE adder plus scheduling. https://www.epfl.ch/labs/lap/wp-content/uploads/2018/05/PaidimarriApr09_FpgaImplementationOfASinglePrecisionFloatingPointMultiplyAccumulatorWithSingleCycleAccumulation_FCCM09.pdf
- **Uguen & de Dinechin** (HAL 2017, design-space exploration of the Kulisch accumulator): an exact wide fixed-point accumulator with one-cycle accumulation at about 344 MHz on Kintex-7. Because it is exact, the result does not depend on the summation order, and 1 000 summands take about 1 111 cycles instead of about 24 000 with an IEEE adder. The cost is several times the resources. It is an option if the §7.5 sum rule is ever changed to an exact sum (order-free, so single vectors run at bus rate). https://core.ac.uk/download/132068379.pdf
- **MIVE** (Alexandridis & Dimitrakopoulos, arXiv 2606.17781, already listed in Run 15): an integer vector engine that shares one multiply-add for RMSNorm, Softmax and LayerNorm. It is the contrast case to our fp32 lanes. https://arxiv.org/abs/2606.17781

## Diagrams
- Figure R37.1 (format F6): `diagrams/daily/R37_1_VU_RMSNorm_Lanes_F6.{drawio,png}`. It shows the lanes, the accumulator RAMs, the scalar rsqrt pipeline with a real layer-13 worked example, the phases and the results, with charts R37_2 (cycles by phase, cycles per token) and R37_3 (verification matrix, sum order, Yosys) embedded.
- Solid-set redraw: none left (S1–S10 were done by Run 15).

<!-- FIGURES -->

## What I need from Khalid
- Still the Vivado out-of-context run (`fpga/README.md` step 1). If possible, add `bs_vu_norm` to the list. The Yosys numbers for the fp32 adders (≈ 635 LUT each) are the main uncertainty for fitting the VU.
- Nothing else new.

## Next steps
- Run 38: the VU element-pass block on the same lanes: residual add with the fused Σh² (feeding bs_vu_norm's TREE/SCAL directly), final scale (y_int → fp32) and q8 quantise. This checks the fused-SQ estimate in RTL.
- Then RoPE and SiLU·mul (exp2 / rcp SFUs), then attention. Run 36's depth audit (bs_topk, bs_refine 20 levels) waits for Vivado.
- Week 3–4 digest on Sat 26 Dec PM.

## Sources
- [LightningRMS, GLSVLSI 2026](https://research.sabanciuniv.edu/id/eprint/54340/)
- [Paidimarri et al., FCCM 2009](https://www.epfl.ch/labs/lap/wp-content/uploads/2018/05/PaidimarriApr09_FpgaImplementationOfASinglePrecisionFloatingPointMultiplyAccumulatorWithSingleCycleAccumulation_FCCM09.pdf)
- [Uguen & de Dinechin, Design-space exploration for the Kulisch accumulator](https://core.ac.uk/download/132068379.pdf) (HAL: https://hal.archives-ouvertes.fr/hal-01488916)
- [MIVE, arXiv 2606.17781](https://arxiv.org/abs/2606.17781)
