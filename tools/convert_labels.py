"""Convert Slot Cart Studio labels/shells to slot. advance's RGB555 BMPs.

No network calls. Accepts a Slot card, Labels directory, or Cart Studio ZIP.
Copyright 2026. GPL-3.0-or-later; artwork and rendering model from Slot.
"""
from __future__ import annotations
import argparse
import sys
import textwrap
from functools import lru_cache
from dataclasses import dataclass, replace
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import struct
import unicodedata
import zipfile
from PIL import Image, ImageDraw, ImageFont, ImageOps
from simple_cartridge import shell_face
from special_cartridge import special_face
import gbc_art
import x7_icons
import x7_sgb
import x7_snes

ROOT = Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parents[1]))
ASSETS = ROOT / 'assets' / 'slot'
PLATFORMS = ('GBA', 'GB', 'GBC')
TRANSPARENT = 0x7c1f  # Standard BMP magenta, identical after RGB555 channel swap.
SPECS = {
    'GBA': ((360, 212), (48, 50, 264, 136), (120, 71)),
    'GB': ((312, 337), (44, 95, 223, 199), (104, 112)),
    'GBC': ((312, 337), (45, 110, 223, 199), (104, 112)),
    # Carts that are another shape. The GBA menus know them by their height, and where
    # their labels are from slot_labels in common/slot_render.h: keep the two in step.
    'DOZER': ((360, 288), (39, 126, 282, 129), (120, 96)),
    'TWISTED': ((360, 288), (39, 126, 282, 129), (120, 96)),
    'TALL': ((360, 288), (39, 126, 282, 129), (120, 96)),
    'RUMBLE': ((312, 330), (18, 15, 276, 111), (104, 110)),
}
SPECIAL = {'dozer': ('GBA',), 'twisted': ('GBA',), 'tall': ('GBA',), 'rumble': ('GB', 'GBC')}
GBA_SHAPES = {'V49': 'dozer', 'RZW': 'twisted', 'KYG': 'tall', 'U3I': 'tall', 'U32': 'tall', 'U33': 'tall', 'KHPJ': 'tall'}
RUMBLE_CARTS = (0x1c, 0x1d, 0x1e)              # header byte 0x147
DEFAULTS = {'GBA': ('35353a', 'solid'), 'GB': ('9a978f', 'solid'), 'GBC': ('7c7a8a', 'clear')}
# Slot shell.rs: longer code overrides are tested before region-independent prefixes.
GBA_CODES = {'AXV': ('c2332e', 'clear'), 'AXP': ('2f5cc0', 'clear'), 'BPE': ('399c3c', 'clear'),
             'BPR': ('d85224', 'solid'), 'BPG': ('63b044', 'solid'), 'U3I': ('d9dbd8', 'clear'),
             'U32': ('d9dbd8', 'clear'), 'U33': ('d9dbd8', 'clear'), 'V49': ('5f4c3d', 'solid'), 'V49J': ('976150', 'solid'),
             'KYGE': ('2f8f4e', 'solid'), 'KYGP': ('2f8f4e', 'solid'), 'KYGJ': ('2f8f4e', 'solid'),
             'A9D': ('cd1b30', 'clear'),
             'RZW': ('5f6264', 'clear'), 'RZWJ': ('eceee8', 'solid')}
GB_CODES = {'AAU': ('b38b3a', 'solid'), 'AAUJ': ('333031', 'solid'), 'AAX': ('a9aaa7', 'solid'),
            'AAXJ': ('333031', 'solid'), 'BYT': ('86b9bf', 'glitter'), 'BXT': ('86b9bf', 'glitter'),
            'KTN': ('ec94b4', 'clear'), 'KKK': ('ec94b4', 'clear'), 'KCE': ('1f9fb6', 'clear'),
            'VCA': ('f0a95e', 'clear'), 'VPHJ': ('e2b413', 'solid'), 'BMG': ('333031', 'solid'),
            'V33J': ('eeb801', 'clear')}
# Carts whose headers have no game code, by the start of the title.
GB_TITLES = (('POKEMON RED', 'c0282c'), ('POKEMON BLU', '2b3a88'), ('POKEMON YEL', 'e9a826'),
             ('DONKEYKONGLAND', 'eeb801'), ('KILLERINSTINCT', '333031'))
# Japanese Famicom Mini: F..J. The ten that were disk games are yellow, the others brown-red.
FAMICOM_DISK = ('FM2J', 'FNMJ', 'FMRJ', 'FPTJ', 'FLBJ', 'FFMJ', 'FTKJ', 'FTUJ', 'FADJ', 'FSDJ')
COVERS = {'VPHJ': '2b292a', 'V33J': '2b292a'}  # battery covers that are not the shell's colour

@dataclass(frozen=True)
class Shell:
    outline: str
    colour: str
    finish: str
    cover: str = ''                             # the battery cover, if it is another colour


def key(s: str) -> str:
    return unicodedata.normalize('NFC', s)

def hidden(name: str) -> bool:
    """macOS metadata is not artwork: .DS_Store, ._resource forks and __MACOSX."""
    return any((p.startswith('.') and p not in ('.', '..')) or p.casefold() == '__macosx' for p in PurePosixPath(name).parts)

def parse_ini(data: bytes) -> dict[str, str]:
    text = data.decode('utf-8-sig')
    result = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(('#', ';', '[')) or '=' not in line:
            continue
        name, value = line.split('=', 1)
        result[key(name.strip())] = value.strip()
    return result


def parse_shell(value: str) -> Shell | None:
    words = value.split()
    if (len(words) == 3 and words[0] in ('auto', 'notched', 'rounded', *SPECIAL)
            and re.fullmatch('[0-9a-fA-F]{6}', words[1]) and words[2] in ('solid', 'clear', 'glitter')):
        return Shell(words[0], words[1].lower(), words[2])
    return None


def layered_shells(system: bytes, labels: bytes) -> dict[str, Shell]:
    out = {k: s for k, v in parse_ini(system).items() if (s := parse_shell(v))}
    for k, v in parse_ini(labels).items():
        if v == 'auto':
            out.pop(k, None)
        elif (s := parse_shell(v)):
            out[k] = s
    return out


class Input:
    """Read a directory or ZIP without ever extracting archive paths."""
    def __init__(self, path: Path):
        self.path = path.resolve()
        self.archive = zipfile.ZipFile(path) if path.is_file() else None
        self.files: dict[str, object] = {}
        entries = self.archive.infolist() if self.archive else sorted(path.rglob('*'))
        for entry in entries:
            if self.archive:
                if entry.is_dir():
                    continue
                name = entry.filename.replace('\\', '/')
                if entry.file_size > 64 * 1024 * 1024:
                    raise ValueError(f'Archive entry exceeds 64 MiB: {name}')
            else:
                if not entry.is_file() or entry.is_symlink():
                    continue
                name = entry.relative_to(path).as_posix()
            if hidden(name):
                continue
            if any(p == '..' for p in PurePosixPath(name).parts) or name.startswith('/') or ':' in name:
                raise ValueError(f'Unsafe input path: {name}')
            n = key(name).casefold()
            if n in self.files:
                raise ValueError(f'Duplicate name after FAT/Unicode normalisation: {name}')
            self.files[n] = entry

    def read(self, name: str) -> bytes:
        entry = self.files[key(name).casefold()]
        return self.archive.read(entry) if self.archive else entry.read_bytes()

    def optional(self, *names: str) -> bytes:
        for name in names:
            if key(name).casefold() in self.files:
                return self.read(name)
        return b''

    def close(self):
        if self.archive:
            self.archive.close()

    def labels(self) -> dict[tuple[str, str], str]:
        out = {}
        for name in self.files:
            parts = PurePosixPath(name).parts
            if 'system' in parts[:-2]:
                continue  # Never re-import this application's generated BMPs.
            if len(parts) < 2 or Path(name).suffix.lower() not in ('.png', '.jpg', '.jpeg', '.bmp', '.webp'):
                continue
            platform = parts[-2].upper()
            if platform not in PLATFORMS:
                continue
            # Avoid treating arbitrary game/save files as art on a full card.
            if len(parts) > 2 and parts[-3] not in ('labels',):
                continue
            entry = self.files[name]
            raw = entry.filename.replace('\\', '/') if self.archive else entry.relative_to(self.path).as_posix()
            stem = key(PurePosixPath(raw).stem)
            k = (platform, stem.casefold())
            if k in out:
                raise ValueError(f'Multiple labels for {platform}/{stem}')
            out[k] = raw
        return out


def lookup(code: str, table: dict) -> tuple | None:
    if code in table:
        return table[code]
    return table.get(code[:3])


def automatic_shell(platform: str, rom: Path | None) -> Shell:
    colour, finish = DEFAULTS[platform]
    outline, cover = 'auto', ''
    if rom:
        with rom.open('rb') as stream:
            header = stream.read(0x150)
        if platform == 'GBA' and len(header) >= 0xb0:
            code = header[0xac:0xb0].decode('ascii', 'replace')
            if code.startswith('V49') and '[pocket rumble]' in rom.name.casefold():
                code = ''                       # hacks that say they are Drill Dozer to make the cartridge rumble
            choice = lookup(code, GBA_CODES)
            if choice:
                colour, finish = choice
            elif code.startswith('M'):
                colour, finish = 'c6c6c9', 'solid'
            elif re.fullmatch('F[A-Z0-9]{2}J', code):
                colour, finish = 'd2ac00' if code in FAMICOM_DISK else '5e2f28', 'solid'
            outline = lookup(code, GBA_SHAPES) or 'auto'
        elif platform in ('GB', 'GBC') and len(header) >= 0x14b:
            flag = header[0x143]
            outline = 'rounded' if flag == 0xc0 else 'notched'
            colour, finish = ('7c7a8a', 'clear') if flag == 0xc0 else (('333031', 'solid') if flag == 0x80 else ('9a978f', 'solid'))
            code = header[0x13f:0x143].decode('ascii', 'replace')
            if not re.fullmatch('[A-Z0-9]{4}',code): code='' 
            choice = lookup(code, GB_CODES)
            if choice:
                colour, finish = choice
            elif header[0x14a] != 0:
                title = header[0x134:0x143].split(b'\0', 1)[0].decode('ascii', 'replace')
                for prefix, ink in GB_TITLES:
                    if title.startswith(prefix):
                        colour, finish = ink, 'solid'
            if header[0x147] in RUMBLE_CARTS:
                outline, cover = 'rumble', COVERS.get(code, '')
    return Shell(outline, colour, finish, cover)


def shape_for(platform: str, shell: Shell) -> str:
    if platform in SPECIAL.get(shell.outline, ()):
        return shell.outline.upper()
    if platform == 'GBA':
        return platform
    return {'notched': 'GB', 'rounded': 'GBC'}.get(shell.outline, platform)


def overlay(base: int, colour: int) -> int:
    if base >= 128:
        return min(255, colour + ((255 - colour) * (base - 128) + 63) // 127)
    return max(0, colour - (colour * (128 - base) + 64) // 128)


@lru_cache(maxsize=128)
def tinted(name: str, colour: str, panel=None, clear=False, glitter=False) -> Image.Image:
    im = Image.open(ASSETS / name).convert('RGBA')
    rgb = bytes.fromhex(colour)
    src = list(im.getdata())
    out = []
    for i, (r, g, b, a) in enumerate(src):
        x, y = i % im.width, i // im.width
        on_label = panel and panel[0] <= x < panel[0]+panel[2] and panel[1] <= y < panel[1]+panel[3]
        if not on_label:
            r, g, b = (overlay(c, ink) for c, ink in zip((r, g, b), rgb))
        if on_label:
            a = 255
        elif clear:
            a = (a * 204 + 127) // 255
        if glitter and a:
            h = ((x * 0x9e3779b9) ^ (y * 0x85ebca6b)) & 0xffffffff
            h ^= h >> 15
            h = h * 0x2c1b3c6d & 0xffffffff
            h ^= h >> 12
            if h % 100 == 0:
                r, g, b = ((c * 155 + 255 * 100) // 255 for c in (r, g, b))
                a = 255
        out.append((r, g, b, a))
    im.putdata(out)
    return im


def generated_label(title: str, size: tuple[int, int]) -> Image.Image:
    # Final-resolution pixels: this image must never pass through a downscale.
    w,h=size
    im=Image.new('RGBA',(w,h),'#e9e4d8');px=im.load()
    data=(ASSETS/'ds-font.bin').read_bytes()
    clean=re.sub(r'\s*\([^)]*\)|\s*\[[^]]*\]', '', title).strip() or title
    lines=textwrap.wrap(clean,width=max(1,(w-8)//6),break_long_words=True)[:max(1,(h-4)//12)]
    y=(h-len(lines)*12)//2
    for line in lines:
        x=(w-len(line)*6)//2
        for char in line:
            code=ord(char) if 32<=ord(char)<127 else ord('?')
            for row in range(12):
                bits=data[code*12+row]
                for col in range(8):
                    xx,yy=x+col,y+row
                    if bits & (128>>col) and 0<=xx<w and 0<=yy<h:px[xx,yy]=(40,40,47,255)
            x+=6
        y+=12
    return im


def needs_own_label(shape, label):
    """Whether a scan is from another cart: too square for a special cart's wide label."""
    if shape.lower() not in SPECIAL:
        return False
    panel = SPECS[shape][1]
    return label.width / label.height * 1.25 < panel[2] / panel[3]


def whole_on_plain(label, size):
    """All of a label that is the wrong shape, on a plain ground of its edges' colour."""
    fitted = ImageOps.contain(label, size, Image.Resampling.LANCZOS)
    left, right = (fitted.crop((x, 0, x + 1, fitted.height)).convert('RGB') for x in (0, fitted.width - 1))
    sides = [c for strip in (left, right) for c in strip.getdata()]
    ground = Image.new('RGBA', size, tuple(sorted(channel)[len(sides) // 2] for channel in zip(*sides)) + (255,))
    ground.alpha_composite(fitted, ((size[0] - fitted.width) // 2, (size[1] - fitted.height) // 2))
    return ground


OWN_LABEL = 'needs a scan of its own cartridge\'s label, which is wide and thin: the label it has was shrunk to fit.'


def label_mask(size):
    # One missing pixel at each corner, with the rest of every edge intact.
    mask=Image.new('L',size,255);w,h=size
    for x,y in ((0,0),(w-1,0),(0,h-1),(w-1,h-1)):mask.putpixel((x,y),0)
    return mask


def compose(platform: str, title: str, label: Image.Image | None, shell: Shell, fit='cover', *, skeuomorphic=True, width=None) -> tuple[Image.Image, Image.Image]:
    shape = shape_for(platform, shell)
    native, panel, small = SPECS[shape]
    part = 1 / 3                                # of the drawing's size; `width`: another, for a bigger screen
    if width:
        part = width / native[0]
        small = width, round(native[1] * part)
    clear = shell.finish != 'solid'
    # Colour the plastic beneath the entire label too. Slot's rectangular grey
    # well was exposed when our sticker mask rounded its corners.
    special = shape.lower() in SPECIAL
    if special:
        face = special_face(ASSETS / 'special', shape, shell.colour, shell.finish, shell.cover, skeuomorphic).copy()
    elif skeuomorphic:
        face = tinted(f'{shape.lower()}_{"clear" if clear and shape != "GB" else "neutral"}.png',
                      shell.colour, None, clear, shell.finish == 'glitter').copy()
    else:
        face=shell_face(ASSETS,shape,shell.colour,shell.finish,panel).copy()
    if clear and skeuomorphic and not special:
        # Slot's three composited layers, flattened before GBA quantisation.
        back = tinted(f'{shape.lower()}_interior.png', shell.colour).copy()
        board = Image.open(ASSETS / ('board.png' if shape == 'GBA' else 'gb_board.png')).convert('RGBA')
        back.alpha_composite(board)
        back.alpha_composite(face)
        face = back
    face = face.resize(small, Image.Resampling.LANCZOS)
    final_size=(round(panel[2]*part),round(panel[3]*part))
    if label is None or str(label.info.get('slot-label','')).startswith('text '):
        label = generated_label(title, final_size)
    else:
        label = ImageOps.exif_transpose(label).convert('RGBA')
        # Discard about one final GBA pixel of scan edge before fitting.
        border_x=max(1,round(label.width/(panel[2]*part)))
        border_y=max(1,round(label.height/(panel[3]*part)))
        if label.width>2*border_x and label.height>2*border_y:
            label=label.crop((border_x,border_y,label.width-border_x,label.height-border_y))
        if needs_own_label(shape, label):
            label = whole_on_plain(label, final_size)
        elif fit == 'contain':
            contained = ImageOps.contain(label, final_size, Image.Resampling.LANCZOS)
            label = Image.new('RGBA', final_size, '#e9e4d8')
            label.alpha_composite(contained, ((final_size[0]-contained.width)//2, (final_size[1]-contained.height)//2))
        else:
            label = ImageOps.fit(label, final_size, method=Image.Resampling.LANCZOS, centering=(.5, .5))
    # Transparent logos get a paper backing, not transparent holes in the cartridge.
    paper = Image.new('RGBA', final_size, '#e9e4d8')
    paper.alpha_composite(label)
    paper.putalpha(label_mask(final_size))
    face.alpha_composite(paper, (round(panel[0]*part),round(panel[1]*part)))
    return face, paper


def round_existing_cart(image,platform,outline='auto'):
    shape=shape_for(platform,Shell(outline,'808080','solid'))
    _,(lx,ly,lw,lh),size=SPECS[shape]
    if image.size!=size:raise ValueError('Existing cartridge BMP has incompatible dimensions; restore its original PNG label.')
    image=image.convert('RGBA');x,y=round(lx/3),round(ly/3);w,h=round(lw/3),round(lh/3)
    # Decode the BMP colour key without altering any opaque source pixels.
    pixels=list(image.getdata());image.putdata([(r,g,b,0 if (r,g,b)==(255,0,255) else a) for r,g,b,a in pixels])
    paper=image.crop((x,y,x+w,y+h));paper.putalpha(label_mask((w,h)))
    fill=image.getpixel((max(0,x-1),min(image.height-1,y+4)))
    image.paste(fill,(x,y,x+w,y+h));image.alpha_composite(paper,(x,y))
    return image,paper


def bmp555(im: Image.Image, dither=False) -> bytes:
    im = im.convert('RGBA')
    w, h = im.size
    stride = (w * 2 + 3) & ~3
    data = bytearray(stride*h)
    bayer = ((0,8,2,10),(12,4,14,6),(3,11,1,9),(15,7,13,5))
    pixels = im.load()
    for y in range(h):
        for x in range(w):
            r,g,b,a = pixels[x,y]
            if a < 128:
                v = TRANSPARENT
            else:
                bias = (bayer[y%4][x%4]-7.5)/2 if dither else 0
                r,g,b = (max(0,min(31,int((c+bias)*31/255+.5))) for c in (r,g,b))
                v = b | g<<5 | r<<10
                if v == TRANSPARENT:
                    v ^= 1
            struct.pack_into('<H',data,(h-1-y)*stride+x*2,v)
    header = struct.pack('<2sIHHI', b'BM', 54+len(data),0,0,54)
    dib = struct.pack('<IiiHHIIiiII',40,w,h,1,16,0,len(data),2835,2835,0,0)
    return header+dib+data


def atomic(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name+'.tmp')
    tmp.write_bytes(data)
    os.replace(tmp, path)


def validate_name(stem: str, suffix='.gba'):
    if not stem or stem in ('.','..') or any(c in stem for c in '/\\<>:"|?*') or stem.endswith((' ','.')):
        raise ValueError(f'Filename cannot be used on FAT: {stem!r}')
    try:
        encoded = (stem+suffix).encode('cp936')
    except UnicodeEncodeError as e:
        raise ValueError(f'Filename is outside the kernel CP936 character set: {stem!r}') from e
    if len(encoded) >= 100:
        raise ValueError(f'Filename exceeds DS Style\'s 99-byte record: {stem+suffix}')


def find_roms(root: Path | None) -> dict[tuple[str,str], Path]:
    result = {}
    if root is None:
        return result
    root = root.resolve()
    for platform in PLATFORMS:
        dirs = [root/'Games'/platform, root/platform, root/'ROMS'/platform]
        directory = next((d for d in dirs if d.is_dir()), None)
        if directory is None:
            continue
        for p in sorted(directory.iterdir()):
            if not p.is_file() or p.name.startswith('.') or p.suffix.lower() not in ({'.gba','.agb'} if platform=='GBA' else {'.'+platform.lower()}):
                continue
            k = (platform, key(p.stem).casefold())
            if k in result:
                raise ValueError(f'Two ROMs share the same artwork stem: {p}')
            validate_name(p.stem, p.suffix)
            result[k] = p
    return result


def convert(source: Path, output: Path, rom_root: Path | None=None, fit='cover', dither=False, previews=False, *, allow_card_output=False, progress=None):
    source, output = source.resolve(), output.resolve()
    # Output can be the SD root but must not replace a source artwork directory.
    if (output == source and not allow_card_output) or source in output.parents:
        raise ValueError('Choose a separate output folder, then copy SYSTEM to the SD card.')
    incoming = Input(source)
    try:
        labels = incoming.labels()
        shells = layered_shells(incoming.optional('Config/cart_shell.txt','Config/cart_shell.ini','System/cart_shell.txt','System/cart_shell.ini'),
                                incoming.optional('Labels/cart_shell.txt','cart_shell.txt','Labels/cart_shell.ini','cart_shell.ini'))
        roms = find_roms(rom_root)
        if rom_root is None and source.is_dir():
            roms = find_roms(source)
        items = sorted(labels.keys() | roms.keys())
        if not items:
            raise ValueError('No labels or ROMs found. Expected Labels/GBA/*.png, GB and GBC, or GBA/*.png in a Labels folder.')
        try: old_manifest=json.loads(incoming.optional('SYSTEM/SLOT/conversion.json') or b'{}')
        except (ValueError,UnicodeError):old_manifest={}
        old_items={(item.get('platform'),key(item.get('stem','')).casefold()):item for item in old_manifest.get('items',[]) if isinstance(item,dict)}
        manifest = {'format':3,'cart_scale':'1/3','bmp':'16-bit BI_RGB RGB555; magenta colour key',
                    'source':source.name,'items':[],'warnings':[]}
        shared_saves = sorted({stem for platform,stem in roms if platform=='GB'} & {stem for platform,stem in roms if platform=='GBC'})
        for stem in shared_saves:
            manifest['warnings'].append(f'GB and GBC share the save stem {stem!r}. DS Style stores both in SYSTEM/SAVER as .esv; use distinct ROM names to keep saves separate.')
        counts = {p:0 for p in PLATFORMS}
        for item_number,(platform, normalized) in enumerate(items,1):
            label_path = labels.get((platform,normalized))
            rom = roms.get((platform,normalized))
            stem = key(rom.stem if rom else PurePosixPath(label_path).stem)
            validate_name(stem, rom.suffix if rom else ('.gba' if platform=='GBA' else '.'+platform.lower()))
            shell = shells.get(stem, automatic_shell(platform,rom))
            if shell.outline == 'auto':
                shell = replace(shell, outline=automatic_shell(platform,rom).outline)
            label = None
            text_label=False
            if label_path:
                with Image.open(io.BytesIO(incoming.read(label_path))) as src:
                    src.load()
                    label = src.copy()
                    text_label=str(src.info.get('slot-label','')).startswith('text ')
            if label and not text_label and needs_own_label(shape_for(platform,shell),label):
                manifest['warnings'].append(f'{stem}: {OWN_LABEL}')
            old=old_items.get((platform,normalized),{})
            existing_name=f'SYSTEM/SLOT/CARTS/{platform}/{stem}.bmp'
            existing=incoming.optional(existing_name) if label is None and not (old and not old.get('scraped_label') and not old.get('recovered_existing_cart')) else b''
            recovered=False
            if existing:
                outline=old.get('shell',{}).get('outline','auto')
                with Image.open(io.BytesIO(existing)) as im:
                    _,small_label=round_existing_cart(im,platform,outline)
                if old.get('shell'):shell=Shell(**old['shell'])
                # Rebuild the plastic, then reuse the surviving label pixels.
                face,_=compose(platform,stem,None,shell)
                shape=shape_for(platform,shell);panel=SPECS[shape][1]
                room=round(panel[2]/3),round(panel[3]/3)
                if small_label.size!=room:small_label=whole_on_plain(small_label,room)
                face.alpha_composite(small_label,(round(panel[0]/3),round(panel[1]/3)))
                recovered=True
            else:
                face, small_label = compose(platform,stem,label,shell,fit)
            flat,_=compose(platform,stem,None if recovered else label,shell,fit,skeuomorphic=False)
            if recovered:flat.alpha_composite(small_label,(round(panel[0]/3),round(panel[1]/3)))
            cart_file = Path('SYSTEM/SLOT/CARTS')/platform/(stem+'.bmp')
            flat_file = Path('SYSTEM/SLOT/CARTS_FLAT')/platform/(stem+'.bmp')
            label_file = Path('SYSTEM/SLOT/LABELS')/platform/(stem+'.bmp')
            atomic(output/cart_file,bmp555(face,dither))
            atomic(output/flat_file,bmp555(flat,dither))
            atomic(output/label_file,bmp555(small_label,dither))
            if previews:
                preview = output/'PREVIEWS'/platform/(stem+'.png')
                preview.parent.mkdir(parents=True,exist_ok=True)
                face.save(preview)
                flat.save(preview.with_name(stem+'-flat.png'))
            counts[platform] += 1
            manifest['items'].append({'platform':platform,'stem':stem,'cart':cart_file.as_posix(),
                'label':label_file.as_posix(),'cart_size':face.size,'label_size':small_label.size,
                'flat_cart':flat_file.as_posix(),'shell':shell.__dict__,'scraped_label':bool(label_path),
                'native_text':not label_path or text_label,'recovered_existing_cart':recovered,'header_read':bool(rom)})
            if progress: progress(item_number,len(items),stem)
        for p,n in counts.items():
            if n>512: manifest['warnings'].append(f'{p}: {n} images converted; the kernel displays at most 512 ROMs per shelf.')
        atomic(output/'SYSTEM/SLOT/conversion.json',json.dumps(manifest,ensure_ascii=False,indent=2).encode('utf-8'))
        return manifest
    finally:
        incoming.close()


def convert_x7(source: Path, output: Path, rom_root: Path, fit='cover', previews=False, warnings=None):
    """The same cartridges as GB Color tiles, for the EverDrive GB X7 menu patch.

    One SYSTEM/SLOT/CARTS/X7/<digit>/<name hash>.ART per GB or GBC ROM found anywhere under rom_root,
    one for the folder of a ROM that shares its name, and one for each version folder. And beside each
    its picture in Super Game Boy colours, SYSTEM/SLOT/CARTS/SGB/<digit>/<name hash>.ART, and as the SNES
    itself draws it, bigger: CARTS/SNES/<digit>/<name hash>.ART, with 00000000.ART for games that have none."""
    carts = output / 'SYSTEM' / 'SLOT' / 'CARTS'

    def save(name, data, large):
        atomic(carts / 'X7' / name[0] / name, data)
        atomic(carts / 'SGB' / name[0] / name, x7_sgb.encode(data)[0])
        atomic(carts / 'SNES' / name[0] / name, large)
    def for_snes(platform, stem, label, shell, tags=()):
        out = b''                               # as on the shelf, and smaller, among a game's versions
        for width in (x7_snes.WIDTH, x7_snes.SMALL):
            face = compose(platform, stem, label, shell, fit, width=width)[0]
            native, panel, _ = SPECS[shape_for(platform, shell)]
            panel = [round(at * width / native[0]) for at in panel]
            star = (x7_snes.WIDTH - width) // 2 + panel[0] + panel[2] - 12, x7_snes.HEIGHT - face.height + panel[1] + 1
            out += x7_snes.encode(x7_snes.badged(face, panel, *tags), star)[0]
        return out
    atomic(carts / 'SNES/0/00000000.ART', for_snes('GB', '', None, Shell('notched', '9a978f', 'solid')))
    incoming = Input(source.resolve())
    try:
        labels = incoming.labels()
        shells = layered_shells(incoming.optional('Config/cart_shell.txt', 'System/cart_shell.txt'),
                                incoming.optional('Labels/cart_shell.txt', 'cart_shell.txt'))
        written, unlabelled, seen, owned = [], [], {}, set()
        for rom in sorted(rom_root.resolve().rglob('*')):
            platform = rom.suffix[1:].upper()
            if platform not in ('GB', 'GBC') or not rom.is_file() or rom.name.startswith('.'):
                continue
            art_name = gbc_art.file_name(rom.name)
            if seen.setdefault(art_name, rom.name) != rom.name:
                raise ValueError(f'Art name clash: {seen[art_name]!r} and {rom.name!r}')
            stem = key(rom.stem)
            label_path = labels.get((platform, stem.casefold()))
            label = None
            if label_path:
                with Image.open(io.BytesIO(incoming.read(label_path))) as src:
                    src.load()
                    label = src.copy()
            else:
                unlabelled.append(rom.name)
            shell = shells.get(stem, automatic_shell(platform, rom))
            if shell.outline == 'auto':
                shell = replace(shell, outline=automatic_shell(platform, rom).outline)
            if warnings is not None and label and needs_own_label(shape_for(platform, shell), label):
                warnings.append(f'{stem}: {OWN_LABEL}')
            flat, _ = compose(platform, stem, label, shell, fit, skeuomorphic=False)
            data, picture = gbc_art.encode(flat)
            own = x7_icons.own_game(rom)
            tags = x7_icons.tags_of(rom.parent, rom.stem, rom.parent.name) if own else x7_icons.tags_of(rom.parent, rom.stem)
            large = for_snes(platform, stem, label, shell, tags)
            # Versions often share the game's file name: the game's own picture is the one to keep.
            if own or art_name not in owned:
                save(art_name, x7_icons.add(data, *tags), large)
            if own:
                owned.add(art_name)
            # A folder named after its game (<Game>/<Game>.gb) shows the same cartridge.
            if own:
                save(gbc_art.file_name(rom.parent.name), x7_icons.add(data, *tags), large)
            # A version's folder (<Game>/<Version>/<rom>) is looked up as "<Game>/<Version>".
            if not own:
                version = gbc_art.file_name(f'{rom.parent.parent.name}/{rom.parent.name}')
                before, tags = tags, x7_icons.tags_of(rom.parent.parent, rom.parent.parent.name, rom.parent.name)
                if tags != before:
                    large = for_snes(platform, stem, label, shell, tags)
                save(version, x7_icons.add(data, *tags), large)
            if previews:
                (output / 'PREVIEWS').mkdir(parents=True, exist_ok=True)
                picture.save(output / 'PREVIEWS' / (rom.stem + '.png'))
            written.append(rom.name)
        return written, unlabelled
    finally:
        incoming.close()


def gui():
    from converter_app import run_gui
    run_gui()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,help='Slot card root, Labels folder, or Cart Studio ZIP')
    parser.add_argument('--output',type=Path,help='Separate staging folder for SYSTEM/SLOT')
    parser.add_argument('--roms',type=Path,help='Card root or parent of GBA, GB and GBC folders; reads headers for automatic shell choices')
    parser.add_argument('--fit',choices=['cover','contain'],default='cover')
    parser.add_argument('--dither',action='store_true')
    parser.add_argument('--previews',action='store_true')
    parser.add_argument('--gui',action='store_true')
    parser.add_argument('--target',choices=['slot','x7'],default='slot',
                        help='slot: GBA menu BMPs; x7: GB Color art for the EverDrive GB X7 menu (needs --roms)')
    args=parser.parse_args()
    if args.gui:
        gui(); return
    if not args.input or not args.output:
        parser.error('--input and --output are required (or use --gui)')
    if args.target=='x7':
        if not args.roms:
            parser.error('--target x7 needs --roms')
        try:
            warnings=[]
            written,unlabelled=convert_x7(args.input,args.output,args.roms,args.fit,args.previews,warnings)
        except (ValueError,OSError,zipfile.BadZipFile) as e:
            parser.exit(1,f'Error: {e}\n')
        print(f'{len(written)} cartridges into {args.output / "SYSTEM/SLOT/CARTS/X7"}, {len(unlabelled)} without a label scan')
        for warning in sorted(set(warnings)): print('Warning:',warning)
        return
    try:
        manifest=convert(args.input,args.output,args.roms,args.fit,args.dither,args.previews)
    except (ValueError,OSError,zipfile.BadZipFile) as e:
        parser.exit(1,f'Error: {e}\n')
    print(f'Converted {len(manifest["items"])} cartridges into {args.output / "SYSTEM/SLOT"}')
    for warning in manifest['warnings']: print('Warning:',warning)

if __name__=='__main__': main()
