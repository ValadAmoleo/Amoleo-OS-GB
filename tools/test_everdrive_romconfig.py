"""Check slot's codec against the actual stock v26.1026 romcfg routines."""
from pathlib import Path
import argparse, ctypes as C, json, struct, subprocess, tempfile
from test_preview import Emulator
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stock-menu',type=Path,required=True)
    p.add_argument('--core',type=Path,required=True)
    p.add_argument('--devkitpro',type=Path,default=Path('C:/devkitPro'))
    a=p.parse_args();binary=a.devkitpro/'devkitARM/bin'
    with tempfile.TemporaryDirectory(dir=ROOT/'work') as folder:
        folder=Path(folder);elf=folder/'probe.elf';blob=folder/'probe.bin'
        subprocess.run([str(binary/'arm-none-eabi-gcc.exe'),'-Os','-mcpu=arm7tdmi','-mthumb','-mthumb-interwork',
            '-ffunction-sections','-fdata-sections','-nostartfiles','-specs=sync-none.specs',
            '-Wl,-Ttext=0x08020000','-Wl,-e,probe','-Wl,--gc-sections','-I'+str(ROOT/'common'),
            str(ROOT/'tests/everdrive_romconfig_probe.c'),'-o',str(elf)],check=True,capture_output=True)
        subprocess.run([str(binary/'arm-none-eabi-objcopy.exe'),'-O','binary',str(elf),str(blob)],check=True)
        symbols=subprocess.check_output([str(binary/'arm-none-eabi-nm.exe'),'-n',str(elf)],text=True)
        entry=next(int(line.split()[0],16)|1 for line in symbols.splitlines() if line.endswith(' T probe'))
        data=bytearray(a.stock_menu.read_bytes()).ljust(0x62000,b'\0')
        # Copy the untouched native image to its expected work-RAM address.
        # Run a small test driver from ROM with a normal IWRAM stack.
        struct.pack_into('<I',data,0,0xea000000|((0x18000-8)//4))
        ops=[0xe59fd028,0xe59f0028,0xe59f1028,0xe59f2028,
             0xe4903004,0xe4813004,0xe2522001,0x1afffffb,0xe59f3018,0xe12fff13,
             0xeafffffe,0xe1a00000,0x03007f00,0x08000000,0x02000000,0x13000//4,entry]
        struct.pack_into('<'+'I'*len(ops),data,0x18000,*ops)
        content=blob.read_bytes();data[0x20000:0x20000+len(content)]=content
        rom=folder/'romconfig.gba';rom.write_bytes(data)
        e=Emulator(a.core)
        try:
            e.load(rom)
            for _ in range(180):
                e.run(1)
                if e.ewram:
                    done,checks,failed=struct.unpack('<3I',C.string_at(e.ewram[0]+0x3f000,12))
                    if done==0x47434647:break
            assert done==0x47434647 and checks>1600 and not failed,(hex(done),checks,failed)
        finally:e.close()
    result={'status':'pass','checks':checks,'failed':failed,'scope':'Real native romcfg reader, writer and CRC32; all 160 legal save/RTC/sensor combinations, corrupt data, missing files, read/write errors. Filesystem alone is stubbed.'}
    (ROOT/'preview/everdrive-romconfig-validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
