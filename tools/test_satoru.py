"""Boot the bundled production Satoru with self-authored GB/GBC ROMs.

Appended layout matches EverDrive's normal INC_MODE=1 loader. MCU save/RTC and
hardware return still require a cartridge; no commercial ROM is used here.
"""
from pathlib import Path
import argparse,json,tempfile,hashlib
from test_preview import Emulator
from test_satoru_slot import live_rom
ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--core',type=Path,required=True);args=parser.parse_args()
    vendor=ROOT/'platform/everdrive-pro/vendor/satoru'
    meta=json.loads((vendor/'source.json').read_text());app=(vendor/'app.gba').read_bytes()
    assert hashlib.sha256(app).hexdigest()==meta['sha256']
    cases=[]
    with tempfile.TemporaryDirectory(dir=ROOT/'work') as directory:
        for color in [False,True]:
            rom=Path(directory)/('gbc.gba' if color else 'gb.gba');rom.write_bytes(app+live_rom(color))
            emulator=Emulator(args.core)
            try:
                emulator.load(rom);emulator.run(420)
                frame=emulator.frame.copy();centre=frame.crop((40,8,200,152))
                colors=centre.getcolors(160*144)
                assert colors and 2<=len(colors)<=8,('GBC' if color else 'GB',colors and len(colors))
                # The fixture paints a repeating two-pixel checkerboard. A
                # title/menu/blank screen does not satisfy this pattern.
                row=[centre.getpixel((x,60)) for x in range(160)]
                assert row[0]!=row[1] and all(row[x]==row[x%2] for x in range(160))
                emulator.keys={3 if meta['modified'] else 10};emulator.run(2)
                emulator.keys={3 if meta['modified'] else 10,2};emulator.run(3)
                emulator.keys=set();emulator.run(25)
                assert emulator.frame.tobytes()!=frame.tobytes(),'Satoru menu did not open'
                cases.append({'system':'GBC' if color else 'GB','boot_pattern':'pass','own_menu':'pass'})
            finally:emulator.close()
    report={'status':'pass','upstream_release':meta['release'],'production_sha256':meta['sha256'],'cases':cases,
            'scope':'Real upstream emulator/GB CPU/render/menu, self-authored games, normal append layout. No physical MCU save, clock, Tilt, native IGM or return validation.'}
    (ROOT/'work/everdrive-pro/satoru-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
