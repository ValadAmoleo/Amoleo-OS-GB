"""Smoke-test the real Pro payload CRT/UI at 08400000 with SD/RTC mocked."""
from pathlib import Path
import argparse,ctypes as C,json,struct,tempfile
from test_preview import Emulator
ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core',type=Path,required=True)
    args=parser.parse_args()
    work=ROOT/'work/everdrive-pro'
    symbols={line.split()[-1]:int(line.split()[0],16) for line in
        (work/'payload-symbols.txt').read_text().splitlines() if len(line.split())==3}
    payload=bytearray((work/'slot-pro.gba').read_bytes())
    def stub(name,code):
        address=symbols[name]
        offset=(symbols['__iwram_lma']-0x08400000+address-0x03000000 if 0x03000000<=address<0x03008000 else address-0x08400000)
        struct.pack_into('<'+'H'*len(code),payload,offset,*code)
    for name in ['ed_init','ed_fci_wr','ed_fs_file_read_fci','SlotEd_WriteFci']:
        if name in symbols:assert 0x03000000<=symbols[name]<0x03007000,(name,hex(symbols[name]))
    stub('ed_init',[0x4770]);stub('ed_fci_wr',[0x4770])
    stub('ed_fs_file_open',[0x2004,0x4770]);stub('ed_fs_dir_load',[0x2005,0x4770])
    stub('ed_rtc_get',[0x2100,0x6001,0x8081,0x4770])
    # Normal cartridge bootstrap enters the real relocated payload CRT.
    rom=bytearray(0x400000)+payload
    rom[:0xc0]=payload[:0xc0]
    struct.pack_into('<II',rom,0xc0,0xe51ff004,0x08400000) # ldr pc,[pc,#-4]
    with tempfile.TemporaryDirectory(dir=ROOT/'work') as directory:
        path=Path(directory)/'payload-test.gba';path.write_bytes(rom)
        emulator=Emulator(args.core)
        try:
            emulator.load(path);emulator.run(180)
            def value(name):
                address=symbols[name]
                pointer=(emulator.ewram[0]+address-0x02000000 if address<0x03000000 else emulator.iwram[0]+address-0x03000000)
                return C.c_uint.from_address(pointer).value
            assert value('slot_count')==0
            assert value('slot_vblanks')>50,'Pro CRT failed to initialise IRQs'
            assert len(set(emulator.frame.tobytes()))>3,'Pro UI failed to draw'
            before=value('slot_theme')
            emulator.press(3,12) # Start -> real Pro settings
            emulator.press(8,12) # A -> next appearance
            assert value('slot_theme')==(before+1)%3
            # SD writes are intentionally absent in this UI smoke test. The
            # facade has its own fault tests; avoid the expected write-error
            # dialog while checking the actual settings-to-shelf transition.
            address=symbols['slot_config_dirty']
            pointer=(emulator.ewram[0]+address-0x02000000 if address<0x03000000 else emulator.iwram[0]+address-0x03000000)
            C.c_uint.from_address(pointer).value=0
            settings_frame=emulator.frame.tobytes()
            emulator.press(0,12) # B -> carousel
            assert value('slot_count')==0 and emulator.frame.tobytes()!=settings_frame
            emulator.press(3,12)
            for _ in range(7):emulator.press(5,4) # Font row
            emulator.press(8,12)
            assert value('slot_chunky_font')==0
            emulator.press(8,12)
            assert value('slot_chunky_font')==1
            emulator.press(5,4);emulator.press(8,12) # Independent title option
            assert value('slot_show_titles')==1
            emulator.frame.save(work/'settings-font-check.png')
            C.c_uint.from_address(pointer).value=0
            emulator.press(0,12)
            assert value('slot_count')==0
        finally:emulator.close()
    report={'status':'pass','checks':'Payload executes at 08400000; CRT, VBlank IRQ, empty shelf, Pro settings, appearance, independent native Unscii/title toggles and return to shelf.',
            'scope':'Real Pro payload, with filesystem/RTC/FCI routines stubbed. Physical IO and populated shelves require hardware.'}
    (work/'payload-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
