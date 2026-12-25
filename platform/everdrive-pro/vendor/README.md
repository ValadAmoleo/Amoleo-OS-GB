The C hardware library and header are from
[krikzz/gba-pro-pub](https://github.com/krikzz/gba-pro-pub), commit
`cb1dc20e8a642469f2c089126e8c49ea50822e6e`, under the included MIT licence.

`everdrive.c` and `everdrive.h` are unmodified. The small `sys.h` / `appmain.h`
shims supply devkitARM/libgba types instead of the SDK sample application's
own declarations. Only referenced library functions are linked.
