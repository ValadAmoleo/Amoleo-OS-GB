"""Parse/verify/repack Pro EFU containers; replace only the native menu entry.

No hardware commands or flashing operations are performed by this module.
"""
from dataclasses import dataclass
import hashlib,struct,zlib

MENU='edgba/syscore/menu.dat'
@dataclass
class Entry:
    header: bytes
    name: bytes
    data: bytes

def unpack_efu(blob):
    if len(blob)<64 or len(blob)%16:raise ValueError('Invalid EFU size/alignment')
    words=struct.unpack('<16I',blob[:64])
    if words[0]!=0xed240000 or words[2]!=64:raise ValueError('Not an EverDrive GBA Pro EFU')
    end=64+words[3]
    if end>len(blob) or len(blob)-end>=16 or any(x!=255 for x in blob[end:]):raise ValueError('Invalid EFU body/padding')
    if zlib.crc32(blob[64:end])!=words[6]:raise ValueError('EFU body CRC mismatch')
    if zlib.crc32(blob[:28])!=words[7]:raise ValueError('EFU header CRC mismatch')
    entries=[];offset=64;names=set()
    for _ in range(words[4]+words[5]):
        if offset+16>end:raise ValueError('Truncated EFU entry')
        header=blob[offset:offset+16];kind,length=header[:2];size,crc=struct.unpack_from('<II',header,8)
        if kind not in (0,1) or not length or offset+16+length+size>end:raise ValueError('Invalid EFU entry')
        name=blob[offset+16:offset+16+length];data=blob[offset+16+length:offset+16+length+size]
        if name in names or b'\0' in name or b'\\' in name or any(p in (b'',b'.',b'..') for p in name.split(b'/')):raise ValueError('Invalid/duplicate EFU name')
        if kind==1 and (size or crc):raise ValueError('Non-empty EFU directory')
        if zlib.crc32(data)!=crc:raise ValueError('EFU entry CRC mismatch')
        entries.append(Entry(header,name,data));names.add(name);offset+=16+length+size
    if offset!=end or sum(e.header[0]==1 for e in entries)!=words[4] or sum(e.header[0]==0 for e in entries)!=words[5]:raise ValueError('EFU entry count/length mismatch')
    return blob[:64],entries

def pack_efu(header,entries):
    body=bytearray()
    for entry in entries:
        h=bytearray(entry.header);struct.pack_into('<II',h,8,len(entry.data),zlib.crc32(entry.data))
        body.extend(h+entry.name+entry.data)
    h=bytearray(header)
    struct.pack_into('<III',h,12,len(body),sum(e.header[0]==1 for e in entries),sum(e.header[0]==0 for e in entries))
    struct.pack_into('<I',h,24,zlib.crc32(body));struct.pack_into('<I',h,28,zlib.crc32(h[:28]))
    result=h+body;result.extend(b'\xff'*(-len(result)%16));return bytes(result)

def patch_menu(stock,hook,profile):
    if len(stock)!=profile['menu_bytes'] or hashlib.sha256(stock).hexdigest()!=profile['menu_sha256']:raise ValueError('Unsupported native menu')
    for offset,key in [(profile['entry_offset'],'entry_original'),(profile['browser_offset'],'browser_original')]:
        if stock[offset:offset+4].hex()!=profile[key]:raise ValueError('Native patch-site mismatch')
    if 'hook_image_ram_address' in profile:
        native_iwram_end=struct.unpack_from('<I',stock,0x1d8)[0]
        if native_iwram_end>min(profile['hook_image_ram_address'],0x030038d0) or profile['hook_image_ram_address']+profile['hook_image_bytes']>0x03007000:
            raise ValueError('Hook overlaps native IWRAM data or stack reservation')
    end=(profile['hook_offset']+len(hook)+3)&~3
    if len(stock)>profile['hook_offset'] or end>0x40000:raise ValueError('Menu/hook overlap or native size limit')
    menu=bytearray(end);menu[:len(stock)]=stock;menu[profile['hook_offset']:profile['hook_offset']+len(hook)]=hook
    menu[0xc4:0xcc]=bytes.fromhex('2846014b1847c046')
    struct.pack_into('<I',menu,0xcc,profile['hook_address']|1)
    if 'black_entry_address' in profile:
        if stock[0xe0:0xe4]!=bytes.fromhex('0103a0e3') or stock[0xbe64:0xbe6c]!=bytes.fromhex('0c4b598a8023db04'):
            raise ValueError('Native display patch-site mismatch')
        native_copy_end=struct.unpack_from('<I',stock,0x1bc)[0]-0x02000000
        if profile['hook_offset']+0x200>native_copy_end:
            raise ValueError('Early black wrapper is outside the native CRT relocation')
        target=profile['black_entry_address']-0x08000000
        struct.pack_into('<I',menu,0xe0,0xea000000|((target-0xe8)//4))
        # Thumb literal veneer in the EWRAM-relocated native graphics routine.
        menu[0xbe64:0xbe68]=bytes.fromhex('004b1847')
        struct.pack_into('<I',menu,0xbe68,profile['display_gate_address']|1)
    if profile.get('native_reset_black'):
        if struct.unpack_from('<III',stock,0xe5b8)!=(0xe3a00301,0xe3a01080,0xe1c010b0) or struct.unpack_from('<I',stock,0xe84c)[0]!=0x04000058:
            raise ValueError('Native forced-blank patch-site mismatch')
        # The preceding native loop leaves r1=04000058 and r2=0. Turn off
        # layers through r1, then clear backdrop colour through r0. Stay in
        # native EWRAM: the cartridge may already be mapped to the game bank.
        struct.pack_into('<III',menu,0xe5b8,0xe14125b8,0xe3a00405,0xe1c020b0)
    if profile.get('native_capture_blank_state'):
        if stock[0xe0b2:0xe0ba]!=bytes.fromhex('c0460842fcd1a022'):
            raise ValueError('Native capture DMA/blank patch-site mismatch')
    distance=0xc4-(profile['browser_offset']+4)
    struct.pack_into('<HH',menu,profile['browser_offset'],0xf000|((distance>>12)&0x7ff),0xf800|((distance>>1)&0x7ff))
    if stock[0x2a2:0x2a6]!=bytes.fromhex('0af095fa'):raise ValueError('Native SST dispatch mismatch')
    distance=0xc4-(0x2a2+4)
    struct.pack_into('<HH',menu,0x2a2,0xf000|((distance>>12)&0x7ff),0xf800|((distance>>1)&0x7ff))
    return bytes(menu)

def build_firmware(original,hook,profile):
    if hashlib.sha256(original).hexdigest()!=profile['firmware_sha256']:raise ValueError('Unsupported original firmware package')
    header,entries=unpack_efu(original)
    if pack_efu(header,entries)!=original:raise ValueError('Original EFU roundtrip is not lossless')
    matches=[i for i,e in enumerate(entries) if e.name.decode('ascii')==MENU]
    if len(matches)!=1:raise ValueError('Native menu not found exactly once')
    index=matches[0];stock=entries[index]
    menu=patch_menu(stock.data,hook,profile)
    changed=entries.copy();changed[index]=Entry(stock.header,stock.name,menu)
    result=pack_efu(header,changed)
    if len(result)>0x80000:raise ValueError('Custom EFU exceeds the conservative 512 KiB budget')
    _,verified=unpack_efu(result)
    unchanged={}
    for before,after in zip(entries,verified):
        if before.name!=after.name:raise ValueError('EFU entry order/name changed')
        if before.name!=MENU.encode():
            if before!=after:raise ValueError('Non-menu firmware component changed')
            unchanged[before.name.decode()]=hashlib.sha256(before.data).hexdigest()
    report={'original_sha256':hashlib.sha256(original).hexdigest(),'custom_sha256':hashlib.sha256(result).hexdigest(),
            'original_bytes':len(original),'custom_bytes':len(result),'changed_entries':[MENU],
            'original_roundtrip_identical':True,'all_header_body_entry_crcs_valid':True,
            'unchanged_components':unchanged,'menu_bytes':len(menu),'normal_boot_menu_patched':True,
            'hardware_tested':False}
    return result,menu,report
