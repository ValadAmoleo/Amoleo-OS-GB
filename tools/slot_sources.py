"""Build-only source art and masks shared by firmware and Theme Studio resources.
Original PNGs are read here; the standalone editor needs only the encoded JSON.
"""
import struct
from PIL import Image,ImageDraw
from theme_model import SIZE,encode_pixels,screw_pixel,FLAT_PALETTES

def source_stock(assets):
    # Always start from the original artwork, never the previously tinted
    # compiled layers. This keeps regeneration stable instead of re-tinting.
    def words(image,transparent=True):
        return list(struct.unpack('<'+str(image.width*image.height)+'H',encode_pixels(image,transparent)))
    with Image.open(assets/'background_default.png') as source:
        stock={'background':words(source.convert('RGB').resize(SIZE,Image.Resampling.LANCZOS),False)}
    for tone in ('dark','light'):
        for layer in ('back','front'):
            with Image.open(assets/f'slot_{layer}_{tone}.png') as source:
                image=source.convert('RGBA').resize((240,19),Image.Resampling.LANCZOS)
            if tone=='dark':
                pixels=image.load()
                for y in range(19):
                    for x in range(240):
                        if layer=='back' and screw_pixel(x,y):continue
                        r,g,b,a=pixels[x,y];level=max(r,g,b)
                        if a and 8<=level<112:
                            lift=round(8*(1-level/112));pixels[x,y]=(r+lift,g+lift,b+lift,a)
            stock[f'real_{layer}_{tone}']=words(image)
        palette=FLAT_PALETTES[tone]
        back=Image.new('RGBA',(240,19));draw=ImageDraw.Draw(back)
        draw.rectangle((75,0,165,14),fill=palette['recess'])
        draw.rectangle((78,0,162,0),fill=palette['edge'])
        draw.rectangle((78,2,162,5),fill=palette['opening'])
        front=Image.new('RGBA',(240,19));draw=ImageDraw.Draw(front)
        for rectangle in ((0,0,74,18),(166,0,239,18),(0,15,239,18),(75,5,82,15),(158,5,165,15)):
            draw.rectangle(rectangle,fill=palette['housing'])
        for x in range(83,158):
            y=round(5+9*(1-(abs(x-120)/38)**4))
            draw.line((x,y,x,15),fill=palette['housing']);draw.point((x,y),fill=palette['edge'])
        stock[f'flat_back_{tone}']=words(back);stock[f'flat_front_{tone}']=words(front)
    return stock
