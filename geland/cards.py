"""Responsive, compact release cards with collapsed notes."""
import tkinter as tk
from tkinter import ttk
from datetime import datetime, timezone, timedelta
from .layout import LayoutTask,wrap_label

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
        self.columnconfigure(0,weight=1,uniform='cards' if columns==2 else '')
        self.columnconfigure(1,weight=1 if columns==2 else 0,uniform='cards' if columns==2 else '')

class ReleaseCard(ttk.Frame):
    def __init__(self,parent,release,components,variable,select,state=None):
        self.release=release
        super().__init__(parent,style='Panel.TFrame',padding=(13,11))
        header=ttk.Frame(self,style='FlatPanel.TFrame');header.pack(fill='x')
        self.title=ttk.Radiobutton(header,style='Panel.TRadiobutton',text=release['id'],variable=variable,value=release['id'],command=select)
        self.title.pack(side='left',anchor='w')
        if state:ttk.Label(header,text=state,style='Panel.TLabel',foreground='#e3998e' if ('下架' in state or '撤回' in state or '失敗' in state) else '#96c595' if '上架' in state else '#d1b579',font=('Microsoft JhengHei UI',9,'bold')).pack(side='right',padx=(8,0))
        self.author=ttk.Label(self,text='作者 · '+(release.get('author') or '授權作者'),style='Panel.TLabel',foreground='#d1b579',font=('Microsoft JhengHei UI',10),wraplength=220)
        self.author.pack(anchor='w',pady=(5,5))
        names='、'.join(components.get(cid,{}).get('name',cid) for cid in release.get('components',{}))
        stamp=release.get('published_at') or release.get('created') or 0
        date=(('上架 ' if release.get('published_at') else '提交 ')+datetime.fromtimestamp(stamp,timezone(timedelta(hours=8))).strftime('%Y/%m/%d %H:%M:%S UTC+8')) if stamp else ''
        self.meta=ttk.Label(self,text='  ·  '.join(x for x in (date,names) if x),style='Panel.TLabel',foreground='#aca99f',font=('Microsoft JhengHei UI',9),wraplength=220)
        self.meta.pack(anchor='w')
        self.note=ttk.Label(self,text=release.get('notes') or '沒有發布備註。',style='Panel.TLabel',foreground='#e9e3d7',font=('Microsoft JhengHei UI',10),wraplength=220)
        self.actions=ttk.Frame(self,style="FlatPanel.TFrame");self.actions.pack(fill="x",pady=(8,0))
        self.toggle=ttk.Button(self.actions,text='備註 ▾',style='CardAction.TButton',width=10,command=self.toggle_note);self.toggle.pack(side='right',padx=(8,0))
        def width_changed(width):
            width=max(160,width-28)
            wrap_label(self.meta,width);wrap_label(self.author,width)
            if self.note.winfo_manager():wrap_label(self.note,width)
        self.resize_layout=LayoutTask(self,width_changed)
        self.bind('<Configure>',lambda e:self.resize_layout.schedule(e.width))
    def toggle_note(self):
        wrap_label(self.note,max(160,self.winfo_width()-28))
        if self.note.winfo_manager():self.note.pack_forget();self.toggle.configure(text='備註 ▾')
        else:self.note.pack(fill='x',pady=(10,1));self.toggle.configure(text='收合 ▴')

    def add_files(self,catalog,choose):
        # Player cards browse files; the radio remains only in personal history.
        self.title.pack_forget()
        ttk.Label(self.title.master,text=self.release['id'],style='Panel.TLabel',font=('Microsoft JhengHei UI',11,'bold'),foreground='#e9e3d7',wraplength=220).pack(side='left',anchor='w')
        self.installed_badge=ttk.Label(self.title.master,style='Panel.TLabel',foreground='#96c595',font=('Microsoft JhengHei UI',9,'bold'))
        self.installed_badge.pack(side='right',padx=(8,0))
        self.selection_badge=ttk.Label(self,style='Panel.TLabel',foreground='#d1b579',font=('Microsoft JhengHei UI',9,'bold'))
        self.selection_badge.pack(anchor='e',pady=(3,0))
        self.file_body=ttk.Frame(self,style='FlatPanel.TFrame')
        ttk.Label(self.file_body,text='可安裝檔案',style='Panel.TLabel',foreground='#d1b579',font=('Microsoft JhengHei UI',10,'bold')).pack(anchor='w',pady=(9,3))
        self.file_variables=[];self.file_widgets=[]
        versions={v['id']:v for v in catalog['versions']}
        for cid,vid in self.release.get('components',{}).items():
            version=versions.get(vid);component=catalog['components'].get(cid)
            if not version or not component:continue
            name=component['target'].split('/')[-1]
            text=name+'\n'+version['version']+' / '+version['author']+' · '+f"{version['size']/1048576:.1f} MB"
            var=tk.BooleanVar(value=False)
            checkbox=ttk.Checkbutton(self.file_body,style='File.Panel.TCheckbutton',text=text,variable=var,command=lambda c=cid,v=vid,value=var:choose(c,v,value.get()))
            checkbox.pack(anchor='w',fill='x',pady=(5,5))
            if not component.get('publish_enabled',True) or version.get('withdrawn'):checkbox.state(['disabled'])
            self.file_variables.append((cid,vid,var));self.file_widgets.append(checkbox)
        self.toggle.pack_forget()
        self.note_heading=ttk.Label(self, text='更新備註',style='Panel.TLabel',foreground='#d1b579',font=('Microsoft JhengHei UI',10,'bold'))
        self.files_toggle=ttk.Button(self.actions,text=f'檔案與備註（{len(self.file_variables)}） ▾',style='CardAction.TButton',width=18,command=self.toggle_files)
        self.files_toggle.pack(side='left')
        available=[entry for entry,widget in zip(self.file_variables,self.file_widgets) if not widget.instate(['disabled'])]
        if len(available)>1:
            self.select_all=ttk.Button(self.actions,text='全選檔案',style='CardAction.TButton',command=lambda:choose(None,available,True))
            self.select_all.pack(side='left',padx=(8,0))

    def toggle_files(self):
        wrap_label(self.note,max(160,self.winfo_width()-28))
        if self.file_body.winfo_manager():
            self.file_body.pack_forget();self.note_heading.pack_forget();self.note.pack_forget()
            self.files_toggle.configure(text=f'檔案與備註（{len(self.file_variables)}） ▾')
        else:
            self.file_body.pack(fill='x',pady=(4,0))
            self.note_heading.pack(anchor='w',pady=(13,3));self.note.pack(fill='x',pady=(0,3))
            self.files_toggle.configure(text='收合內容 ▴')
