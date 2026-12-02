"""Structured daily administration; privileged APIs remain authoritative."""
import copy
import json
from pathlib import Path
import time
import tkinter as tk
from tkinter import ttk,filedialog
from .core import require


def merge_tool(tools, value, editing_id=None):
    require(value['id'] and value['name'], '請填工具 ID 與名稱')
    require(editing_id is None or value['id']==editing_id, '既有工具 ID 不可變更')
    require(editing_id is not None or not any(t['id']==value['id'] for t in tools), '工具 ID 已存在，請先選取後編輯')
    result=[copy.deepcopy(t) for t in tools if t['id']!=value['id']]
    result.append(value)
    return sorted(result,key=lambda t:(t['order'],t['id']))


class AdminForms(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent);self.app=app;self.tool_id=None;self.authors=[];self.manager_file=None
        self.kind=tk.StringVar(value='工具入口')
        top=ttk.Frame(self);top.pack(fill='x',pady=(0,10))
        ttk.Label(top,text='管理項目',foreground='#d1b579').pack(side='left',padx=(0,10))
        chooser=ttk.Combobox(top,textvariable=self.kind,values=['工具入口','發布審核','作者權限','元件設定','程式本體發布'],state='readonly',width=20);chooser.pack(side='left');chooser.bind('<<ComboboxSelected>>',lambda e:self.show())
        self.canvas=tk.Canvas(self,bg='#11151b',highlightthickness=0)
        bar=ttk.Scrollbar(self,orient='vertical',command=self.canvas.yview);bar.pack(side='right',fill='y')
        self.canvas.configure(yscrollcommand=bar.set);self.canvas.pack(fill='both',expand=True)
        self.content=ttk.Frame(self.canvas);window=self.canvas.create_window(0,0,window=self.content,anchor='nw')
        self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(window,width=e.width))
        self.content.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.frames={k:ttk.Frame(self.content) for k in ['工具入口','發布審核','作者權限','元件設定','程式本體發布']}
        self.build_tools();self.build_reviews();self.build_authors();self.build_components();self.build_manager();self.show()
    def show(self):
        for frame in self.frames.values():frame.pack_forget()
        self.frames[self.kind.get()].pack(fill='both',expand=True)
        self.canvas.yview_moveto(0)
    def btn(self,parent,label,action):return self.app.button(parent,label,action)
    def fields(self,parent,definitions):
        form=ttk.Frame(parent);form.pack(fill='x');form.columnconfigure(0,weight=1);form.columnconfigure(1,weight=1)
        variables={}
        for i,(key,label,default) in enumerate(definitions):
            r,c=divmod(i,2);v=tk.StringVar(value=default);variables[key]=v
            ttk.Label(form,text=label,foreground='#d1b579').grid(row=r*2,column=c,sticky='w',padx=(0,12),pady=(5,3))
            ttk.Entry(form,textvariable=v,width=24).grid(row=r*2+1,column=c,sticky='ew',padx=(0,12),pady=(0,5))
        return variables
    def build_tools(self):
        f=self.frames['工具入口']
        self.tools_tree=ttk.Treeview(f,columns=('state','type','order'),show='tree headings',height=4)
        self.tools_tree.heading('#0',text='名稱');self.tools_tree.column('#0',width=240)
        for key,label,width in [('state','上架',75),('type','類型',90),('order','排序',65)]:
            self.tools_tree.heading(key,text=label);self.tools_tree.column(key,width=width,stretch=False)
        self.tools_tree.pack(fill='x');self.tools_tree.bind('<<TreeviewSelect>>',lambda e:self.select_tool())
        self.tool_vars=self.fields(f,[('id','工具 ID',''),('name','名稱',''),('icon','圖示（文字或符號）','◆'),('version','版本',''),('url','HTTPS 網址／下載連結',''),('order','顯示順序','0'),('description','簡短介紹',''),('notes','備註','')])
        row=ttk.Frame(f);row.pack(fill='x',pady=8)
        self.tool_type=tk.StringVar(value='網頁 · 免下載');ttk.Combobox(row,textvariable=self.tool_type,values=['網頁 · 免下載','獨立程式 · 需下載'],state='readonly',width=22).pack(side='left',padx=(0,8))
        self.tool_active=tk.BooleanVar(value=True);ttk.Checkbutton(row,text='上架',variable=self.tool_active).pack(side='left')
        row=ttk.Frame(f);row.pack(fill='x',pady=5)
        self.btn(row,'新增工具',self.new_tool);self.btn(row,'儲存工具',self.save_tool);self.btn(row,'上架／下架',self.toggle_tool);self.btn(row,'重新整理',self.reload_tools)
        ttk.Label(f,text='下架會保留設定。其他工具不會隨漢化更新自動安裝。',foreground='#aca99f',wraplength=650).pack(anchor='w',pady=6)
        self.render_tools()
    def render_tools(self):
        self.tools_tree.delete(*self.tools_tree.get_children())
        for t in sorted((self.app.cat or {}).get('tools',[]),key=lambda t:t['order']):
            self.tools_tree.insert('', 'end',iid=t['id'],text=t['name'],values=('是' if t['active'] else '否','免下載' if t['type']=='web' else '需下載',t['order']))
    def reload_tools(self):
        def done(cat):self.app.cat=cat;self.render_tools();self.app.render_tools()
        self.app.job('讀取工具清單…',self.app.client.catalog,done)
    def new_tool(self):
        self.tool_id=None;self.tools_tree.selection_remove(self.tools_tree.selection())
        for key,v in self.tool_vars.items():v.set('0' if key=='order' else '◆' if key=='icon' else '')
        self.tool_active.set(True);self.tool_type.set('網頁 · 免下載')
    def select_tool(self):
        selected=self.tools_tree.selection()
        if not selected:return
        t=next(t for t in self.app.cat['tools'] if t['id']==selected[0]);self.tool_id=t['id']
        for key,v in self.tool_vars.items():v.set(t.get(key,''))
        self.tool_active.set(t['active']);self.tool_type.set('網頁 · 免下載' if t['type']=='web' else '獨立程式 · 需下載')
    def save_tool(self):
        value={key:v.get().strip() for key,v in self.tool_vars.items()};value['order']=int(value['order'])
        value.update(type='web' if self.tool_type.get().startswith('網頁') else 'download',active=self.tool_active.get())
        self.app.open_url_validate(value['url'])
        editing=self.tool_id
        def work():
            cat=self.app.client.catalog();payload=merge_tool(cat['tools'],value,editing)
            self.app.client.request('/configure',{'kind':'tools','payload':payload})
            return self.app.client.catalog()
        def done(cat):self.app.cat=cat;self.tool_id=value['id'];self.render_tools();self.app.render_tools()
        self.app.job('儲存工具設定…',work,done)
    def toggle_tool(self):
        require(self.tool_id,'請先選擇工具');self.tool_active.set(not self.tool_active.get());self.save_tool()
    def build_authors(self):
        f=self.frames['作者權限'];row=ttk.Frame(f);row.pack(fill='x',pady=6);self.btn(row,'讀取作者清單',self.load_authors)
        self.author_choice=tk.StringVar();box=ttk.Combobox(row,textvariable=self.author_choice,state='readonly',width=35);box.pack(side='left');box.bind('<<ComboboxSelected>>',lambda e:self.select_author());self.author_box=box
        self.author_vars=self.fields(f,[('uid','帳號代碼',''),('name','作者名稱',''),('expires','權限有效至（YYYY-MM-DD）','')])
        self.grant_components={};row=ttk.Frame(f);row.pack(fill='x',pady=8)
        for cid,c in self.app.cat['components'].items():
            v=tk.BooleanVar(value=False);self.grant_components[cid]=v;ttk.Checkbutton(row,text=c['name'],variable=v).pack(side='left',padx=(0,8))
        row=ttk.Frame(f);row.pack(fill='x');self.grant_flags={}
        for key,label in [('edit_notes','修改自身備註'),('withdraw','撤回自身版本'),('direct_publish','免審核發布'),('revoked','撤銷權限')]:
            v=tk.BooleanVar(value=False);self.grant_flags[key]=v;ttk.Checkbutton(row,text=label,variable=v).pack(side='left',padx=(0,6))
        row=ttk.Frame(f);row.pack(fill='x',pady=12);self.btn(row,'儲存作者權限',self.save_author)
        ttk.Label(f,text='新作者請先在「作者授權」產生一次性授權碼；此處管理已兌換的作者。',foreground='#aca99f',wraplength=650).pack(anchor='w')
    def load_authors(self):
        def done(data):
            self.authors=data['authors'];self.author_box['values']=[a['uid']+' · '+a['name'] for a in self.authors]
            if self.authors:self.author_choice.set(self.author_box['values'][0]);self.select_author()
            else:self.app.status.set('目前沒有已兌換授權的作者。')
        self.app.job('讀取作者權限…',lambda:self.app.client.request('/admin'),done)
    def select_author(self):
        uid=self.author_choice.get().split(' · ')[0];a=next(a for a in self.authors if a['uid']==uid)
        for key,v in self.author_vars.items():v.set(time.strftime('%Y-%m-%d',time.localtime(a['expires'])) if key=='expires' else a.get(key,''))
        for cid,v in self.grant_components.items():v.set(cid in a['components'])
        for key,v in self.grant_flags.items():v.set(a.get(key,False))
    def save_author(self):
        uid=self.author_vars['uid'].get().strip();require(any(a['uid']==uid for a in self.authors),'請先讀取並選擇作者')
        expiry=int(time.mktime(time.strptime(self.author_vars['expires'].get().strip(),'%Y-%m-%d')))+86399
        grant={'name':self.author_vars['name'].get().strip(),'expires':expiry,'components':[cid for cid,v in self.grant_components.items() if v.get()],**{key:v.get() for key,v in self.grant_flags.items()}}
        require(grant['name'] and grant['components'],'請填作者名稱並選擇至少一個元件')
        self.app.job('更新作者授權…',lambda:self.app.client.request('/grant',{'uid':uid,'grant':grant}),lambda _:self.load_authors())
    def build_components(self):
        f=self.frames['元件設定'];self.component_choice=tk.StringVar()
        self.component_box=ttk.Combobox(f,textvariable=self.component_choice,values=list(self.app.cat['components']),state='readonly',width=25);self.component_box.pack(anchor='w');self.component_box.bind('<<ComboboxSelected>>',lambda e:self.select_component())
        self.component_vars=self.fields(f,[('id','元件 ID',''),('name','名稱',''),('target','安裝目標（ge/*.ipf）',''),('unavailable_reason','尚未提供時的說明','')])
        self.component_enabled=tk.BooleanVar(value=False);ttk.Checkbutton(f,text='開放發布與安裝',variable=self.component_enabled).pack(anchor='w',pady=8)
        self.profile=None;self.component_editing=None
        row=ttk.Frame(f);row.pack(fill='x');self.btn(row,'新增元件',self.new_component);self.btn(row,'匯入已審查的驗證規則',self.import_profile);self.btn(row,'儲存元件',self.save_component)
        ttk.Label(f,text='既有安裝目標不可變更。新元件必須先有經審查的 IPF 規則，不能任意覆蓋 IES、語系或遊戲 EXE。',foreground='#aca99f',wraplength=650).pack(anchor='w',pady=8)
    def new_component(self):
        self.component_editing=None;self.profile=None;self.component_choice.set('');self.component_enabled.set(False)
        for v in self.component_vars.values():v.set('')
    def select_component(self):
        cid=self.component_choice.get();c=self.app.cat['components'][cid];self.component_editing=cid;self.profile=c.get('ipf_profile')
        for key,v in self.component_vars.items():v.set(cid if key=='id' else c.get(key,''))
        self.component_enabled.set(c.get('publish_enabled',True))
    def import_profile(self):
        path=filedialog.askopenfilename(title='選擇已審查的元件規則 JSON',filetypes=[('元件規則','*.json')])
        if not path:return
        data=json.loads(Path(path).read_text('utf-8-sig'));self.profile=data.get('ipf_profile',data)
        require(self.profile.get('format')=='ge-obfuscated-zip-v1' and self.profile.get('entries'),'規則格式無效')
        self.app.status.set('已載入元件驗證規則；儲存時仍會由伺服器驗證。')
    def save_component(self):
        values={k:v.get().strip() for k,v in self.component_vars.items()};cid=values.pop('id')
        require(cid and values['name'],'請填元件 ID 與名稱')
        require(not self.component_editing or cid==self.component_editing,'既有元件 ID 不可變更')
        require(not self.component_enabled.get() or self.profile,'開放元件前須先匯入經審查的驗證規則')
        profile=copy.deepcopy(self.profile);enabled=self.component_enabled.get();editing=self.component_editing
        def work():
            cat=self.app.client.catalog();components=cat['components']
            require(editing or cid not in components,'元件 ID 已存在')
            old=components.get(cid,{})
            require(not old or values['target']==old['target'],'既有元件安裝目標不可變更')
            components[cid]={**old,**values,'publish_enabled':enabled}
            if profile:components[cid]['ipf_profile']=profile
            if not old:components[cid]['admin_approved']=True
            self.app.client.request('/configure',{'kind':'components','payload':components});return self.app.client.catalog()
        def done(cat):self.app.cat=cat;self.component_box['values']=list(cat['components']);self.component_editing=cid;self.app.render_components()
        self.app.job('驗證並儲存元件…',work,done)
    def build_manager(self):
        f=self.frames['程式本體發布'];self.manager_vars=self.fields(f,[('version','程式內建版本（例如 0.3.0）','')])
        row=ttk.Frame(f);row.pack(fill='x',pady=8);self.btn(row,'選擇管理器 EXE',self.pick_manager)
        self.manager_label=ttk.Label(f,text='尚未選擇 EXE',foreground='#aca99f',wraplength=650);self.manager_label.pack(anchor='w',pady=8)
        row=ttk.Frame(f);row.pack(fill='x');self.btn(row,'上傳並發布本體更新',self.publish_manager)
        ttk.Label(f,text='檔案會先由伺服器與 GitHub Actions 驗證，再加入簽章更新清單。版本必須與 EXE 內建版本一致。',foreground='#aca99f',wraplength=650).pack(anchor='w',pady=10)
    def pick_manager(self):
        path=filedialog.askopenfilename(filetypes=[('Windows EXE','*.exe')])
        if path:self.manager_file=Path(path);self.manager_label.configure(text=str(path))
    def publish_manager(self):
        from .updater import check_exe,version_key
        require(self.manager_file and self.manager_file.is_file(),'請先選擇管理器 EXE')
        version=self.manager_vars['version'].get().strip();require(version_key(version),'版本格式不正確')
        check_exe(self.manager_file);require(self.manager_file.stat().st_size<=90*1024*1024,'EXE 超過上傳大小限制')
        path=self.manager_file
        def work():
            upload=self.app.client.request('/upload/manager/exe',raw=path.read_bytes())
            return self.app.client.request('/configure',{'kind':'manager_update','payload':{'version':version,'sha256':upload['sha256']}})
        self.app.job('上傳並提交程式本體更新…',work,lambda _:self.app.status.set('已提交本體更新，請至歷史管理查看驗證與發布狀態。'))

    def build_reviews(self):
        f=self.frames['發布審核']
        ttk.Label(f,text='待審核的作者提交',foreground='#d1b579',font=('Microsoft JhengHei UI',12,'bold')).pack(anchor='w',pady=(6,10))
        ttk.Label(f,text='此處只處理提交審核；自己的已發布版本請到「歷史管理」編輯。',foreground='#aca99f',wraplength=650).pack(anchor='w',pady=(0,10))
        self.btn(f,'重新整理待審核清單',self.load_reviews).pack_configure(anchor='w',side='top')
        self.review_list=ttk.Frame(f);self.review_list.pack(fill='x',pady=10)
        self.render_reviews()
    def load_reviews(self):
        def done(rows):
            self.app.publications=rows;self.render_reviews()
        self.app.job('讀取待審核提交…',lambda:self.app.client.request('/publications'),done)
    def render_reviews(self):
        for child in self.review_list.winfo_children():child.destroy()
        rows=[r for r in self.app.publications if r['status']=='awaiting_review']
        if not rows:ttk.Label(self.review_list,text='目前沒有待審核的提交。',foreground='#aca99f').pack(anchor='w',pady=10)
        for record in rows:
            card=ttk.Frame(self.review_list,style='Panel.TFrame',padding=14);card.pack(fill='x',pady=(0,10))
            ttk.Label(card,text=record['id'],style='Panel.TLabel',foreground='#d1b579').pack(anchor='w')
            ttk.Label(card,text='作者：'+(record.get('author') or '授權作者'),style='Panel.TLabel',foreground='#aca99f').pack(anchor='w',pady=6)
            ttk.Label(card,text=record.get('notes') or '未填發布備註',style='Panel.TLabel',wraplength=650).pack(fill='x',pady=(0,8))
            row=ttk.Frame(card,style='FlatPanel.TFrame');row.pack(fill='x')
            self.btn(row,'核准發布',lambda rid=record['id']:self.review_action(rid,'approve'))
            self.btn(row,'撤回提交',lambda rid=record['id']:self.review_action(rid,'withdraw'))
    def review_action(self,rid,action):
        self.app.job('處理作者提交…',lambda:self.app.client.request('/release',{'id':rid,'action':action}),lambda _:self.load_reviews())
