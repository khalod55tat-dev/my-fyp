# Run 30 (2026-12-18 AM): Gumbel CSRs in the bs_soc CPU map + firmware LM-head runs

Main item (BACKLOG, named by Run 29): map the Gumbel CSRs (GSEED, TOK, GSCALE, GSH, rk_ok) into the PicoRV32 address
space of `rtl/bs_soc.sv` (A3 §3 window 0x1100_0000) and run the LM-head pass 1 from C firmware, greedy and Gumbel,
on synthetic heads and on the real Qwen3-0.6B head.

## RTL change (`rtl/bs_soc.sv`)
| offset | register | access |
|---|---|---|
| 0x00 | GSEED_LO | RW |
| 0x04 | GSEED_HI (a write pulses `g_seed_load` one cycle later → 21-cycle key schedule → rk_ok) | RW |
| 0x08 | TOK[13:0] | RW |
| 0x0C | GSCALE[17:0] | RW |
| 0x10 | GSH[4:0] | RW |
| 0x14 | GSTAT {busy[3], err[2], seeded[1], rk_ok[0]} | RO |

CSR writes wait (mem_ready low) while the engine is busy; reads never wait. `FAULT_CSR` 1 = GSEED_HI write does not start
the key schedule, 2 = TOK writes ignored, 3 = GSEED halves swapped, 4 = GSH write lands in GSCALE. bs_core unchanged.

## Files
| file | what |
|---|---|
| `gen_head_soc.py` | `syn <dir>`: the Run-29 synthetic heads regenerated (asserted = Run-29 topk.hex), 3 packed in one DDR image, 6-record program; `real <dir>`: the Run-29 real 'en' p37 S2.0 cases (greedy K 512, Gumbel K 128), 3-record program |
| `fw/main_head.c`, `fw/build.sh` | firmware (Run-24 start.S / link.ld / bs.h): x + descriptor, GSEED + rk_ok poll, TOK / GSCALE / GSH, bs.cfg / run / wait, bs.stat 2 / 5 / 11 / 12–15, check word, 16-word mailbox record |
| `sv/tb_soc_head.sv`, `sv/build.sh`, `sv/run_sv.sh` | testbench (result words = golden set + order, each once; no y-row write; mailbox vs expect.hex; no CSR / scratchpad write while busy; trap; BFM protocol), build, regression `syn` / `faults` / `real` |
| `vectors/syn_soc/` | synthetic case incl. `ddr.hex`, `fw.hex` (CI) |
| `vectors/real_soc/` | real case without the DDR image (use `work/run29/img_S2/ddr.hex`) |
| `analyse.py`, `charts.py` | `analysis.json`, `tables.md`, `R30_2_soc_head_timeline.png`, `R30_3_soc_head_verif.png` |
| `synth/synth.sh` | Yosys 0.33 estimate of the bs_soc glue before (`bs_soc_run29.sv`) and after the CSR block (bs_core / picorv32 / bs_pcpi black boxes, `-nolutram`) |
| `sv_results.txt`, `mb/` | regression lines, mailbox logs |

## Commands (repo root)
```
apt-get install -y iverilog yosys gcc-riscv64-unknown-elf
python3 sim/2026-12-18_run30_soc_head/gen_head_soc.py syn sim/2026-12-18_run30_soc_head/vectors/syn_soc
bash sim/2026-12-18_run30_soc_head/fw/build.sh sim/2026-12-18_run30_soc_head/vectors/syn_soc
bash sim/2026-12-18_run30_soc_head/sv/run_sv.sh syn        # 4 runs, ~3 min
bash sim/2026-12-18_run30_soc_head/sv/run_sv.sh faults     # 7 runs, ~6 min
# real: needs models/qwen3-0.6b (scripts/get_qwen3.sh) and tokenizers==0.21.1
python3 sim/2026-12-17_run29_head_core/gen_vectors.py real
python3 sim/2026-12-18_run30_soc_head/gen_head_soc.py real work/run30/real_soc
bash sim/2026-12-18_run30_soc_head/fw/build.sh work/run30/real_soc
bash sim/2026-12-18_run30_soc_head/sv/run_sv.sh real       # ~50 min in Icarus (2 full heads)
python3 sim/2026-12-18_run30_soc_head/analyse.py && python3 sim/2026-12-18_run30_soc_head/charts.py
bash sim/2026-12-18_run30_soc_head/synth/synth.sh
```
Labels: [sim] = Icarus Verilog 12, RTL, Run-12 randomised AXI BFM (nominal `+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160`,
harsh `+PAR=50 +PRV=60 +PRR=70 +LMIN=20 +LMAX=300`, real seed 7 with the tb defaults); inputs synthetic (random weights)
or real (Qwen3-0.6B tied head, Run-16 uniform-S planes, FP-model hidden state, prompt 'en' position 37); [est] = Yosys.

## Results (see `tables.md`)
- synthetic program, seeds 1 / 2 / 3 nominal + harsh: PASS; real S2.0 head (rejected, greedy K 512, Gumbel K 128): PASS,
  793 482 / 788 812 cycles from bs.run to the bs.wait return (3.17 / 3.16 ms at 250 MHz) [sim];
- planted faults CSR 1–4, PCPI 1–3: 7 / 7 FAIL;
- control per head record 47–198 CPU cycles (TOK / GSCALE / GSH ≈ 60, new seed + rk_ok poll ≈ 80 more) [sim];
- CSR block + decode ≈ +203 LUT / +136 FF in the bs_soc glue [est].
