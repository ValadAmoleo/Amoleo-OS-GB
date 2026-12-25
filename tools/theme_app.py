"""slot. advance Theme Studio. Offline, single-window background and slot editor."""
import colorsys,json,math,queue,sys,threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,font as tkfont
from PIL import Image,ImageTk
from theme_model import (Preview,RESOURCES,MODELS,BLACK,WHITE,SIZE,HEADER,build_theme,
    decode_pixels,load_image,parse_colour,detect_model,save_to_card)

class ColourWheel(tk.Toplevel):
    def __init__(self,parent,colour,changed):
        super().__init__(parent);self.title('Slot colour');self.resizable(False,False);self.transient(parent)
        self.changed=changed;self.original=colour;self.accepted=False
        self.h,self.s,self.v=colorsys.rgb_to_hsv(*(v/255 for v in parse_colour(colour)))
        body=ttk.Frame(self,padding=20);body.grid()
        self.canvas=tk.Canvas(body,width=220,height=220,highlightthickness=0);self.canvas.grid(row=0,column=0,columnspan=2)
        image=Image.new('RGB',(220,220),'#f0f0f0')
        for y in range(220):
            for x in range(220):
                dx,dy=x-110,y-110;radius=math.hypot(dx,dy)/104
                if radius<=1:image.putpixel((x,y),tuple(round(c*255) for c in colorsys.hsv_to_rgb((math.atan2(dy,dx)/(2*math.pi))%1,radius,1)))
        self.photo=ImageTk.PhotoImage(image);self.canvas.create_image(0,0,anchor='nw',image=self.photo)
        self.marker=self.canvas.create_oval(0,0,0,0,outline='white',width=2)
        self.canvas.bind('<Button-1>',self.pick);self.canvas.bind('<B1-Motion>',self.pick)
        ttk.Label(body,text='Brightness').grid(row=1,column=0,sticky='w',pady=(15,0))
        self.brightness=tk.DoubleVar(value=self.v*100)
        ttk.Scale(body,from_=0,to=100,variable=self.brightness,command=self.bright).grid(row=2,column=0,columnspan=2,sticky='ew')
        self.hex=tk.StringVar(value=colour)
        ttk.Label(body,text='Hex colour').grid(row=3,column=0,sticky='w',pady=(12,8))
        entry=ttk.Entry(body,textvariable=self.hex,width=12);entry.grid(row=3,column=1,sticky='e');entry.bind('<Return>',self.from_hex);entry.bind('<FocusOut>',self.from_hex)
        self.swatch=tk.Canvas(body,width=220,height=28,highlightthickness=0);self.swatch.grid(row=4,column=0,columnspan=2,pady=(0,16))
        ttk.Button(body,text='Cancel',command=self.cancel).grid(row=5,column=0,sticky='w')
        ttk.Button(body,text='Use colour',command=self.accept).grid(row=5,column=1,sticky='e')
        self.protocol('WM_DELETE_WINDOW',self.cancel);self.bind('<Escape>',lambda _:self.cancel());self.draw(False)
        self.grab_set()
    def draw(self,notify=True):
        colour='#'+''.join(f'{round(c*255):02x}' for c in colorsys.hsv_to_rgb(self.h,self.s,self.v))
        self.hex.set(colour);self.swatch.configure(bg=colour)
        x=110+math.cos(self.h*2*math.pi)*self.s*104;y=110+math.sin(self.h*2*math.pi)*self.s*104
        self.canvas.coords(self.marker,x-4,y-4,x+4,y+4)
        if notify:self.changed(colour)
    def pick(self,event):
        self.h=(math.atan2(event.y-110,event.x-110)/(2*math.pi))%1;self.s=min(1,math.hypot(event.x-110,event.y-110)/104);self.draw()
    def bright(self,_):self.v=self.brightness.get()/100;self.draw()
    def from_hex(self,_=None):
        try:self.h,self.s,self.v=colorsys.rgb_to_hsv(*(v/255 for v in parse_colour(self.hex.get())))
        except ValueError:return False
        self.brightness.set(self.v*100);self.draw()
        return True
    def accept(self):
        if not self.from_hex():
            messagebox.showerror('Invalid colour','Enter six hexadecimal digits, such as #426980.',parent=self);return
        self.accepted=True;self.destroy()
    def cancel(self):self.changed(self.original);self.destroy()

class ThemeStudio:
    def __init__(self,root):
        self.root=root;root.title('slot. advance Theme Studio')
        style=ttk.Style(root)
        if 'vista' in style.theme_names():style.theme_use('vista')
        style.configure('Title.TLabel',font=('Segoe UI',22,'bold'));style.configure('Step.TLabel',font=('Segoe UI',11,'bold'))
        style.configure('Muted.TLabel',foreground='#666666');style.configure('TButton',padding=(10,4))
        ui_font=tkfont.nametofont('TkDefaultFont')
        panel_width=max(300,max(ui_font.measure(model) for model in MODELS)+48)
        self.preview=Preview();self.jobs=queue.Queue();self.pending=None;self.busy=False;self.data=None
        stock=json.loads((RESOURCES/'stock.json').read_text());self.image=Image.new('RGB',SIZE)
        from theme_model import rgb555
        self.image.putdata([rgb555(v) for v in stock['background']])
        self.name=tk.StringVar(value='Original wood background');self.info=tk.StringVar(value='Images are converted to 240 x 160 automatically.')
        self.preserve=tk.BooleanVar(value=True);self.tint=tk.StringVar(value=BLACK);self.colour_choice=tk.StringVar(value='Black')
        self.model=tk.StringVar(value='EZ-FLASH Omega');self.card=tk.StringVar()
        self.skeuo=tk.BooleanVar(value=True);self.chunky=tk.BooleanVar(value=False);self.titles=tk.BooleanVar(value=False);self.screen=tk.StringVar(value='Home')
        self.status=tk.StringVar(value='Choose a background, then save it to your SD card.')
        outer=ttk.Frame(root,padding=(24,18));outer.pack(fill='both',expand=True)
        ttk.Label(outer,text='slot. advance',style='Title.TLabel').pack(anchor='w')
        ttk.Label(outer,text='Theme Studio',font=('Segoe UI',11),style='Muted.TLabel').pack(anchor='w',pady=(0,20))
        columns=ttk.Frame(outer);columns.pack(fill='both',expand=True);columns.columnconfigure(1,weight=1);columns.rowconfigure(0,weight=1)
        left=ttk.Frame(columns);left.grid(row=0,column=0,sticky='nsew',padx=(0,24))
        left.columnconfigure(0,weight=1,minsize=panel_width)
        self.left_panel=left
        row=0
        def label(text):
            nonlocal row
            ttk.Label(left,text=text,style='Step.TLabel').grid(row=row,column=0,sticky='w',pady=(0 if row==0 else 16,8));row+=1
        label('1. Background')
        ttk.Button(left,text='Choose image...',command=self.choose_image).grid(row=row,column=0,sticky='ew');row+=1
        ttk.Label(left,textvariable=self.name,wraplength=panel_width).grid(row=row,column=0,sticky='w',pady=(8,4));row+=1
        ttk.Checkbutton(left,text='Keep image proportions',variable=self.preserve,command=self.schedule).grid(row=row,column=0,sticky='w');row+=1
        ttk.Label(left,text='On: centred crop. Off: stretch to fill.',style='Muted.TLabel',wraplength=panel_width).grid(row=row,column=0,sticky='w',pady=(4,0));row+=1
        label('2. Slot colour')
        colours=ttk.Frame(left);colours.grid(row=row,column=0,sticky='ew');row+=1
        for name in ('Black','White','Custom'):
            ttk.Radiobutton(colours,text=name,value=name,variable=self.colour_choice,command=self.choose_colour).pack(side='left',padx=(0,12))
        self.swatch=tk.Canvas(left,width=1,height=24,highlightthickness=1,highlightbackground='#cccccc',bg=BLACK)
        self.swatch.grid(row=row,column=0,sticky='ew',pady=(10,0));self.swatch.bind('<Button-1>',lambda _:self.open_colour());row+=1
        label('3. Save to your card')
        ttk.Label(left,text='Cartridge',style='Muted.TLabel').grid(row=row,column=0,sticky='w');row+=1
        self.model_box=ttk.Combobox(left,textvariable=self.model,values=list(MODELS),state='readonly',width=1)
        self.model_box.grid(row=row,column=0,sticky='ew',pady=(4,10));self.model_box.bind('<<ComboboxSelected>>',lambda _:self.model_changed());row+=1
        self.picker=ttk.Button(left,text='Select SD card...',command=self.choose_card);self.picker.grid(row=row,column=0,sticky='ew');row+=1
        ttk.Entry(left,textvariable=self.card,width=1,state='readonly').grid(row=row,column=0,sticky='ew',pady=(5,8));row+=1
        self.save=ttk.Button(left,text='Save to SD card',command=self.save_card);self.save.grid(row=row,column=0,sticky='ew')
        right=ttk.Frame(columns);right.grid(row=0,column=1,sticky='nsew')
        controls=ttk.Frame(right);controls.pack(fill='x',pady=(0,10))
        ttk.Label(controls,text='Preview',style='Step.TLabel').pack(side='left')
        ttk.Checkbutton(controls,text='Skeuomorphic',variable=self.skeuo,command=self.schedule).pack(side='right')
        self.canvas=tk.Canvas(right,width=480,height=320,highlightthickness=1,highlightbackground='#cccccc',bg='#e7e7e7')
        self.canvas.pack(fill='both',expand=True);self.image_item=self.canvas.create_image(0,0,anchor='nw');self.canvas.bind('<Configure>',lambda _:self.draw_preview())
        options=ttk.Frame(right);options.pack(fill='x',pady=(12,0))
        for name in ('Home','Settings'):ttk.Radiobutton(options,text=name,value=name,variable=self.screen,command=self.schedule).pack(side='left',padx=(0,12))
        self.font_check=ttk.Checkbutton(options,text='Chunky font',variable=self.chunky,command=self.schedule);self.font_check.pack(side='right')
        self.title_check=ttk.Checkbutton(options,text='Game titles',variable=self.titles,command=self.schedule);self.title_check.pack(side='right',padx=10)
        ttk.Label(right,text='Exact 240 x 160 preview. Whole-number zoom.',style='Muted.TLabel').pack(anchor='center',pady=(10,0))
        footer=ttk.Frame(outer);footer.pack(fill='x',pady=(15,0))
        self.progress=ttk.Progressbar(footer,mode='determinate');self.progress.pack(fill='x',pady=(0,7))
        ttk.Label(footer,textvariable=self.status,wraplength=1010).pack(anchor='w')
        root.update_idletasks()
        minimum_width=max(940,root.winfo_reqwidth())
        minimum_height=max(650,root.winfo_reqheight()+8)
        root.minsize(minimum_width,minimum_height)
        root.geometry(f'{max(1100,minimum_width)}x{max(760,minimum_height)}')
        self.schedule();root.after(70,self.poll)
        root.protocol('WM_DELETE_WINDOW',self.close)
    def close(self):
        if self.busy:self.status.set('Finishing the current operation. Please wait before closing.')
        else:self.root.destroy()
    def model_changed(self):
        self.chunky.set(self.model.get()=='EverDrive GBA Pro');self.titles.set(False)
        if self.card.get():
            path=Path(self.card.get())/('SLOTADV/SETTINGS.TXT' if self.model.get()=='EverDrive GBA Pro' else 'SYSTEM/SLOT/SETTINGS.TXT')
            try:
                with path.open('r',encoding='utf-8-sig') as f:lines=f.read(4096).splitlines()
                for line in lines:
                    key,_,value=line.partition('=')
                    if value in ('0','1'):
                        if key=='Font':self.chunky.set(value=='1')
                        elif key=='Titles':self.titles.set(value=='1')
                        elif key=='Skeuomorphic':self.skeuo.set(value=='1')
            except (OSError,UnicodeError):pass
        self.schedule()
    def schedule(self):
        if self.pending:self.root.after_cancel(self.pending)
        self.pending=self.root.after(100,self.refresh)
    def refresh(self):
        self.pending=None
        try:
            self.data=build_theme(self.image,self.tint.get(),self.preserve.get())
            pro=self.model.get()=='EverDrive GBA Pro'
            frame=self.preview.render(self.data,self.skeuo.get(),'pro' if pro else 'omega',self.chunky.get(),self.titles.get(),self.screen.get()=='Settings')
            self.preview_frame=frame;self.draw_preview()
        except Exception as e:self.data=None;self.status.set(str(e))
    def draw_preview(self):
        if not hasattr(self,'preview_frame'):return
        width,height=self.canvas.winfo_width(),self.canvas.winfo_height();scale=max(1,min((width-2)//240,(height-2)//160))
        self.photo=ImageTk.PhotoImage(self.preview_frame.resize((240*scale,160*scale),Image.Resampling.NEAREST))
        self.canvas.itemconfigure(self.image_item,image=self.photo);self.canvas.coords(self.image_item,(width-240*scale)//2,(height-160*scale)//2)
    def choose_image(self):
        path=filedialog.askopenfilename(parent=self.root,title='Choose a background',filetypes=[('Images','*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff'),('All files','*.*')])
        if not path:return
        self.set_busy(True,'Loading background...')
        def work():
            try:self.jobs.put(('image',load_image(path),Path(path).name))
            except Exception as e:self.jobs.put(('error','Could not open that image. Try a PNG, JPEG, WebP or BMP.\n\n'+str(e)))
        threading.Thread(target=work,daemon=True).start()
    def set_tint(self,value):self.tint.set(value);self.swatch.configure(bg=value);self.schedule()
    def choose_colour(self):
        choice=self.colour_choice.get()
        if choice=='Custom':self.open_colour()
        else:self.set_tint(BLACK if choice=='Black' else WHITE)
    def open_colour(self):self.colour_choice.set('Custom');ColourWheel(self.root,self.tint.get(),self.set_tint)
    def choose_card(self):
        path=filedialog.askdirectory(parent=self.root,title='Select the top level of your SD card')
        if path:
            self.card.set(path);model=detect_model(path)
            if model:self.model.set(model)
            self.status.set('Ready. Your games, saves, artwork and settings stay in place.');self.model_changed()
    def set_busy(self,busy,text):
        self.busy=busy;self.status.set(text)
        for widget in (self.save,self.picker):widget.configure(state='disabled' if busy else 'normal')
        if busy:self.progress.configure(mode='indeterminate');self.progress.start(12)
        else:self.progress.stop();self.progress.configure(mode='determinate',value=0)
    def save_card(self):
        if self.busy:return
        if not self.card.get():self.choose_card()
        if not self.card.get():return
        if self.pending:self.root.after_cancel(self.pending);self.pending=None
        self.refresh()
        if self.data is None:return
        data=self.data;card=self.card.get()
        self.set_busy(True,'Saving your theme...')
        def work():
            try:save_to_card(card,data);self.jobs.put(('saved',))
            except Exception as e:self.jobs.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                event=self.jobs.get_nowait()
                if event[0]=='image':
                    self.image=event[1];name=event[2]
                    self.name.set(name if len(name)<=48 else name[:24]+'...'+name[-21:])
                    self.set_busy(False,'Background loaded. Choose your slot colour.');self.schedule()
                elif event[0]=='error':self.set_busy(False,'Could not finish. Your existing games and saves are unchanged.');messagebox.showerror('slot. advance Theme Studio',event[1],parent=self.root)
                elif event[0]=='saved':
                    next_step='Restart the GBA and choose Settings > Appearance > Custom.'
                    self.set_busy(False,'Saved. Safely eject the card. '+next_step)
                    messagebox.showinfo('Theme saved','Your custom theme is ready.\n\nSafely eject the card.\n\n'+next_step,parent=self.root)
        except queue.Empty:pass
        self.root.after(70,self.poll)

def main():
    root=tk.Tk()
    if len(sys.argv)==3 and sys.argv[1]=='--self-test':
        from theme_smoke import run
        try:run(root,ThemeStudio,sys.argv[2])
        except Exception:
            import traceback
            Path(sys.argv[2]).write_text(traceback.format_exc(),encoding='utf-8');raise
        return
    try:ThemeStudio(root)
    except Exception as e:root.withdraw();messagebox.showerror('Theme Studio could not start',str(e),parent=root);root.destroy();return
    root.mainloop()
if __name__=='__main__':main()
