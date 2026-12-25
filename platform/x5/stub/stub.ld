SECTIONS { .all 0x0200847c : SUBALIGN(4) { *(.text.entry) *(.text*) *(.rodata*) *(.glue*) *(.v4_bx) *(.data*) *(.bss*) } }
