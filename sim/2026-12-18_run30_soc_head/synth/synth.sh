#!/usr/bin/env bash
# Yosys 0.33 estimate (synth_xilinx -family xcup, not Vivado) of the bs_soc glue with and without the Run-30 Gumbel CSRs:
# bs_core, picorv32 and bs_pcpi are black boxes, so the numbers are the address decode, mailbox, CSRs, firmware BRAM and
# scratchpad banks only. bs_soc_run29.sv = rtl/bs_soc.sv at commit 78abec6 (before Run 30).
cd "$(dirname "$0")"; R=../../../rtl
echo 00000013 > fw.hex   # dummy firmware image (one NOP) for $readmemh
for v in run29 run30; do
  src=$([ $v = run29 ] && echo bs_soc_run29.sv || echo $R/bs_soc.sv)
  yosys -q -p "read_verilog -sv -lib $R/bs_core.sv $R/bs_pcpi.sv; read_verilog -lib $R/third_party/picorv32.v; read_verilog -sv $src; \
    synth_xilinx -family xcup -top bs_soc -nolutram; tee -o soc_${v}_stat.txt stat" > soc_$v.log 2>&1
  echo "== bs_soc glue $v"; grep -E "LUT[1-6] |FDCE|FDRE|FDPE|FDSE|RAMB|Number of cells" soc_${v}_stat.txt
done
