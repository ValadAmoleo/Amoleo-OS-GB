"""Build-time only: retrieve the three pinned cartridge labels, never ROMs."""
from pathlib import Path
import hashlib,json,urllib.request
ROOT=Path(__file__).resolve().parents[1]
def main():
    destination=ROOT/'work/theme-tool/labels';destination.mkdir(parents=True,exist_ok=True)
    metadata=json.loads((ROOT/'tools/theme_example_sources.json').read_text())
    for entry in metadata:
        target=destination/(entry['name']+'.png')
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()==entry['sha256']:continue
        request=urllib.request.Request(entry['url'],headers={'User-Agent':'slot. advance theme builder'})
        data=urllib.request.urlopen(request,timeout=30).read()
        if hashlib.sha256(data).hexdigest()!=entry['sha256']:raise ValueError('The example label changed upstream: '+entry['name'])
        target.write_bytes(data)
    (ROOT/'work/theme-tool/label-sources.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8')
    print('Three preview labels ready. No game files downloaded.')
if __name__=='__main__':main()
