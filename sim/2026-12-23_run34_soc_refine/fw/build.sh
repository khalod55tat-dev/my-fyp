#!/usr/bin/env bash
# build the Run-34 one-descriptor head firmware for one case: bash build.sh <case dir with fw_data.h> -> <case dir>/fw.hex (+ fw.elf, fw.lst)
# start.S / link.ld / bs.h are the Run-24 files (sim/2026-12-15_run24_pcpi_firmware/fw).
set -e; C=$(realpath "$1"); cd "$(dirname "$0")"; F24=../../2026-12-15_run24_pcpi_firmware/fw
riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -O2 -ffreestanding -nostdlib -nostartfiles -fno-builtin -I"$C" -I$F24 \
  -T $F24/link.ld -o "$C/fw.elf" $F24/start.S main_refine.c -lgcc
riscv64-unknown-elf-objcopy -O binary "$C/fw.elf" "$C/fw.bin"
riscv64-unknown-elf-objdump -d "$C/fw.elf" > "$C/fw.lst"
python3 -c "
b = open('$C/fw.bin','rb').read(); b += bytes(-len(b) % 4)
assert len(b) <= 65536 - 4096, len(b)
open('$C/fw.hex','w').write(''.join('%08x\n' % int.from_bytes(b[i:i+4], 'little') for i in range(0, len(b), 4)))
print('fw.hex', len(b), 'bytes')"
rm -f "$C/fw.bin"
