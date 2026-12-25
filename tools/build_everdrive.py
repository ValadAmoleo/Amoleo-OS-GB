"""Build a local default-boot Pro firmware package. Never flashes hardware."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--devkitpro',type=Path,default=Path('C:/devkitPro'))
    parser.add_argument('--firmware',type=Path,required=True,help='Original official Pro v26.1026 EFU')
    parser.add_argument('--output-dir',type=Path,default=ROOT/'dist/everdrive-pro-firmware')
    parser.add_argument('--converter',type=Path,help='Existing label converter EXE to bundle')
    parser.add_argument('--diagnostics',action='store_true',help='Identify the loaded bridge in About for local hardware tests')
    args=parser.parse_args()
    sdk=args.devkitpro.resolve()
    work=ROOT/'work/everdrive-pro'
    work.mkdir(parents=True,exist_ok=True)
    platform=ROOT/'platform/everdrive-pro'
    binary=sdk/'devkitARM/bin'
    gcc=binary/'arm-none-eabi-gcc.exe'
    def run(command,log):
        result=subprocess.run([str(x) for x in command],capture_output=True,text=True)
        (work/log).write_text(result.stdout+result.stderr)
        if result.returncode:
            raise RuntimeError(result.stdout+result.stderr)
        return result.stdout
    flags=['-Os','-g','-mcpu=arm7tdmi','-mthumb','-mthumb-interwork',
           '-ffunction-sections','-fdata-sections','-Wall','-Wextra','-Wno-pointer-sign',
           '-Wno-unused-function','-Wno-unused-variable','-Wno-sign-compare',
           '-I'+str(platform),'-I'+str(platform/'vendor'),'-I'+str(ROOT/'common'),
           '-I'+str(sdk/'libgba/include')]
    if args.diagnostics:flags+=['-DSLOT_ED_TEST_BUILD']
    objects=[]
    for source in [platform/'main.c',platform/'native_reset.s',platform/'vendor/everdrive.c',ROOT/'common/slot_blit.s']:
        target=work/(source.stem+('.iwram.o' if source.name=='everdrive.c' else '.o'))
        run([gcc,*flags,'-c',source,'-o',target],source.stem+'.log')
        objects.append(target)
    script=(sdk/'devkitARM/arm-none-eabi/lib/gba_cart.ld').read_text()
    script=script.replace('ORIGIN = 0x08000000, LENGTH = 32M','ORIGIN = 0x08400000, LENGTH = 2M')
    linker=work/'payload.ld'
    linker.write_text(script)
    specs=work/'payload.specs'
    specs.write_text('''%include <sync-none.specs>
*link:
+ --gc-sections --no-warn-rwx-segments

*startfile:
gba_crt0%O%s crti%O%s crtbegin%O%s

''')
    elf=work/'slot-pro.elf'
    run([gcc,*flags,'-specs='+str(specs),'-Wl,-T,'+str(linker),
         '-Wl,--gc-sections','-Wl,-Map,'+str(work/'payload.map'),*objects,
         '-L'+str(sdk/'libgba/lib'),'-lgba','-o',elf],'payload-link.log')
    rom=work/'slot-pro.gba'
    run([binary/'arm-none-eabi-objcopy.exe','-O','binary',elf,rom],'payload-copy.log')
    run([sdk/'tools/bin/gbafix.exe',rom,'-tSLOT ADV PRO','-cSLTP'],'payload-fix.log')
    # This payload is entered at 08400000, so the Omega black-entry patch is
    # inapplicable. Its menu bridge controls the screen before the jump.
    if rom.stat().st_size>0x200000:raise RuntimeError('Payload exceeds its reserved 2 MiB bank region')
    sections=run([binary/'arm-none-eabi-size.exe','-A',elf],'sections.txt')
    run([binary/'arm-none-eabi-nm.exe','-n',elf],'payload-symbols.txt')
    for name,size,address in re.findall(r'^(\.\S+)\s+(\d+)\s+(\d+)',sections,re.M):
        size,address=int(size),int(address)
        if 0x02000000<=address<0x02040000 and address+size>0x0203f000:
            raise RuntimeError('Payload EWRAM exceeds reserved budget')
        if 0x03000000<=address<0x03008000 and address+size>0x03007000:
            raise RuntimeError('Payload IWRAM exceeds reserved stack budget')
    bridge=[]
    irq_obj=work/'native-hotkeys.o';irq_bin=work/'native-hotkeys.bin'
    run([gcc,'-mcpu=arm7tdmi','-c',platform/'native_hotkeys.s','-o',irq_obj],'native-hotkeys-build.log')
    run([binary/'arm-none-eabi-objcopy.exe','-O','binary','-j','.text',irq_obj,irq_bin],'native-hotkeys-copy.log')
    template=irq_bin.read_bytes()
    if len(template)!=0x9c:raise RuntimeError('Unexpected native IRQ header allocation')
    if bytes.fromhex('af20a0e3') in template or bytes.fromhex('ad20a0e3') in template:
        raise RuntimeError('Game-ROM IRQ header must not unlock cartridge registers')
    control_literal=template.index((0x0880049d).to_bytes(4,'little'))
    if 0x7c<=control_literal<0x8c:
        raise RuntimeError('IRQ controller literal overlaps unlocked cartridge registers')
    runtime_obj=work/'native-hotkey-runtime.o';runtime_elf=work/'native-hotkey-runtime.elf';runtime_bin=work/'native-hotkey-runtime.bin'
    layout=(platform/'native_hotkey_layout.h').read_text()
    code_offset=int(re.search(r'#define SLOT_ED_IRQ_CODE_OFFSET (0x[0-9a-f]+)u',layout).group(1),16)
    state_offset=int(re.search(r'#define SLOT_ED_IRQ_STATE_OFFSET (0x[0-9a-f]+)u',layout).group(1),16)
    runtime_script=work/'native-hotkey-runtime.ld'
    runtime_script.write_text('ENTRY(SlotEd_IrqControl)\nSECTIONS { . = 0x08800498; .text : { LONG(0x088005f4) *(.text.SlotEd_IrqControl) *(.text*) *(.rodata*) } /DISCARD/ : { *(.comment) *(.ARM.attributes) } }\n')
    run([gcc,'-Os','-mcpu=arm7tdmi','-mthumb','-mthumb-interwork','-ffreestanding','-fno-builtin','-ffunction-sections','-c',platform/'native_hotkey_runtime.c','-o',runtime_obj],'native-runtime-build.log')
    run([gcc,'-mcpu=arm7tdmi','-mthumb','-nostdlib','-Wl,-T,'+str(runtime_script),runtime_obj,'-o',runtime_elf],'native-runtime-link.log')
    run([binary/'arm-none-eabi-objcopy.exe','-O','binary',runtime_elf,runtime_bin],'native-runtime-copy.log')
    runtime=runtime_bin.read_bytes()
    if int.from_bytes(runtime[:4],'little')!=0x08800000+state_offset:
        raise RuntimeError('Native capture state literal is not at MICC +0x498')
    if code_offset!=0x498 or state_offset+3*4>0x600:
        raise RuntimeError('Native hotkey allocation overlaps capture/resume or cheats')
    if len(runtime)>state_offset-code_offset:
        raise RuntimeError('Native runtime overlaps its MICC state block: '+str(len(runtime)))
    header='/* Generated from native_hotkeys.s and native_hotkey_runtime.c. */\n'
    irq_symbols=run([binary/'arm-none-eabi-nm.exe','-n',irq_obj],'native-irq-symbols.txt')
    irq_entries={line.split()[-1]:int(line.split()[0],16) for line in irq_symbols.splitlines() if len(line.split())==3}
    cheat_offset=irq_entries['SlotEd_IrqNoCheatsBranch']
    cheat_template=bytearray(template)
    cheat_template[cheat_offset:cheat_offset+4]=bytes.fromhex('0000a0e1')
    (work/'native-hotkeys-cheats.bin').write_bytes(cheat_template)
    (work/'native-irq-layout.json').write_text(json.dumps({'controller_entry':0x0880049d,'cheat_branch_offset':cheat_offset,'state_address':0x08800000+state_offset},indent=2)+'\n')
    runtime_symbols=run([binary/'arm-none-eabi-nm.exe','-n',runtime_elf],'native-runtime-symbols.txt')
    runtime_entries={line.split()[-1]:int(line.split()[0],16) for line in runtime_symbols.splitlines() if len(line.split())==3}
    if runtime_entries.get('SlotEd_IrqControl')!=0x0880049c:
        raise RuntimeError('Native IRQ controller entry does not match its header call')
    for name,data in [('template',template),('cheats_template',cheat_template),('control',runtime)]:
        header+='static const unsigned char slot_ed_irq_'+name+'[] = {'+','.join(str(x) for x in data)+'};\n'
    (work/'native_hotkeys_data.h').write_text(header)
    flags+=['-I'+str(work)]
    for source in [platform/'hook.c',platform/'vendor/everdrive.c',platform/'native_reset.s']:
        target=work/('bridge-'+source.stem+'.o')
        run([gcc,*flags,'-c',source,'-o',target],'bridge-'+source.stem+'.log')
        bridge.append(target)
    hook_script=work/'hook.ld'
    hook_script.write_text('''ENTRY(SlotEd_MenuHook)
SECTIONS {
 . = 0x03004000;
 .text : { *(.text*) *(.iwram*) *(.rodata*) }
 .data : { *(.data*) }
 .bss 0x03007008 (NOLOAD) : { *(.bss*) *(COMMON) }
 /DISCARD/ : { *(.comment) *(.ARM.attributes) *(.eh_frame*) }
}
''')
    hook_elf=work/'hook.elf'
    run([gcc,*flags,'-nostartfiles','-specs=sync-none.specs','-Wl,-T,'+str(hook_script),
         '-Wl,--gc-sections',*bridge,'-lc','-lgcc','-o',hook_elf],'hook-link.log')
    hook_image=work/'hook-image.bin'
    run([binary/'arm-none-eabi-objcopy.exe','-O','binary',hook_elf,hook_image],'hook-copy.log')
    symbols=run([binary/'arm-none-eabi-nm.exe','-n',hook_elf],'hook-symbols.txt')
    addresses={line.split()[-1]:int(line.split()[0],16) for line in symbols.splitlines() if len(line.split())==3}
    hook_sections=run([binary/'arm-none-eabi-size.exe','-A',hook_elf],'hook-sections.txt')
    for name,size in re.findall(r'^(\.(?:data|bss))\s+(\d+)',hook_sections,re.M):
        if int(size):raise RuntimeError('Relocated hook needs unsupported mutable static storage: '+name)
    image=hook_image.read_bytes();image+=b'\0'*(-len(image)%4)
    if len(image)>0x3000:raise RuntimeError('Hook exceeds IWRAM 4000..7000 window')
    loader_obj=work/'hook-loader.o';loader_elf=work/'hook-loader.elf';loader_bin=work/'hook-loader.bin'
    definitions={'SLOT_ED_HOOK_IMAGE_ROM':0x08014200,'SLOT_ED_HOOK_IMAGE_RAM':0x03004000,
                 'SLOT_ED_HOOK_IMAGE_END':0x03004000+len(image),'SLOT_ED_HOOK_ENTRY':addresses['SlotEd_MenuHook']|1,
                 'SLOT_ED_IRQ_STATE_ADDRESS':0x08800000+state_offset}
    run([gcc,*flags,*['-Wa,--defsym,'+key+'='+hex(value) for key,value in definitions.items()],
        '-c',platform/'hook_loader.s','-o',loader_obj],'hook-loader-build.log')
    run([gcc,'-mcpu=arm7tdmi','-mthumb','-mthumb-interwork','-nostdlib','-Wl,-Ttext=0x08014000',
        '-Wl,-e,SlotEd_HookLoader',loader_obj,'-o',loader_elf],'hook-loader-link.log')
    run([binary/'arm-none-eabi-objcopy.exe','-O','binary',loader_elf,loader_bin],'hook-loader-copy.log')
    loader_symbols=run([binary/'arm-none-eabi-nm.exe','-n',loader_elf],'hook-loader-symbols.txt')
    loader_addresses={line.split()[-1]:int(line.split()[0],16) for line in loader_symbols.splitlines() if len(line.split())==3}
    loader=loader_bin.read_bytes()
    if len(loader)>0x200:raise RuntimeError('ROM hook loader exceeds reservation')
    hook=work/'hook.bin';hook.write_bytes(loader.ljust(0x200,b'\0')+image)
    if 0x14000+hook.stat().st_size>0x40000:raise RuntimeError('Menu bridge exceeds stock menu reservation')
    profile=json.loads((platform/'firmware-profile.json').read_text())
    profile.update({'hook_address':0x08014000,'hook_runtime_address':addresses['SlotEd_MenuHook'],
                    'hook_image_rom_offset':0x14200,'hook_image_ram_address':0x03004000,
                    'hook_image_bytes':len(image),'boot_diagnostics':False,
                    'black_entry_address':loader_addresses['SlotEd_BlackEntry'],
                    'display_gate_address':loader_addresses['SlotEd_DisplayGate'],
                    'native_reset_black':True,
                    'native_capture_blank_state':True,
                    'hook_sha256':hashlib.sha256(hook.read_bytes()).hexdigest(),
                    'payload_sha256':hashlib.sha256(rom.read_bytes()).hexdigest()})
    from everdrive_firmware import build_firmware
    original=args.firmware.read_bytes()
    firmware,menu,firmware_report=build_firmware(original,hook.read_bytes(),profile)
    (work/'firmware-validation.json').write_text(json.dumps(firmware_report,indent=2)+'\n')
    (work/'firmware-menu-test.gba').write_bytes(menu)
    output=args.output_dir.resolve()
    output.mkdir(parents=True,exist_ok=True)
    card=output/'SD_CARD/SLOTADV'
    card.mkdir(parents=True,exist_ok=True)
    shutil.copy2(rom,card/'FRONTEND.BIN')
    (output/'SD_CARD/slot-advance-pro.efu').write_bytes(firmware)
    restore=output/'RESTORE';restore.mkdir(exist_ok=True)
    (restore/'edgba-pro-fw-v26.1026.efu').write_bytes(original)
    (output/'SD_CARD/USERNAME.TXT').write_bytes(b'')
    for name in ['GBA','GB','GBC']:(output/'SD_CARD/Games'/name).mkdir(parents=True,exist_ok=True)
    (output/'SD_CARD/SYSTEM/SLOT').mkdir(parents=True,exist_ok=True)
    emulator=platform/'vendor/satoru'
    emulator_meta=json.loads((emulator/'source.json').read_text())
    if hashlib.sha256((emulator/'app.gba').read_bytes()).hexdigest()!=emulator_meta['sha256']:
        raise RuntimeError('Bundled Satoru release checksum mismatch')
    apps=output/'SD_CARD/edgba/edapp'
    for extension in ['gb','gbc']:
        folder=apps/extension;folder.mkdir(parents=True,exist_ok=True)
        shutil.copy2(emulator/'app.gba',folder/'app.gba')
        (folder/'config.txt').write_text('INC_MODE=1\nEXE_MODE=1\nBRM_TYPE=SRAM\n',newline='\n')
    shutil.copy2(emulator/'LICENSE.txt',apps/'SATORU-LICENSE.txt')
    shutil.copy2(emulator/'NOTICE.txt',apps/'SATORU-NOTICE.txt')
    if args.converter:shutil.copy2(args.converter,output/'Label Converter.exe')
    from release_guides import guide
    version=re.search(r'SLOT_DISPLAY_VERSION "([^"]+)"',(ROOT/'common/slot_version.h').read_text()).group(1)
    (output/'README.txt').write_text(guide('everdrive-pro',version),encoding='utf-8',newline='\n')
    if args.diagnostics:
        with (output/'README.txt').open('a',encoding='utf-8') as out:
            out.write('\nLOCAL IRQ TEST 5\nAfter installing the EFU, open Settings > About. The extra line should\nsay IRQ test 5: firmware OK. If it says FW mismatch, the frontend could\nnot confirm the matching firmware bridge. Reinstall the EFU and restart\nbefore testing the in-game controls.\n')
    shutil.copy2(platform/'vendor/LICENSE',card/'LICENSE.txt')
    (work/'runtime-profile.json').write_text(json.dumps(profile,indent=2)+'\n')
    report={'payload_bytes':rom.stat().st_size,'hook_bytes':hook.stat().st_size,'firmware':profile['firmware'],
            'efu_bytes':len(firmware),'install':'One-time EFU install; slot. advance becomes the default boot menu',
            'native_start_mode':0,'native_safe_mode':1,'native_ingame_menu':'Stock native menu and Exit Game handlers with rebindable IRQ hotkeys; per-game Safe override disables in-game features',
            'hook_runs_in_iwram':True,'frontend_driver_runs_in_iwram':True,'boot_diagnostics':False,
            'native_display_gate':True,'gb_gbc_emulator':emulator_meta,
            'source_reference':'nelynes/everfront@da1ad15fc233fc59a0eb21bd50052474e11d7df7',
            'base_commit':'a2a2fe9e0e620d07313c6212934198cb0b4fefdb','hardware_tested':False}
    (work/'build.json').write_text(json.dumps(report,indent=2)+'\n')
    archive=output.parent/(output.name+'.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as package:
        for path in output.rglob('*'):
            package.write(path,path.relative_to(output))
    print(json.dumps(report,indent=2))
    print(archive)

if __name__=='__main__':main()
