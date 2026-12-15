#!/usr/bin/env bash
# build the Run-24 firmware for one case: bash build.sh <case dir with fw_data.h> -> <case dir>/fw.hex (+ fw.elf, fw.lst)
set -e; C=$(realpath "$1"); cd "$(dirname "$0")"
riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -O2 -ffreestanding -nostdlib -nostartfiles -fno-builtin -I"$C" \
  -T link.ld -Wl,--no-relax -o "$C/fw.elf" start.S main.c -lgcc 2>&1 || \
riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -O2 -ffreestanding -nostdlib -nostartfiles -fno-builtin -I"$C" \
  -T link.ld -o "$C/fw.elf" start.S main.c
riscv64-unknown-elf-objcopy -O binary "$C/fw.elf" "$C/fw.bin"
riscv64-unknown-elf-objdump -d "$C/fw.elf" > "$C/fw.lst"
python3 -c "
import sys; b = open('$C/fw.bin','rb').read(); b += bytes(-len(b) % 4)
assert len(b) <= 65536 - 4096, len(b)
open('$C/fw.hex','w').write(''.join('%08x\n' % int.from_bytes(b[i:i+4], 'little') for i in range(0, len(b), 4)))
print('fw.hex', len(b), 'bytes')"
