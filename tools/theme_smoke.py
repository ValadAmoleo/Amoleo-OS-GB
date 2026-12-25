"""Unattended source/frozen-app check. Its test window stays transparent/offscreen."""
from pathlib import Path
import ctypes as C,hashlib,json,tempfile
from theme_model import MODELS,RESOURCES,HEADER,THEME_PATH,validate_theme

def run(root,app_class,destination):
    root.withdraw();app=app_class(root);root.attributes('-alpha',0.0)
    root.geometry('1100x820+30000+30000');root.update_idletasks()
    user=C.windll.user32;user.GetAncestor.argtypes=[C.c_void_p,C.c_uint];user.GetAncestor.restype=C.c_void_p
    user.GetWindowLongPtrW.argtypes=[C.c_void_p,C.c_int];user.GetWindowLongPtrW.restype=C.c_ssize_t
    user.SetWindowLongPtrW.argtypes=[C.c_void_p,C.c_int,C.c_ssize_t];user.SetWindowLongPtrW.restype=C.c_ssize_t
    hwnd=user.GetAncestor(root.winfo_id(),2)
    user.SetWindowLongPtrW(hwnd,-20,user.GetWindowLongPtrW(hwnd,-20)|0x08000000)
    root.deiconify();root.update()
    layouts=[]
    for width,height in [(1100,820),(1040,690)]:
        root.geometry(f'{width}x{height}+30000+30000');root.update();app.refresh();root.update_idletasks()
        def children(widget):
            for child in widget.winfo_children():yield child;yield from children(child)
        for widget in children(root):
            if not widget.winfo_manager():continue
            x=widget.winfo_rootx()-root.winfo_rootx();y=widget.winfo_rooty()-root.winfo_rooty()
            assert x>=0 and y>=0 and x+widget.winfo_width()<=root.winfo_width()+1 and y+widget.winfo_height()<=root.winfo_height()+1,(widget,x,y,widget.winfo_width(),widget.winfo_height(),root.winfo_width(),root.winfo_height())
            parent=widget.master;x,y=widget.winfo_x(),widget.winfo_y()
            assert x>=0 and y>=0 and x+widget.winfo_width()<=parent.winfo_width()+1 and y+widget.winfo_height()<=parent.winfo_height()+1,('parent clipping',widget,x,y,widget.winfo_width(),widget.winfo_height(),parent.winfo_width(),parent.winfo_height())
            if widget.winfo_class() in ('TButton','TCheckbutton','TRadiobutton'):
                assert widget.winfo_width()>=widget.winfo_reqwidth(),('control text clipped',widget)
            if widget.winfo_class() in ('TButton','TLabel','TCheckbutton','TRadiobutton'):
                assert str(widget.cget('text')).isascii(),('garbled control text',widget,widget.cget('text'))
        layouts.append([root.winfo_width(),root.winfo_height()])
    renders=0;cards=0
    for model in MODELS:
        app.model.set(model);app.model_changed()
        for style in (False,True):
            app.skeuo.set(style)
            for chunky in (False,True):
                app.chunky.set(chunky);app.titles.set(True)
                for screen in ('Home','Settings'):
                    app.screen.set(screen);app.refresh();assert app.data is not None
                    validate_theme(app.data);assert app.preview_frame.size==(240,160);renders+=1
        with tempfile.TemporaryDirectory(dir=Path(destination).resolve().parent) as folder:
            card=Path(folder);(card/'Games/GBA').mkdir(parents=True)
            (card/'USERNAME.TXT').write_text('Tester');(card/'example.sav').write_bytes(b'USER SAVE')
            from theme_model import save_to_card
            # Existing installers and firmware must remain byte-for-byte intact.
            originals={'ezkernel.bin':b'OMEGA FIRMWARE','ezkernelnew.bin':b'DE FIRMWARE',
                       'slot-advance-pro.efu':b'PRO FIRMWARE','SLOTADV/FRONTEND.BIN':b'PRO FRONTEND'}
            for name,data in originals.items():
                path=card/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
            before={p.relative_to(card):p.read_bytes() for p in card.rglob('*') if p.is_file()}
            save_to_card(card,app.data)
            after={p.relative_to(card):p.read_bytes() for p in card.rglob('*') if p.is_file()}
            assert set(after)-set(before)=={THEME_PATH}
            assert all(after[name]==data for name,data in before.items())
            assert (card/THEME_PATH).read_bytes()==app.data
            assert (card/'USERNAME.TXT').read_text()=='Tester' and (card/'example.sav').read_bytes()==b'USER SAVE'
            cards+=1
    assert not hasattr(app,'copy_update')
    if getattr(__import__('sys'),'frozen',False):
        assert not (RESOURCES/'firmware').exists() and not (RESOURCES/'firmware.json').exists()
    root.withdraw();root.destroy()
    report={'status':'pass','window_sizes':layouts,'all_controls_within_window':True,'all_controls_within_parent':True,'button_text_unclipped':True,'ui_text_ascii_safe':True,'renders':renders,'theme_save_targets':cards,'firmware_bundled':False,'only_theme_file_written':True,'standalone':True,'visible_window':False}
    Path(destination).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
