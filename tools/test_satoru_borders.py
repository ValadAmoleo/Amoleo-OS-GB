"""Check black margins with real SGB packets and an older saved border setting."""
from pathlib import Path
import argparse,ctypes as C,json,tempfile
from test_preview import Emulator
from test_emulator import gb_rom
ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--core',type=Path,required=True);args=parser.parse_args()
    folder=ROOT/'work/satoru-slot/production'
    symbols={l.split()[-1]:int(l.split()[0],16) for l in (folder/'symbols.txt').read_text().splitlines() if len(l.split())==3}
    results=[]
    with tempfile.TemporaryDirectory(dir=ROOT/'work') as directory:
        for color in [False,True]:
            rom=Path(directory)/('sgb-gbc.gba' if color else 'sgb-gb.gba')
            rom.write_bytes((folder/'satoru-slot.gba').read_bytes()+gb_rom(color))
            emulator=Emulator(args.core)
            try:
                emulator.load(rom);emulator.run(420)
                def ptr(address):
                    return emulator.ewram[0]+address-0x02000000 if address<0x03000000 else emulator.iwram[0]+address-0x03000000
                def byte(name):return C.c_ubyte.from_address(ptr(symbols[name]))
                def margins():
                    for box in [(0,0,240,8),(0,152,240,160),(0,8,40,152),(200,8,240,152)]:
                        assert max(emulator.frame.crop(box).tobytes())==0,(color,box,'margin not black')
                assert not byte('auto_border').value and not (byte('g_satoru_border').value&3)
                assert byte('_autoborderstate').value!=1,'GBC stuck capturing an SGB border'
                if not color:
                    received=C.c_ubyte.from_address(ptr(symbols['GLOBAL_PTR_BASE']+symbols['borderpartsadded'])).value
                    assert received&4,'fixture did not send its real SGB PCT_TRN packet'
                margins()
                emulator.keys={2,3};emulator.run(3);emulator.keys=set();emulator.run(25)
                # Simulate a border-on preference from a previous version. The
                # normal emulator menu close saves it into real battery SRAM.
                byte('g_satoru_border').value|=1
                emulator.press(0,30)
                assert byte('g_satoru_border').value&1
                emulator.lib.retro_reset();emulator.run(420)
                assert not byte('auto_border').value and not (byte('g_satoru_border').value&3)
                margins()
                results.append({'system':'GBC' if color else 'GB','black_margins':True,'old_border_setting_cleared':True,'sgb_capture_skipped':True})
            finally:emulator.close()
    report={'status':'pass','cases':results,'scope':'Bundled production emulator with self-authored SGB-capable GB/GBC battery fixtures: real SGB border packet, all four screen margins, normal menu save and full reset from a border-on preference. Cartridge IO is not emulated.'}
    (ROOT/'work/everdrive-pro/satoru-borders-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
