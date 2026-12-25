"""Custom themes: quantise once, preview with firmware C, write one SD file."""
from pathlib import Path
from functools import lru_cache
import array, ctypes as C, json, os, struct, sys, tempfile, zlib
from PIL import Image, ImageOps, ImageStat

ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parents[1]))
RESOURCES=ROOT/'theme-resources' if getattr(sys,'frozen',False) else ROOT/'work/theme-tool/resources'
SIZE=(240,160)
HEADER=struct.Struct('<8sHHI8HII')
PAYLOAD_BYTES=(240*160+4*240*19)*2
THEME_PATH=Path('SYSTEM/SLOT/THEME.BIN')
MODELS={'EZ-FLASH Omega':'omega','EZ-FLASH Omega DE':'omega-de','EverDrive GBA Pro':'pro'}
BLACK='#242429'
WHITE='#e0e0dc'

def colour555(rgb):
    r,g,b=rgb;return (r>>3)|((g>>3)<<5)|((b>>3)<<10)

def rgb555(value):
    return tuple(((value>>shift)&31)*255//31 for shift in (0,5,10))

def encode_pixels(image,transparent=False):
    image=image.convert('RGBA')
    pixels=image.get_flattened_data() if hasattr(image,'get_flattened_data') else image.getdata()
    values=array.array('H',(0x8000 if transparent and a<128 else colour555((r,g,b))
        for r,g,b,a in pixels))
    if sys.byteorder!='little':values.byteswap()
    return values.tobytes()

def decode_pixels(data,size):
    values=array.array('H');values.frombytes(data)
    if sys.byteorder!='little':values.byteswap()
    result=Image.new('RGBA',size)
    result.putdata([(*rgb555(v),0 if v==0x8000 else 255) for v in values])
    return result

def load_image(path):
    with Image.open(path) as source:
        source.seek(0)
        image=ImageOps.exif_transpose(source).convert('RGBA')
        image.load()
    background=Image.new('RGBA',image.size,'black');background.alpha_composite(image)
    return background.convert('RGB')

def fit_background(image,preserve=True):
    if preserve:return ImageOps.fit(image.convert('RGB'),SIZE,Image.Resampling.LANCZOS,centering=(.5,.5))
    return image.convert('RGB').resize(SIZE,Image.Resampling.LANCZOS)

def parse_colour(value):
    value=value.lstrip('#')
    if len(value)!=6:raise ValueError('Enter a six-digit colour, such as #426980.')
    try:return tuple(int(value[i:i+2],16) for i in (0,2,4))
    except ValueError:raise ValueError('Enter a six-digit colour, such as #426980.') from None

def luminance(rgb):return sum(c*w for c,w in zip(rgb,(.2126,.7152,.0722)))

def contrast(rgb):return (24,24,28) if luminance(rgb)>145 else (248,248,240)

def housing_positions(image):
    return [(x,y) for y in range(8,18) for x in list(range(5,65))+list(range(175,235))
            if image.getpixel((x,y))[3]>=128]

# The source metal head is centred above the lower plastic recess highlight.
# Use equal radii rather than hand-written row widths, which included that
# highlight and stretched the preserved area vertically. Coordinates refer
# to destination pixel centres, including the screw's half-pixel X position.
SCREW_CENTRE=(119.5,3.5)
SCREW_RADIUS=2.75

def screw_pixel(x,y):
    dx=x-SCREW_CENTRE[0];dy=y-SCREW_CENTRE[1]
    return dx*dx+dy*dy<=SCREW_RADIUS*SCREW_RADIUS


def stock_layer(stock,name):
    image=Image.new('RGBA',(240,19))
    image.putdata([(*rgb555(v),0 if v==0x8000 else 255) for v in stock[name]])
    return image

# Upstream slot_chrome.rs semantic colours, plus the light palette already
# used by slot. advance's untextured renderer in generate_assets.py.
FLAT_PALETTES={
    'dark':{'housing':(0x24,0x24,0x29),'recess':(0x1a,0x1a,0x1d),
            'opening':(0x05,0x05,0x08),'edge':(0x4d,0x4d,0x57)},
    'light':{'housing':(0xe0,0xe0,0xdc),'recess':(0xc5,0xc5,0xc2),
             'opening':(0x42,0x42,0x47),'edge':(0xaa,0xaa,0xad)}}

def native_colour(rgb):
    levels=tuple(code*255//31 for code in range(32))
    return tuple(min(levels,key=lambda value:abs(value-c)) for c in rgb)

def shaded_housing_average(back,front):
    # Average the actual displayed plastic, including highlights and shadows.
    # Light is averaged before sRGB encoding; metal and the empty opening are
    # not plastic and must not pull the result towards silver or black.
    back=decode_pixels(encode_pixels(back,True),(240,19))
    front=decode_pixels(encode_pixels(front,True),(240,19))
    def linear(c):
        v=c/255;return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
    totals=[0.,0.,0.];count=0
    for y in range(19):
        for x in range(240):
            pixel=front.getpixel((x,y))
            if pixel[3]<128:
                if y>=9 or screw_pixel(x,y):continue
                pixel=back.getpixel((x,y))
            if pixel[3]<128:continue
            for channel in range(3):totals[channel]+=linear(pixel[channel])
            count+=1
    def srgb(v):return 255*(12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055)
    return native_colour(tuple(srgb(v/count) for v in totals))

def flat_slot_palette(housing,tone):
    source=FLAT_PALETTES[tone];reference=source['housing'];result={'housing':housing}
    for role in ('recess','opening','edge'):
        colour=[]
        for target,base,value in zip(housing,reference,source[role]):
            # Preserve the source's tonal relationships instead of forcing
            # a near-black slit or a one-step rim on every chosen colour.
            colour.append(target*value/base if value<=base else
                          target+(255-target)*(value-base)/(255-base))
        result[role]=native_colour(colour)
    return result

@lru_cache(maxsize=16)
def tinted_layers(tint):
    stock=json.loads((RESOURCES/'stock.json').read_text())
    return make_slot_layers(stock,tint)

def make_slot_layers(stock,tint):
    from collections import Counter
    tone='light' if luminance(tint)>145 else 'dark'
    source=[stock_layer(stock,f'real_{layer}_{tone}') for layer in ('back','front')]
    metal=stock_layer(stock,'real_back_dark')
    sample=housing_positions(source[1])
    reference=sum(luminance(source[1].getpixel(p)[:3]) for p in sample)/len(sample)
    # One native colour step of headroom lets even black/white retain texture.
    target=tuple(max(8,min(247,c)) for c in tint)
    converted=[]
    for layer,image in enumerate(source):
        output=Image.new('RGBA',image.size);pixels=[]
        for y in range(19):
            for x in range(240):
                r,g,b,a=image.getpixel((x,y))
                if a<128:pixels.append((0,0,0,0));continue
                if layer==0 and screw_pixel(x,y):
                    pixels.append(metal.getpixel((x,y)));continue
                light=luminance((r,g,b))
                if layer==0 and y>=9:
                    # The realistic opening is a recess; the plastic around
                    # the screw and the front retain their original relief.
                    rgb=[round(c*.16+light*.15) for c in target]
                else:
                    detail=light-reference
                    rgb=[round(c+detail) for c in target]
                pixels.append((*[max(0,min(255,c)) for c in rgb],a))
        output.putdata(pixels);converted.append(output)
    # A single offset preserves local highlight/shadow differences. The old
    # per-pixel contrast compression erased most of the plastic's texture.
    native_target=rgb555(colour555(target));delta=[]
    for channel in range(3):
        histogram=Counter(converted[1].getpixel(p)[channel] for p in sample)
        def error(shift):
            mean=sum((((max(0,min(255,value+shift))>>3)*255)//31)*count for value,count in histogram.items())/len(sample)
            return (abs(native_target[channel]-mean),abs(shift))
        delta.append(min(range(-24,25),key=error))
    for layer in range(2):
        image=converted[layer];pixels=[]
        for y in range(19):
            for x in range(240):
                r,g,b,a=image.getpixel((x,y))
                if a and not(layer==0 and (y>=9 or screw_pixel(x,y))):
                    r,g,b=(max(0,min(255,c+d)) for c,d in zip((r,g,b),delta))
                pixels.append((r,g,b,a))
        image.putdata(pixels)
    # Restore upstream's four flat colour roles and its continuous curved
    # opening. Existing native masks retain the original one-third geometry.
    flat=[];palette=flat_slot_palette(shaded_housing_average(*converted),tone)
    for layer in ('back','front'):
        values=stock[f'flat_{layer}_dark'];pixels=[]
        for position,value in enumerate(values):
            if value==0x8000:pixels.append((0,0,0,0));continue
            x,y=position%240,position//240
            if value==0x2929:role='edge'
            elif layer=='front':role='housing'
            elif value==0x0400 or (83<=x<158 and y>=5):role='opening'
            elif y==0:role='housing'
            else:role='recess'
            pixels.append((*palette[role],255))
        image=Image.new('RGBA',(240,19));image.putdata(pixels);flat.append(image)
    result=[]
    for back,front in (converted,flat):
        # Settings/Help draw the base without a foreground pass. A complete
        # base fixes those views on existing firmware; drawing the foreground
        # again after the cartridge still gives correct insertion occlusion.
        base=Image.alpha_composite(back,front)
        result.extend(encode_pixels(im,True) for im in (base,front))
    return result

def build_theme(image,tint=BLACK,preserve=True):
    tint=parse_colour(tint) if isinstance(tint,str) else tint
    background=fit_background(image,preserve)
    average=tuple(round(x) for x in ImageStat.Stat(background).mean)
    dark=luminance(average)<120
    panel=tuple(round(c*.22+(24 if dark else 238)*.78) for c in tint)
    selection=tuple(round(c*.75+(215 if dark else 36)*.25) for c in tint)
    shadow=tuple(round(c*.75) for c in average)
    layers=tinted_layers(tint)
    housing=rgb555(struct.unpack_from('<H',layers[3],(10*240+10)*2)[0])
    palette=[contrast(housing),contrast(average),panel,contrast(panel),selection,contrast(selection),shadow,tint]
    payload=encode_pixels(background)+b''.join(layers)
    assert len(payload)==PAYLOAD_BYTES
    header=HEADER.pack(b'SLTTHM1\0',240,160,PAYLOAD_BYTES,*map(colour555,palette),0,0)
    checksum=zlib.crc32(payload,zlib.crc32(header[:32]))
    return header[:32]+struct.pack('<I',checksum)+header[36:]+payload

def validate_theme(data):
    if len(data)!=HEADER.size+PAYLOAD_BYTES:raise ValueError('This theme file is incomplete or uses an unsupported format.')
    h=HEADER.unpack_from(data)
    if h[:4]!=(b'SLTTHM1\0',240,160,PAYLOAD_BYTES) or h[-1] or any(c&0x8000 for c in h[4:12]):
        raise ValueError('This is not a supported slot. advance theme.')
    if zlib.crc32(data[HEADER.size:],zlib.crc32(data[:32]))!=h[-2]:raise ValueError('The theme file is damaged. Save it again from the original image.')
    return h

def write_theme(card,data):
    validate_theme(data);card=Path(card).resolve()
    if not card.is_dir() or not any((card/n).exists() for n in ('Games','edgba','ezkernel.bin','ezkernelnew.bin','SLOTADV','SYSTEM')):
        raise ValueError('Select the top level of your slot. advance SD card, containing Games, SYSTEM or edgba.')
    destination=card/THEME_PATH;destination.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='theme-',suffix='.tmp',dir=destination.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        if Path(name).read_bytes()!=data:raise OSError('The card could not verify the theme. Check the connection and free space.')
        os.replace(name,destination)
    finally:
        if Path(name).exists():Path(name).unlink()
    return destination

def detect_model(card):
    card=Path(card)
    if (card/'edgba').is_dir():return 'EverDrive GBA Pro'
    if (card/'ezkernelnew.bin').exists():return 'EZ-FLASH Omega DE'
    if (card/'ezkernel.bin').exists():return 'EZ-FLASH Omega'
    return None

def save_to_card(card,data):
    # Theme Studio never installs or replaces firmware.
    return write_theme(card,data)


class Preview:
    def __init__(self):
        self.libs={};self.carts={}
        for platform in ('omega','pro'):
            lib=C.CDLL(str(RESOURCES/f'preview-{platform}.dll'))
            lib.slot_theme_preview.argtypes=[C.c_void_p,C.c_uint,C.c_void_p,C.c_uint,C.c_uint,C.c_uint,C.c_uint,C.c_void_p]
            lib.slot_theme_preview.restype=C.c_uint;self.libs[platform]=lib
        for style in (0,1):self.carts[style]=C.create_string_buffer((RESOURCES/f'carts-{style}.bin').read_bytes())
        self.output=(C.c_uint16*(240*160))()
    def render(self,data,style=True,platform='omega',chunky=True,titles=False,settings=False):
        theme=C.create_string_buffer(data)
        if not self.libs[platform].slot_theme_preview(theme,len(data),self.carts[int(style)],int(style),int(chunky),int(titles),int(settings),self.output):
            raise ValueError('The preview could not read this theme.')
        return decode_pixels(bytes(self.output),SIZE).convert('RGB')
