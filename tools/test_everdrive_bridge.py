"""Run the patched stock CRT and bridge in mGBA, with hardware calls stubbed.

The real cartridge MCU, save recovery and ROM loader still require hardware.
No modified stock ROM used here is included in the test package.
"""
from pathlib import Path
import argparse, ctypes as C, json, struct, tempfile
from test_preview import Emulator
from boot_entry import thumb_bl

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock-menu',type=Path,required=True)
    parser.add_argument('--patched-menu',type=Path,default=ROOT/'work/everdrive-pro/firmware-menu-test.gba')
    parser.add_argument('--core',type=Path,required=True)
    args=parser.parse_args()
    symbols={line.split()[-1]:int(line.split()[0],16) for line in
        (ROOT/'work/everdrive-pro/hook-symbols.txt').read_text().splitlines() if len(line.split())==3}
    profile=json.loads((ROOT/'work/everdrive-pro/runtime-profile.json').read_text())
    def hook_offset(name):
        return profile['hook_image_rom_offset']+symbols[name]-profile['hook_image_ram_address']
    with tempfile.TemporaryDirectory(dir=ROOT/'work') as directory:
        card=Path(directory)
        # Padding forces cartridge loading: otherwise mGBA identifies this
        # small stock menu as multiboot and leaves the cartridge bus unmapped.
        original=bytearray(args.patched_menu.read_bytes()).ljust(0x62000,b'\0')
        def put(data,offset,halfwords):
            struct.pack_into('<'+'H'*len(halfwords),data,offset,*halfwords)
        def marker(data,offset,value):
            # Exercise the actual patched native display setter, recording its
            # blend registers before stopping at the normal dispatch marker.
            ops=[];literals=[]
            def literal(register,address):
                literals.append((len(ops),register,address));ops.append(0)
            literal(2,0x05000000);literal(0,0x7fff);ops.extend([0x8010,0x2001])
            ops.extend(struct.unpack('<HH',thumb_bl(offset+len(ops)*2,0xbe64)))
            literal(2,0x04000050);ops.append(0x8811)
            literal(3,0x0203ffa0);ops.append(0x8019)
            literal(2,0x0203ffb0);ops.extend([0x2000|value,0x60d0,0xe7fe])
            if (offset+len(ops)*2)%4:ops.append(0x46c0)
            code=bytearray(struct.pack('<'+'H'*len(ops),*ops))
            for index,register,address in literals:
                distance=offset+len(code)-((offset+index*2+4)&~3)
                struct.pack_into('<H',code,index*2,0x4800|(register<<8)|(distance//4))
                code+=struct.pack('<I',address)
            data[offset:offset+len(code)]=code
        def mailbox(action,platform=2):
            data=bytearray(276)
            struct.pack_into('<4I',data,0,0x50544c53,action,platform,0)
            path=b'/Games/GBC/Bridge test.gbc'
            data[16:16+len(path)]=path
            value=2166136261
            for byte in data[:-4]:value=((value^byte)*16777619)&0xffffffff
            struct.pack_into('<I',data,272,value)
            return data
        cases=[(0,1,0xe003,0),(0x4252,1,1,0),(0x4252,2,9,0),(0x5452,0,0xe003,0),(0x5453,1,13,0),(0,0,42,0),(0x5452,0,42,0),(0,0,0xe007,0),(0,0,9,1),(0x5452,0,9,1),(0x4252,1,9,1),(0x4252,2,43,0)]
        cases += [(0x5453,2,44,0),(0x4252,1,1,0)] # Same native launch with a GBA hardware profile.
        cases += [(0x4252,1,1,0),(0x4252,1,45,0)] # Explicit On / Safe-Off.
        for case_index,(mode,action,expected,restore) in enumerate(cases):
            platform=0 if case_index>=len(cases)-3 else 2
            data=original.copy().ljust(0x800600,b'\0')
            struct.pack_into('<I',data,0x8005f4,2 if expected==44 else 0)
            struct.pack_into('<H',data,0xbe,mode)
            data[0x60000:0x60114]=mailbox(action,platform)
            if case_index>=len(cases)-3:
                game=bytearray(276)
                struct.pack_into('<4I',game,0,0x314f4753,case_index-(len(cases)-3),255,0)
                name=b'/games/gbc/bridge test.gbc';game[16:16+len(name)]=name
                check=2166136261
                for byte in game[:-4]:check=((check^byte)*16777619)&0xffffffff
                struct.pack_into('<I',game,272,check);data[0x61060:0x61174]=game
            keys=[0x4b485453,4,12,1];keys.append(~(keys[0]^keys[1]^keys[2]^keys[3])&0xffffffff)
            struct.pack_into('<5I',data,0x61000,*keys)
            # Let native main reach its normal browser/SST boundary without
            # waiting for the absent MCU. All dispatch/CRT instructions stay real.
            ops=[];literals=[]
            def init_literal(register,value):
                literals.append((len(ops),register,value));ops.append(0)
            init_literal(2,0x04000000);ops.append(0x8811)
            init_literal(3,0x0203ff90);ops.extend([0x8019,0x3250,0x8811,0x8059])
            init_literal(2,0x03000078);init_literal(1,0x03000164);ops.append(0x6011)
            init_literal(2,0x0300037e);ops.extend([0x2192,0x7011])
            init_literal(2,0x03000392);ops.extend([0x2101,0x7011,0x2000,0x4770])
            if (0x353c+len(ops)*2)%4:ops.append(0x46c0)
            init=bytearray(struct.pack('<'+'H'*len(ops),*ops))
            for index,register,value in literals:
                distance=0x353c+len(init)-((0x353c+index*2+4)&~3)
                struct.pack_into('<H',init,index*2,0x4800|(register<<8)|(distance//4));init+=struct.pack('<I',value)
            data[0x353c:0x353c+len(init)]=init
            put(data,hook_offset('ed_fci_wr'),[0x4770])
            # Model only the MCU state read. A return request must choose the
            # stock Exit Game function rather than showing its menu.
            read_offset=hook_offset('ed_fci_rd')
            read_ops=[0,0x6010,0x2002 if expected==44 else 0x2000,0x6008,0x4770]
            if (read_offset+len(read_ops)*2)%4:read_ops.append(0x46c0)
            read_literal=read_offset+len(read_ops)*2
            read_ops[0]=0x4a00|((read_literal-((read_offset+4)&~3))//4)
            put(data,read_offset,read_ops)
            struct.pack_into('<I',data,read_literal,0x0203ff80)
            put(data,hook_offset('ed_fs_file_open'),[0x2004,0x4770])
            put(data,hook_offset('ed_fs_file_test'),[0x2000 if restore else 0x2004,0x4770])
            marker(data,0x6010,9);marker(data,0xa7d0,13);marker(data,0xa3d4,44)
            # Prepare records its two arguments, then succeeds. Start records
            # its mode and enters the REAL native mode/IGM dispatcher. Only
            # the final hardware-dependent IGM installer is stubbed. Passing
            # Safe mode (1) must not satisfy this test.
            put(data,0x3070,[0x4a02,0x6010,0x6051,0x2000,0x4770,0x46c0])
            struct.pack_into('<I',data,0x307c,0x0203ffb0)
            put(data,0x3274,[0x4a02,0x6090,0x4b02,0x4718])
            struct.pack_into('<II',data,0x3280,0x0203ffb0,0x0200a345)
            marker(data,0xa264,1)
            if expected==45:marker(data,0xa372,45)
            if expected in (42,0xe007):
                # Successful payload transfer on COLD boot. A tiny ARM marker
                # stands in for the payload whose own CRT/UI has a separate test.
                put(data,hook_offset('ed_fs_file_open'),[0x2000,0x4770])
                put(data,hook_offset('ed_fs_file_available'),[0x2001,0x0200,0x4770])
                put(data,hook_offset('ed_fs_file_read_fci'),[0x2000,0x4770])
                put(data,hook_offset('ed_fs_file_close'),[0x2000,0x4770])
                data=data.ljust(0x400100,b'\0')
                struct.pack_into('<5I',data,0x400000,0xe59f0008,0xe3a0102a,0xe5801000,0xeafffffe,0x0203ffbc)
                if expected==42:data[0x4000ac:0x4000b0]=b'SLTP'
            if expected==43:
                # Real native reset entry segment, with only its later hardware
                # work replaced by a marker. A white backdrop exposes regressions.
                put(data,0x6010,[0x4a02,0x4803,0x8010,0x4b03,0x4718,0x46c0])
                struct.pack_into('<III',data,0x601c,0x05000000,0x7fff,0x0200e5a0)
                struct.pack_into('<8I',data,0xe5c4,0xe3a00301,0xe1d010b0,0xe59f200c,0xe5821000,
                                 0xe3a0002b,0xe582000c,0xeafffffe,0x0203ffb0)
            if expected==44:
                # Enter the native CRT from an already-black running display,
                # as the production fade does. Initial emulator/BIOS startup
                # frames are not part of a game's powered return.
                first=struct.unpack_from('<I',data)[0];assert first>>24==0xea
                target=8+((first&0xffffff)-(0x1000000 if first&0x800000 else 0))*4
                shim=0x13000
                ops=[0xe1a0300f,0xe3130302,
                     0x0a000000|(((target-(shim+2*4+8))//4)&0xffffff),
                     0xe3a00301,0xe3a01000,0xe1c010b0,0xe3a010ff,0xe1c015b0,
                     0xe3a01010,0xe1c015b4,0xe59f2018,0xe3a01001,0xe5821000,
                     0xe5921000,0xe3510002,0x1afffffc,
                     0xea000000|(((target-(shim+16*4+8))//4)&0xffffff),0xeafffffe,
                     0x0203ff84]
                struct.pack_into('<I',data,0,0xea000000|((shim-8)//4))
                struct.pack_into('<'+'I'*len(ops),data,shim,*ops)
            rom=card/'bridge-test.gba';rom.write_bytes(data)
            emulator=Emulator(args.core)
            try:
                emulator.load(rom)
                if expected==44:
                    emulator.run(40)
                    trigger=C.c_uint.from_address(emulator.ewram[0]+0x3ff84)
                    assert trigger.value==1,'Warm-entry shim failed to reach black'
                    trigger.value=2
                    for _ in range(40):
                        emulator.run(1)
                        assert emulator.frame.getextrema()==((0,0),(0,0),(0,0)), 'Hold return revealed the native display'
                else:emulator.run(40)
                memory=emulator.ewram[0]
                native_visible=C.c_uint.from_address(emulator.iwram[0]+0x3ff0).value
                assert native_visible==int(expected in (9,13,43)),(hex(mode),action,native_visible)
                initial_display,initial_blend=struct.unpack('<HH',C.string_at(memory+0x3ff90,4))
                if (mode==0x5453 and expected!=44) or (mode==0x4252 and action==2):
                    # The original HLE BIOS display state must reach native
                    # initialisation unchanged for SST/browser requests.
                    assert initial_display==0x80 and initial_blend==0,(hex(initial_display),hex(initial_blend))
                else:assert initial_display==0 and initial_blend==0xff
                assert C.string_at(memory+0xc0,4)==data[0xc0:0xc4]
                assert C.string_at(memory+0xc4,8)==bytes.fromhex('2846014b1847c046')
                path,prepare_mode,start_mode,mark=struct.unpack('<4I',C.string_at(memory+0x3ffb0,16))
                if expected>=0xe000:
                    assert C.c_uint.from_address(memory+0x3ffe0).value==expected,(hex(mode),action,mark)
                else:assert mark==expected,(hex(mode),action,expected,mark)
                if mode==0x5453:
                    assert C.c_uint.from_address(memory+0x3ff80).value==0x088505f4
                # The actual ROM trampoline copies the driver before MCU IO.
                address=symbols['ed_fci_wr'];offset=hook_offset('ed_fci_wr')
                assert C.string_at(emulator.iwram[0]+address-0x03000000,2)==data[offset:offset+2]
                if expected==45:
                    assert prepare_mode==1 and start_mode==1
                    assert C.c_uint.from_address(memory+0xe568).value!=0x030038d0
                elif expected==1:
                    assert prepare_mode==1 and start_mode==0
                    assert C.c_uint.from_address(memory+0xe568).value==0x030038d0
                    capture=bytearray(args.stock_menu.read_bytes()[0xdfd4:0xe46c])
                    capture[0xde:0xe6]=bytes.fromhex('ee4a1278023ac046')
                    assert C.string_at(emulator.iwram[0]+0x38d0,0x498)==capture
                    irq=(ROOT/'work/everdrive-pro/native-hotkeys.bin').read_bytes()
                    control=(ROOT/'work/everdrive-pro/native-hotkey-runtime.bin').read_bytes()
                    assert C.string_at(emulator.iwram[0]+0x3d68,len(control))==control
                    # The stock installer receives one complete MICC upload;
                    # key polling no longer needs to switch to menu PSRAM.
                    state=struct.unpack('<3I',C.string_at(emulator.iwram[0]+0x38d0+0x5f4,12))
                    assert state==(0,4,12),state
                    assert C.c_uint.from_address(memory+0xe584).value==156
                    for slot,blob in [(0xe574,irq),(0xe578,bytearray(irq))]:
                        if slot==0xe578:blob=(ROOT/'work/everdrive-pro/native-hotkeys-cheats.bin').read_bytes()
                        address=C.c_uint.from_address(memory+slot).value
                        assert C.string_at(emulator.iwram[0]+address-0x03000000,len(blob))==blob
                    flags=C.c_ubyte.from_address(emulator.iwram[0]+0x37e).value
                    assert flags==(0x82 if platform else 0x92),(platform,hex(flags))
                    pointer=(emulator.iwram[0]+path-0x03000000 if path>=0x03000000 else memory+path-0x02000000)
                    assert C.string_at(pointer)==b'/Games/GBC/Bridge test.gbc'
                else:assert path==0 and prepare_mode==0 and start_mode==0
                if expected==13:
                    state=struct.unpack('<3I',C.string_at(emulator.iwram[0]+0x38d0+0x5f4,12))
                    assert state==(0xa2,4,12),state
                if expected in (1,9,13):
                    blend=struct.unpack('<H',C.string_at(memory+0x3ffa0,2))[0]
                    assert blend==(0x244 if expected in (9,13) else 0xff),(expected,hex(blend))
                if expected in (1,42,43,44,45):assert emulator.frame.getextrema()==((0,0),(0,0),(0,0))
                if expected in (9,13):assert all(low==high and low>=248 for low,high in emulator.frame.getextrema()),emulator.frame.getextrema()
            finally:emulator.close()
    report={'status':'pass','cases':len(cases),
        'checks':'Native hold request takes stock Exit Game and stays black across every captured native CRT frame; menu chord retains visible stock SST; compact MICC state upload/resume gate and state-read address verified; custom hook templates preserve installed context-capture bytes and cheat dispatch; GB/GBC EDAPP context and Tilt-off guard (SRAM/RTC preserved), GBA flags unchanged; restore.efu routes cold/return/launch to native browser; native reset uses black instead of forced-white; ROM-to-IWRAM relocation; black cold boot/launch; visible actual load errors; Default/On NORMAL native IGM dispatch; Off follows the real SAFE branch and skips custom IRQ installation.',
        'scope':'MCU and native loader functions stubbed. Does not validate physical save recovery or game launch.'}
    (ROOT/'work/everdrive-pro/bridge-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
