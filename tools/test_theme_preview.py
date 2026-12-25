"""Pixel-for-pixel comparison: Windows preview DLL vs real GBA ARM renderer."""
from pathlib import Path
import argparse,ctypes as C,json,subprocess
from PIL import Image
from theme_model import Preview,RESOURCES,build_theme
from test_preview import Emulator
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--core',type=Path,required=True);a=p.parse_args()
    work=ROOT/'work/theme-tool/check';work.mkdir(parents=True,exist_ok=True)
    image=Image.new('RGB',(480,320));image.putdata([((x*3)%256,(y*5)%256,(x+y)%256) for y in range(320) for x in range(480)])
    sdk=Path('C:/devkitPro');gcc=sdk/'devkitARM/bin/arm-none-eabi-gcc.exe';preview=Preview();cases=0;stock_cases=0
    for tint in ('#242429','#e0e0dc','#426980'):
        blob=build_theme(image,tint);(work/'theme.bin').write_bytes(blob)
        source=work/'data.s'
        source.write_text('.section .rodata\n.align 2\n'+''.join(f'.global {name}\n{name}:\n.incbin "{path.as_posix()}"\n.align 2\n' for name,path in [('theme_blob',work/'theme.bin'),('carts_flat',RESOURCES/'carts-0.bin'),('carts_real',RESOURCES/'carts-1.bin')]))
        for platform in ('omega','pro'):
            elf=work/f'{platform}.elf';rom=work/f'{platform}.gba'
            cmd=[gcc,'-Os','-mcpu=arm7tdmi','-mthumb','-mthumb-interwork','-specs=gba.specs','-I'+str(ROOT/'common'),'-I'+str(sdk/'libgba/include')]
            if platform=='pro':cmd+=['-DSLOT_EVERDRIVE_PRO=1','-DCART_DEFAULT_CHUNKY=1']
            subprocess.run([str(x) for x in cmd+[ROOT/'tests/theme_preview_gba.c',ROOT/'common/slot_blit.s',source,'-L'+str(sdk/'libgba/lib'),'-lgba','-o',elf]],check=True,capture_output=True)
            subprocess.run([str(sdk/'devkitARM/bin/arm-none-eabi-objcopy.exe'),'-O','binary',str(elf),str(rom)],check=True)
            subprocess.run([str(sdk/'tools/bin/gbafix.exe'),str(rom)],check=True,capture_output=True)
            e=Emulator(a.core)
            try:
                e.load(rom);e.run(60)
                for flags in range(16):
                    C.c_uint.from_address(e.ewram[0]+0x3f000).value=flags;e.run(20)
                    assert C.c_uint.from_address(e.ewram[0]+0x3f004).value==flags+1,(platform,flags,'fixture incomplete')
                    preview.render(blob,bool(flags&1),platform,bool(flags&2),bool(flags&4),bool(flags&8))
                    arm=C.string_at(e.vram[0],240*160*2)
                    assert arm==bytes(preview.output),(platform,flags,'preview differs from GBA VRAM')
                    cases+=1
                if tint=='#426980':
                    stock=preview.libs[platform].slot_stock_preview
                    stock.argtypes=[C.c_uint,C.c_void_p,C.c_uint,C.c_uint,C.c_uint,C.c_uint,C.c_void_p]
                    stock.restype=C.c_uint
                    for appearance in range(3):
                        for flags in range(16):
                            command=((appearance+1)<<4)|flags
                            C.c_uint.from_address(e.ewram[0]+0x3f000).value=command;e.run(20)
                            assert C.c_uint.from_address(e.ewram[0]+0x3f004).value==command+1
                            assert stock(appearance,preview.carts[flags&1],flags&1,bool(flags&2),bool(flags&4),bool(flags&8),preview.output)
                            assert C.string_at(e.vram[0],240*160*2)==bytes(preview.output),(platform,appearance,flags,'built-in theme differs from GBA VRAM')
                            stock_cases+=1
            finally:e.close()
    report={'status':'pass','cases':cases+stock_cases,'custom_cases':cases,'built_in_cases':stock_cases,'pixels_per_case':38400,'comparison':'Exact RGB555 framebuffer bytes: Windows DLL vs ARM7TDMI in mGBA; both backends, both styles/fonts, titles on/off, home/settings.','tints':['Black','White','Custom blue'],'built_in_themes':['Wood','Dark','Light'],'physical_display_tested':False}
    (work.parent/'preview-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
