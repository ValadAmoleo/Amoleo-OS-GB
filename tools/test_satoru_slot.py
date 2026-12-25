"""Exercise actual GB/GBC CPU, hotkeys, menu, save roundtrip and black exit."""
from pathlib import Path
import argparse,ctypes as C,json,tempfile
from test_preview import Emulator
from test_emulator import gb_rom
ROOT=Path(__file__).resolve().parents[1]
def live_rom(color):
    data=gb_rom(color)
    end=max(i for i,v in enumerate(data) if v)+1
    assert data[end-4:end-2]==bytes.fromhex('00c3')
    loop=end-4
    # A real GB CPU heartbeat in WRAM, rather than just the GBA display clock.
    code=bytes.fromhex('2101c03420022334c3')+bytes([loop&255,loop>>8])
    data[loop:loop+len(code)]=code
    # This is a GB/GBC CPU fixture, not an SGB border-loading program. The
    # Omega fixture's partial SGB packet deliberately never supplies a full
    # border and can leave upstream Satoru in its SGB capture dry run.
    data[0x146]=0
    check=0
    for value in data[0x134:0x14d]:check=(check-value-1)&255
    data[0x14d]=check
    data[0x14e:0x150]=(sum(data[:0x14e]+data[0x150:])&65535).to_bytes(2,'big')
    return data
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--core',type=Path,required=True);a=p.parse_args()
    work=ROOT/'work/satoru-slot/test'
    symbols={l.split()[-1]:int(l.split()[0],16) for l in (work/'symbols.txt').read_text().splitlines() if len(l.split())==3}
    cases=[];checks=0
    with tempfile.TemporaryDirectory(dir=ROOT/'work') as directory:
        for color in [False,True]:
            path=Path(directory)/('test-gbc.gba' if color else 'test-gb.gba')
            path.write_bytes((work/'satoru-slot.gba').read_bytes()+live_rom(color))
            e=Emulator(a.core)
            try:
                e.load(path);e.run(420)
                def pointer(name):
                    v=symbols[name]
                    return (e.ewram[0]+v-0x02000000 if v<0x03000000 else e.iwram[0]+v-0x03000000)
                def get(name):return C.c_uint.from_address(pointer(name)).value
                def put(name,n):C.c_uint.from_address(pointer(name)).value=n
                def check(x,label):
                    nonlocal checks
                    checks+=1
                    assert x,(color,label,{n:get(n) for n in ['Slot_SatoruVBlanks','Slot_SatoruTestExit','main_ui_selection','slot_hold','slot_menu','slot_exit','slot_keys','Slot_SatoruFade']})
                def press(keys,frames=2,after=25):e.keys=set(keys);e.run(frames);e.keys=set();e.run(after)
                check(C.c_ubyte.from_address(pointer('XGB_SRAM')+1).value==1,'battery fixture boot')
                press([2],20);check(not get('Slot_SatoruTestExit'),'short Select')
                press([2,3],220);check(get('main_ui_selection')!=0xffffffff,'Start+Select menu; no hold exit while menu open')
                check(not get('Slot_SatoruTestExit'),'menu priority')
                press([0]);check(get('main_ui_selection')==0xffffffff,'B resume')
                for cycle in range(4):
                    before=C.c_ushort.from_address(pointer('XGB_RAM')+1).value
                    e.run(12)
                    check(C.c_ushort.from_address(pointer('XGB_RAM')+1).value!=before,'GB CPU heartbeat after menu close')
                    press([2,3]);check(get('main_ui_selection')!=0xffffffff,'menu reopens repeatedly')
                    press([0]);check(get('main_ui_selection')==0xffffffff,'repeat resume')
                canaries=[get(n) for n in ['CANARY1','CANARY2']]
                e.keys={2};e.run(170);check(not get('Slot_SatoruTestExit'),'hold threshold')
                luminance=[]
                for _ in range(40):
                    e.run(1)
                    if get('Slot_SatoruFade') and not get('Slot_SatoruTestExit'):
                        data=e.frame.crop((80,20,160,140)).tobytes();luminance.append(round(sum(data)/len(data),2))
                check(get('Slot_SatoruTestExit')==1,'hold return path')
                check(max(e.frame.tobytes())==0,'complete black exit')
                check([get(n) for n in ['CANARY1','CANARY2']]==canaries,'IWRAM canaries')
                e.keys=set();e.lib.retro_reset();e.run(420)
                check(C.c_ubyte.from_address(pointer('XGB_SRAM')+1).value==2,'battery survives full reset')
                check(not get('Slot_SatoruTestExit'),'cold boot no return')
                press([2,3])
                for _ in range(11):press([7])
                check(get('main_ui_selection')==11,'Exit tile selected')
                press([8],2,40)
                check(get('Slot_SatoruTestExit')==1,'manual Exit tile uses same return path')
                check(max(e.frame.tobytes())==0,'manual exit black')
                e.lib.retro_reset();e.run(420)
                put('slot_hold',0);press([2],220);check(not get('Slot_SatoruTestExit'),'disabled hold')
                put('slot_hold',8);put('slot_menu',0x300)
                press([2,3]);check(get('main_ui_selection')==0xffffffff,'old chord inactive')
                press([10,11]);check(get('main_ui_selection')!=0xffffffff,'rebound L+R menu')
                press([0]);press([2],220);check(not get('Slot_SatoruTestExit'),'old return inactive')
                press([3],220);check(get('Slot_SatoruTestExit')==1,'rebound Start returns')
                check(max(e.frame.tobytes())==0,'rebound exit black')
                cases.append({'system':'GBC' if color else 'GB','cpu_heartbeat_after_resume':True,'repeated_menu_cycles':4,'hold_return':True,'rebind':True,'battery_roundtrip':True,'black_fade':True,'fade_luminance':luminance})
            finally:e.close()
    report={'status':'pass','checks':checks,'cases':cases,'scope':'Full modified emulator with self-authored GB/GBC battery games. Settings bank read and final MCU/RT reboot shimmed; actual CPU WRAM heartbeat across repeated menu resumes, controls, physical VBlank clock, menu, SRAM backup/config, raster IRQ/fade and reset save persistence run. Cartridge IO still requires hardware.'}
    (ROOT/'work/everdrive-pro/satoru-slot-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
