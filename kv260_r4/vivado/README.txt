BitSieve R4M / KV260 / 150 MHz / Vivado 2025.2
==============================================
R4M = R4C plus read controls in register 0x90, bits 4:3
  0 steered (as R4C)   1 every plane of the used columns   2 every plane of every column
The result y is the same in all three. With bits 4:3 = 0 it behaves like R4C.
ID register 0x74 = 0x52340802 (R4C: 0x52340801).

Extract under C:\FPGA so the folder is C:\FPGA\R4M. Leave R4C intact.
Run START_150.cmd, or in a new Vivado Tcl Console: source C:/FPGA/R4M/R4M_150.tcl
Result: runs/r4m_150/01/candidate (.bit and .hwh). Never use files in pending.
Same clocking, checks and export rules as the R4C package (only names, the
RTL checksums and two RTL files changed: bs_core.sv, bs_slice.sv).

Board: copy r4m_150.bit and .hwh and the host folder next to bs37_balance.py
  python3 host/r4_bench.py --selftest --shapes sources
  sudo -E python3 host/r4_bench.py --bit r4m_150.bit --r4 --shapes sources
bs37_bound.py does not accept this image (it checks the R4C checksums).

Simulated only. No Vivado run, timing result or board speed is included.
