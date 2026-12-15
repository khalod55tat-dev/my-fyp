/* Run 24: firmware image in the 64 KB firmware BRAM at 0 (A3 §3). */
MEMORY { RAM (rwx) : ORIGIN = 0x00000000, LENGTH = 0x10000 }
SECTIONS {
  .text : { *(.text.start) *(.text*) } > RAM
  .rodata : { *(.rodata*) *(.srodata*) } > RAM
  .data : { *(.data*) *(.sdata*) } > RAM
  .bss : { _bss_start = .; *(.bss*) *(.sbss*) *(COMMON) . = ALIGN(4); _bss_end = .; } > RAM
}
