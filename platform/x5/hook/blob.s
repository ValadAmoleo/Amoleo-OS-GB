@ The built patcher, carried by the front end. Made by tools/build_x5.py.
    .section .rodata.x5_hook_blob,"a",%progbits
    .align 2
    .global x5_hook_blob,x5_hook_words
x5_hook_blob:
    .incbin "hook.bin"
    .align 2
x5_hook_end:
x5_hook_words:
    .word (x5_hook_end-x5_hook_blob)/4
