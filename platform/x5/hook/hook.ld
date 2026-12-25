SECTIONS { .all 0x02020000 : SUBALIGN(4) { *(.text.entry) *(.text*) *(.rodata*) *(.glue*) *(.v4_bx) *(.data*) *(.bss*) } }
