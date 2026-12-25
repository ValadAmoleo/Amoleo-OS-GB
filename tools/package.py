"""Build separate cartridge installation ZIPs from verified binaries."""
from pathlib import Path
import hashlib,json,zipfile,re,argparse
ROOT=Path(__file__).resolve().parents[1]
DIST=ROOT/'dist'
VERSION=re.search(r'SLOT_DISPLAY_VERSION \"([^\"]+)\"',(ROOT/'common/slot_version.h').read_text()).group(1)

from release_guides import guide as cartridge_guide

def guide(model):
    target='omega' if model=='Original EZ-FLASH Omega' else 'omega-de'
    return cartridge_guide(target,VERSION)


def main():
    global DIST
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,default=DIST)
    parser.add_argument('--everdrive-dir',type=Path,help='Verified Pro build folder to include as a third ZIP')
    parser.add_argument('--theme-studio',type=Path,help='Verified Theme Studio EXE; defaults to its app build manifest')
    args=parser.parse_args()
    DIST=args.output_dir.resolve()
    DIST.mkdir(parents=True,exist_ok=True)
    builds=json.loads((ROOT/'build-report.json').read_text(encoding='utf-8'))
    app=json.loads((ROOT/'app/build.json').read_text(encoding='utf-8'))
    converter=(ROOT/'app'/app['file']).read_bytes()
    assert hashlib.sha256(converter).hexdigest()==app['sha256']
    theme_app=json.loads((ROOT/'app/theme-build.json').read_text(encoding='utf-8'))
    assert theme_app['version']==VERSION and theme_app['firmware_bundled'] is False
    studio=(args.theme_studio or ROOT/'app'/theme_app['file']).read_bytes()
    assert len(studio)==theme_app['bytes'] and hashlib.sha256(studio).hexdigest()==theme_app['sha256']
    studio_name='THEME_STUDIO/Theme Studio.exe'
    def write_package(archive,files,folders):
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for name,data in files.items():z.writestr(name,data)
            for name in folders:z.writestr('SD_CARD/'+name+'/',b'')
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            assert {n for n in z.namelist() if not n.endswith('/')}==set(files)
            assert len(z.namelist())==len(files)+len(folders)
            assert z.read('SD_CARD/USERNAME.TXT')==b''
            for name,data in files.items():assert z.read(name)==data
        print(archive.name,archive.stat().st_size)
    packages=[]
    for build in builds:
        kernel=(ROOT/'release'/build['target']/build['file']).read_bytes()
        assert len(kernel)<2*1024*1024
        assert hashlib.sha256(kernel).hexdigest()==build['sha256']
        model='Original EZ-FLASH Omega' if build['target']=='omega' else 'Original Omega Definitive Edition (Rev A / Rev B)'
        archive=DIST/('slot-advance-'+VERSION+'-'+build['target']+'.zip')
        files={'README.txt':guide(model).encode('utf-8'),'Label Converter.exe':converter,
               studio_name:studio,'SD_CARD/'+build['file']:kernel,'SD_CARD/USERNAME.TXT':b''}
        write_package(archive,files,['Games/GBA','Games/GB','Games/GBC','SYSTEM/SAVER','SYSTEM/SLOT'])
        packages.append({'model':build['target'],'file':archive.name,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
                         'converter_included':True,'theme_studio_included':True,'empty_username_included':True,'files':len(files),'zip_integrity':'pass'})
    if args.everdrive_dir:
        folder=args.everdrive_dir.resolve()
        firmware=json.loads((ROOT/'work/everdrive-pro/firmware-validation.json').read_text())
        pro_firmware=(folder/'SD_CARD/slot-advance-pro.efu').read_bytes()
        assert firmware['status']=='pass' and hashlib.sha256(pro_firmware).hexdigest()==firmware['custom_sha256']
        assert (folder/'SD_CARD/USERNAME.TXT').read_bytes()==b''
        assert (folder/'Label Converter.exe').read_bytes()==converter
        assert (folder/'README.txt').read_text(encoding='utf-8')==cartridge_guide('everdrive-pro',VERSION)
        profile=json.loads((ROOT/'work/everdrive-pro/runtime-profile.json').read_text())
        assert hashlib.sha256((folder/'SD_CARD/SLOTADV/FRONTEND.BIN').read_bytes()).hexdigest()==profile['payload_sha256']
        archive=DIST/('slot-advance-'+VERSION+'-everdrive-pro.zip')
        # An explicit list keeps leftover local tests and user files out of releases.
        names=['README.txt','Label Converter.exe','RESTORE/edgba-pro-fw-v26.1026.efu',
               'SD_CARD/slot-advance-pro.efu','SD_CARD/SLOTADV/FRONTEND.BIN','SD_CARD/SLOTADV/LICENSE.txt','SD_CARD/USERNAME.TXT',
               'SD_CARD/edgba/edapp/SATORU-LICENSE.txt','SD_CARD/edgba/edapp/SATORU-NOTICE.txt']
        names += ['SD_CARD/edgba/edapp/'+system+'/'+name for system in ['gb','gbc'] for name in ['app.gba','config.txt']]
        files={name:(folder/name).read_bytes() for name in names};files[studio_name]=studio
        write_package(archive,files,['Games/GBA','Games/GB','Games/GBC','SYSTEM/SLOT'])
        packages.append({'model':'everdrive-pro','file':archive.name,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
                         'converter_included':True,'theme_studio_included':True,'empty_username_included':True,'files':len(files),
                         'zip_integrity':'pass','firmware_sha256':firmware['custom_sha256']})
    (ROOT/'validation/release-validation.json').write_text(json.dumps({'status':'pass','version':VERSION,
        'theme_studio_sha256':theme_app['sha256'],'packages':packages},indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':main()
