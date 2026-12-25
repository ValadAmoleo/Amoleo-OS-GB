"""Build the pinned Satoru v1.11 source with Pro slot. hotkeys and native RT exit."""
from pathlib import Path
import argparse,concurrent.futures,hashlib,json,shutil,subprocess
ROOT=Path(__file__).resolve().parents[1]

def integrate(src):
    def edit(name,before,after):
        p=src/name;s=p.read_text(encoding='latin1')
        if s.count(before)!=1:raise RuntimeError('Unrecognised Satoru hook: '+name)
        p.write_text(s.replace(before,after),encoding='latin1',newline='\r\n')
    edit('includes.h','#include "config.h"','''#include "config.h"
void Slot_SatoruInit(void);
unsigned Slot_SatoruInput(unsigned held);
unsigned Slot_SatoruTakeExit(void);
void Slot_SatoruResume(void);
void Slot_SatoruFadeBlack(void);
void Slot_SatoruReturn(void) __attribute__((long_call,noreturn));''')
    edit('main.c','\tewram_canary_2 = 0xDEADBEEF;','\tewram_canary_2 = 0xDEADBEEF;\n\tSlot_SatoruInit();')
    # Start with plain black margins, including saves made before this build.
    # SGB palettes/colour attributes stay available; only border art is opt-in.
    edit('sgb.s','\t.byte 1\t@autoborder','\t.byte 0\t@autoborder')
    edit('main.c','\treadconfig();','\treadconfig();\n\tauto_border=0;g_satoru_border&=~3;')
    edit('sgb.s','draw_sgb_border:\n','''draw_sgb_border:
\tldrb_ r0,autoborder
\tcmp r0,#0
\tbxeq lr
''')
    edit('timeout.s','''\tadr lr,line0x\t\t@return here after doing L/R + SEL/START

\ttst r1,#0x204\t\t@if L or SELECT was pressed
\ttstne r0,#0x200
\ttstne r0,#0x004\t\t@and both L+SELECT are held..
\tldrne r1,=ui
\tbxne r1\t\t\t@do menu''','''\tadr r2,line0x
\tbl_long Slot_SatoruDispatch''')
    edit('lcd.s','\t\tands r0,r1,#0x01\n\t\tldrne r12,vblankfptr','''\t\tands r0,r1,#0x01
\tldrne r3,=Slot_SatoruVBlanks
\tldrne r12,[r3]
\taddne r12,r12,#1
\tstrne r12,[r3]
\t\tldrne r12,vblankfptr''')
    edit('lcd.s','irq0:\n\tldmfd sp!,{lr}','''irq0:
\tldr r0,=Slot_SatoruFade
\tldr r0,[r0]
\tcmp r0,#0
\tblne_long Slot_SatoruApplyFade
\tldmfd sp!,{lr}''')
    edit('ui.c','\tmain_ui_selection = 0;','\tif(Slot_SatoruTakeExit()){exit_();return;}\n\tmain_ui_selection = 0;')
    edit('ui.c','\tmain_ui_selection = -1;','\tmain_ui_selection = -1;\n\tSlot_SatoruResume();')
    edit('ui.c','void exit_()\n{','void exit_()\n{\n\tif(!backup_gb_sram(1))return;')
    edit('ui.c','''\tfadetowhite();
\tREG_DISPCNT=FORCE_BLANK;\t\t//screen OFF
\tREG_BG0HOFS=0;
\tREG_BG0VOFS=0;
\tREG_BLDMOD=0;\t\t\t\t\t//no blending
\tdoReset();''','''\tSlot_SatoruFadeBlack();
\tSlot_SatoruReturn();''')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True)
    p.add_argument('--devkitpro',type=Path,default=Path('C:/devkitPro'));p.add_argument('--test',action='store_true')
    p.add_argument('--install',action='store_true');a=p.parse_args()
    sdk=a.devkitpro.resolve();platform=ROOT/'platform/everdrive-pro';source=a.source.resolve()
    meta=json.loads((platform/'vendor/satoru/source.json').read_text());digest=hashlib.sha256()
    for f in sorted(x for x in (source/'src').rglob('*') if x.is_file()):
        digest.update(f.relative_to(source/'src').as_posix().encode()+b'\0'+f.read_bytes())
    if digest.hexdigest()!=meta['source_tree_sha256']:raise RuntimeError('Use the unmodified pinned Satoru v1.11 source tree')
    work=ROOT/'work/satoru-slot'/('test' if a.test else 'production');work.mkdir(parents=True,exist_ok=True)
    src=work/'src';shutil.copytree(source/'src',src,dirs_exist_ok=True);integrate(src)
    binary=sdk/'devkitARM/bin';gcc=binary/'arm-none-eabi-gcc.exe';copy=binary/'arm-none-eabi-objcopy.exe'
    def run(args,name):
        r=subprocess.run([str(v) for v in args],cwd=src,capture_output=True,text=True)
        (work/(name+'.log')).write_text(r.stdout+r.stderr)
        if r.returncode:raise RuntimeError(name+': '+(r.stdout+r.stderr)[-5000:])
    flags=['-Os','-g','-mcpu=arm7tdmi','-mtune=arm7tdmi','-mthumb','-mthumb-interwork','-fomit-frame-pointer','-ffast-math','-fcommon','-std=gnu99','-DRTC_ALWAYS_ON=1','-I'+str(src),'-I'+str(ROOT/'common'),'-I'+str(platform),'-I'+str(sdk/'libgba/include')]
    if a.test:flags+=['-DSLOT_SATORU_TEST']
    files=[f for f in sorted(src.glob('*.c')) if f.name!='batteryless.c']+[src/'all.s',src/'gba_crt0_my.s',platform/'satoru_slot.c',platform/'satoru_input.s',platform/'native_reset.s']
    def compile(f):
        obj=work/(f.stem+'.o');extra=['-x','assembler-with-cpp'] if f.suffix=='.s' else []
        if f.name=='satoru_slot.c':extra+=['-marm']
        run([gcc,*flags,*extra,'-c',f,'-o',obj],f.stem);return obj
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:objects=list(pool.map(compile,files))
    # The emulator's IWRAM is tight; this final reboot only needs RAM residency.
    run([copy,'--rename-section','.iwram=.ewram',work/'native_reset.o'],'reset-relocate')
    # Keep the SDK bank-switching driver and literals in EWRAM. GC removes the
    # filesystem/other unused API; no bank-dependent ROM calls survive on exit.
    obj=work/'ed_driver.o';run([gcc,*flags,'-mlong-calls','-ffunction-sections','-fdata-sections','-I'+str(platform/'vendor'),'-c',platform/'vendor/everdrive.c','-o',obj],'ed-driver')
    sections=subprocess.check_output([str(binary/'arm-none-eabi-objdump.exe'),'-h',str(obj)],text=True)
    renames=[]
    for line in sections.splitlines():
        fields=line.split()
        if len(fields)>1 and fields[1].startswith('.text.'):
            renames+=['--rename-section',fields[1]+'=.ewram.'+fields[1][6:]]
    run([copy,*renames,obj], 'ed-driver-relocate');objects.append(obj)
    link=src/'gba_cart_my.ld'
    script=link.read_text().replace('*(.ewram)','*(.ewram .ewram.*)')
    # The CPU uses constant offsets across these assembler data sections.
    # GC cannot see those references: discarding even unused padding moves
    # WRAM/HRAM relative to the CPU's global pointer and breaks menu resume.
    script=script.replace('*(SORT_BY_NAME(.iwram.*))','KEEP (*(SORT_BY_NAME(.iwram.*)))')
    link.write_text(script,newline='\n')
    for name in ['font.lz77','fontpal.bin','menuicons.bin','menuiconspal.bin','logo3d.bin','logo3dpal.bin','designs.bin']:
        symbol=name.replace('.','_');asm=work/(symbol+'.s');obj=work/(symbol+'.o')
        asm.write_text('.section .rodata\n.align 2\n.global '+symbol+'\n'+symbol+':\n.incbin "'+(src/name).as_posix()+'"\n')
        run([gcc,'-c',asm,'-o',obj],symbol);objects.append(obj)
    crt=objects.pop(objects.index(work/'gba_crt0_my.o'))
    def crtfile(name):return subprocess.check_output([str(gcc),'-mthumb','-mcpu=arm7tdmi','-print-file-name='+name],text=True).strip()
    elf=work/'satoru-slot.elf';rom=work/'satoru-slot.gba'
    run([gcc,*flags,'-nostartfiles','-specs=sync-none.specs','-Wl,--gc-sections,--no-warn-rwx-segments','-T',link,'-Wl,-Map,'+str(work/'satoru-slot.map'),crt,crtfile('crti.o'),*objects,'-L'+str(sdk/'libgba/lib'),'-lgba','-lc','-lgcc',crtfile('crtn.o'),'-o',elf],'link')
    run([copy,'-O','binary',elf,rom],'copy');run([sdk/'tools/bin/gbafix.exe',rom,'-tSATORU SLOT','-cSATR'],'fix')
    symbols=subprocess.check_output([str(binary/'arm-none-eabi-nm.exe'),'-n',str(elf)],text=True);(work/'symbols.txt').write_text(symbols)
    addresses={l.split()[-1]:int(l.split()[0],16) for l in symbols.splitlines() if len(l.split())==3}
    for exported,offset in [('XGB_RAM','xgb_ram'),('XGB_HRAM','xgb_hram')]:
        if addresses[exported]!=addresses['GLOBAL_PTR_BASE']+addresses[offset]:
            raise RuntimeError('Emulator fixed-offset layout mismatch: '+exported)
    for name in ['ed_init','ed_bootmod_set','ed_fci_wr','ed_wait_mcu','memset','Slot_SatoruReturn','SlotEd_ResetStock']:
        if not a.test and not 0x02000000<=addresses[name]<0x02040000:raise RuntimeError('Bank-dependent exit code: '+name)
    if not a.test:
        import re
        disassembly=subprocess.check_output([str(binary/'arm-none-eabi-objdump.exe'),'-d','-j','.ewram',str(elf)],text=True)
        (work/'ram-exit-disassembly.txt').write_text(disassembly)
        for value in re.findall(r'\.word\s+0x([0-9a-f]+)',disassembly):
            address=int(value,16)
            if 0x08000000<=address<0x0e000000 and address not in (0x08000080,0x0800008e,0x08061000,0x08061014):
                raise RuntimeError('Cartridge-dependent RAM exit literal: '+hex(address))
    headroom=addresses['__sp_usr']-addresses['__bss_end__']
    if headroom<128:raise RuntimeError('Insufficient emulator stack headroom')
    report={'release':'v1.11','modified':True,'patchset':'slot. advance Pro hotkeys / save-before-return / black fade / borders off by default','bytes':rom.stat().st_size,'sha256':hashlib.sha256(rom.read_bytes()).hexdigest(),'iwram_headroom_bytes':headroom,'test_shims':a.test}
    (work/'build.json').write_text(json.dumps(report,indent=2)+'\n')
    if a.install and not a.test:
        vendor=platform/'vendor/satoru';meta=json.loads((vendor/'source.json').read_text())
        meta.setdefault('upstream_sha256',meta['sha256']);meta.update(report)
        shutil.copy2(rom,vendor/'app.gba');(vendor/'source.json').write_text(json.dumps(meta,indent=2)+'\n',newline='\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
