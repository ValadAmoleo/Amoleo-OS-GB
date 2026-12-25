"""Integration tests for the real Slot/Cart Studio export layout and BMP contract."""
from pathlib import Path
import hashlib,io,json,os,struct,sys,tempfile,unittest,zipfile
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import convert_labels as c

class ConverterTests(unittest.TestCase):
    def setUp(self):
        temp=Path(os.environ.get('SLOT_TEST_TMP',ROOT/'work'));temp.mkdir(parents=True,exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=temp);self.base=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def png(self,colour='red',size=(128,66)):
        b=io.BytesIO();Image.new('RGBA',size,colour).save(b,format='PNG');return b.getvalue()
    def export(self,entries):
        p=self.base/'export.zip'
        with zipfile.ZipFile(p,'w',zipfile.ZIP_STORED) as z:
            for name,data in entries.items():z.writestr(name,data)
        return p
    def rom(self,platform,name,code='',flag=0,title=b''):
        p=self.base/'card/Games'/platform/name;p.parent.mkdir(parents=True,exist_ok=True)
        data=bytearray(0x150)
        if platform=='GBA':data[0xac:0xb0]=code.ljust(4).encode()
        else:
            data[0x134:0x134+len(title)]=title;data[0x13f:0x143]=code.ljust(4).encode();data[0x143]=flag;data[0x14a]=1
        p.write_bytes(data);return p
    def test_export_layout_matches_cart_studio(self):
        # web/studio.js writes these exact paths in a store-only UTF-8 ZIP.
        z=self.export({'Labels/GBA/Orbit.png':self.png(),'Labels/GB/Moon.png':self.png(),
                       'Labels/GBC/Prism.png':self.png(),'Labels/cart_shell.txt':'Orbit = auto 8844cc clear\nMoon = notched aabbcc solid\nPrism = rounded 123456 glitter\n'})
        before=hashlib.sha256(z.read_bytes()).digest()
        report=c.convert(z,self.base/'out',previews=True)
        self.assertEqual(len(report['items']),3)
        by_platform={x['platform']:x for x in report['items']}
        self.assertEqual(by_platform['GBA']['cart_size'],(120,71))
        self.assertEqual(by_platform['GBA']['label_size'],(88,45))
        self.assertEqual(by_platform['GB']['cart_size'],(104,112))
        self.assertEqual(by_platform['GB']['label_size'],(74,66))
        self.assertEqual(by_platform['GBC']['label_size'],(74,66))
        self.assertEqual(by_platform['GBA']['shell']['colour'],'8844cc')
        self.assertEqual(by_platform['GBC']['shell']['finish'],'glitter')
        self.assertEqual(hashlib.sha256(z.read_bytes()).digest(),before)
        self.assertTrue((self.base/'out/SYSTEM/SLOT/conversion.json').is_file())
    def test_folder_labels_and_case_insensitive_extensions(self):
        d=self.base/'Labels/GBA';d.mkdir(parents=True)
        (d/'Orbit.PNG').write_bytes(self.png())
        self.assertEqual(c.convert(d.parent,self.base/'out')['items'][0]['stem'],'Orbit')
    def test_system_colour_overridden_by_label_choice(self):
        system=b'A = auto ff0000 solid\nB = rounded 223344 clear\n'
        labels=b'A = auto 00ff00 glitter\nB = auto\n'
        result=c.layered_shells(system,labels)
        self.assertEqual(result['A'],c.Shell('auto','00ff00','glitter'));self.assertNotIn('B',result)
    def test_unicode_nfc_shell_keys(self):
        result=c.layered_shells(b'', 'Cafe\u0301 = auto 223344 solid\n'.encode())
        self.assertIn('Café',result)
    def test_malformed_shell_values_ignored(self):
        for value in ('auto zzzzzz solid','rounded ff0000 chrome','auto ff0000 solid extra','nonsense'):
            self.assertIsNone(c.parse_shell(value))
    def test_comments_and_bom(self):
        self.assertEqual(c.parse_ini(b'\xef\xbb\xbf# foo\n[A]\n; comment\nA = auto\n'),{'A':'auto'})
    def test_zip_traversal_rejected(self):
        z=self.export({'../escape.png':self.png()})
        with self.assertRaises(ValueError):c.Input(z)
        self.assertFalse((self.base.parent/'escape.png').exists())
    def test_absolute_zip_path_rejected(self):
        z=self.export({'C:/escape.png':self.png()})
        with self.assertRaises(ValueError):c.Input(z)
    def test_case_collision_rejected(self):
        z=self.export({'Labels/GBA/A.png':self.png(),'Labels/GBA/a.PNG':self.png()})
        with self.assertRaises(ValueError):c.Input(z)
    def test_same_stem_two_image_formats_rejected(self):
        z=self.export({'Labels/GBA/A.png':self.png(),'Labels/GBA/A.bmp':self.png()})
        with self.assertRaises(ValueError):c.convert(z,self.base/'out')
    def test_empty_export_rejected(self):
        z=self.export({'README.txt':'No labels'})
        with self.assertRaises(ValueError):c.convert(z,self.base/'out')
    def test_corrupt_image_rejected(self):
        z=self.export({'Labels/GBA/A.png':b'not a PNG'})
        with self.assertRaises(OSError):c.convert(z,self.base/'out')
    def test_macos_metadata_ignored(self):
        # Resource forks are AppleDouble, not images; __MACOSX mirrors the archive.
        z=self.export({'Labels/GBA/A.png':self.png(),'Labels/GBA/._A.png':b'not a PNG',
                       '__MACOSX/Labels/GBA/._A.png':b'not a PNG','.DS_Store':b'junk'})
        report=c.convert(z,self.base/'out')
        self.assertEqual([item['stem'] for item in report['items']],['A'])
        d=self.base/'Labels/GBA';d.mkdir(parents=True)
        (d/'A.png').write_bytes(self.png())
        (d/'._A.png').write_bytes(b'not a PNG')
        (self.base/'Labels/.DS_Store').write_bytes(b'junk')
        self.assertEqual([item['stem'] for item in c.convert(d.parent,self.base/'out')['items']],['A'])
    def test_source_cannot_be_overwritten(self):
        d=self.base/'Labels/GBA';d.mkdir(parents=True);(d/'A.png').write_bytes(self.png())
        with self.assertRaises(ValueError):c.convert(d.parent,d.parent)
        with self.assertRaises(ValueError):c.convert(d.parent,d.parent/'converted')
    def test_fat_name_validation(self):
        for name in ('x'*96,'bad/name','bad:foo','emoji\U0001f600','bad.','bad '):
            with self.assertRaises(ValueError,msg=name):c.validate_name(name)
        c.validate_name('x'*95);c.validate_name('测试');c.validate_name('Orbit (USA)')
    def test_automatic_gba_special_shells(self):
        for code,colour,finish in [('AXVE','c2332e','clear'),('BPEE','399c3c','clear'),('RZWJ','eceee8','solid'),('MXXX','c6c6c9','solid')]:
            self.assertEqual(c.automatic_shell('GBA',self.rom('GBA',code+'.gba',code)).colour,colour)
            self.assertEqual(c.automatic_shell('GBA',self.rom('GBA',code+'.gba',code)).finish,finish)
    def test_automatic_gb_flags_choose_outline(self):
        for flag,shape,colour in [(0,'notched','9a978f'),(0x80,'notched','333031'),(0xc0,'rounded','7c7a8a')]:
            p=self.rom('GBC','Header.gbc',flag=flag)
            s=c.automatic_shell('GBC',p);self.assertEqual((s.outline,s.colour),(shape,colour))
    def test_automatic_gb_special_code_glitter(self):
        p=self.rom('GBC','Crystal.gbc',code='BYTE',flag=0xc0)
        self.assertEqual(c.automatic_shell('GBC',p),c.Shell('rounded','86b9bf','glitter'))
    def test_original_gb_title_shell(self):
        p=self.rom('GB','Red.gb',title=b'POKEMON RED')
        self.assertEqual(c.automatic_shell('GB',p).colour,'c0282c')
    def test_roms_without_labels_get_title_cartridges(self):
        self.rom('GBA','Orbit.gba',code='BPEE')
        z=self.export({'README.txt':'Metadata only'})
        item=c.convert(z,self.base/'out',self.base/'card')['items'][0]
        self.assertFalse(item['scraped_label']);self.assertTrue(item['header_read'])
        self.assertEqual(item['shell']['colour'],'399c3c')
    def test_matching_label_and_rom_convert_once(self):
        self.rom('GBA','Orbit.gba',code='BPRX')
        z=self.export({'Labels/GBA/ORBIT.png':self.png()})
        report=c.convert(z,self.base/'out',self.base/'card')
        self.assertEqual(len(report['items']),1);self.assertEqual(report['items'][0]['stem'],'Orbit')
    def test_gbc_shape_override_keeps_shelf(self):
        z=self.export({'Labels/GBC/Orbit.png':self.png(),'Labels/cart_shell.txt':'Orbit = notched 223344 solid\n'})
        item=c.convert(z,self.base/'out')['items'][0]
        self.assertEqual(item['platform'],'GBC');self.assertEqual(item['shell']['outline'],'notched')
        self.assertEqual(item['cart_size'],(104,112))
    def test_bmp555_red_and_blue_channels(self):
        im=Image.new('RGBA',(2,1));im.putdata([(255,0,0,255),(0,0,255,255)])
        data=c.bmp555(im)
        self.assertEqual(struct.unpack_from('<2H',data,54),(0x7c00,0x001f))
        decoded=Image.open(io.BytesIO(data)).convert('RGB')
        self.assertEqual(list(decoded.getdata()),[(255,0,0),(0,0,255)])
    def test_bmp_padding_bottom_up_and_size(self):
        im=Image.new('RGBA',(3,2));im.putdata([(255,0,0,255)]*3+[(0,0,255,255)]*3)
        data=c.bmp555(im)
        self.assertEqual(len(data),54+8*2)
        self.assertEqual(struct.unpack_from('<H',data,54)[0],31)
        self.assertEqual(struct.unpack_from('<H',data,62)[0],0x7c00)
        self.assertEqual(struct.unpack_from('<I',data,2)[0],len(data))
        self.assertEqual(struct.unpack_from('<H',data,28)[0],16)
    def test_transparency_key_and_magenta_collision(self):
        im=Image.new('RGBA',(2,1));im.putdata([(0,0,0,0),(255,0,255,255)])
        a,b=struct.unpack_from('<2H',c.bmp555(im),54)
        self.assertEqual(a,c.TRANSPARENT);self.assertNotEqual(b,c.TRANSPARENT)
    def test_cover_and_contain(self):
        label=Image.new('RGB',(100,10),'red')
        a,la=c.compose('GB','A',label,c.Shell('auto','ffffff','solid'),'cover')
        b,lb=c.compose('GB','A',label,c.Shell('auto','ffffff','solid'),'contain')
        self.assertNotEqual(la.tobytes(),lb.tobytes());self.assertEqual(a.size,b.size)
    def test_transparent_logo_gets_paper(self):
        im=Image.new('RGBA',(100,100),(0,0,0,0))
        _,label=c.compose('GBA','A',im,c.Shell('auto','333333','solid'))
        self.assertEqual(label.getpixel((label.width//2,label.height//2))[3],255)
        self.assertEqual(label.getpixel((0,0))[3],0)
    def test_cached_shells_do_not_leak_previous_labels(self):
        shell=c.Shell('auto','4444cc','clear')
        first,_=c.compose('GBA','A',Image.new('RGB',(128,66),'red'),shell)
        second,_=c.compose('GBA','B',Image.new('RGB',(128,66),'blue'),shell)
        again,_=c.compose('GBA','A',Image.new('RGB',(128,66),'red'),shell)
        self.assertEqual(first.tobytes(),again.tobytes());self.assertNotEqual(first.tobytes(),second.tobytes())
    def test_default_fit_is_centre_crop(self):
        im=Image.new('RGB',(1000,100),'red');im.paste('blue',(400,0,600,100))
        _,label=c.compose('GB','A',im,c.Shell('auto','333333','solid'))
        self.assertGreater(label.getpixel((label.width//2,label.height//2))[2],200)
    def test_repeat_conversion_is_deterministic(self):
        z=self.export({'Labels/GBA/A.png':self.png()})
        c.convert(z,self.base/'out');file=self.base/'out/SYSTEM/SLOT/CARTS/GBA/A.bmp';before=file.read_bytes()
        c.convert(z,self.base/'out');self.assertEqual(file.read_bytes(),before)
    def test_shared_gb_gbc_save_stem_warning(self):
        self.rom('GB','Same.gb');self.rom('GBC','Same.gbc',flag=0xc0)
        z=self.export({'README.txt':'No art'})
        report=c.convert(z,self.base/'out',self.base/'card')
        self.assertEqual(len(report['items']),2)
        self.assertTrue(any('.esv' in warning for warning in report['warnings']))
    def test_malformed_shell_does_not_override_valid_config(self):
        z=self.export({'Labels/GBA/A.png':self.png(),'Config/cart_shell.txt':'A = auto 112233 solid\n','Labels/cart_shell.txt':'A = bad\n'})
        self.assertEqual(c.convert(z,self.base/'out')['items'][0]['shell']['colour'],'112233')

    def test_round_label_corners_reveal_shell_well(self):
        face,label=c.compose('GBA','A',Image.new('RGBA',(1280,661),'red'),c.Shell('auto','444444','solid'))
        self.assertEqual(label.getpixel((0,0))[3],0)
        self.assertEqual(label.getpixel((label.width//2,label.height//2)),(255,0,0,255))
        self.assertNotEqual(face.getpixel((16,17))[:3],(255,0,0))
        for platform in c.PLATFORMS:
            _,paper=c.compose(platform,'A',None,c.Shell('auto','444444','solid'))
            w,h=paper.size
            missing={(x,y) for y in range(h) for x in range(w) if paper.getpixel((x,y))[3]==0}
            self.assertEqual(missing,{(0,0),(w-1,0),(0,h-1),(w-1,h-1)})
    def test_scan_border_is_removed(self):
        source=Image.new('RGBA',(880,450),'red')
        source.paste('blue',(10,10,870,440))
        _,label=c.compose('GBA','A',source,c.Shell('auto','444444','solid'))
        self.assertGreater(label.getpixel((label.width//2,2))[2],200)
    def test_sd_card_app_converts_in_place_without_touching_inputs(self):
        from converter_app import convert_card
        rom=self.rom('GBA','Orbit.gba',code='BPEE')
        label=self.base/'card/Labels/GBA/Orbit.png';label.parent.mkdir(parents=True);label.write_bytes(self.png('red'))
        save=self.base/'card/SYSTEM/SAVER/Orbit.sav';save.parent.mkdir(parents=True);save.write_bytes(b'KEEP THIS SAVE')
        originals={p:p.read_bytes() for p in (rom,label,save)}
        progress=[];result=convert_card(self.base/'card',lambda *args:progress.append(args))
        self.assertEqual(len(result['items']),1);self.assertEqual(progress[-1][:2],(1,1))
        for p,data in originals.items():self.assertEqual(p.read_bytes(),data)
        result=convert_card(self.base/'card')
        self.assertEqual(len(result['items']),1)
    def test_card_app_preserves_existing_labels_when_png_missing(self):
        from converter_app import convert_card
        self.rom('GBA','Orbit.gba',code='BPEE')
        cart=self.base/'card/SYSTEM/SLOT/CARTS/GBA/Orbit.bmp';cart.parent.mkdir(parents=True)
        face,_=c.compose('GBA','Orbit',Image.new('RGBA',(880,450),'red'),c.Shell('auto','44aa44','solid'))
        cart.write_bytes(c.bmp555(face));result=convert_card(self.base/'card')
        self.assertTrue(result['items'][0]['recovered_existing_cart'])
        center=Image.open(cart).getpixel((60,40));self.assertGreater(center[0],200);self.assertLess(center[2],30)
        once=cart.read_bytes();convert_card(self.base/'card');self.assertEqual(cart.read_bytes(),once)
    def test_card_app_rejects_unrelated_folder(self):
        from converter_app import convert_card
        with self.assertRaises(ValueError):convert_card(self.base)

    def test_generated_text_has_only_native_ink_and_paper(self):
        _,label=c.compose('GBA','Native Pixel Name',None,c.Shell('auto','8855cc','solid'))
        colours={px[:3] for px in label.getdata() if px[3]}
        self.assertEqual(colours,{(40,40,47),(233,228,216)})

    def test_slot_text_metadata_is_redrawn_in_native_font(self):
        source=Image.new('RGBA',(1280,661),'white');source.info['slot-label']='text aabbcc'
        _,tagged=c.compose('GBA','Native Pixel Name',source,c.Shell('auto','8855cc','solid'))
        _,native=c.compose('GBA','Native Pixel Name',None,c.Shell('auto','8855cc','solid'))
        self.assertEqual(tagged.tobytes(),native.tobytes())
        source.info['slot-label']='logo aabbcc'
        _,logo=c.compose('GBA','Native Pixel Name',source,c.Shell('auto','8855cc','solid'))
        self.assertNotEqual(logo.tobytes(),native.tobytes())

    def test_transparent_label_corners_show_coloured_plastic(self):
        a,_=c.compose('GBA','A',Image.new('RGB',(880,450),'white'),c.Shell('auto','cc2222','solid'))
        b,_=c.compose('GBA','A',Image.new('RGB',(880,450),'white'),c.Shell('auto','2222cc','solid'))
        red=a.getpixel((16,17));blue=b.getpixel((16,17))
        self.assertGreater(red[0],red[2]);self.assertGreater(blue[2],blue[0])

    def test_simple_style_uses_slot_mould_details_and_preserves_label(self):
        shell=c.Shell('auto','cc2222','solid');photo=Image.new('RGB',(880,450),'blue')
        real,label=c.compose('GBA','A',photo,shell)
        flat,flat_label=c.compose('GBA','A',photo,shell,skeuomorphic=False)
        self.assertEqual(label.tobytes(),flat_label.tobytes());self.assertNotEqual(real.tobytes(),flat.tobytes())
        # Slot's embossed lettering/ridge now shades the coloured plastic.
        shoulder=[flat.getpixel((x,y)) for y in range(3,16) for x in range(12,108)]
        self.assertGreater(len(set(shoulder)),10)
        self.assertTrue(all(r>g and r>b for r,g,b,a in shoulder if a))
        export=self.export({'Labels/GBA/A.png':self.png()});result=c.convert(export,self.base/'out')
        self.assertTrue((self.base/'out'/result['items'][0]['flat_cart']).is_file())

    def test_simple_clear_plastic_keeps_slot_board_and_rim(self):
        solid,_=c.compose('GBC','A',None,c.Shell('rounded','8855cc','solid'),skeuomorphic=False)
        clear,_=c.compose('GBC','A',None,c.Shell('rounded','8855cc','clear'),skeuomorphic=False)
        glitter,_=c.compose('GBC','A',None,c.Shell('rounded','8855cc','glitter'),skeuomorphic=False)
        self.assertNotEqual(solid.tobytes(),clear.tobytes());self.assertNotEqual(clear.tobytes(),glitter.tobytes())
        self.assertEqual(solid.getpixel((0,0))[3],0);self.assertEqual(clear.getpixel((0,0))[3],0)
    def test_special_carts_have_their_own_shape_and_colour(self):
        def auto(platform,code='',title=b'',flag=0,kind=0):
            p=self.rom(platform,'Special.'+platform.lower(),code,flag,title)
            data=bytearray(p.read_bytes());data[0x147]=kind;p.write_bytes(data)
            return c.automatic_shell(platform,p)
        for code,shape in (('V49E','dozer'),('RZWE','twisted'),('KYGP','tall'),('U3IE','tall'),('KHPJ','tall'),('AXVE','auto')):
            self.assertEqual(auto('GBA',code).outline,shape)
        self.assertEqual(c.automatic_shell('GBA',self.rom('GBA','Other Game [Pocket Rumble].gba','V49E')),c.Shell('auto','35353a','solid'))
        for kind,shape in ((0x1b,'notched'),(0x1c,'rumble'),(0x1d,'rumble'),(0x1e,'rumble'),(0x20,'notched')):
            self.assertEqual(auto('GBC','VPHE',flag=0x80,kind=kind).outline,shape)
        self.assertEqual(auto('GBC','VPHJ',flag=0x80,kind=0x1e),c.Shell('rumble','e2b413','solid','2b292a'))
        self.assertEqual(auto('GBC','VPHE',flag=0x80,kind=0x1e).cover,'')
        for title in (b'DONKEYKONGLAND',b'DONKEYKONGLAND 2',b'DONKEYKONGLAND95'):
            self.assertEqual(auto('GB',title=title[:11],code=title[11:15].decode()).colour,'eeb801')
        self.assertEqual(auto('GB',title=b'KILLERINSTI',code='NCT9').colour,'333031')
        self.assertEqual(auto('GBA','A9DP'),c.Shell('auto','cd1b30','clear'))
        self.assertEqual([auto('GBA',x).colour for x in ('FM2J','FSMJ','FSME')],['d2ac00','5e2f28','35353a'])
    def test_special_carts_are_the_sizes_the_menus_know(self):
        heights={'dozer':96,'twisted':96,'tall':96,'rumble':110}
        for shape,platforms in c.SPECIAL.items():
            for platform in c.PLATFORMS:
                for finish in ('solid','clear','glitter'):
                    for real in (True,False):
                        face,label=c.compose(platform,'A',None,c.Shell(shape,'8855cc',finish),skeuomorphic=real)
                        usual=c.SPECS[platform][2]
                        self.assertEqual(face.size,(usual[0],heights[shape]) if platform in platforms else usual)
            for real in (True,False):       # clear plastic has the same outline as solid
                outline=[c.compose(platforms[-1],'A',None,c.Shell(shape,'8855cc',finish),skeuomorphic=real)[0].getchannel('A').point(lambda v:255*(v>=128)) for finish in ('solid','clear')]
                self.assertEqual(*(im.tobytes() for im in outline))
            native,panel,small=c.SPECS[shape.upper()]
            # The part that goes in is as wide as an ordinary cartridge's.
            usual,_=c.compose(platforms[-1],'A',None,c.Shell('notched' if shape=='rumble' else 'auto','8855cc','solid'))
            face,_=c.compose(platforms[-1],'A',None,c.Shell(shape,'8855cc','solid'))
            foot=lambda im:im.crop((0,im.height-12,im.width,im.height-6)).getchannel('A').point(lambda v:255*(v>=128)).getbbox()
            self.assertLessEqual(max(abs(a-b) for a,b in zip(foot(face),foot(usual))),1)
        # and the menus' table of label places is the converter's
        source=(ROOT/'common/slot_render.h').read_text(encoding='utf-8')
        row=source.split('slot_labels[SLOT_KINDS][4] = {{')[1].split('}}')[0].split('},{')
        for text,shape in zip(row,('GBA','GB','GBC','TALL','RUMBLE')):
            self.assertEqual([int(v) for v in text.split(',')],[round(v/3) for v in c.SPECS[shape][1]])
        self.assertEqual({c.SPECS[s][1:] for s in ('DOZER','TWISTED','TALL')},{c.SPECS['TALL'][1:]})
    def test_square_label_is_kept_whole_on_a_wide_one(self):
        square=Image.new('RGB',(600,527),'red');square.paste('blue',(60,60,540,467))
        shell=c.Shell('rumble','333031','solid')
        _,label=c.compose('GBC','A',square,shell);label=label.convert('RGB')
        self.assertEqual(label.size,(92,37))
        self.assertGreater(label.getpixel((5,18))[0],200);self.assertGreater(label.getpixel((46,18))[2],200)
        self.assertGreater(label.getpixel((46,0))[0],label.getpixel((46,0))[2])     # its top edge is there
        self.assertFalse(c.needs_own_label('RUMBLE',Image.new('RGB',(930,370))))
        self.assertFalse(c.needs_own_label('GBC',square));self.assertTrue(c.needs_own_label('RUMBLE',square))
        rom=self.rom('GBC','Shaker.gbc','VPHE',0x80);data=bytearray(rom.read_bytes());data[0x147]=0x1e;rom.write_bytes(data)
        report=c.convert(self.export({'Labels/GBC/Shaker.png':self.png(size=(600,527))}),self.base/'out',self.base/'card')
        self.assertEqual(report['items'][0]['cart_size'],(104,110));self.assertTrue(report['warnings'][0].startswith('Shaker: '))
        notes=[];c.convert_x7(self.base/'export.zip',self.base/'x7',self.base/'card',warnings=notes)
        self.assertEqual(len(notes),1)
        # Run on the card again without the scan: the shape and label survive.
        again=c.convert(self.base/'out',self.base/'again',self.base/'card')
        self.assertEqual(again['items'][0]['shell']['outline'],'rumble')

    def test_x7_icons_follow_the_tags(self):
        import gbc_art,x7_icons
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);shelf=root/'roms/Games/GB/Backups';labels=root/'in/Labels/GB';labels.mkdir(parents=True)
            Image.new('RGB',(40,40),(200,30,30)).save(labels/'Tetris.png')
            game=shelf/'Tetris [3DS eShop]';version=game/'Tetris DX [Japan]';plain=shelf/'Zelda'
            for folder,rom in ((game,'Tetris.gb'),(version,'Tetris DX.gb'),(plain,'Zelda.gb')):
                folder.mkdir(parents=True);(folder/rom).write_bytes(bytes(0x150))
            (game/'[USA].txt').touch();(game/'[Rumble Support].txt').touch()
            c.convert_x7(root/'in',root/'out',root/'roms')
            def art(key):
                name=gbc_art.file_name(key)
                return (root/'out/SYSTEM/SLOT/CARTS/X7'/name[0]/name).read_bytes()
            first,second=art(game.name),art(f'{game.name}/{version.name}')
            self.assertEqual({len(first),len(second)},{gbc_art.SIZE})
            self.assertEqual((first[150],art('Zelda')[150]),(5,0))      # flag, 3DS, crossed-out rumble
            self.assertEqual(second[150],5);self.assertNotEqual(first[4320:4576],second[4320:4576])
            import x7_sgb
            made={p.relative_to(root/'out/SYSTEM/SLOT/CARTS/X7') for p in (root/'out/SYSTEM/SLOT/CARTS/X7').rglob('*.ART')}
            self.assertEqual(made,{p.relative_to(root/'out/SYSTEM/SLOT/CARTS/SGB') for p in (root/'out/SYSTEM/SLOT/CARTS/SGB').rglob('*.ART')})
            sgb,palettes,which=x7_sgb.encode(first)
            self.assertEqual((len(sgb),sgb[32:34],sgb[49],sgb[65],sgb[142:152]),(2560,b'\x53\x01',9,0x3c,first[142:152]))
            self.assertEqual((len(which),palettes[0][0]),(110,(0,0,0)));self.assertEqual(sgb,x7_sgb.encode(first)[0])
            self.assertEqual(sgb[512+0x370:1024],first[512+0x370:1024])
            bare=x7_icons.add(first)
            self.assertFalse(any(bare[142:151]));self.assertEqual(x7_icons.add(bare,(2,),'3DS',('rumble',)),first)
        self.assertEqual(x7_icons.plain_name('Tetris [3DS eShop] [Rev A]'),'Tetris [Rev A]')
        self.assertEqual(x7_icons.plain_name('[Japan]',True),'Original')

    def test_x7_snes_carts(self):
        import x7_snes as s
        plain=Image.new('RGBA',(96,104),(120,120,120,255));panel=(13,30,70,60)
        data,look=s.encode(plain,(71,35));self.assertEqual((len(data),data[:2],tuple(data[12:14])),(5120,b'AO',(71,35)))
        self.assertEqual(sum(int.from_bytes(data[i:i+2],'little') for i in range(0,5120,2))&0xffff,0)
        def changed(*tags):
            a,b=plain.convert('RGB'),s.badged(plain.copy(),panel,*tags).convert('RGB')
            return {(x,y) for y in range(104) for x in range(96) if a.getpixel((x,y))!=b.getpixel((x,y))}
        none,flag,store,link=changed((),None,()),changed((2,),None,()),changed((),'3DS',()),changed((),None,('link',))
        self.assertEqual(none,set());self.assertTrue(flag and store and link);self.assertFalse(flag&store|store&link|flag&link)
        self.assertEqual(changed((2,),'3DS',('link',)),flag|store|link)
        self.assertEqual(changed((),None,('colour',)),set())

    def test_x7_snes_screens(self):
        import random,x7_snes_view as v,make_x7_manual as m
        def words(data,at,n):return [int.from_bytes(data[at+i*2:at+i*2+2],'little') for i in range(n)]
        def shown(file):                        # the picture as the SNES has it
            for at in range(0,len(file),5120):self.assertEqual((file[at:at+2],sum(words(file,at,2560))&0xffff),(b'AO',0))
            data=b''.join(file[at+128:at+5120] for at in range(0,len(file),5120));self.assertEqual(data[3],len(file)//5120)
            top,bottom=words(data,4,2);self.assertLessEqual(max(top,bottom),448*64)
            colours,out=words(data,64,128),Image.new('RGB',(512,224))
            for n,cell in enumerate(words(data,320,896)):
                self.assertFalse(cell&0xe001)
                for half in range(2):
                    tile=data[2112+(top if n>=448 else 0)+((cell&1023)+half)*32:][:32]
                    for y in range(8):
                        for x in range(8):
                            c=sum((tile[[y*2,y*2+1,16+y*2,17+y*2][p]]>>7-x&1)<<p for p in range(4))
                            c=colours[(cell>>10)*16+c] if c else 0
                            out.putpixel((n%32*16+half*8+x,n//32*8+y),tuple(round((c>>s&31)*255/31) for s in (0,5,10)))
            return out
        r=random.Random(4);noise=Image.new('RGB',(512,224));noise.putdata([(r.randrange(256),)*3 for _ in range(512*224)])
        half=Image.new('RGB',(512,224));half.paste((255,0,0),(0,0,200,50));half.paste((0,0,255),(300,100,512,224))
        for picture in (noise,half):
            file,look=v.encode(picture,3,True);self.assertEqual(file[128:131],bytes((3,1,0)));self.assertEqual(shown(file).tobytes(),look.tobytes())
        self.assertEqual(look.tobytes(),half.tobytes());self.assertLess(len(file),len(v.encode(noise)[0]))
        # a zoomed one, a piece in each block: 16 by 4 cells, wherever it is in the picture
        big=Image.new('RGB',(600,300));big.putdata([(r.randrange(256),)*3 for _ in range(600*300)]);file,look=v.encode_large(big,2)
        for at in range(0,len(file),5120):self.assertEqual((file[at:at+2],sum(words(file,at,2560))&0xffff),(b'AO',0))
        self.assertEqual((file[128:132],words(file,132,2),len(file)),(bytes((2,3,10,31)),[304,304],31*5120));colours=words(file,192,128)
        for piece in (0,2,14,28):
            at=(piece+1)*5120+128;out=Image.new('RGB',(256,32))
            for n in range(64):
                for half in range(2):
                    tile=file[at+n*64+half*32:][:32]
                    for y in range(8):
                        for x in range(8):
                            c=sum((tile[[y*2,y*2+1,16+y*2,17+y*2][p]]>>7-x&1)<<p for p in range(4));c=colours[(file[at+4096+n]>>2)*16+c] if c else 0
                            out.putpixel((n%16*16+half*8+x,n//16*8+y),tuple(round((c>>s&31)*255/31) for s in (0,5,10)))
            x,y=piece%3*256,piece//3*32;self.assertEqual(out.tobytes(),look.crop((x,y,x+256,y+32)).tobytes())
        for size,page in (((300,300),0),((30,300),0),((300,30),0),((200,300),1),((200,900),1)):
            red=Image.new('RGB',size,'red');self.assertEqual(v.whole(red).size,(512,224));out=v.large(red,page);w,h=out.width//2,out.height
            self.assertTrue(264<=w<=512 and 224<=h<=1016,(size,w,h));self.assertEqual(out.crop((0,0,16,h)).getbbox(),None);v.encode_large(out)
        # text, in the theme's four colours
        pages=v.text_pages('Tetris',[('Year','1989'),('Multiplayer','Link cable, a cartridge each')],['Falling blocks. '*40],2);self.assertEqual(len(pages),2)
        for page in pages:
            file,look=v.encode(page,4,themed=v.THEMED);self.assertEqual((file[128:131],len(file)),(bytes((4,0,1)),len(file)//5120*5120));self.assertLess(len(file)//5120,6)
            self.assertEqual({c for _,c in shown(file).getcolors()},{tuple(int(x) for x in c) for _,c in look.getcolors()});self.assertEqual(len(look.getcolors()),5)
        file=v.numbered(v.shot_files([Image.new('RGB',(160,144),'red')]),203,4)['PAGE203/SCREEN00.BIN'];self.assertEqual(file[128],4);self.assertEqual(sum(words(file,0,2560))&0xffff,0)
        folder=self.base/'X7/12345678';self.assertEqual(m.write((Image.new('RGB',(40,60),c) for c in ('red','blue')),[folder]),2)
        made=self.base/'SNES/12345678';self.assertEqual(sorted(f.relative_to(made).as_posix() for f in made.rglob('*.BIN')),[f'PAGE00{p}/SCREEN0{n}.BIN' for p in (1,2) for n in range(2)])
        self.assertEqual((made/'PAGE002/SCREEN00.BIN').read_bytes()[128],2)

    def test_x7_box_turning_files(self):
        import make_x7_box as b
        sizes=dict(F=(280,280),R=(48,280),B=(280,280),L=(48,280),T=(280,48),U=(280,48))
        shade=dict(F=0,R=85,B=170,L=255,T=85,U=255)
        faces={k:Image.new('RGB',s,(shade[k],)*3) for k,s in sizes.items()}
        grey=b.turn_grey(faces);self.assertEqual(len(grey)%512,0)
        # Two sectors of tiles for the top and underside, then 21 packed columns a sector.
        self.assertEqual(grey[:384],bytes((255,0))*192);self.assertEqual(grey[512:896],b'\xff'*384)
        columns=[grey[1024+n//21*512+n%21*24:][:24] for n in range(16+93+16+93+16)]
        self.assertEqual(columns,[b'\xff'*24]*16+[b'\0'*24]*93+[b'\x55'*24]*16+[b'\xaa'*24]*93+[b'\xff'*24]*16)
        for rows in (8,16):
            data=b.turn_data(faces,rows);self.assertEqual(len(data),45*512)
            for part in (data[43*512:44*512],data[44*512:]):self.assertFalse(any(part[400:]))

    def test_x7_snes_box_textures(self):
        import x7_snes_box as b,x7_snes_view as v
        sizes=dict(F=(280,280),R=(48,280),B=(280,280),L=(48,280),T=(280,48),U=(280,48))
        colour=dict(F=(255,0,0),R=(0,255,0),B=(0,0,255),L=(255,255,0),T=(0,255,255),U=(255,0,255))
        faces={k:Image.new('RGB',s,colour[k]) for k,s in sizes.items()};faces['L'].info['missing']=True
        made=b.files(faces,'Pok\u00e9mon '+'x'*60);self.assertEqual(list(made),['PAGE007/SCREEN00.BIN'])
        file=made['PAGE007/SCREEN00.BIN'];self.assertEqual(len(file),17*5120)
        blocks=[file[n*5120:][:5120] for n in range(17)]
        for block in blocks:self.assertEqual(sum(int.from_bytes(block[i:i+2],'little') for i in range(0,5120,2))&0xffff,0)
        first=blocks[0][128:];self.assertEqual(tuple(first[:5]),(17,156,156,27,0b110111))
        words=[int.from_bytes(first[i:i+2],'little') for i in range(16,16+2*476,2)]
        self.assertEqual([words[n] for n in (0,110,220,284,348,412)],[31,31<<10,31<<5,31<<5|31,31<<10|31<<5,31<<10|31])
        self.assertTrue(any(first[968:968+52*32]));self.assertFalse(any(first[968+52*32:]))
        # A column of the front has the front, the right side on its side and the top; and so with the back.
        for block,runs in ((1,(1,111,175)),(9,(1,111,175))):
            column=blocks[block][128+20*0:][224*2:224*3]
            self.assertEqual((column[0],column[80],column[159],column[160],column[190],column[192],column[222]),(runs[0],)*3+(runs[1],)*2+(runs[2],)*2)

    def test_x7_box_needs_only_a_front(self):
        import make_x7_box as b
        d=self.base/'faces';d.mkdir()
        with self.assertRaises(SystemExit):b.load_faces(d)
        Image.new('RGB',(144,150),'red').save(d/'front.png')
        faces=b.load_faces(d);self.assertEqual(''.join(faces),'FRBLTU')
        self.assertEqual(faces['B'].size,(144,150));self.assertEqual(faces['L'].size,(26,150));self.assertEqual(faces['T'].size,(144,26))
        for k in 'RBLTU':self.assertEqual(faces[k].getcolors()[0][1],(128,128,128))
        # A side with no picture of its own is not zoomed.
        self.assertEqual(len(list(b.screens(faces))),6+25)
        Image.new('RGB',(26,150),'blue').save(d/'left.png');Image.new('RGB',(144,26),'blue').save(d/'top.png')
        shown=dict(b.screens(b.load_faces(d)))
        self.assertEqual(''.join(n[1] for n in shown if n[0]=='L'),'ZAFKPU');self.assertEqual(''.join(n[1] for n in shown if n[0]=='T'),'ZABCDE')
        self.assertEqual(''.join(n[1] for n in shown if n[0] in 'RBU'),'ZZZ')
        self.assertEqual({v.size for v in shown.values()},{(160,144)})

    def test_about_files(self):
        import make_about as a
        xml="""<?xml version="1.0"?><LaunchBox>
<Game><Name>Pok\u00e9mon Ruby Version</Name><Platform>Nintendo Game Boy Advance</Platform><DatabaseID>1</DatabaseID><MaxPlayers>4</MaxPlayers><ReleaseDate>2003-07-25T00:00:00</ReleaseDate><Genres>Role-Playing; Strategy</Genres><Publisher>Nintendo</Publisher><Overview>One\u2019s first line. """+'Some more words. '*60+"""</Overview><Cooperative>false</Cooperative></Game>
<Game><Name>Metroid II: Distress Call</Name><Platform>Nintendo Game Boy</Platform><DatabaseID>2</DatabaseID><ReleaseType>ROM Hack</ReleaseType></Game>
<Game><Name>Metroid II: Return of Samus</Name><Platform>Nintendo Game Boy</Platform><DatabaseID>3</DatabaseID><ReleaseYear>1991</ReleaseYear><MaxPlayers>1</MaxPlayers></Game>
<Game><Name>Raider: One</Name><Platform>Nintendo Game Boy</Platform><DatabaseID>4</DatabaseID></Game>
<Game><Name>Raider: Two</Name><Platform>Nintendo Game Boy</Platform><DatabaseID>5</DatabaseID></Game>
<Game><Name>Elsewhere</Name><Platform>Sega Genesis</Platform><DatabaseID>6</DatabaseID></Game>
<GameAlternateName><AlternateName>Drop Blocks</AlternateName><DatabaseID>3</DatabaseID></GameAlternateName></LaunchBox>"""
        cache=self.base/'cache';(cache/'launchbox').mkdir(parents=True);(cache/'wikipedia').mkdir()
        with zipfile.ZipFile(cache/'launchbox/Metadata.zip','w') as z:z.writestr('Metadata.xml',xml.encode())
        (cache/'wikipedia/multiplayer-game-boy.txt').write_text("==Two-player games via the [[Game Link Cable]]==\n* ''[[Blocks (Game Boy)|Blocks]]'' (''Stones'')\n"
            "==Four-player games via the Four Player Adapter==\n* ''Blocks''\n* ''Race'' (4 players only with the use of Super Game Boy)\n"
            "==Games with local multiplayer only (on the same Game Boy)==\n* ''[[Worms]]'' (turn-based)\n==See also==\n* [[Other]]\n",encoding='utf8')
        base=a.Database(cache)
        self.assertEqual(base.ways,{'blocks':{'link','four'},'stones':{'link'},'race':{'super'},'worms':{'same'}})
        find=lambda s,t:(lambda g,m:(g and g['Name'],m))(*base.find(s,t))
        self.assertEqual(find('GB','Metroid II'),('Metroid II: Return of Samus',['Metroid II: Return of Samus']))
        self.assertEqual(find('GB','Drop Blocks'),('Metroid II: Return of Samus',[]))
        self.assertEqual(find('GBC','Raider'),(None,[]))
        self.assertEqual(find('GB','Raider'),(None,['Raider: One','Raider: Two']));self.assertEqual(find('GB','!!'),(None,[]))
        ruby=a.tidy(a.facts(base.find('GBA','Pokemon Ruby')[0]),200)
        self.assertEqual({k:v for k,v in ruby.items() if k!='about'},{'Title':'Pokemon Ruby Version','Year':'2003','Publisher':'Nintendo','Genre':'Role-Playing, Strategy','Players':'1-4'})
        self.assertTrue(ruby['about'].startswith("One's first line. ") and ruby['about'].endswith('words.') and len(ruby['about'])<=200)
        self.assertEqual(a.shorten('word '*50,30),'word word word word word...')
        blocks={'Players':'1-2'};a.together(blocks,{'link','four'});self.assertEqual(blocks,{'Players':'1-4','Multiplayer':'Link cable; Four Player Adapter for up to 4'})
        self.assertEqual(a.parse(a.slot_file(ruby).decode()),ruby)
        self.assertEqual(a.parse('\ufeffyear: 1990\r\nWords here: yes\r\n'),{'Year':'1990','about':'Words here: yes'})
        data=a.x7_file({**ruby,'Developer':'A studio with a rather long name'});self.assertEqual(len(data)%512,0)
        for at in range(0,len(data),512):
            count,title,_,*lines=data[at:at+512].split(b'\0')[0].decode().split('\n')
            self.assertEqual((int(count),title.strip()),(len(data)//512,'Pokemon Ruby Version'));self.assertTrue(0<len(lines)<=15 and all(len(x)<=20 for x in lines))
        # a whole card: your own words win, and its link cable tag counts
        game=self.base/'card/Games/GBA/Backups/Pokemon Ruby [Pokemon Box]';game.mkdir(parents=True);(game/(game.name+'.gba')).write_bytes(b'x')
        (game/'[Link Cable Supported].txt').touch();self.rom('GB','Unknown.gb')
        own=self.base/'own';own.mkdir();(own/'Pokemon Ruby.txt').write_text('Year: 1999\n\nMine.')
        def run(*more):
            args,sys.argv=sys.argv,['x','--card',str(self.base/'card'),'--output',str(self.base/'made'),'--cache',str(cache),'--text',str(own),*more]
            try:self.assertEqual(a.main(),0)
            finally:sys.argv=args
        run();made=[p for p in (self.base/'made').rglob('*') if p.is_file()]
        self.assertEqual([p.relative_to(self.base/'made').as_posix() for p in made],['SYSTEM/SLOT/ABOUT/GBA/Pokemon Ruby [Pokemon Box].txt'])
        self.assertEqual(made[0].read_text(),'Title: Pokemon Ruby\nYear: 1999\nPublisher: Nintendo\nGenre: Role-Playing, Strategy\nPlayers: 1-4\nMultiplayer: Link cable\n\nMine.\n')
        (own/'Unknown.txt').write_text('Title: Metroid II');run('--target','x7')
        import gbc_art
        self.assertIn(b'Year: 1991',(self.base/'made/SYSTEM/SLOT/MANUALS/X7'/gbc_art.file_name('Unknown')[:8]/'GAMEINFO.TXT').read_bytes())

    def test_about_pictures(self):
        import make_about as a,about_pictures as p,gbc_art,random
        rng=random.Random(4);cell=lambda n,w=160,h=144:Image.effect_noise((w//8,h//8),90).convert('RGB').resize((w,h),0)
        one,two,three=(cell(n) for n in range(3));same=lambda x,y:self.assertEqual(x.tobytes(),y.tobytes())
        # back to the console's own pixels
        for got in (one,one.resize((640,576),0),one.resize((1200,1080),0)):same(p.native(got,(160,144))[0],one)
        border=Image.new('RGB',(256,224),'red');border.paste(one,(48,40));same(p.native(border,(160,144))[0],one)
        self.assertEqual(p.native(one.resize((640,576),0),(160,144))[1],0);self.assertGreater(p.native(one.resize((397,355),3),(160,144))[1],1)
        self.assertIsNone(p.native(one.resize((300,144)),(160,144)));self.assertIsNone(p.native(one.resize((80,72)),(160,144)))
        # four shades, whichever colours they came in
        shades=Image.new('RGB',(160,144));shades.putdata([[(20,30,10),(80,90,40),(150,160,70),(220,230,150)][i%4] for i in range(160*144)])
        self.assertEqual([c for _,c in sorted(p.greys(shades).getcolors(),key=lambda c:c[1])],[(v,)*3 for v in (0,85,170,255)])
        # what to fetch, and what to keep: English first, no blanks, none twice, the sharp before the blurred
        rows=[['Gameplay','Japan','j'],['Gameplay','','n'],['Gameplay','Europe','e'],['Game Title','Japan','tj'],['Game Title','World','tw'],['Gameplay','Italy','i'],['Gameplay','North America','u']]
        self.assertEqual(p.wanted(rows),(['tw'],['u','e','n']));self.assertEqual(p.wanted(rows[:1]),([],['j']))
        def save(name,picture):
            f=self.base/name;f.parent.mkdir(parents=True,exist_ok=True);picture.save(f);return f
        blurred=save('blurred.png',two.resize((397,355),3));title=save('title.png',one);sharp=save('sharp.png',three);blank=save('blank.png',Image.new('RGB',(160,144),'blue'));bad=self.base/'bad.png';bad.write_bytes(b'no')
        kept=p.choose([title],[blank,bad,blurred,title,sharp],'GB',3);self.assertEqual(len(kept),3);same(kept[0],one);same(kept[1],three)
        self.assertEqual(len(p.choose([title],[sharp],'GB',1)),1);self.assertEqual(p.choose([title],[],'GB',0),[])
        # the files
        data=p.slot_file([one,two]);self.assertEqual((data[:7],len(data)),(b'SPIC\x02\xa0\x90',512+2*160*144*2))
        r,g,b=two.getpixel((3,5));at=512+160*144*2+(5*160+3)*2;self.assertEqual(int.from_bytes(data[at:at+2],'little'),r>>3|g>>3<<5|b>>3<<10)
        self.assertEqual({k:len(v)//512 for k,v in p.x7_files([one]).items()},{'PAGE201C.BIN':16,'PAGE201S.BIN':13,'PAGE201G.BIN':12})
        long={'Title':'T','about':'word '*600};self.assertEqual([a.x7_file(long,n)[:3] for n in (0,3)],[b'9\nT'.ljust(3)[:2]+b' ',b'63\n'])
        # a whole card, from the database and from pictures of your own
        xml="""<?xml version="1.0"?><LaunchBox><Game><Name>Blocks</Name><Platform>Nintendo Game Boy</Platform><DatabaseID>1</DatabaseID><ReleaseYear>1990</ReleaseYear></Game>
<GameImage><DatabaseID>1</DatabaseID><FileName>t.png</FileName><Type>Screenshot - Game Title</Type></GameImage><GameImage><DatabaseID>1</DatabaseID><FileName>g.png</FileName><Type>Screenshot - Gameplay</Type></GameImage>
<GameImage><DatabaseID>1</DatabaseID><FileName>../bad.png</FileName><Type>Screenshot - Gameplay</Type></GameImage><GameImage><DatabaseID>1</DatabaseID><FileName>f.png</FileName><Type>Box - Front</Type></GameImage></LaunchBox>"""
        cache=self.base/'cache';save('cache/launchbox/pictures/t.png',one);save('cache/launchbox/pictures/g.png',two);(cache/'wikipedia').mkdir();(cache/'wikipedia/multiplayer-game-boy.txt').write_text('x')
        with zipfile.ZipFile(cache/'launchbox/Metadata.zip','w') as z:z.writestr('Metadata.xml',xml)
        self.rom('GB','Blocks.gb');self.rom('GB','Mine.gb');save('own/Mine/1.png',three.resize((200,300)));made=self.base/'made'
        def run(*more):
            args,sys.argv=sys.argv,['x','--card',str(self.base/'card'),'--output',str(made),'--cache',str(cache),'--pictures',str(self.base/'own'),*more]
            try:self.assertEqual(a.main(),0)
            finally:sys.argv=args
        run();about=made/'SYSTEM/SLOT/ABOUT/GB';self.assertEqual({f.name:f.read_bytes()[4] for f in about.glob('*.pic')},{'Blocks.pic':2,'Mine.pic':1})
        self.assertEqual((about/'Mine.txt').read_text(),'Title: Mine\n\n\n')
        run('--screenshots','0');self.assertFalse((about/'Blocks.pic').exists())
        run('--target','x7');x7=made/'SYSTEM/SLOT/MANUALS/X7'/gbc_art.file_name('Blocks')[:8]
        self.assertEqual(sorted(f.name for f in x7.iterdir()),['GAMEINFO.TXT']+[f'PAGE20{n}{m}.BIN' for n in (1,2) for m in 'CGS']);self.assertEqual((x7/'GAMEINFO.TXT').read_bytes()[:3],b'12\n')
        def snes():return sorted(f.parent.name for f in (made/'SYSTEM/SLOT/MANUALS/SNES'/x7.name).glob('*/SCREEN00.BIN'))
        self.assertEqual(snes(),['PAGE201','PAGE202','PAGE203'])        # the text, then the screenshots
        self.assertEqual([(made/'SYSTEM/SLOT/MANUALS/SNES'/x7.name/f'PAGE20{n}/SCREEN00.BIN').read_bytes()[128:131] for n in (1,2,3)],[bytes((3,0,1)),bytes((3,0,0)),bytes((3,0,0))])
        (x7/'PAGE001C.BIN').write_bytes(b'manual');run('--target','x7','--screenshots','1');self.assertEqual(sorted(f.name for f in x7.iterdir()),['GAMEINFO.TXT','PAGE001C.BIN']+[f'PAGE201{m}.BIN' for m in 'CGS']);self.assertEqual(snes(),['PAGE201','PAGE202'])

if __name__=='__main__':
    runner=unittest.main(verbosity=2,exit=False)
    result=runner.result
    report={'run':result.testsRun,'failed':len(result.failures)+len(result.errors)}
    (ROOT/'validation').mkdir(exist_ok=True)
    (ROOT/'validation/converter-validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    raise SystemExit(0 if result.wasSuccessful() else 1)
