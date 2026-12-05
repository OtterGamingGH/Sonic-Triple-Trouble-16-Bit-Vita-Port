.arch armv7-a
.arm
.section .vitalink.fstubs.kubridge,"ax",%progbits

/* Vita import records: flags, library NID, function NID, ARM nop.
 * Define KUBRIDGE_WEAK_IMPORTS to emit optional imports instead. */
.macro kubridge_import name, nid
    .balign 16
    .global \name
    .type \name, %function
\name:
#ifdef KUBRIDGE_WEAK_IMPORTS
    .word 0x00010008
#else
    .word 0x00010000
#endif
    .word 0x6db9389b
    .word \nid
    nop
.endm

kubridge_import kuKernelAllocMemBlock, 0x2ef7c290
kubridge_import kuKernelFlushCaches, 0x38b70744
kubridge_import kuKernelCpuUnrestrictedMemcpy, 0x91d9cabc
