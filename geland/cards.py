"""Responsive, compact release cards with collapsed notes."""
import tkinter as tk
from tkinter import ttk
from datetime import datetime, timezone, timedelta

class CardGrid(ttk.Frame):
    def __init__(self,parent,**kw):
        super().__init__(parent,**kw);self.cards=[];self.columns=0;self.pending=None
        self.columnconfigure(0,weight=1,uniform='cards');self.columnconfigure(1,weight=1,uniform='cards')
        self.bind('<Configure>',lambda e:self.schedule())
    def schedule(self):
        if self.pending is None:self.pending=self.after_idle(self.reflow)
    def clear(self):
        for card in self.winfo_children():card.destroy()
        self.cards=[];self.columns=0
    def add(self,card):
        self.cards.append(card);self.columns=0;self.schedule()
    def reflow(self):
        self.pending=None
        if not self.winfo_exists():return
        columns=2 if self.winfo_width()>=680 else 1
        if columns==self.columns:return
        self.columns=columns
        for i,card in enumerate(self.cards):
            card.grid(row=i//columns,column=i%columns,sticky='new',padx=(0,10) if columns==2 and i%2==0 else 0,pady=(0,10))
        self.columnconfigure(1,weight=1 if columns==2 else 0)

class ReleaseCard(ttk.Frame):
    def __init__(self,parent,release,components,variable,select,state=None):
        super().__init__(parent,style='Panel.TFrame',padding=(13,11))
        header=ttk.Frame(self,style='FlatPanel.TFrame');header.pack(fill='x')
        self.title=ttk.Radiobutton(header,style='Panel.TRadiobutton',text=release['id'],variable=variable,value=release['id'],command=select)
        self.title.pack(side='left',anchor='w')
        if state:ttk.Label(header,text=state,style='Panel.TLabel',foreground='#aca99f',font=('Microsoft JhengHei UI',9)).pack(side='right',padx=(8,0))
        self.author=ttk.Label(self,text='作者 · '+(release.get('author') or '授權作者'),style='Panel.TLabel',foreground='#d1b579',font=('Microsoft JhengHei UI',10),wraplength=220)
        self.author.pack(anchor='w',pady=(7,3))
        names='、'.join(components.get(cid,{}).get('name',cid) for cid in release.get('components',{}))
        stamp=release.get('published_at') or release.get('created') or 0
        date=datetime.fromtimestamp(stamp,timezone(timedelta(hours=8))).strftime('%Y/%m/%d') if stamp else ''
        self.meta=ttk.Label(self,text='  ·  '.join(x for x in (date,names) if x),style='Panel.TLabel',foreground='#aca99f',font=('Microsoft JhengHei UI',9),wraplength=220)
        self.meta.pack(anchor='w')
        self.note=ttk.Label(self,text=release.get('notes') or '沒有發布備註。',style='Panel.TLabel',foreground='#e9e3d7',font=('Microsoft JhengHei UI',10),wraplength=220)
        self.toggle=ttk.Button(header,text='備註 ▾',style='Quiet.TButton',command=self.toggle_note);self.toggle.pack(side='right',padx=(8,0))
        def width_changed(e):
            width=max(160,e.width-28)
            if int(self.note.cget('wraplength'))!=width:
                self.note.configure(wraplength=width);self.meta.configure(wraplength=width);self.author.configure(wraplength=width)
        self.bind('<Configure>',width_changed)
    def toggle_note(self):
        if self.note.winfo_manager():self.note.pack_forget();self.toggle.configure(text='備註 ▾')
        else:self.note.pack(fill='x',pady=(10,1));self.toggle.configure(text='收合 ▴')
