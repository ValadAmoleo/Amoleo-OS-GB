"""Check MCU-backed state transitions and the real native IRQ return chain."""
from pathlib import Path
import argparse,ctypes as C,json,subprocess
from test_preview import Emulator
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--core',type=Path,required=True)
    p.add_argument('--entry-mode',choices=['irq','system','both'],default='both')
    p.add_argument('--devkitpro',type=Path,default=Path('C:/devkitPro'))
    p.add_argument('--tcc',type=Path,default=ROOT/'../tcc/tcc');a=p.parse_args()
    work=ROOT/'work/everdrive-pro';sdk=a.devkitpro;gcc=sdk/'devkitARM/bin/arm-none-eabi-gcc.exe'
    layout=json.loads((work/'native-irq-layout.json').read_text())
    raw=(work/'native-hotkeys.bin').read_bytes();assert len(raw)==156
    (work/'control-test.bin').write_bytes(raw)
    asm=work/'control-test.s';asm.write_text('.section .rodata\n.align 2\n.global control_start,control_end\ncontrol_start:\n.incbin "'+(work/'control-test.bin').as_posix()+'"\ncontrol_end:\n')
    wrapper_checks=0
    for mode in (['irq','system'] if a.entry_mode=='both' else [a.entry_mode]):
        elf=work/('hotkeys-test-'+mode+'.elf');rom=work/('hotkeys-test-'+mode+'.gba')
        subprocess.run([str(v) for v in [gcc,'-Os','-mcpu=arm7tdmi','-marm','-mthumb-interwork','-specs=gba.specs','-I'+str(sdk/'libgba/include'),'-DSLOT_TEST_IRQ_ENTRY_MODE='+('0xd2' if mode=='irq' else '0xdf'),'-DSLOT_ED_IRQ_CONTROL_ENTRY='+hex(layout['controller_entry']),'-DSLOT_ED_IRQ_CHEAT_BRANCH='+str(layout['cheat_branch_offset']),ROOT/'tests/everdrive_hotkeys_gba.c',asm,'-L'+str(sdk/'libgba/lib'),'-lgba','-o',elf]],check=True)
        subprocess.run([str(sdk/'devkitARM/bin/arm-none-eabi-objcopy.exe'),'-O','binary',str(elf),str(rom)],check=True)
        subprocess.run([str(sdk/'tools/bin/gbafix.exe'),str(rom)],check=True,capture_output=True)
        data=bytearray(rom.read_bytes()).ljust(0x800620,b'\0')
        import struct
        for offset,address in [(0x800000,0x0203ff20),(0x800600,0x0203ff24)]:
            struct.pack_into('<6I',data,offset,0xe59f000c,0xe5901000,0xe2811001,0xe5801000,0xe12fff1e,address)
        rom.write_bytes(data)
        e=Emulator(a.core)
        try:
            e.load(rom);e.run(120);values=(C.c_uint*7).from_address(e.ewram[0]+0x3ff00)
            assert values[0]==0x600d,list(values)
            wrapper_checks+=values[1]
        finally:e.close()
    # The mock persists state only after receiving a complete valid MCU FCI
    # packet. A controller relying on CPU writes to cartridge ROM cannot pass.
    tcc=C.CDLL(str(a.tcc.resolve()/'libtcc.dll'));tcc.tcc_new.restype=C.c_void_p
    for name,types in [('tcc_set_lib_path',[C.c_void_p,C.c_char_p]),('tcc_add_include_path',[C.c_void_p,C.c_char_p]),('tcc_add_library_path',[C.c_void_p,C.c_char_p]),('tcc_set_output_type',[C.c_void_p,C.c_int]),('tcc_add_file',[C.c_void_p,C.c_char_p]),('tcc_output_file',[C.c_void_p,C.c_char_p]),('tcc_delete',[C.c_void_p])]:getattr(tcc,name).argtypes=types
    state=tcc.tcc_new();base=a.tcc.resolve();dll=work/'hotkeys-host.dll'
    try:
        tcc.tcc_set_lib_path(state,str(base).encode())
        for path in [base/'include',base/'include/winapi']:tcc.tcc_add_include_path(state,str(path).encode())
        tcc.tcc_add_library_path(state,str(base/'lib').encode());assert tcc.tcc_set_output_type(state,3)==0
        assert tcc.tcc_add_file(state,str(ROOT/'tests/everdrive_hotkeys_host.c').encode())==0
        assert tcc.tcc_output_file(state,str(dll).encode())==0
    finally:tcc.tcc_delete(state)
    lib=C.CDLL(str(dll));assert lib.run_tests()==0,'MCU-backed hotkey regression'
    lib.check_count.restype=C.c_uint;host_checks=lib.check_count()
    report={'status':'pass','checks':wrapper_checks+host_checks,'irq_wrapper_checks':wrapper_checks,
            'game_mapping_preserved':True,'rapid_tap_cycles':1200,
            'entry_modes':(['irq','system'] if a.entry_mode=='both' else [a.entry_mode]),
            'scope':'Real ARM header: locked-register mode AE on entry to RAM-resident mock controller; original game IRQ receives a single tail handoff with its entry mode/stack preserved, tested from IRQ and system contexts, with/without cheats. Real C controller: one busy read inside MICC, restores AE on every path, complete asynchronous FIFO packets, state visible only after return, no status spins, all ten keys, repeated menu release, 3000ms hold with low-16-bit timer wrap, 1200 taps, chord priority and disabled hold. Only committed exits call the MICC fade. Header executes from console RAM; cartridge bus overlay, MCU and full capture body mocked. Physical launch/timing needs cartridge confirmation.'}
    (work/'hotkeys-validation.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
