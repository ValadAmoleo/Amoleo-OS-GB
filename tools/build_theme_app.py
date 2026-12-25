"""Bundle the theme editor and native preview renderer, without cartridge firmware."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
from re import search
VERSION=search(r'SLOT_DISPLAY_VERSION "([^"]+)"',(ROOT/'common/slot_version.h').read_text()).group(1)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundler-path',type=Path,default=ROOT/'work/theme-tool/bundler')
    p.add_argument('--tcl-library',type=Path,default=ROOT/'../tcl-runtime/tcl8.6')
    p.add_argument('--output',type=Path,default=ROOT/'app'/f'slot-advance-theme-studio-{VERSION}.exe')
    a=p.parse_args();work=ROOT/'work/theme-tool';resources=work/'resources'
    shutil.copy2(work/'label-sources.json',resources/'label-sources.json')
    # Explicit allowlist: old resource caches may still contain firmware.
    resource_names=('stock.json','preview-omega.dll','preview-pro.dll',
                    'carts-0.bin','carts-1.bin','label-sources.json')
    for name in resource_names:
        if not (resources/name).is_file():raise SystemExit('Missing preview resource: '+name)
    licenses=work/'licenses';licenses.mkdir(exist_ok=True)
    shutil.copy2(Path(sys.base_prefix)/'LICENSE.txt',licenses/'Python.txt')
    shutil.copy2(a.tcl_library.resolve().parent/'tk8.6/license.terms',licenses/'Tcl-Tk.txt')
    import importlib.metadata
    pillow=importlib.metadata.distribution('pillow')
    for file in pillow.files:
        if 'licenses' in file.parts:
            target=licenses/'Pillow'/Path(*file.parts[file.parts.index('licenses')+1:]);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(pillow.locate_file(file),target)
    bootloader_license=next(a.bundler_path.glob('pyinstaller-*.dist-info/licenses/COPYING.txt'));shutil.copy2(bootloader_license,licenses/'PyInstaller.txt')
    env=os.environ.copy();env['PYTHONPATH']=str(a.bundler_path.resolve())+os.pathsep+env.get('PYTHONPATH','')
    env['TCL_LIBRARY']=os.path.relpath(a.tcl_library.resolve());env['TK_LIBRARY']=os.path.relpath(a.tcl_library.resolve().parent/'tk8.6')
    args=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onefile','--windowed','--name','slot-advance-theme-studio','--distpath',str(work/'dist'),'--workpath',str(work/'build'),'--specpath',str(work/'spec'),'--paths',str(ROOT/'tools')]
    for name in ['numpy','scipy','matplotlib','pandas','cv2','pytest','IPython']:args+=['--exclude-module',name]
    for source,target in [(resources/name,'theme-resources') for name in resource_names]+[(licenses,'licenses'),(ROOT/'LICENSE','.'),(ROOT/'NOTICE.md','.')]:args+=['--add-data',str(source)+os.pathsep+target]
    args+=[str(ROOT/'tools/theme_app.py')]
    with (work/'app-build.log').open('w',encoding='utf-8') as log:result=subprocess.run(args,env=env,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:raise SystemExit('Application build failed; see '+str(work/'app-build.log'))
    output=a.output.resolve();output.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(work/'dist/slot-advance-theme-studio.exe',output)
    report={'file':output.name,'version':VERSION,'bytes':output.stat().st_size,'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'firmware_bundled':False,'writes_only':'SYSTEM/SLOT/THEME.BIN','one_file':True,'network_required':False,'compiler_required':False}
    (ROOT/'app/theme-build.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    (work/'app-build.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
