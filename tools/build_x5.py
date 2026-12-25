"""Build slot. advance for the EverDrive GBA Mini / X5.

    python3 tools/build_x5.py /opt/devkitpro [GBAOS.GBA]

makes work/x5/FRONTEND.BIN (goes to GBASYS/SLOT/) and, given a copy of the
stock menu, work/x5/GBAOS.GBA with the loader patched in.
"""
from pathlib import Path
import hashlib, subprocess, sys

from x5_patch import BROWSER, CALL, LIMIT, STOCK_SHA256, STUB, branch, runs

root = Path(__file__).resolve().parents[1]
sdk = Path(sys.argv[1])
work = root / 'work/x5'
work.mkdir(parents=True, exist_ok=True)
here, common = root / 'platform/x5', root / 'common'
fat = root / 'kernels/omega-de/source/ff15'
binary = sdk / 'devkitARM/bin'
gcc = binary / 'arm-none-eabi-gcc'

def run(*command):
    result = subprocess.run([str(x) for x in command], capture_output=True, text=True)
    if result.returncode:
        sys.exit(result.stdout + result.stderr)
    if result.stderr.strip():
        print(result.stderr.strip())
    return result.stdout


machine = ['-mcpu=arm7tdmi', '-mthumb', '-mthumb-interwork']
flags = ['-Os', '-g', *machine, '-ffunction-sections', '-fdata-sections', '-Wall', '-Wextra',
         '-Wno-pointer-sign', '-Wno-unused-function', '-Wno-unused-variable', '-Wno-sign-compare',
         '-Wno-unused-parameter', '-Wno-missing-field-initializers', '-DSLOT_X5=1', f'-I{here}', f'-I{common}', f'-I{fat}',
         f'-I{root / "platform/everdrive-pro"}', f'-I{sdk / "libgba/include"}']
sources = [(here / 'main.c', 'main.o'), (here / 'diskio.c', 'diskio.o'), (here / 'return.s', 'return.o'),
           (fat / 'ff.c', 'ff.o'), (fat / 'ffunicode.c', 'ffunicode.o'), (fat / 'ffsystem.c', 'ffsystem.o'),
           (here / 'sdk/everdrive.c', 'everdrive.iwram.o'), (here / 'sdk/disk.c', 'disk.iwram.o'),
           (common / 'slot_blit.s', 'slot_blit.o'),
           (root / 'kernels/omega-de/source/RTC.c', 'rtc.o')]

# The patcher for games, linked where return.s puts it and carried as a blob.
hook_objects = []
for source, name in ((here / 'hook/hook.c', 'hook.o'), (here / 'hook/payload.s', 'payload.o')):
    extra = ['-x', 'assembler-with-cpp'] if source.suffix == '.s' else [
        '-ffreestanding', '-fno-builtin', '-fno-tree-loop-distribute-patterns']
    run(gcc, '-Os', *machine, '-Wall', f'-I{here / "hook"}', f'-I{common}', f'-Wa,-I{common}', *extra, '-c', source, '-o', work / name)
    hook_objects.append(work / name)
run(gcc, *machine, '-nostdlib', '-T', here / 'hook/hook.ld', '-Wl,--no-warn-rwx-segments',
    *hook_objects, '-lgcc', '-o', work / 'hook.elf')
run(binary / 'arm-none-eabi-objcopy', '-O', 'binary', work / 'hook.elf', work / 'hook.bin')
if (work / 'hook.bin').stat().st_size > 0x2000:
    sys.exit('hook does not fit')
sources.append((here / 'hook/blob.s', 'blob.o'))

objects = []
for source, name in sources:
    extra = ['-w', f'-I{here / "sdk"}'] if source.parent.name == 'sdk' else []
    if source.name == 'RTC.c':
        extra = ['-w', '-Drtc_enable=rtc_gpio_enable', '-Drtc_disenable=rtc_gpio_disenable']
    if source.suffix == '.s':
        extra += ['-x', 'assembler-with-cpp', f'-Wa,-I{work}']
    run(gcc, *flags, *extra, '-c', source, '-o', work / name)
    objects.append(work / name)
script = (sdk / 'devkitARM/arm-none-eabi/lib/gba_cart.ld').read_text()
(work / 'payload.ld').write_text(script.replace('ORIGIN = 0x08000000, LENGTH = 32M',
                                                'ORIGIN = 0x08400000, LENGTH = 1M'))
(work / 'payload.specs').write_text(
    '%include <sync-none.specs>\n*link:\n+ --gc-sections --no-warn-rwx-segments\n\n'
    '*startfile:\ngba_crt0%O%s crti%O%s crtbegin%O%s\n\n')
elf, rom = work / 'slot-x5.elf', work / 'FRONTEND.BIN'
run(gcc, *flags, f'-specs={work / "payload.specs"}', f'-Wl,-T,{work / "payload.ld"}', '-Wl,--gc-sections',
    *objects, f'-L{sdk / "libgba/lib"}', '-lgba', '-o', elf)
run(binary / 'arm-none-eabi-objcopy', '-O', 'binary', elf, rom)
run(sdk / 'tools/bin/gbafix', rom, '-tSLOT ADV X5', '-cSLX5')
# The stock menu reads this into cartridge memory and copies a part-filled last
# sector a byte at a time, which that memory cannot take: fill the sector.
data = rom.read_bytes()
rom.write_bytes(data + bytes(-len(data) % 512))
for line in run(binary / 'arm-none-eabi-size', '-A', elf).splitlines():
    parts = line.split()
    if len(parts) == 3 and parts[1].isdigit():
        size, address = int(parts[1]), int(parts[2])
        for base, end, limit, name in ((0x02000000, 0x02040000, 0x0203f000, 'EWRAM'),
                                       (0x03000000, 0x03008000, 0x03007000, 'IWRAM')):
            if base <= address < end:
                print(f'  {name} {parts[0]} ends {limit - address - size} bytes below the budget')
                if address + size > limit:
                    sys.exit(f'{name} exceeds its budget')
print('built', rom.name, rom.stat().st_size)

stub_objects = []
for source, name in ((here / 'stub/stub.c', 'stub.o'), (here / 'stub/handover.s', 'handover.o')):
    extra = ['-x', 'assembler-with-cpp'] if source.suffix == '.s' else ['-fno-builtin',
             '-fno-tree-loop-distribute-patterns', '-ffreestanding']
    run(gcc, '-Os', *machine, '-Wall', f'-I{here}', *extra, '-c', source, '-o', work / name)
    stub_objects.append(work / name)
run(gcc, *machine, '-nostdlib', '-T', here / 'stub/stub.ld', '-Wl,--no-warn-rwx-segments',
    *stub_objects, '-lgcc', '-o', work / 'stub.elf')
run(binary / 'arm-none-eabi-objcopy', '-O', 'binary', work / 'stub.elf', work / 'stub.bin')
stub = (work / 'stub.bin').read_bytes()
print(f'stub {len(stub)} of {LIMIT - STUB} bytes')
if STUB + len(stub) > LIMIT:
    sys.exit('stub does not fit')
if len(sys.argv) > 2:
    menu = bytearray(Path(sys.argv[2]).read_bytes())
    if hashlib.sha256(menu).hexdigest() != STOCK_SHA256:
        sys.exit('not the stock menu this patch was written for')

    assert bytes(menu[CALL:CALL + 4]) == branch(CALL, BROWSER)
    for at, data in runs(stub):
        menu[at:at + len(data)] = data
    (work / 'GBAOS.GBA').write_bytes(menu)
    print('patched menu', hashlib.sha256(menu).hexdigest())
