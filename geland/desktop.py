"""Compact native Windows UI. Background jobs never touch Tk widgets."""
import json
import os
from pathlib import Path
import queue
import re
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import webbrowser
from urllib.parse import urlsplit
from . import __version__
from .cards import CardGrid, ReleaseCard
from .layout import LayoutTask,wrap_label
from .selection import choose_file, release_installation, local_installation
from .client import Client, APIError
from .core import Installer, SafetyError, atomic_json, discover_games, game_running, import_bundle, read_json, resolve, file_hash, require

BG, PANEL, SURFACE, GOLD, BORDER, TEXT, MUTED = "#11151b", "#1a2029", "#212833", "#d1b579", "#78613e", "#e9e3d7", "#aca99f"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GEland · 漢化管理器")
        available_width = max(600, self.winfo_screenwidth() - 60)
        available_height = max(480, self.winfo_screenheight() - 100)
        self.geometry(f"{min(1060, available_width)}x{min(820, available_height)}")
        self.minsize(min(790, available_width), min(540, available_height))
        self.configure(bg=BG)
        self.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(self); style.theme_use("clam")
        style.configure(".", background=PANEL, foreground=TEXT, font=("Microsoft JhengHei UI", 11), bordercolor="#3b414c", fieldbackground=BG)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG)
        style.configure("Gold.TLabel", foreground=GOLD, font=("Georgia", 23))
        style.configure("TButton", background="#272821", foreground="#e6c98d", padding=(12, 7), borderwidth=1, relief="solid")
        style.configure("Primary.TButton", background="#c4a770", foreground="#15181c", font=("Microsoft JhengHei UI", 10, "bold"))
        style.map("Primary.TButton", background=[("active", "#dfc38a")])
        style.configure("Panel.TFrame", background=PANEL, bordercolor="#3b414c", relief="solid", borderwidth=1)
        style.configure("Panel.TLabel", background=PANEL)
        style.configure("Section.TLabel", foreground="#e0c89b", font=("Microsoft JhengHei UI", 11, "bold"))
        style.map("TButton", background=[("active", BORDER)], foreground=[("disabled", MUTED)])
        style.configure("TNotebook", background=BG, borderwidth=0, bordercolor=BG, lightcolor=BG, darkcolor=BG, relief="flat")
        style.layout("TNotebook", [("Notebook.client", {"sticky": "nswe", "border": 0})])
        style.layout("Main.TNotebook.Tab", [])
        style.layout("Nav.TButton", [("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})])
        style.configure("TSeparator", background="#343b45", bordercolor="#343b45", lightcolor="#343b45", darkcolor="#343b45")
        style.configure("Nav.TButton", background=BG, foreground=MUTED, borderwidth=0, relief="flat", padding=(18, 9), font=("Microsoft JhengHei UI", 11))
        style.map("Nav.TButton", background=[("active", PANEL)])
        style.configure("Active.Nav.TButton", foreground=GOLD, background=BG)
        style.configure("Horizontal.TProgressbar", troughcolor=BG, background=GOLD, bordercolor=BG, lightcolor=BG, darkcolor=BG, borderwidth=0, thickness=2)
        style.configure("TNotebook.Tab", padding=(24, 10), background=BG, borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", SURFACE)], foreground=[("selected", GOLD)])
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, rowheight=30)
        style.configure("Treeview.Heading", background=SURFACE, foreground=GOLD)
        style.map("Treeview", background=[("selected", BORDER)])
        style.configure("TEntry", fieldbackground=BG, foreground=TEXT, insertcolor=TEXT, padding=(10, 7), bordercolor="#50535a", lightcolor=BG, darkcolor=BG)
        style.configure("TCombobox", fieldbackground=BG, background=BG, foreground=TEXT, arrowcolor=MUTED, padding=(9, 6), bordercolor="#50535a", lightcolor=BG, darkcolor=BG)
        style.map("TCombobox", fieldbackground=[("readonly", BG), ("disabled", PANEL)], foreground=[("disabled", MUTED), ("readonly", TEXT)], selectbackground=[("readonly", BG)], selectforeground=[("readonly", TEXT)])
        style.configure("TCheckbutton", background=BG, foreground=TEXT, indicatorbackground=BG, indicatorforeground=GOLD, padding=(0, 4))
        style.map("TCheckbutton", background=[("active", BG), ("disabled", BG)], foreground=[("disabled", MUTED)], indicatorbackground=[("selected", GOLD), ("disabled", PANEL)])
        from .rounded_theme import install as install_rounded_theme
        install_rounded_theme(self, style)
        self.option_add("*TCombobox*Listbox.background", SURFACE)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.queue = queue.Queue(); self.busy = False; self.cat = None; self.user = None; self.bundle = None
        self.login_cancel = threading.Event(); self.publish_component_vars = {}
        self.auth_pending = False; self.auth_linking = False; self.auth_providers = set(); self.auth_checked = False
        self.account_code = tk.StringVar(value="尚未登入")
        self.install_choices = {}; self.file_selection_vars=[]
        self.component_vars = {}; self.override_vars = {}; self.component_boxes = {}; self.version_ids = {}; self.publications = []
        config_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "client-config.json"
        self.client = Client(read_json(config_path, {}))
        self.preferences_path = self.client.home / "preferences.json"
        self.preferences = read_json(self.preferences_path, {})
        self.remember_login = tk.BooleanVar(value=self.preferences.get("remember_login", True))
        if self.remember_login.get(): self.client.restore_session()
        self.path_var = tk.StringVar(value=self.preferences.get("game_path", ""))
        self.status = tk.StringVar(value="準備就緒 · 請選擇遊戲目錄並檢查版本")
        self.release_var = tk.StringVar(); self.author_var = tk.StringVar(value="全部作者")
        assets = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "assets"
        self.brand_image = tk.PhotoImage(file=str(assets / "brand.png"))
        self.window_image = tk.PhotoImage(file=str(assets / "geland.png"))
        self.iconphoto(True, self.window_image)
        header = ttk.Frame(self, padding=(22, 12)); header.pack(fill="x")
        ttk.Label(header, image=self.brand_image).pack(side="left", padx=(0, 12))
        brand = ttk.Frame(header); brand.pack(side="left")
        ttk.Label(brand, text="GEland", style="Gold.TLabel").pack(anchor="w")
        ttk.Label(brand, text="THE PIONEER'S ARCHIVE", foreground=MUTED, font=("Georgia", 8)).pack(anchor="w")
        from .update_badge import update_icon
        self.update_icon=update_icon(self)
        self.update_notice = ttk.Button(header, text="有新版", image=self.update_icon, compound="left", style="Update.TButton", command=self.guard(self.manager_update))
        self.identity = ttk.Label(header, text="玩家免登入", foreground=MUTED); self.identity.pack(side="right")
        ttk.Label(header, text="漢化管理器  /  " + __version__, foreground=MUTED).pack(side="right", padx=20)
        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")
        self.navigation = ttk.Frame(self, padding=(24, 0)); self.navigation.pack(fill="x")
        self.nav_buttons = {}
        self.tabs = ttk.Notebook(self, style="Main.TNotebook"); self.tabs.pack(fill="both", expand=True, padx=22)
        self.tabs.bind("<<NotebookTabChanged>>", self.sync_navigation)
        self.scroll_pages = []
        self.player = self.add_scroll_page("漢化管理")
        self.tools = self.add_scroll_page("其他工具")
        self.settings = self.add_scroll_page("設定")
        self.bind("<MouseWheel>", self.scroll_page_wheel, add="+")
        self.build_player(); self.build_settings(); self.render_tools()
        self.update_auth_controls()
        self.sync_navigation()
        self.progress = ttk.Progressbar(self, mode="indeterminate", style="Horizontal.TProgressbar")
        self.status_label = ttk.Label(self, textvariable=self.status, wraplength=1000, foreground=GOLD, padding=(24, 10))
        self.status_label.pack(side="bottom", fill="x", before=self.tabs)
        self.status_layout=LayoutTask(self.status_label,lambda width:wrap_label(self.status_label,max(200,width-48)))
        self.status_label.bind("<Configure>",lambda e:self.status_layout.schedule(e.width))
        result_path = self.client.home / "updates" / "result.json"
        result = read_json(result_path, {})
        if result:
            self.status.set("程式更新完成：" + result.get("version", "") + " · 已於原位置重新啟動" if result.get("ok") else "更新未完成：" + result.get("message", "已保留原程式"))
            result_path.unlink(missing_ok=True)
        self.after(100, self.drain)
        self.after(200, self.enable_file_drop)
        if self.client.base:
            self.after(250, self.refresh)
        self.maintenance_running=False;self.maintenance_queue=queue.Queue();self.shortcut_notice=None
        if getattr(sys,'frozen',False) and '--smoke-test' not in sys.argv:
            self.after(1800,self.start_maintenance)

    def start_maintenance(self,repair_shortcut=False):
        if not getattr(sys,'frozen',False) or self.maintenance_running:return
        executable=Path(sys.executable).absolute()
        if executable.is_relative_to(self.client.home/'updates'):return
        self.maintenance_running=True
        def work():
            result={}
            try:
                from .update_cleanup import cleanup_updates
                result['cleanup']=cleanup_updates(self.client.home,self.client.config,executable)
            except Exception as exc:result['cleanup_error']=str(exc)
            if os.environ.get('GELAND_DISABLE_DESKTOP_SHORTCUT')!='1':
                try:
                    from .shortcut import ensure_shortcut
                    result['shortcut']=ensure_shortcut(executable,self.client.home,__version__,initial_only=not repair_shortcut)
                except Exception as exc:result['shortcut_error']=str(exc)
            try:atomic_json(self.client.home/'maintenance-last.json',{'version':__version__,'time':time.time(),**result})
            except Exception:pass
            self.maintenance_queue.put(result)
        threading.Thread(target=work,daemon=True).start()
        def poll():
            try:result=self.maintenance_queue.get_nowait()
            except queue.Empty:self.after(100,poll);return
            self.maintenance_running=False
            if result.get('shortcut',{}).get('notice'):
                self.show_shortcut_notice('桌面捷徑已建立' if result['shortcut']['status']=='created' else '桌面捷徑已備妥','之後可從桌面「'+Path(result['shortcut']['path']).stem+'」開啟，捷徑指向目前程式位置。')
            elif result.get('shortcut_error'):
                self.show_shortcut_notice('桌面捷徑尚未建立','可繼續使用程式，或在設定按「建立／修復桌面捷徑」重試。',False)
            if result.get('cleanup',{}).get('pending_jobs') and not getattr(self,'maintenance_retried',False):
                self.maintenance_retried=True;self.after(15000,self.start_maintenance)
        self.after(100,poll)

    def show_shortcut_notice(self,title,message,acknowledge=True):
        if self.shortcut_notice is not None and self.shortcut_notice.winfo_exists():self.shortcut_notice.destroy()
        frame=ttk.Frame(self,style='Panel.TFrame',padding=(14,9));self.shortcut_notice=frame
        frame.pack(fill='x',padx=22,pady=(5,7),before=self.tabs);frame.columnconfigure(0,weight=1)
        body=ttk.Frame(frame,style='FlatPanel.TFrame');body.grid(row=0,column=0,sticky='ew')
        ttk.Label(body,text=title,style='Panel.TLabel',foreground=GOLD,font=('Microsoft JhengHei UI',10,'bold')).pack(anchor='w')
        text=ttk.Label(body,text=message,style='Panel.TLabel',foreground=TEXT,font=('Microsoft JhengHei UI',9),wraplength=600);text.pack(anchor='w',pady=(3,0))
        def dismiss():
            if acknowledge:
                from .shortcut import acknowledge_notice
                acknowledge_notice(self.client.home,sys.executable)
            frame.destroy()
        button=ttk.Button(frame,text='知道了',command=dismiss);button.grid(row=0,column=1,padx=(14,0))
        def fit(event):
            width=max(160,event.width-button.winfo_reqwidth()-56)
            if int(text.cget('wraplength'))!=width:text.configure(wraplength=width)
        frame.bind('<Configure>',fit)
        def record_notice():
            try:atomic_json(self.client.home/'desktop-notice-shown.json',{'version':__version__,'time':time.time(),'mapped':bool(frame.winfo_exists() and frame.winfo_ismapped()),'shortcut_ready':acknowledge})
            except Exception:pass
        self.after_idle(record_notice)

    def add_scroll_page(self, title, notebook=None):
        notebook = self.tabs if notebook is None else notebook
        page = ttk.Frame(notebook)
        canvas = tk.Canvas(page, background=BG, highlightthickness=0, borderwidth=0)
        gutter=ttk.Frame(page,width=12);gutter.pack(side='right',fill='y');gutter.pack_propagate(False)
        bar = ttk.Scrollbar(gutter, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="both", expand=True)
        content = ttk.Frame(canvas, padding=12)
        window = canvas.create_window(0, 0, window=content, anchor="nw")
        def layout_scroll():
            region=canvas.bbox('all')
            if tuple(canvas.tk.splitlist(canvas.cget('scrollregion'))) != tuple(str(n) for n in (region or ())):canvas.configure(scrollregion=region)
            needed = content.winfo_reqheight() > canvas.winfo_height()
            if needed and not bar.winfo_manager():
                bar.pack(side="right", fill="y")
            elif not needed and bar.winfo_manager():
                bar.pack_forget(); canvas.yview_moveto(0)
        scroll_task=LayoutTask(content,layout_scroll)
        def resized(event=None):scroll_task.schedule()
        def layout_wrap():
            width=max(200,canvas.winfo_width()-32)
            def wrap(widget):
                if isinstance(widget,(CardGrid,ReleaseCard)) or getattr(widget,'owns_wrapping',False):return
                for child in widget.winfo_children():
                    if isinstance(child, ttk.Label) and int(float(child.cget("wraplength") or 0)) > 0:
                        wrap_label(child,width)
                    wrap(child)
            wrap(content)
            resized()
        wrap_task=LayoutTask(canvas,layout_wrap)
        def width_changed(event):
            if int(float(canvas.itemcget(window,'width')))!=event.width:
                canvas.itemconfigure(window,width=event.width)
                wrap_task.schedule()
            resized()
        content.bind("<Configure>", resized)
        canvas.bind("<Configure>", width_changed)
        notebook.add(page, text=title)
        self.scroll_pages.append((page, canvas, content))
        return content

    def scroll_page_wheel(self, event):
        # Let native dropdowns/text boxes keep their own wheel behavior.
        if isinstance(event.widget, (ttk.Combobox, tk.Text, ttk.Treeview)):
            return
        if hasattr(self,"history_canvas") and self.history_canvas.winfo_exists():
            widget=event.widget
            while widget is not None:
                if widget in (self.history_list,self.history_canvas):
                    if self.history_list.winfo_reqheight()>self.history_canvas.winfo_height():
                        self.history_canvas.yview_scroll(-1 if event.delta>0 else 1,"units");return "break"
                    break
                widget=getattr(widget,"master",None)
        for page, canvas, content in self.scroll_pages:
            widget = event.widget
            while widget is not None:
                if widget in (content, canvas):
                    if content.winfo_reqheight() > canvas.winfo_height():
                        canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
                        return "break"
                    return
                widget = getattr(widget, "master", None)

    def sync_navigation(self, event=None):
        selected = self.tabs.select()
        current = set(self.tabs.tabs())
        for tab_id in list(self.nav_buttons):
            if tab_id not in current:
                self.nav_buttons.pop(tab_id)[0].destroy()
        for tab_id in self.tabs.tabs():
            if tab_id not in self.nav_buttons:
                group = ttk.Frame(self.navigation); group.pack(side="left", padx=(0, 12))
                button = ttk.Button(group, text=self.tabs.tab(tab_id, "text"), style="Nav.TButton", command=lambda t=tab_id: self.tabs.select(t))
                button.pack()
                line = tk.Frame(group, height=2, bg=BG); line.pack(fill="x")
                self.nav_buttons[tab_id] = (group, button, line)
            _, button, line = self.nav_buttons[tab_id]
            button.configure(style="Active.Nav.TButton" if tab_id == selected else "Nav.TButton")
            line.configure(bg=GOLD if tab_id == selected else BG)

    def close(self):
        if self.busy:
            self.status.set("作業進行中，請等待驗證或檔案復原完成再關閉。")
            return
        atomic_json(self.preferences_path, {"game_path": self.path_var.get(), "remember_login": self.remember_login.get()})
        self.destroy()

    def destroy(self):
        # Tcl callbacks from a destroyed root must not leak into later test roots.
        try:
            for identifier in self.tk.call("after", "info"):
                self.tk.call("after", "cancel", identifier)
        except tk.TclError:
            pass
        super().destroy()

    def job(self, label, function, done=lambda result: None):
        if self.busy:
            self.status.set("請等待目前作業完成。")
            return
        self.busy = True; self.status.set(label)
        self.progress.pack(side="bottom", fill="x", padx=24, pady=(3, 0), before=self.tabs)
        self.progress.start(12)
        self.update_auth_controls()
        def work():
            try:
                result = function()
                self.queue.put((True, result, done))
            except Exception as exc:
                self.queue.put((False, str(exc), done))
        threading.Thread(target=work, daemon=False).start()

    def drain(self):
        try:
            while True:
                ok, result, done = self.queue.get_nowait()
                self.busy = False; self.progress.stop(); self.progress.pack_forget()
                if ok:
                    self.status.set("作業完成")
                    try:
                        done(result)
                    except Exception as exc:
                        self.auth_pending = False
                        self.status.set(str(exc))
                else:
                    self.auth_pending = False
                    self.status.set("操作停止：" + result)
                self.update_auth_controls()
        except queue.Empty:
            pass
        self.after(100, self.drain)

    def button(self, parent, text, command, **kw):
        b = ttk.Button(parent, text=text, command=self.guard(command)); b.pack(side="left", padx=(0, 10), pady=kw.pop("pady", 3), **kw)
        return b

    def guard(self, fn):
        def call():
            if self.busy:
                self.status.set("請等待目前作業完成。")
                return
            try:
                fn()
            except Exception as exc:
                self.status.set("操作停止：" + str(exc))
        return call

    def build_player(self):
        self.player_options_toggle=self.button(self.player,"遊戲目錄與版本篩選 ▾",self.toggle_player_options)
        self.player_options_toggle.pack_configure(side="top",anchor="w",pady=(0,10))
        self.player_options=ttk.Frame(self.player)
        hero = tk.Canvas(self.player_options, height=86, bg="#171d25", highlightthickness=0)
        hero.pack(fill="x", pady=(0, 12))
        hero_edges=[hero.create_polygon(0,0,0,0,0,0,0,0,outline='#34332f',fill='') for _ in range(2)]
        hero_heading=hero.create_text(0,19,text='GRANADO ESPADA  ·  LOCALIZATION',fill=GOLD,font=('Georgia',9))
        hero_title=hero.create_text(0,49,text='漢 化 版 本 管 理',fill='#e8d5ae',font=('PMingLiU',24))
        hero_left=hero.create_line(0,79,0,79,fill=BORDER);hero_diamond=hero.create_text(0,79,text='◆',fill=GOLD,font=('Georgia',11));hero_right=hero.create_line(0,79,0,79,fill=BORDER)
        def draw_hero(event):
            w=event.width
            for item,x in zip(hero_edges,(0,w)):hero.coords(item,x-110,0,x,-110,x+110,0,x,110)
            hero.coords(hero_heading,w/2,19);hero.coords(hero_title,w/2,49);hero.coords(hero_left,w/2-125,79,w/2-18,79);hero.coords(hero_diamond,w/2,79);hero.coords(hero_right,w/2+18,79,w/2+125,79)
        hero.bind("<Configure>", draw_hero)
        controls = ttk.Frame(self.player_options, style="Panel.TFrame", padding=16); controls.pack(fill="x", pady=(0, 15))
        # Bounded author field; the useful path and release fields receive remaining width.
        controls.columnconfigure(0, weight=1)
        controls.columnconfigure(1, weight=2)
        ttk.Label(controls, text="遊戲安裝目錄", style="Panel.TLabel", foreground=GOLD).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        path = ttk.Frame(controls, style="FlatPanel.TFrame", borderwidth=0); path.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ttk.Entry(path, textvariable=self.path_var).pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.button(path, "選擇目錄", self.choose_path); self.button(path, "自動偵測", self.discover)
        ttk.Label(controls, text="依作者篩選下方版本", style="Panel.TLabel", foreground=GOLD).grid(row=2, column=0, sticky="w", pady=(0, 6))
        ttk.Label(controls, text="快速展開版本", style="Panel.TLabel", foreground=GOLD).grid(row=2, column=1, sticky="w", pady=(0, 6))
        self.author_box = ttk.Combobox(controls, textvariable=self.author_var, state="readonly", width=16)
        self.author_box.grid(row=3, column=0, sticky="ew", padx=(0, 14))
        self.author_box.bind("<<ComboboxSelected>>", lambda e: self.render_releases())
        releases = ttk.Frame(controls, style="FlatPanel.TFrame", borderwidth=0); releases.grid(row=3, column=1, sticky="ew")
        self.release_box = ttk.Combobox(releases, textvariable=self.release_var, state="readonly", width=23)
        self.release_box.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.release_box.bind("<<ComboboxSelected>>", self.guard_event(lambda e:self.open_release(self.release_var.get())))
        self.button(releases, "重新整理漢化版本", self.refresh)
        ttk.Label(controls,text="篩選或快速展開不會加入待安裝；勾選檔案才會加入，並不會立即下載。",style="Panel.TLabel",foreground=MUTED,font=("Microsoft JhengHei UI",9),wraplength=700).grid(row=4,column=0,columnspan=2,sticky="w",pady=(7,0))
        self.release_cards = CardGrid(self.player)
        local_tools=ttk.Frame(self.player);self.player_local_tools=local_tools;local_tools.pack(fill="x",pady=(0,10))
        self.build_label=ttk.Label(local_tools,text="本機狀態尚未讀取",foreground=MUTED,font=("Microsoft JhengHei UI",9));self.build_label.pack(side="left",padx=(0,10))
        self.button(local_tools,"讀取本機狀態",self.inspect_game)
        self.button(local_tools,"原廠還原 ▾",self.toggle_restore_panel)
        self.restore_panel=ttk.Frame(self.player,style="Panel.TFrame",padding=12)
        self.restore_component_vars={}
        self.restore_options=ttk.Frame(self.restore_panel,style="FlatPanel.TFrame");self.restore_options.pack(fill="x")
        self.button(self.restore_panel,"還原勾選元件",self.restore)
        self.install_panel=ttk.Frame(self.player,style="Panel.TFrame",padding=14)
        self.install_panel.pack(fill="x",pady=(0,14))
        heading = ttk.Frame(self.install_panel,style="FlatPanel.TFrame"); heading.pack(fill="x", pady=(0, 7))
        ttk.Label(heading, text="待安裝元件", style="Panel.TLabel", foreground=GOLD, font=("Microsoft JhengHei UI",11,"bold")).pack(side="left")
        self.cart_count=ttk.Label(heading,text="0 個檔案",style="Panel.TLabel",foreground=MUTED);self.cart_count.pack(side="right")
        self.component_frame = ttk.Frame(self.install_panel,style="FlatPanel.TFrame"); self.component_frame.pack(fill="x")
        ttk.Label(self.component_frame, text="尚未加入檔案 · 請在下方版本展開內容挑選。", style="Panel.TLabel", foreground=MUTED).pack(anchor="w", pady=12)
        self.install_summary=ttk.Label(self.install_panel,style="Panel.TLabel",foreground=MUTED,wraplength=700,font=("Microsoft JhengHei UI",9))
        self.install_summary.pack(fill="x",pady=(8,3))
        row = ttk.Frame(self.install_panel,style="FlatPanel.TFrame"); row.pack(fill="x", pady=(8, 0))
        self.install_button=self.button(row, "安裝選定檔案", self.install);self.install_button.configure(style="Primary.TButton");self.install_button.state(["disabled"])
        self.cart_actions=row
        self.clear_install_button=self.button(row,"清空待安裝",self.clear_install_selection);self.clear_install_button.state(["disabled"])
        ttk.Label(row, text="未勾選的元件會保留", style="Panel.TLabel", foreground=MUTED, font=("Microsoft JhengHei UI", 9)).pack(side="right")
        self.versions_heading=ttk.Label(self.player,text="可選版本 · 展開檔案挑選",style="Section.TLabel")
        self.versions_heading.pack(anchor="w",pady=(14,8))
        self.release_cards.pack(fill="x",pady=(0,14))

    def toggle_player_options(self):
        if self.player_options.winfo_manager():
            self.player_options.pack_forget();self.player_options_toggle.configure(text="遊戲目錄與版本篩選 ▾")
        else:
            self.player_options.pack(fill="x",before=self.player_local_tools,pady=(0,8))
            self.player_options_toggle.configure(text="收合遊戲目錄與版本篩選 ▴")

    def choose_path(self):
        path = filedialog.askdirectory(title="選擇包含 ge 資料夾的遊戲根目錄")
        if path:
            self.path_var.set(path)
            if self.cat:
                self.inspect_game()

    def discover(self):
        def done(paths):
            if paths:
                self.path_var.set(paths[0]); self.status.set("找到：" + "；".join(paths))
            else:
                self.status.set("未找到 Steam 遊戲目錄，請手動選擇遊戲根目錄。")
        self.job("搜尋遊戲安裝目錄…", discover_games, done)

    def refresh(self):
        def work():
            user = None
            if self.client.token:
                try: user = self.client.request("/me")
                except APIError as exc:
                    if exc.status != 401: raise
                    self.client.forget_session(); self.client.token = ""
            cat = self.client.catalog()
            publications = self.client.request("/publications") if user else []
            health = self.client.request("/health")
            return cat, publications, health, user
        def done(result):
            cat, self.publications, health, user = result
            self.auth_providers = set(health.get("providers", [])); self.auth_checked = True
            self.update_auth_controls()
            self.cat = cat
            self.apply_publication_defaults()
            self.render_update_notice()
            authors = sorted({r["author"] for r in cat["releases"] if not r["withdrawn"]})
            self.author_box["values"] = ["全部作者"] + authors
            if self.author_var.get() not in ["全部作者"] + authors:self.author_var.set("全部作者")
            self.render_releases(); self.render_tools()
            self.status.set("可信版本清單已更新 · 版本依發布時間由新到舊排列")
            if user:
                self.logged_in(user); self.render_release_admin()
            elif self.user and not self.client.token:
                self.clear_local_login()
        self.job("下載並驗證版本清單…", work, done)

    def render_releases(self):
        if not self.cat:
            return
        releases = [r for r in sorted(self.cat["releases"], key=lambda r: (r.get("published_at", 0), r["id"]), reverse=True) if not r["withdrawn"] and (self.author_var.get() == "全部作者" or r["author"] == self.author_var.get())]
        self.release_box["values"] = [r["id"] for r in releases]
        ids = [r["id"] for r in releases]
        if self.release_var.get() not in ids:
            self.release_var.set(ids[0] if ids else "")
        self.release_cards.clear();self.file_selection_vars=[]
        for release in releases:
            def choose(rid=release["id"]):
                self.release_var.set(rid);self.render_components()
            card=ReleaseCard(self.release_cards,release,self.cat["components"],self.release_var,choose)
            card.add_files(self.cat,lambda cid,vid,checked:self.guard(lambda:self.pick_install_file(cid,vid,checked))())
            self.file_selection_vars.extend(card.file_variables)
            self.release_cards.add(card)
        self.render_components()

    def open_release(self,rid):
        card=next((card for card in self.release_cards.cards if card.release['id']==rid),None)
        require(card is not None,'請先選擇可瀏覽的版本')
        self.release_var.set(rid)
        if not card.file_body.winfo_manager():card.toggle_files()
        self.render_components()
        self.status.set('已展開 '+rid+'；勾選檔案才會加入待安裝')
        def locate():
            if not card.winfo_exists():return
            _,canvas,content=next(p for p in self.scroll_pages if p[2] is self.player)
            top=card.winfo_rooty()-content.winfo_rooty()
            canvas.yview_moveto(max(0,top-12)/max(1,content.winfo_reqheight()))
        self.after_idle(locate)

    def installed_state(self):
        if not self.path_var.get():
            return {"components": {}}
        try:
            return local_installation(Installer(self.path_var.get(), self.cat, allow_unregistered=True))
        except Exception:
            return {"components": {}}

    def render_components(self):
        if not self.cat:return
        for child in self.component_frame.winfo_children():child.destroy()
        self.component_vars={};self.override_vars={};self.component_boxes={};self.version_ids={}
        self.cart_file_labels={};self.cart_remove_buttons={};self.cart_invalid=[]
        local=self.installed_state();installed=local['components']
        self.build_label.configure(text=('原廠版本：'+local['build']+' · 已識別 '+str(len(installed))+' 個元件') if local.get('build') else '本機版本尚未識別')
        versions={v['id']:v for v in self.cat['versions']}
        if not self.install_choices:
            ttk.Label(self.component_frame,text='尚未加入檔案 · 請在下方版本展開內容挑選。',style='Panel.TLabel',foreground=MUTED,padding=(0,12)).pack(anchor='w')
        for cid,vid in self.install_choices.items():
            component=self.cat['components'].get(cid);version=versions.get(vid)
            valid=bool(component and version and version['component']==cid and not version.get('withdrawn') and component.get('publish_enabled',True))
            if not valid:self.cart_invalid.append(cid)
            self.component_vars[cid]=tk.BooleanVar(value=True)
            label=(version['version']+' / '+version['author']) if version else '版本已不可用'
            self.override_vars[cid]=tk.StringVar(value=label);self.version_ids[cid]={label:vid}
            row=ttk.Frame(self.component_frame,style='FlatPanel.TFrame');row.pack(fill='x',pady=7)
            row.owns_wrapping=True;row.columnconfigure(0,weight=1)
            info=ttk.Frame(row,style='FlatPanel.TFrame');info.grid(row=0,column=0,sticky='ew')
            name=Path(component['target']).name if component else cid
            title=ttk.Label(info,text=name,style='Panel.TLabel',foreground=TEXT,font=('Microsoft JhengHei UI',11,'bold'),wraplength=300);title.pack(anchor='w')
            self.cart_file_labels[cid]=title
            state='已是此版本，將略過下載' if installed.get(cid)==vid else '已加入待安裝' if valid else '版本已下架或不可用，請移除'
            metadata=ttk.Label(info,text=label+'  ·  '+state,style='Panel.TLabel',foreground=MUTED if valid else '#e3998e',wraplength=400,font=('Microsoft JhengHei UI',9));metadata.pack(anchor='w',pady=(3,0))
            button=ttk.Button(row,text='移除',style='Quiet.TButton',command=self.guard(lambda c=cid:self.remove_install_file(c)));button.grid(row=0,column=1,padx=(12,0));self.cart_remove_buttons[cid]=button
            def fit(event,text=metadata,heading=title,remove=button):
                width=max(120,event.width-remove.winfo_reqwidth()-24)
                if int(text.cget('wraplength'))!=width:text.configure(wraplength=width);heading.configure(wraplength=width)
            row.bind('<Configure>',fit)
        self.render_restore_options(installed)
        self.sync_install_selection(installed)

    def remove_install_file(self,cid):
        self.install_choices.pop(cid,None);self.render_components()

    def clear_install_selection(self):
        self.install_choices.clear();self.render_components()

    def toggle_restore_panel(self):
        if self.restore_panel.winfo_manager():self.restore_panel.pack_forget()
        else:self.restore_panel.pack(fill='x',pady=(0,12),before=self.install_panel);self.render_restore_options(self.installed_state()['components'])

    def render_restore_options(self,installed):
        previous={cid:var.get() for cid,var in self.restore_component_vars.items()}
        for child in self.restore_options.winfo_children():child.destroy()
        self.restore_component_vars={}
        ttk.Label(self.restore_options,text='原廠還原 · 與待安裝清單分開操作',style='Panel.TLabel',foreground=GOLD).pack(anchor='w',pady=(0,7))
        if not installed:ttk.Label(self.restore_options,text='尚未辨識到可還原的已安裝元件。',style='Panel.TLabel',foreground=MUTED).pack(anchor='w')
        for cid in installed:
            var=tk.BooleanVar(value=previous.get(cid,True));self.restore_component_vars[cid]=var
            ttk.Checkbutton(self.restore_options,text=self.cat['components'][cid]['name'],style='Panel.TCheckbutton',variable=var).pack(side='left',padx=(0,14))

    def guard_event(self,callback):
        return lambda event:self.guard(lambda:callback(event))()

    def pick_install_file(self,cid,vid,checked):
        if cid is None:
            updated=dict(self.install_choices)
            for component,version,_ in vid:choose_file(self.cat,updated,component,version)
            self.install_choices=updated;self.render_components();self.status.set('已加入此版本全部可用檔案；同檔名只保留一個版本');return
        if checked:
            try:old=choose_file(self.cat,self.install_choices,cid,vid)
            except Exception:self.sync_install_selection();raise
            self.render_components();self.status.set('已改選此檔案版本' if old and old!=vid else '已加入待安裝')
        elif self.install_choices.get(cid)==vid:self.remove_install_file(cid)

    def sync_install_selection(self,installed=None):
        if installed is None:installed=self.installed_state()['components']
        selected={cid:self.install_choices.get(cid) for cid,var in self.component_vars.items() if var.get()}
        for cid,vid,var in self.file_selection_vars:var.set(selected.get(cid)==vid)
        for card in self.release_cards.cards:
            marker=release_installation(card.release,installed)
            card.installed_badge.configure(text=marker,foreground=GOLD if marker.startswith('◐') else '#96c595')
            count=sum(selected.get(cid)==vid for cid,vid in card.release.get('components',{}).items())
            card.selection_badge.configure(text=f"✓ 已選 {count} 項" if count else "")
        versions={v['id']:v for v in self.cat['versions']}
        size=sum(versions[vid]['size'] for vid in selected.values() if vid in versions)
        self.cart_count.configure(text=f'{len(selected)} 個檔案')
        self.install_summary.configure(text=f'合計約 {size/1048576:.1f} MB' if selected else '')
        if selected:self.install_summary.pack(fill='x',pady=(6,0),before=self.cart_actions)
        else:self.install_summary.pack_forget()
        self.clear_install_button.state(['!disabled'] if selected else ['disabled'])
        self.install_button.state(['!disabled'] if selected and not self.cart_invalid else ['disabled'])

    def require_catalog(self):
        require(self.cat is not None, "版本清單尚未載入，請稍候或重新連線；不需要先檢查目前安裝版本")
        require(self.path_var.get(), "請選擇遊戲目錄")

    def inspect_game(self):
        self.require_catalog()
        root, cat = self.path_var.get(), self.cat

        def work():
            installer = Installer(root, cat, allow_unregistered=True)
            return local_installation(installer), installer.unregistered, (installer.home / "journal.json").is_file()

        def done(result):
            state, unregistered, pending = result
            label = "原廠版本尚未登錄" if unregistered else "原廠版本：" + state["build"]
            self.build_label.configure(text=f'{label}　｜　已安裝元件：{len(state["components"])}')
            self.render_components()
            if pending:
                self.status.set("偵測到先前未完成的安裝，下次安裝或還原時會先回復。")
            elif unregistered:
                self.status.set("已讀取本機狀態。原廠版本尚未登錄，仍可選取漢化後確認安裝。")

        self.job("讀取本機版本與安裝狀態…", work, done)

    def install(self):
        self.require_catalog()
        require(not self.cart_invalid,"請先移除已不可用的待安裝檔案")
        selected = [c for c, v in self.component_vars.items() if v.get()]
        require(selected, "請至少選擇一個元件")
        overrides = {cid: self.version_ids[cid].get(self.override_vars[cid].get()) for cid in selected}
        root, rid = self.path_var.get(), self.release_var.get()
        def prepare():
            latest = self.client.catalog()
            active = [r for r in latest["releases"] if not r.get("withdrawn")]
            base = next((r for r in active if r["id"] == rid), active[-1] if active else None)
            require(base, "目前沒有可安裝版本")
            installer = Installer(root, latest, allow_unregistered=True)
            versions = {v["id"]: v for v in latest["versions"]}
            mismatches = []
            for cid in selected:
                vid = overrides.get(cid, base["components"].get(cid))
                version = versions.get(vid)
                require(version and version["component"] == cid and not version.get("withdrawn"), "選取的元件已不可用")
                if installer.build not in version["game_builds"]:
                    mismatches.append(vid)
            unknown_pids = []
            require(not game_running(installer.root, unknown_pids=unknown_pids),
                    "選定目錄的遊戲正在執行，請完全關閉後再安裝")
            return installer.build, base["id"], mismatches, installer.unregistered, unknown_pids

        def confirm(result):
            build, release_id, mismatches, unregistered, unknown_pids = result
            warnings = []
            if unknown_pids:
                pids = ", ".join(map(str, unknown_pids))
                warnings.append(f"Windows 無法辨識同名遊戲程序的路徑（PID {pids}）。請先確定選定目錄的遊戲已完全關閉。")
            if unregistered:
                warnings.append("原廠版本尚未登錄。會先備份目前檔案，但無法確認它們是原廠版本。")
            if mismatches:
                warnings.append("所選漢化尚未驗證支援目前的遊戲版本。安裝後可能有缺字、介面異常或無法進入遊戲。")
            if warnings and not messagebox.askyesno(
                "確認安裝漢化", "\n\n".join(warnings + ["確定要安裝嗎？"]),
                parent=self, default="no",
            ):
                self.status.set("已取消安裝。")
                return

            def work():
                installer = Installer(root, self.client.catalog(), allow_unregistered=True,
                                      allowed_unknown_pids=unknown_pids)
                require(installer.build == build, "確認後遊戲版本已變更，請重新選擇安裝")
                changed = installer.install(release_id, selected, self.client.fetch, overrides,
                                            allowed_build_mismatches=mismatches)
                return changed, installer.state().get("external_components", {})

            self.job("驗證檔案、備份後安裝…", work, done)

        def done(result):
            changed, external = result
            message = f"安裝完成，更新 {len(changed)} 個元件；未勾選元件已保留。"
            if selected == ["map"] and "text" in external:
                message = f"安裝完成，更新 {len(changed)} 個元件；已保留外部文字漢化（版本未識別）。"
            self.render_components()
            self.status.set(message)

        self.job("檢查遊戲版本與選取的漢化…", prepare, confirm)

    def restore(self):
        self.require_catalog()
        root = self.path_var.get(); selected = [c for c, v in self.restore_component_vars.items() if v.get()]
        require(selected, "請選擇要還原的元件")
        def done(changed):
            self.render_components(); self.status.set("已還原 " + str(len(changed)) + " 個相容原廠元件。")
        self.job("檢查原廠備份並還原…", lambda: Installer(root, self.client.catalog()).restore(selected), done)

    def render_tools(self):
        for child in self.tools.winfo_children():
            child.destroy()
        ttk.Label(self.tools, text="GEland 其他工具", foreground=GOLD, font=("Microsoft JhengHei UI", 15)).pack(anchor="w", pady=(0, 12))
        from .service import MARKET
        tools = self.cat.get("tools", []) if self.cat else [MARKET]
        for tool in sorted(tools, key=lambda t: t["order"]):
            if not tool["active"]:
                continue
            row = ttk.Frame(self.tools, padding=(0, 7)); row.pack(fill="x")
            ttk.Label(row, text=tool.get("icon", "◆") + "  " + tool["name"], foreground=GOLD).pack(side="left")
            ttk.Label(row, text="  " + tool.get("version", "") + (" · 免下載" if tool["type"] == "web" else " · 需下載"), foreground=MUTED).pack(side="left")
            button = ttk.Button(row, text="開啟" if tool["type"] == "web" else "下載", command=self.guard(lambda t=tool: self.open_url(t["url"]))); button.pack(side="right")
            ttk.Label(self.tools, text=tool["description"] + "  " + tool.get("notes", ""), foreground=MUTED, wraplength=730).pack(anchor="w", pady=(0, 8))

    def open_url_validate(self, url):
        p = urlsplit(url)
        require(p.scheme == "https" and p.hostname and not p.username and not p.password, "只允許 HTTPS 網址")
        return url

    def open_url(self, url):
        webbrowser.open(self.open_url_validate(url))

    def build_settings(self):
        ttk.Label(self.settings, text="帳號與作者授權", style="Section.TLabel").pack(anchor="w", pady=(2, 8))
        ttk.Label(self.settings, text="一般玩家免登入；發布與管理功能於授權後顯示。", foreground=MUTED).pack(anchor="w", pady=(0, 12))
        self.auth_status = ttk.Label(self.settings, text="○ 未登入 · 玩家模式", foreground=MUTED, font=("Microsoft JhengHei UI", 12, "bold"))
        self.auth_status.pack(anchor="w", pady=(0, 8))
        ttk.Checkbutton(self.settings,text="記住登入（Windows 帳號加密，最長 30 天）",variable=self.remember_login,command=self.guard(self.change_remember_login)).pack(anchor="w",pady=(0,8))
        row = ttk.Frame(self.settings); row.pack(fill="x")
        self.login_buttons = {provider: self.button(row, title + " 登入", lambda p=provider: self.login(p)) for provider, title in (("discord", "Discord"), ("google", "Google"))}
        self.logout_button = self.button(row, "登出", self.logout)
        self.cancel_login_button = ttk.Button(row, text="取消登入", command=self.cancel_login)
        self.cancel_login_button.pack(side="left")
        row = ttk.Frame(self.settings); row.pack(fill="x", pady=(8, 8))
        ttk.Label(row, text="新增登入方式", foreground=MUTED).pack(side="left", padx=(0, 12))
        self.link_buttons = {provider: self.button(row, "綁定 " + title, lambda p=provider: self.login(p, True)) for provider, title in (("discord", "Discord"), ("google", "Google"))}
        ttk.Label(self.settings, text="登入：進入你的帳號。綁定：登入後新增另一種登入方式，共用原有權限與發布紀錄。", foreground=MUTED, wraplength=700, font=("Microsoft JhengHei UI", 10)).pack(anchor="w", pady=(0, 10))
        profile = ttk.Frame(self.settings); profile.pack(fill="x", pady=(0, 12))
        ttk.Label(profile, text="發布暱稱", foreground=GOLD).pack(side="left", padx=(0, 10))
        self.nickname_var = tk.StringVar()
        ttk.Entry(profile, textvariable=self.nickname_var, width=24).pack(side="left", padx=(0, 8))
        self.button(profile, "儲存暱稱", self.save_nickname)
        ttk.Label(self.settings, text="變更暱稱後，你已發布與之後發布的版本都會顯示此名稱；帳號與權限維持不變。", foreground=MUTED, wraplength=700, font=("Microsoft JhengHei UI", 10)).pack(anchor="w", pady=(0, 12))
        fields = ttk.Frame(self.settings); fields.pack(fill="x")
        fields.columnconfigure(0, weight=1); fields.columnconfigure(1, weight=1)
        for col, title in enumerate(("帳號代碼", "一次性作者授權碼")):
            ttk.Label(fields, text=title, foreground=GOLD).grid(row=0, column=col, sticky="w", pady=(0, 5))
        ttk.Entry(fields, textvariable=self.account_code, state="readonly", width=28).grid(row=1, column=0, sticky="ew", padx=(0, 14))
        redeem = ttk.Frame(fields); redeem.grid(row=1, column=1, sticky="ew")
        self.code = ttk.Entry(redeem, width=22, show="•"); self.code.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.redeem_button = self.button(redeem, "兌換", self.redeem)
        ttk.Separator(self.settings).pack(fill="x", pady=18)
        row = ttk.Frame(self.settings); row.pack(fill="x")
        ttk.Label(row, text="管理器與更新", style="Section.TLabel").pack(side="left", padx=(0, 18))
        self.button(row, "檢查管理器更新", self.manager_update)
        self.shortcut_button=self.button(row,"建立／修復桌面捷徑",lambda:self.start_maintenance(True))
        if not getattr(sys,"frozen",False):self.shortcut_button.state(["disabled"])
        self.button(row, "開啟資料目錄", lambda: os.startfile(self.client.home))
        ttk.Label(self.settings, text="發布來源  ·  " + (self.client.base or "尚未部署"), foreground=MUTED, wraplength=700).pack(anchor="w", pady=(14, 6))
        ttk.Label(self.settings, text="版本清單簽章驗證  ·  下載完整性檢查  ·  安裝前自動備份", foreground=GOLD).pack(anchor="w", pady=(0, 6))
        ttk.Label(self.settings, text="本版僅提供文字漢化，中文地圖尚未製作。未知遊戲版本會停止安裝。", foreground=MUTED, wraplength=700).pack(anchor="w")

    def update_auth_controls(self):
        if not hasattr(self, "login_buttons"):
            return
        idle = not self.busy and not self.auth_pending
        self.render_update_notice()
        for provider, button in self.login_buttons.items():
            available = provider in self.auth_providers
            title = "Discord" if provider == "discord" else "Google"
            button.configure(text=title + (" 登入" if available else " · 未啟用" if self.auth_checked else " · 檢查中"), state="normal" if idle and not self.user and available else "disabled")
            linked = bool(self.user and provider in self.user.get("providers", []))
            self.link_buttons[provider].configure(text=title + " 已綁定" if linked else "綁定 " + title, state="normal" if idle and self.user and available and not linked else "disabled")
        self.logout_button.configure(state="normal" if idle and self.user else "disabled")
        self.cancel_login_button.configure(state="normal" if self.auth_pending and not self.login_cancel.is_set() else "disabled")
        self.redeem_button.configure(state="normal" if idle and self.user else "disabled")
        self.code.configure(state="normal" if idle and self.user else "disabled")
        if self.auth_pending:
            text = "◌ 正在綁定登入方式" if self.auth_linking else "◌ 等待瀏覽器登入"
            if self.login_cancel.is_set(): text = "◌ 正在取消，請稍候"
            color = GOLD
        elif self.user:
            role = "最高管理者" if self.user["admin"] else self.user["grant"].get("name", "尚未取得作者授權")
            text, color = "● 已登入 · " + role, "#b8c99a"
        else:
            text, color = "○ 未登入 · 玩家模式", MUTED
        self.auth_status.configure(text=text, foreground=color)

    def change_remember_login(self):
        if self.remember_login.get(): self.client.remember_session()
        else: self.client.forget_session()
        atomic_json(self.preferences_path,{"game_path":self.path_var.get(),"remember_login":self.remember_login.get()})

    def cancel_login(self):
        if self.auth_pending:
            self.login_cancel.set()
            self.status.set("正在取消登入；已登入的帳號會保留。" if self.user else "正在取消登入，請稍候。")
            self.update_auth_controls()

    def login(self, provider, link=False):
        require(not self.busy and not self.auth_pending, "請等待目前作業完成")
        require(provider in self.auth_providers, "此登入服務尚未啟用")
        require(not link or self.user, "請先登入目前帳號再連結另一身分")
        require(link or not self.user, "請先登出目前帳號，或使用綁定新增登入方式")
        require(not link or provider not in self.user.get("providers", []), "此平台已綁定，不需要重複操作")
        self.auth_pending = True; self.auth_linking = link; self.login_cancel.clear()
        def done(result):
            flow, verifier = result
            if self.login_cancel.is_set():
                self.auth_pending = False; self.status.set("已取消登入"); return
            allowed = {"discord.com", "accounts.google.com"}
            require(urlsplit(flow["url"]).hostname in allowed, "登入網址來源無效")
            webbrowser.open(flow["url"])
            deadline = time.time() + 300
            def poll():
                while time.time() < deadline and not self.login_cancel.is_set():
                    response = self.client.request("/auth/poll", {"flow": flow["flow"], "verifier": verifier})
                    if response.get("token"):
                        session_client = Client(self.client.config, home=self.client.home)
                        session_client.token = response["token"]
                        if self.login_cancel.is_set():
                            session_client.request("/logout", {})
                            raise SafetyError("已取消登入")
                        return response["token"], session_client.request("/me")
                    self.login_cancel.wait(2)
                if self.login_cancel.is_set():
                    raise SafetyError("已取消登入")
                raise SafetyError("登入已逾時，請重新登入")
            def accepted(result):
                token, user = result
                if self.login_cancel.is_set():
                    def revoke():
                        client = Client(self.client.config, home=self.client.home); client.token = token
                        client.request("/logout", {})
                    self.auth_pending = False
                    self.job("取消登入…", revoke, lambda _: self.status.set("已取消登入"))
                    return
                self.client.token = token
                remember_failed=False
                if self.remember_login.get():
                    try: self.client.remember_session()
                    except Exception: self.remember_login.set(False);remember_failed=True
                self.logged_in(user)
                if remember_failed:self.status.set("登入成功，但 Windows 加密儲存失敗；本次僅保留到關閉程式。")
            self.job("請在瀏覽器完成登入，管理器會自動接收結果…", poll, accepted)
        self.job("建立安全登入流程…", lambda: self.client.start_login(provider, link), done)

    def save_nickname(self):
        require(self.user is not None, "請先登入作者帳號")
        nickname = self.nickname_var.get().strip()
        require(1 <= len(nickname) <= 40, "暱稱須為 1 至 40 字")
        self.job("儲存發布暱稱…", lambda: self.client.request("/profile", {"nickname": nickname}), lambda user: (self.logged_in(user), self.refresh()))

    def logged_in(self, user):
        self.auth_pending = False
        signature=(bool(user['admin']),tuple(sorted(user['grant'].get('components',[]))))
        if hasattr(self,'author_tab') and signature!=getattr(self,'author_role_signature',None):
            self.tabs.forget(self.author_tab);self.author_tab.destroy();del self.author_tab
            self.sync_navigation()
        self.author_role_signature=signature
        self.user = user
        self.nickname_var.set(user.get("nickname", user.get("grant", {}).get("name", "GEland" if user.get("admin") else "")))
        self.update_auth_controls()
        self.account_code.set(user["uid"])
        name = "最高管理者" if user["admin"] else user["grant"].get("name", "尚未授權的帳號")
        self.identity.configure(text=name)
        self.status.set("登入成功：" + name)
        if (user["admin"] or user["grant"].get("components")) and self.cat is None:
            self.refresh(); return
        if (user["admin"] or user["grant"].get("components")) and not hasattr(self, "author_tab"):
            self.author_tab = ttk.Frame(self.tabs, padding=12); self.tabs.add(self.author_tab, text="發布管理")
            self.sync_navigation()
            self.build_author()

    def clear_local_login(self):
        self.client.token = ""; self.user = None; self.identity.configure(text="玩家免登入")
        self.client.forget_session(); self.account_code.set("尚未登入")
        if hasattr(self, "author_tab"):
            self.tabs.forget(self.author_tab); self.author_tab.destroy(); del self.author_tab
        self.sync_navigation(); self.update_auth_controls()

    def logout(self):
        require(self.user is not None,"目前尚未登入")
        def work():
            try: self.client.request("/logout",{})
            except Exception: return False
            return True
        def done(revoked):
            self.clear_local_login()
            self.status.set("已登出 · 玩家模式" if revoked else "已清除本機登入；遠端撤銷失敗，伺服器登入將於期限到期後失效。")
        self.job("登出…",work,done)

    def redeem(self):
        code = self.code.get().strip()
        def work():
            self.client.request("/redeem", {"code": code})
            return self.client.request("/me")
        def done(user):
            self.code.delete(0, "end"); self.logged_in(user)
        self.job("兌換一次性授權碼…", work, done)

    def build_author(self):
        toolbar = ttk.Frame(self.author_tab); toolbar.pack(fill="x", pady=(0, 8))
        ttk.Label(toolbar, text="選擇發布檔案 → 填寫備註 → 發布", foreground=GOLD).pack(side="left", padx=(0, 18))
        self.button(toolbar, "其他管理 ▾", self.toggle_author_management)
        inner = ttk.Notebook(self.author_tab); inner.pack(fill="both", expand=True); self.author_inner = inner
        publish = self.add_scroll_page("發布版本",inner); publish_tab=inner.tabs()[0]
        history = self.add_scroll_page("歷史管理",inner)
        row = ttk.Frame(publish); row.pack(fill="x")
        self.button(row, "選擇發布檔案", self.pick_bundle)
        self.button(row, "清空", self.clear_import)
        self.bundle_label = ttk.Label(row, text="拖入 dictionary.ipf 或本次更新的元件", foreground=MUTED, wraplength=500); self.bundle_label.pack(side="left", padx=6)
        self.publish_component_frame = ttk.Frame(publish); self.publish_component_frame.pack(fill="x", pady=(6, 0))
        self.pub_vars = {k: tk.StringVar() for k in ("id", "base", "game_builds", "compatibility")}
        row = ttk.Frame(publish); row.pack(fill="x", pady=10)
        ttk.Label(row, text="發布版本", foreground=GOLD).pack(side="left", padx=(0, 10))
        ttk.Entry(row, textvariable=self.pub_vars['id'], width=25).pack(side="left", padx=(0, 12), pady=4)
        self.button(row, "進階設定 ▾", self.toggle_publish_advanced)
        self.pub_auto_label = ttk.Label(publish, foreground=MUTED, wraplength=700); self.pub_auto_label.pack(anchor="w", pady=(0, 8))
        self.pub_advanced = ttk.Frame(publish)
        for i,(key,label) in enumerate((("base","沿用版本"),("game_builds","適用遊戲版本"),("compatibility","相容群組"))):
            ttk.Label(self.pub_advanced,text=label,foreground=MUTED).grid(row=i,column=0,sticky="w",padx=(0,14),pady=7)
            ttk.Entry(self.pub_advanced,textvariable=self.pub_vars[key],width=36).grid(row=i,column=1,sticky="w",pady=7)
        self.pub_notes_heading=ttk.Label(publish,text="發布備註",foreground=GOLD);self.pub_notes_heading.pack(anchor="w")
        self.pub_notes=tk.Text(publish,height=4,bg=SURFACE,fg=TEXT,insertbackground=TEXT,relief="flat",wrap="word");self.pub_notes.pack(fill="x",pady=5)
        self.preview=tk.Text(publish,height=5,bg=BG,fg=MUTED,relief="flat",wrap="word");self.preview.pack(fill="x",pady=5)
        row=ttk.Frame(publish);row.pack(fill="x",pady=6)
        self.button(row,"預覽",self.preview_publish);self.button(row,"發布版本",self.publish).configure(style="Primary.TButton")
        self.publish_ready=None;self.extra_details=None
        self.apply_publication_defaults()
        header = ttk.Frame(history); header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="我的發布版本", style="Section.TLabel").pack(side="left", padx=(0, 16))
        self.button(header, "重新整理", self.refresh).pack_configure(side="right", padx=0)
        self.history_var = tk.StringVar()
        self.history_list_area=ttk.Frame(history)
        self.history_list_area.pack(fill="x",pady=(0,14))
        self.history_list=CardGrid(self.history_list_area)
        self.history_list.pack(fill="x")
        self.history_toggle=self.button(history,"編輯所選版本備註 ▾",self.toggle_history_editor)
        self.history_toggle.pack_configure(side="top",anchor="w",before=self.history_list_area,pady=(0,10))
        self.history_editor = ttk.Frame(history, style="Panel.TFrame", padding=16)
        self.history_title = ttk.Label(self.history_editor, text="選擇自己的版本以修改備註", style="Panel.TLabel", foreground=GOLD)
        self.history_title.pack(anchor="w", pady=(0, 10))
        self.history_notes = tk.Text(self.history_editor, height=5, bg=SURFACE, fg=TEXT, insertbackground=TEXT, relief="flat", wrap="word", padx=12, pady=10, font=("Microsoft JhengHei UI", 10))
        self.history_notes.pack(fill="x", pady=(0, 10))
        actions=ttk.Frame(self.history_editor, style="FlatPanel.TFrame"); actions.pack(fill="x")
        self.history_save=self.button(actions, "儲存此版本備註", lambda: self.act_release("notes"))
        self.history_save.configure(style="Primary.TButton")
        self.history_withdraw=self.button(actions, "下架此版本", lambda: self.act_release("withdraw"))
        self.history_delete=self.button(actions,"刪除此已下架版本",lambda:self.act_release("delete"))
        self.delete_confirmation=ttk.Frame(self.history_editor,style="FlatPanel.TFrame")
        self.delete_message=tk.StringVar()
        ttk.Label(self.delete_confirmation,textvariable=self.delete_message,style="Panel.TLabel",foreground="#e3998e",wraplength=650).pack(anchor="w",pady=(6,6))
        confirmation_actions=ttk.Frame(self.delete_confirmation,style="FlatPanel.TFrame");confirmation_actions.pack(fill="x")
        self.button(confirmation_actions,"確認刪除",lambda:self.act_release("delete",confirmed=True))
        self.button(confirmation_actions,"取消",self.delete_confirmation.pack_forget)
        if self.user["admin"]:
            self.build_admin(inner)
        self.render_release_admin()
        self.author_extra_tabs=[(tab,inner.tab(tab,'text')) for tab in inner.tabs() if tab!=publish_tab]
        for tab,_ in self.author_extra_tabs:inner.forget(tab)

    def toggle_author_management(self):
        visible=len(self.author_inner.tabs())>1
        for tab,title in self.author_extra_tabs:
            if visible:self.author_inner.forget(tab)
            else:self.author_inner.add(tab,text=title)

    def toggle_publish_advanced(self):
        if self.pub_advanced.winfo_manager():self.pub_advanced.pack_forget()
        else:self.pub_advanced.pack(fill="x",pady=(0,8),before=self.pub_notes_heading)

    def apply_publication_defaults(self,imported_version=None):
        if not self.cat or not hasattr(self,'pub_vars'):return
        from .publishing_defaults import publication_defaults
        defaults=publication_defaults(self.cat,self.user or {},self.path_var.get(),imported_version,reserved_ids=[p["id"] for p in self.publications])
        previous=getattr(self,'pub_automatic_defaults',{})
        for key,value in defaults.items():
            current=self.pub_vars[key].get()
            if not current or current==previous.get(key) or key=='id' and imported_version:self.pub_vars[key].set(value)
        self.pub_automatic_defaults=defaults
        self.pub_auto_label.configure(text="遊戲版本："+(self.pub_vars['game_builds'].get() or "純文字發布可留空")+"  ·  未更新元件自動沿用相容版本")

    def pick_bundle(self):
        paths=filedialog.askopenfilenames(title="選擇本次要發布的 IPF",filetypes=[("IPF／既有 ZIP","*.ipf *.zip")])
        if paths:self.import_paths(paths)

    def enable_file_drop(self):
        from .drop import enable_drop
        try:
            self.drop_binding = enable_drop(self, self.receive_drop)
        except OSError:
            self.drop_binding = None

    def receive_drop(self, paths):
        if not self.user or not hasattr(self, "author_tab"):
            self.status.set("拖放發布檔案需要先登入並取得作者授權。")
            return
        if self.busy:
            self.status.set("請等待目前作業完成再拖入檔案。")
            return
        self.tabs.select(self.author_tab)
        self.guard(lambda:self.import_paths(paths))()

    def import_path(self,path):
        return self.import_paths([path])

    def import_paths(self,paths):
        def done(bundle):
            previous = self.bundle or {"files": {}, "details": None, "version": None}
            self.bundle = {"files": {**previous["files"], **bundle["files"]}, "details": None, "version": bundle["version"] or previous["version"]}
            self.publish_ready = None
            self.bundle_label.configure(text="、".join(self.bundle["files"]))
            for child in self.publish_component_frame.winfo_children(): child.destroy()
            self.publish_component_vars = {}
            ttk.Label(self.publish_component_frame, text="本次更新：", foreground=GOLD).pack(side="left")
            for name in self.bundle["files"]:
                var = tk.BooleanVar(value=True); self.publish_component_vars[name] = var
                ttk.Checkbutton(self.publish_component_frame, text=name, variable=var).pack(side="left", padx=5)
            self.apply_publication_defaults(bundle["version"])
            self.status.set("匯入成功，僅辨識安裝 IPF；日期備存檔與 XLSX 不會裝入遊戲。")
        allowed = [Path(c["target"]).name for c in self.cat["components"].values()]
        def work():
            merged={"files":{},"details":None,"version":None}
            for path in paths:
                bundle=import_bundle(path,allowed)
                require(not set(merged['files']) & set(bundle['files']),"本次選取的檔案含重複元件")
                merged['files'].update(bundle['files']);merged['version']=bundle['version'] or merged['version']
            return merged
        self.job("檢查本次發布檔案…",work,done)

    def clear_import(self):
        self.bundle = None; self.extra_details = None; self.publish_ready = None; self.publish_component_vars = {}
        self.bundle_label.configure(text="尚未匯入")
        for child in self.publish_component_frame.winfo_children(): child.destroy()

    def pick_details(self):
        path = filedialog.askopenfilename(filetypes=[("修改明細", "*.xlsx")])
        if path:
            require(Path(path).stat().st_size <= 30 * 1024 * 1024, "修改明細過大")
            self.extra_details = Path(path).read_bytes(); self.publish_ready = None
            self.status.set("已附加修改明細：" + Path(path).name)

    def publish_request(self):
        require(self.bundle and self.cat, "請先選擇本次發布的 IPF")
        request = {k: v.get().strip() for k, v in self.pub_vars.items()}
        request["game_builds"] = [x.strip() for x in request["game_builds"].split(",") if x.strip()]
        request["notes"] = self.pub_notes.get("1.0", "end").strip()
        return request

    def preview_publish(self):
        r = self.publish_request()
        from .core import validate_ipf
        updates = {}
        for name, data in self.bundle["files"].items():
            if not self.publish_component_vars[name].get():
                continue
            cid = next((cid for cid, c in self.cat["components"].items() if Path(c["target"]).name == name), None)
            require(cid, "尚未登錄此元件")
            require(self.cat["components"][cid].get("publish_enabled", True), self.cat["components"][cid].get("unavailable_reason", "此元件尚未開放發布"))
            validate_ipf(data, self.cat["components"][cid])
            updates[cid] = data
        require(updates, "請勾選至少一個本次更新元件")
        base = next((x for x in self.cat["releases"] if x["id"] == r["base"]), None)
        require(not r["base"] or base and not base["withdrawn"], "沿用來源無效")
        require(r["id"], "請輸入發布版本")
        if not r["game_builds"]:
            require(set(updates) == {"text"} and (not base or set(base["components"]) <= {"text"}),
                    "含世界地圖或其他元件的發布需要填寫適用遊戲版本")
            r["compatibility"] = "unverified-text"
        else:
            require(r["compatibility"], "請填寫相容群組")
        lines = ["更新：" + self.cat["components"][cid]["name"] for cid in updates]
        if base:
            for cid, vid in base["components"].items():
                if cid not in updates:
                    v = next(v for v in self.cat["versions"] if v["id"] == vid)
                    require(not v["withdrawn"] and v["compatibility"] == r["compatibility"] and all(b in v["game_builds"] for b in r["game_builds"]), "沿用元件相容性不符")
                    lines.append("沿用：" + self.cat["components"][cid]["name"] + " / " + v["version"] + " / " + v["author"])
        lines.append("只發布本次更新的安裝檔案，不包含日期備存或修改明細。")
        self.preview.delete("1.0", "end"); self.preview.insert("1.0", "\n".join(lines))
        self.publish_ready = (r, updates)
        self.status.set("預覽完成，確認內容後可發布。伺服器會再次驗證權限與相容性。")

    def publish(self):
        self.preview_publish()
        r, updates = self.publish_ready
        details = None
        def work():
            r["updates"] = {cid: self.client.request("/upload/" + cid + "/ipf", raw=data)["sha256"] for cid, data in updates.items()}
            if details:
                r["details"] = self.client.request("/upload/" + next(iter(updates)) + "/xlsx", raw=details)["sha256"]
            return self.client.request("/publish", r)
        def done(result):
            self.status.set("已送出自動驗證；稍後按重新整理查看結果。" if result.get("pending_validation") else "已送審" if result["pending"] else "已正式發布：" + result["id"])
            self.after(500, self.refresh)
        self.job("上傳、驗證與發布元件…", work, done)

    def render_release_admin(self):
        if not self.cat or not hasattr(self, "history_list") or not self.history_list.winfo_exists() or not self.user:
            return
        self.history_list.clear()
        rows=[r for r in self.cat["releases"] if r["author_id"]==self.user["uid"]]
        rows.sort(key=lambda r:(r.get("published_at",0),r["id"]), reverse=True)
        self.history_records={r["id"]:r for r in rows}
        phases={"validating":"自動驗證中","awaiting_review":"待審核","publishing":"正在發布","failed":"發布失敗","withdrawn":"已撤回"}
        for publication in self.publications:
            if publication["status"] not in phases or publication["id"] in self.history_records:continue
            if publication["author_id"]!=self.user["uid"]:continue
            record={**publication,"pending":True,"notes":publication.get("notes", ""),"author":publication.get("author") or self.user.get("nickname"),"components":{},"phase":phases[publication["status"]]}
            rows.append(record); self.history_records[record["id"]]=record
        rows.sort(key=lambda r:(not r.get("pending",False),r.get("published_at",r.get("created",0)),r["id"]),reverse=True)
        for record in rows:
            state=record.get("phase") or ("● 已下架" if record.get("withdrawn") else "● 上架中")
            self.history_list.add(ReleaseCard(self.history_list,record,self.cat["components"],self.history_var,self.select_history_release,state))
        if not rows:
            ttk.Label(self.history_list,text="你尚未發布版本；發布後可在這裡選擇並修改備註。",foreground=MUTED).pack(anchor="w",pady=12)
        if self.history_var.get() not in self.history_records:self.history_var.set(rows[0]["id"] if rows else "")
        self.select_history_release()
        if hasattr(self,"admin_forms") and self.admin_forms.winfo_exists():self.admin_forms.render_reviews()

    def toggle_history_editor(self):
        if self.history_editor.winfo_manager():self.history_editor.pack_forget();self.history_toggle.configure(text="編輯所選版本備註 ▾")
        else:self.history_editor.pack(fill="x",pady=(8,12),before=self.history_list_area);self.history_toggle.configure(text="收合備註編輯 ▴")

    def select_history_release(self):
        self.delete_confirmation.pack_forget()
        record=self.history_records.get(self.history_var.get())
        self.history_title.configure(text=("修改備註 · "+record["id"]) if record else "選擇自己的版本以修改備註")
        self.history_notes.configure(state="normal");self.history_notes.delete("1.0","end")
        if record:self.history_notes.insert("1.0",record.get("notes") or "")
        own=bool(record and record["author_id"]==self.user["uid"])
        editable=bool(record and not record.get("pending") and (self.user["admin"] or own and self.user["grant"].get("edit_notes")))
        self.history_save.state(["!disabled"] if editable else ["disabled"])
        self.history_notes.configure(state="normal" if editable else "disabled")
        withdraw=bool(record and (self.user["admin"] or own and self.user["grant"].get("withdraw")) and not record.get("withdrawn"))
        self.history_withdraw.state(["!disabled"] if withdraw else ["disabled"])
        deletable=bool(record and own and record.get("withdrawn") and not record.get("pending") and (self.user["admin"] or self.user["grant"].get("withdraw")))
        self.history_delete.state(["!disabled"] if deletable else ["disabled"])

    def act_release(self, action,confirmed=False):
        rid=self.history_var.get();require(rid in self.history_records,"請選擇版本")
        require(self.history_records[rid]["author_id"]==self.user["uid"],"此頁只能管理自己發布的版本")
        if action=="delete":
            require(self.history_records[rid].get('withdrawn') and not self.history_records[rid].get('pending'),"請先下架此版本")
            if not confirmed:
                self.delete_message.set("確定刪除 "+rid+"？版本將從清單移除；刪除後你可重用此版號，共用檔案與必要稽核會保留。")
                self.delete_confirmation.pack(fill="x",pady=(8,0));return
        b={"id":rid,"action":action}
        if action=="notes":b["notes"]=self.history_notes.get("1.0","end-1c")
        self.job("儲存版本備註…" if action=="notes" else "更新版本狀態…",lambda:self.client.request("/release",b),lambda _:self.refresh())

    def build_admin(self, inner):
        from .admin_forms import AdminForms
        self.admin_forms = AdminForms(inner, self); inner.add(self.admin_forms, text="管理中心")
        tab = ttk.Frame(inner, padding=10); inner.add(tab, text="作者授權")
        row = ttk.Frame(tab); row.pack(fill="x")
        self.invite_name = tk.StringVar(); self.invite_days = tk.StringVar(value="7"); self.author_days = tk.StringVar(value="365")
        for label, var, width in (("作者名稱", self.invite_name, 20), ("兌換天數", self.invite_days, 6), ("權限天數", self.author_days, 6)):
            ttk.Label(row, text=label).pack(side="left", padx=4); ttk.Entry(row, textvariable=var, width=width).pack(side="left")
        row = ttk.Frame(tab); row.pack(fill="x", pady=10)
        self.invite_components = {}
        for cid, c in (self.cat or {"components": {}})["components"].items():
            v = tk.BooleanVar(value=True); self.invite_components[cid] = v
            ttk.Checkbutton(row, text=c["name"], variable=v).pack(side="left", padx=4)
        self.invite_flags = {}
        for key, label in (("edit_notes", "修改自身備註"), ("withdraw", "撤回自身版本"), ("direct_publish", "免審核發布")):
            v = tk.BooleanVar(value=False); self.invite_flags[key] = v
            ttk.Checkbutton(row, text=label, variable=v).pack(side="left", padx=4)
        row = ttk.Frame(tab); row.pack(fill="x")
        self.button(row, "產生一次性授權碼", self.create_invite)
        self.invite_output = ttk.Entry(row); self.invite_output.pack(side="left", fill="x", expand=True)
        advanced = ttk.Frame(inner, padding=10); inner.add(advanced, text="管理設定與稽核")
        ttk.Label(advanced, text="設定類型：tools／components／game_builds／grant。JSON 設定與稽核可直接讀取及儲存。", foreground=MUTED, wraplength=800).pack(anchor="w")
        row = ttk.Frame(advanced); row.pack(fill="x", pady=8)
        self.admin_kind = tk.StringVar(value="tools")
        ttk.Combobox(row, textvariable=self.admin_kind, values=["tools", "components", "game_builds", "grant", "manager_update"], state="readonly", width=18).pack(side="left", padx=4)
        self.button(row, "讀取設定", self.read_admin_settings); self.button(row, "儲存設定", self.save_admin_settings); self.button(row, "作者清單與稽核", self.read_audit)
        self.button(row, "上傳管理器 EXE", self.upload_manager)
        self.admin_text = tk.Text(advanced, bg=SURFACE, fg=TEXT, insertbackground=TEXT, relief="flat", wrap="none", font=("Consolas", 10)); self.admin_text.pack(fill="both", expand=True)

    def create_invite(self):
        b = {"name": self.invite_name.get().strip(), "redeem_by": int(time.time()) + int(self.invite_days.get()) * 86400, "expires": int(time.time()) + int(self.author_days.get()) * 86400, "components": [c for c, v in self.invite_components.items() if v.get()], **{k: v.get() for k, v in self.invite_flags.items()}}
        def done(result):
            self.invite_output.delete(0, "end"); self.invite_output.insert(0, result["code"])
            self.status.set("授權碼只顯示一次，請安全交付指定作者。")
        self.job("產生安全授權碼…", lambda: self.client.request("/invite", b), done)

    def read_admin_settings(self):
        require(self.cat, "請先重新整理版本清單")
        kind = self.admin_kind.get()
        value = self.cat.get(kind, {"uid": "作者 UID", "grant": {"name": "作者名稱", "expires": int(time.time()) + 86400, "components": ["text"], "edit_notes": True, "withdraw": True, "direct_publish": False, "revoked": False}})
        self.admin_text.delete("1.0", "end"); self.admin_text.insert("1.0", json.dumps(value, ensure_ascii=False, indent=2))

    def upload_manager(self):
        path = filedialog.askopenfilename(filetypes=[("管理器 EXE", "*.exe")])
        if not path:
            return
        def done(result):
            self.admin_kind.set("manager_update")
            self.admin_text.delete("1.0", "end")
            self.admin_text.insert("1.0", json.dumps({"version": "請填入新版本，例如 0.1.1", "sha256": result["sha256"]}, ensure_ascii=False, indent=2))
            self.status.set("EXE 已上傳；填寫版本後儲存，即可發布可信管理器更新。")
        def work():
            require(Path(path).stat().st_size <= 512 * 1024 * 1024, "EXE 過大")
            return self.client.request("/upload/manager/exe", raw=Path(path).read_bytes())
        self.job("上傳管理器 EXE…", work, done)

    def save_admin_settings(self):
        kind = self.admin_kind.get(); value = json.loads(self.admin_text.get("1.0", "end"))
        endpoint = "/grant" if kind == "grant" else "/configure"
        body = value if kind == "grant" else {"kind": kind, "payload": value}
        self.job("驗證並儲存管理設定…", lambda: self.client.request(endpoint, body), lambda _: self.refresh())

    def read_audit(self):
        def done(result):
            self.admin_text.delete("1.0", "end"); self.admin_text.insert("1.0", json.dumps(result, ensure_ascii=False, indent=2))
        self.job("讀取作者與操作稽核…", lambda: self.client.request("/admin"), done)

    @staticmethod
    def is_newer_manager(version):
        from .updater import newer
        return newer(version)

    def render_update_notice(self):
        update = (self.cat or {}).get("manager_update")
        if update and self.is_newer_manager(update.get("version")):
            self.update_notice.configure(text="新版 " + update["version"], state="disabled" if self.busy or self.auth_pending else "normal")
            if not self.update_notice.winfo_manager():
                self.update_notice.pack(side="right", padx=(12, 0), before=self.identity)
        else:
            self.update_notice.pack_forget()

    def manager_update(self):
        require(not self.auth_pending, "請先完成或取消登入")
        require(getattr(sys, "frozen", False), "一鍵更新僅適用免安裝 EXE；原始碼模式請使用 Git 更新")
        def work():
            from .updater import stage
            return stage(self.client, sys.executable, os.getpid())
        def done(plan):
            if not plan:
                self.status.set("目前已是最新版本。")
                return
            from .updater import launch_helper
            atomic_json(self.preferences_path, {"game_path": self.path_var.get(), "remember_login": self.remember_login.get()})
            helper=launch_helper(plan)
            nonce=read_json(plan)['nonce'];deadline=time.monotonic()+45
            self.busy=True;self.update_auth_controls()
            self.status.set("正在啟動已驗證的更新助手；目前視窗將在助手就緒後關閉…")
            def waiting():
                try: ready=read_json(plan.parent/'helper-ready.json',{})
                except (ValueError,OSError): ready={}
                if ready.get('nonce')==nonce:
                    self.status.set("更新助手已就緒，正在重新啟動…")
                    self.after(100,self.destroy)
                    return
                if helper.poll() is not None or time.monotonic()>deadline:
                    if helper.poll() is None:
                        import subprocess
                        subprocess.run(['taskkill','/PID',str(helper.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    self.busy=False;self.update_auth_controls()
                    result=read_json(self.client.home/'updates/result.json',{})
                    reason=result.get('message') if result.get('ok') is False else '助手啟動未完成'
                    self.status.set("更新停止，已保留目前程式："+str(reason))
                    return
                self.after(100,waiting)
            self.after(100,waiting)
        self.job("下載並驗證程式更新，完成後將自動重新啟動…", work, done)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--apply-self-update":
        from .updater import run_helper
        config_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "client-config.json"
        client = Client(read_json(config_path, {}))
        raise SystemExit(run_helper(sys.argv[2], client.config, client.home))
    if len(sys.argv) == 4 and sys.argv[1] == "--finish-self-update":
        from .updater import acknowledge
        app = App()
        def ready():
            try:
                acknowledge(sys.argv[2], sys.argv[3], app.client.home)
                app.status.set("程式本體更新完成。")
            except Exception as exc:
                atomic_json(Path(sys.argv[2]).parent/"startup-failed.json",{"message":str(exc)})
                app.status.set("更新啟動驗證失敗：" + str(exc))
                app.destroy()
        app.after(100, ready); app.mainloop()
        return
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        app = App(); app.withdraw()
        def finish():
            app.enable_file_drop()
            atomic_json(sys.argv[2], {"version": __version__, "tk_started": True, "menu": [app.tabs.tab(t, "text") for t in app.tabs.tabs()], "windows_drop_hook_enabled": bool(app.drop_binding), "production_api_configured": bool(app.client.base), "frozen": bool(getattr(sys, "frozen", False))})
            app.destroy()
        app.after(50, finish); app.mainloop()
    else:
        App().mainloop()
