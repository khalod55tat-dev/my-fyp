# Run 24 firmware start-up for bs_soc (PicoRV32, RV32I): stack at the top of the 64 KB firmware BRAM, zero .bss, main().
    .section .text.start
    .global _start
_start:
    li   sp, 0x10000
    la   t0, _bss_start
    la   t1, _bss_end
1:  bgeu t0, t1, 2f
    sw   zero, 0(t0)
    addi t0, t0, 4
    j    1b
2:  call main
    li   t0, 0x10000000
    li   t1, 0xB5FFFFFF
    sw   t1, 0(t0)          # end marker to the mailbox
3:  j    3b
