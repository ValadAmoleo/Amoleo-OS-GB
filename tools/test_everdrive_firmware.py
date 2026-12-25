"""Verify the custom EFU and exact preservation of every non-menu component."""
from pathlib import Path
import argparse,hashlib,json,struct,zlib
from everdrive_firmware import MENU,unpack_efu,pack_efu,build_firmware
ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original',type=Path,required=True)
    parser.add_argument('--package',type=Path,required=True)
    args=parser.parse_args();work=ROOT/'work/everdrive-pro'
    original=args.original.read_bytes();custom=(args.package/'SD_CARD/slot-advance-pro.efu').read_bytes()
    header,stock=unpack_efu(original);_,changed=unpack_efu(custom)
    assert pack_efu(header,stock)==original
    profile=json.loads((work/'runtime-profile.json').read_text())
    rebuilt,menu,report=build_firmware(original,(work/'hook.bin').read_bytes(),profile)
    assert len(menu)%4==0 and len(menu)<=0x40000
    assert custom==rebuilt
    assert len(stock)==len(changed) and [e.name for e in stock]==[e.name for e in changed]
    differing=[a.name.decode() for a,b in zip(stock,changed) if a!=b]
    assert differing==[MENU]
    assert all(a==b for a,b in zip(stock,changed) if a.name!=MENU.encode())
    assert (work/'firmware-menu-test.gba').read_bytes()==menu
    assert (args.package/'RESTORE/edgba-pro-fw-v26.1026.efu').read_bytes()==original
    assert (args.package/'SD_CARD/SLOTADV/FRONTEND.BIN').read_bytes()==(work/'slot-pro.gba').read_bytes()
    assert not list((args.package/'SD_CARD').glob('*.gba'))
    assert not list(args.package.glob('Install.*'))
    emulator_root=ROOT/'platform/everdrive-pro/vendor/satoru'
    emulator=json.loads((emulator_root/'source.json').read_text())
    for extension in ('gb','gbc'):
        folder=args.package/'SD_CARD/edgba/edapp'/extension
        image=(folder/'app.gba').read_bytes()
        assert image==(emulator_root/'app.gba').read_bytes()
        assert hashlib.sha256(image).hexdigest()==emulator['sha256']
        assert (folder/'config.txt').read_text().splitlines()==['INC_MODE=1','EXE_MODE=1','BRM_TYPE=SRAM']
    for filename,source in [('SATORU-LICENSE.txt','LICENSE.txt'),('SATORU-NOTICE.txt','NOTICE.txt')]:
        assert (args.package/'SD_CARD/edgba/edapp'/filename).read_bytes()==(emulator_root/source).read_bytes()
    assert {p.relative_to(args.package/'SD_CARD').as_posix() for p in (args.package/'SD_CARD').rglob('*.gba')}=={
        'edgba/edapp/gb/app.gba','edgba/edapp/gbc/app.gba'}
    cases=[]
    for label,offset in [('header',4),('body',64+16),('file',len(custom)//2)]:
        bad=bytearray(custom);bad[offset]^=1;cases.append((label,bytes(bad)))
    # Recompute outer checksums after corrupting a file to exercise the nested
    # per-file CRC rather than merely detecting the overall body mismatch.
    bad=bytearray(custom);body_end=64+struct.unpack_from('<I',bad,12)[0]
    first_data=64
    while bad[first_data]==1:first_data+=16+bad[first_data+1]
    first_data+=16+bad[first_data+1];bad[first_data]^=1
    struct.pack_into('<I',bad,24,zlib.crc32(bad[64:body_end]));struct.pack_into('<I',bad,28,zlib.crc32(bad[:28]));cases.append(('nested file CRC',bytes(bad)))
    for label,bad in cases:
        try:unpack_efu(bad)
        except ValueError:pass
        else:raise AssertionError(label+' corruption accepted')
    report.update({'status':'pass','corruption_cases_rejected':len(cases),
        'stock_restore_identical':True,'no_launchable_gba_in_sd_root':True,'bundled_emulator_verified':emulator['sha256'],'scope':'Container/CRC and component preservation checks; physical firmware installation and boot require hardware.'})
    (work/'firmware-validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='unchanged_components'},indent=2))

if __name__=='__main__':main()
