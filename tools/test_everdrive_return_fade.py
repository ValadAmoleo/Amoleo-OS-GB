"""Capture native GBA return fading, DMA freeze and the black handoff."""
from pathlib import Path
import argparse,ctypes as C,json,subprocess
from test_preview import Emulator
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--core',type=Path,required=True);a=p.parse_args()
    work=ROOT/'work/everdrive-pro';out=work/'return-fade-test';out.mkdir(exist_ok=True)
    sdk=Path('C:/devkitPro');binary=sdk/'devkitARM/bin';gcc=binary/'arm-none-eabi-gcc.exe'
    def run(cmd):return subprocess.check_output([str(x) for x in cmd],text=True)
    symbols={line.split()[-1]:int(line.split()[0],16) for line in run([
        binary/'arm-none-eabi-nm.exe','-n',work/'native-hotkey-runtime.elf']).splitlines() if len(line.split())==3}
    freeze=symbols['exit_fade']|1
    linker=out/'test.ld'
    linker.write_text((sdk/'devkitARM/arm-none-eabi/lib/gba_cart.ld').read_text())
    specs=out/'test.specs';specs.write_text((work/'payload.specs').read_text())
    elf=out/'return-fade.elf';rom=out/'return-fade.gba'
    run([gcc,'-Os','-mcpu=arm7tdmi','-marm','-mthumb-interwork','-specs='+str(specs),
         '-Wl,-T,'+str(linker),'-I'+str(ROOT/'common'),'-I'+str(sdk/'libgba/include'),
         '-DSLOT_TEST_FREEZE_ADDRESS='+hex(freeze),ROOT/'tests/everdrive_return_fade.c',
         '-L'+str(sdk/'libgba/lib'),'-lgba','-o',elf])
    run([binary/'arm-none-eabi-objcopy.exe','-O','binary',elf,rom])
    run([sdk/'tools/bin/gbafix.exe',rom])
    data=bytearray(rom.read_bytes()).ljust(0x800600,b'\0')
    runtime=(work/'native-hotkey-runtime.bin').read_bytes()
    data[0x800000:0x800498]=(work/'firmware-menu-test.gba').read_bytes()[0xdfd4:0xe46c]
    data[0x8000de:0x8000e6]=bytes.fromhex('ee4a1278023ac046')
    data[0x8000ea:0x8000ec]=bytes.fromhex('7047')
    data[0x800498:0x800498+len(runtime)]=runtime
    import struct
    struct.pack_into('<3I',data,0x8005f4,2,4,12)
    cases=[]
    for variant in range(5):
        struct.pack_into('<I',data,0x8005f4,0xa2 if variant==4 else 2);rom.write_bytes(data)
        e=Emulator(a.core)
        try:
            e.load(rom);e.run(20)
            result=(C.c_uint*18).from_address(e.ewram[0]+0x3f000)
            result[17]=variant;result[16]=1;e.run(5)
            assert result[0]==0x52464144 and result[1]==1,list(result)
            baseline=max(e.frame.tobytes());result[16]=2
            frames=[];peaks=[]
            for _ in range(75):
                e.run(1);raw=e.frame.tobytes();frames.append(round(sum(raw)/len(raw),3));peaks.append(max(raw))
            assert result[0]==0x52464144 and result[1]==3,list(result)
            if variant==4:
                assert max(peaks)==255 and result[4]==0,'Normal native menu lost its forced blank'
                continue
            assert result[4]==1,list(result)
            assert max(peaks)<=max(baseline,160),('bright/white handoff',variant,max(peaks))
            black=frames.index(0);last=max(i for i,x in enumerate(frames) if x==0)
            assert len(set(frames[:black]))>=5,('missing fade out',variant,frames)
            assert len(set(frames[last+1:]))>=5,('missing fade in',variant,frames)
            assert last-black>=19,('black hold interrupted',variant,frames)
            assert all(frames[i+1]<=frames[i] for i in range(black)),('fade out brightened',variant,frames)
            assert all(frames[i+1]>=frames[i] for i in range(last,len(frames)-1)),('fade in darkened',variant,frames)
            cases.append({'variant':variant,'max_channel':max(peaks),'black_frames':last-black+1,'frames':frames})
        finally:e.close()
    report={'status':'pass','cases':cases,'scope':'Unmodified production MICC fade binary and actual installed native blank-selector instructions; mode 3/4, windows with effects initially off, active HBlank DMA, black hold and shared frontend fade-in. Normal menu marker retains native forced blank, exit marker selects black. No separate fade-stage or one-byte MCU-patch mock. Full physical capture, IRQ timing and save recovery still need cartridge confirmation.'}
    (work/'return-fade-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({**report,'cases':[{k:v for k,v in c.items() if k!='frames'} for c in cases]},indent=2))

if __name__=='__main__':main()
