"""Regenerate the compact, one-third-scale assets used by both kernels."""
from pathlib import Path
import sys,re
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(0,str(Path(__file__).parent))
from convert_labels import ASSETS,ROOT,PLATFORMS,Shell,compose,DEFAULTS
from slot_sources import source_stock
from theme_model import make_slot_layers,parse_colour,decode_pixels,BLACK,WHITE

def pixels(im):
    vals=[]
    im=im.convert('RGBA')
    data=im.get_flattened_data() if hasattr(im,'get_flattened_data') else im.getdata()
    for r,g,b,a in data:
        v=0x8000 if a<128 else (r>>3)|((g>>3)<<5)|((b>>3)<<10)
        vals.append(v)
    return vals

def array(name,im):
    vals=pixels(im)
    rows=['static const unsigned short '+name+'['+str(len(vals))+'] = {']
    rows+=['    '+','.join(f'0x{v:04x}' for v in vals[i:i+16])+',' for i in range(0,len(vals),16)]
    rows+=['};']
    return '\n'.join(rows)

# Slot-only updates leave labels, fonts, backgrounds and boot art unchanged.
stock=source_stock(ASSETS);slot_arrays=[]
for tone,tint in (('dark',BLACK),('light',WHITE)):
    layers=make_slot_layers(stock,parse_colour(tint))
    for name,data in zip((f'slot_back_{tone}',f'slot_front_{tone}',
                          f'slot_back_flat_{tone}',f'slot_front_flat_{tone}'),layers):
        slot_arrays.append((name,array(name,decode_pixels(data,(240,19)))))
if '--slots-only' in sys.argv:
    path=ROOT/'common/slot_assets.h';original=path.read_bytes();text=original.decode('utf-8').replace('\r\n','\n')
    for name,declaration in slot_arrays:
        pattern=r'static const unsigned short '+name+r'\[\d+\] = \{.*?\n\};'
        text,count=re.subn(pattern,lambda _:declaration,text,flags=re.S)
        if count!=1:raise ValueError('Expected one built-in layer: '+name)
    path.write_bytes((text.replace('\n','\r\n') if b'\r\n' in original else text).encode('utf-8'))
    print('Updated eight built-in slot layers; other assets preserved.')
    raise SystemExit(0)
out=['/* Generated from Slot artwork by Markus. GPL-3.0. Run tools/generate_assets.py. */','#ifndef SLOT_ASSETS_H','#define SLOT_ASSETS_H']
background=Image.open(ASSETS/'background_default.png').convert('RGB').resize((240,160),Image.Resampling.LANCZOS)
out.append(array('slot_background',background))
out.extend(declaration for _,declaration in slot_arrays)
for platform in PLATFORMS:
    colour,finish=DEFAULTS[platform]
    face,_=compose(platform,'',None,Shell('auto',colour,finish))
    out.append(array('slot_fallback_'+platform.lower(),face))
    face,_=compose(platform,'',None,Shell('auto',colour,finish),skeuomorphic=False)
    out.append(array('slot_flat_'+platform.lower(),face))
out.append(array('slot_board',Image.open(ASSETS/'board.png').resize((120,71),Image.Resampling.LANCZOS)))
# Preserve DS Style's original 6x12 bitmap glyphs verbatim.
font_source=(ROOT/'kernels/omega/source/asc126_new.h').read_bytes().decode('latin1')
font_data=[int(x,16) for x in re.findall(r'0x([0-9a-fA-F]{2})',font_source.split('= {',1)[1])]
assert len(font_data)==1536
out.append('static const unsigned char slot_font[128][12] = {')
out += ['    {'+','.join(str(v) for v in font_data[c*12:(c+1)*12])+'},' for c in range(128)]
out.append('};')
splash=Image.open(ASSETS/'bootlogo.bmp').convert('RGB')
# Slot supplies a wordmark or full-screen bitmap. Fit, preserve aspect ratio,
# and always place it on black at GBA resolution.
if splash.width==720 and splash.height==480:
    splash=splash.resize((240,160),Image.Resampling.LANCZOS)
else:
    from PIL import ImageOps
    splash=splash.resize((max(1,round(splash.width/3)),max(1,round(splash.height/3))),Image.Resampling.LANCZOS)
    bg=Image.new('RGB',(240,160),'black');bg.paste(splash,((240-splash.width)//2,(160-splash.height)//2));splash=bg
splash.putdata([(0,0,0) if max(rgb)<32 else rgb for rgb in splash.getdata()])
out.append(array('slot_splash',splash))
out+=['#endif']
(ROOT/'common/slot_assets.h').write_text('\n'.join(out)+'\n',encoding='utf-8')
print('Generated',ROOT/'common/slot_assets.h')
