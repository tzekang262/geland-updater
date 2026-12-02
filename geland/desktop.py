"""Compact native Windows UI. Background jobs never touch Tk widgets."""
import json
import os
from pathlib import Path
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog
import webbrowser
from urllib.parse import urlsplit
from . import __version__
from .client import Client
from .core import Installer, SafetyError, atomic_json, discover_games, import_bundle, read_json, resolve, file_hash, require

BG, PANEL, SURFACE, GOLD, BORDER, TEXT, MUTED = "#11151b", "#1a2029", "#212833", "#d1b579", "#78613e", "#e9e3d7", "#aca99f"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GEland · 漢化管理器")
        self.geometry("1060x730"); self.minsize(790, 600)
        self.configure(bg=BG)
        self.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(self); style.theme_use("clam")
        style.configure(".", background=PANEL, foreground=TEXT, font=("Microsoft JhengHei UI", 10), bordercolor=BORDER, fieldbackground=BG)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG)
        style.configure("Gold.TLabel", foreground=GOLD, font=("Georgia", 23))
        style.configure("TButton", background=SURFACE, foreground=GOLD, padding=(10, 5))
        style.map("TButton", background=[("active", BORDER)], foreground=[("disabled", MUTED)])
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(20, 8), background=PANEL)
        style.map("TNotebook.Tab", background=[("selected", SURFACE)], foreground=[("selected", GOLD)])
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, rowheight=30)
        style.configure("Treeview.Heading", background=SURFACE, foreground=GOLD)
        style.map("Treeview", background=[("selected", BORDER)])
        style.configure("TEntry", fieldbackground=SURFACE, insertcolor=TEXT)
        style.configure("TCombobox", fieldbackground=SURFACE)
        self.option_add("*TCombobox*Listbox.background", SURFACE)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.queue = queue.Queue(); self.busy = False; self.cat = None; self.user = None; self.bundle = None
        self.login_cancel = threading.Event(); self.publish_component_vars = {}
        self.account_code = tk.StringVar(value="尚未登入")
        self.component_vars = {}; self.override_vars = {}; self.component_boxes = {}; self.version_ids = {}; self.publications = []
        config_path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "client-config.json"
        self.client = Client(read_json(config_path, {}))
        self.preferences_path = self.client.home / "preferences.json"
        self.preferences = read_json(self.preferences_path, {})
        self.path_var = tk.StringVar(value=self.preferences.get("game_path", ""))
        self.status = tk.StringVar(value="準備就緒 · 請選擇遊戲目錄並檢查版本")
        self.release_var = tk.StringVar(); self.author_var = tk.StringVar(value="全部作者")
        header = ttk.Frame(self, padding=(20, 14)); header.pack(fill="x")
        ttk.Label(header, text="⚜  GEland", style="Gold.TLabel").pack(side="left")
        ttk.Label(header, text="漢化管理器  ·  " + __version__, foreground=MUTED).pack(side="left", padx=20)
        self.identity = ttk.Label(header, text="玩家免登入", foreground=MUTED); self.identity.pack(side="right")
        self.tabs = ttk.Notebook(self); self.tabs.pack(fill="both", expand=True, padx=16)
        self.player = ttk.Frame(self.tabs, padding=12); self.tabs.add(self.player, text="漢化管理")
        self.tools = ttk.Frame(self.tabs, padding=12); self.tabs.add(self.tools, text="其他工具")
        self.settings = ttk.Frame(self.tabs, padding=12); self.tabs.add(self.settings, text="設定")
        self.build_player(); self.build_settings(); self.render_tools()
        self.progress = ttk.Progressbar(self, mode="indeterminate"); self.progress.pack(fill="x", padx=16, pady=(7, 0))
        ttk.Label(self, textvariable=self.status, wraplength=1000, foreground=GOLD, padding=(16, 10)).pack(fill="x")
        self.after(100, self.drain)
        self.after(200, self.enable_file_drop)
        if self.client.base:
            self.after(250, self.refresh)

    def close(self):
        if self.busy:
            self.status.set("作業進行中，請等待驗證或檔案復原完成再關閉。")
            return
        atomic_json(self.preferences_path, {"game_path": self.path_var.get()})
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
        self.busy = True; self.status.set(label); self.progress.start(12)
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
                self.busy = False; self.progress.stop()
                if ok:
                    self.status.set("作業完成")
                    try:
                        done(result)
                    except Exception as exc:
                        self.status.set(str(exc))
                else:
                    self.status.set("操作停止：" + result)
        except queue.Empty:
            pass
        self.after(100, self.drain)

    def button(self, parent, text, command, **kw):
        b = ttk.Button(parent, text=text, command=self.guard(command)); b.pack(side="left", padx=(0, 6), **kw)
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
        row = ttk.Frame(self.player); row.pack(fill="x")
        ttk.Label(row, text="遊戲目錄").pack(side="left", padx=(0, 8))
        ttk.Entry(row, textvariable=self.path_var).pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.button(row, "選擇", self.choose_path); self.button(row, "自動偵測", self.discover)
        row = ttk.Frame(self.player); row.pack(fill="x", pady=10)
        self.button(row, "檢查最新版本", self.refresh)
        ttk.Label(row, text="作者").pack(side="left", padx=(10, 6))
        self.author_box = ttk.Combobox(row, textvariable=self.author_var, state="readonly", width=17); self.author_box.pack(side="left")
        self.author_box.bind("<<ComboboxSelected>>", lambda e: self.render_releases())
        ttk.Label(row, text="整體版本").pack(side="left", padx=(12, 6))
        self.release_box = ttk.Combobox(row, textvariable=self.release_var, state="readonly", width=27); self.release_box.pack(side="left", fill="x", expand=True)
        self.release_box.bind("<<ComboboxSelected>>", lambda e: self.render_components())
        self.build_label = ttk.Label(self.player, text="原廠版本：尚未偵測　｜　目前安裝：尚未讀取", foreground=MUTED); self.build_label.pack(anchor="w", pady=(0, 8))
        self.component_frame = ttk.Frame(self.player); self.component_frame.pack(fill="x")
        ttk.Label(self.component_frame, text="請先取得可信版本清單，元件預設全選。", foreground=MUTED).pack(anchor="w", pady=14)
        row = ttk.Frame(self.player); row.pack(fill="x", pady=12)
        self.button(row, "安裝／更新所選元件", self.install)
        self.button(row, "還原所選原廠元件", self.restore)
        self.button(row, "讀取目前安裝狀態", self.inspect_game)
        ttk.Label(self.player, text="取消勾選會保留已安裝元件。選擇歷史版本或各元件版本即可回退。", foreground=MUTED).pack(anchor="w")
        self.details = tk.Text(self.player, height=10, bg=PANEL, fg=TEXT, relief="flat", wrap="word", font=("Microsoft JhengHei UI", 10), padx=12, pady=10)
        self.details.pack(fill="both", expand=True, pady=(10, 0)); self.details.configure(state="disabled")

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
            cat = self.client.catalog()
            publications = self.client.request("/publications") if self.client.token else []
            return cat, publications
        def done(result):
            cat, self.publications = result
            self.cat = cat
            authors = sorted({r["author"] for r in cat["releases"] if not r["withdrawn"]})
            self.author_box["values"] = ["全部作者"] + authors
            self.render_releases(); self.render_tools()
            self.status.set("可信版本清單已更新；" + ("推薦版本：" + cat["recommended"] if cat["recommended"] else "尚無推薦版本"))
            if self.user:
                if not hasattr(self, "author_tab"):
                    self.logged_in(self.user)
                self.render_release_admin()
        self.job("下載並驗證版本清單…", work, done)

    def render_releases(self):
        if not self.cat:
            return
        releases = [r for r in reversed(self.cat["releases"]) if not r["withdrawn"] and (self.author_var.get() == "全部作者" or r["author"] == self.author_var.get())]
        self.release_box["values"] = [r["id"] for r in releases]
        ids = [r["id"] for r in releases]
        if self.release_var.get() not in ids:
            self.release_var.set(self.cat["recommended"] if self.cat["recommended"] in ids else ids[0] if ids else "")
        self.render_components()

    def installed_state(self):
        if not self.path_var.get():
            return {"components": {}}
        try:
            return Installer(self.path_var.get(), self.cat).state()
        except Exception:
            return {"components": {}}

    def render_components(self):
        if not self.cat:
            return
        previous = {cid: v.get() for cid, v in self.component_vars.items()}
        for child in self.component_frame.winfo_children():
            child.destroy()
        self.component_vars = {}; self.override_vars = {}; self.component_boxes = {}; self.version_ids = {}
        release = next((r for r in self.cat["releases"] if r["id"] == self.release_var.get()), None)
        installed = self.installed_state()["components"]
        for col, (text, weight) in enumerate((("安裝元件", 0), ("目前版本／作者", 1), ("目標版本／作者（可獨立回退）", 2), ("狀態", 0))):
            ttk.Label(self.component_frame, text=text, foreground=GOLD).grid(row=0, column=col, sticky="w", padx=6, pady=5)
            self.component_frame.columnconfigure(col, weight=weight)
        for row, (cid, c) in enumerate(self.cat["components"].items(), 1):
            selected = tk.BooleanVar(value=previous.get(cid, True)); self.component_vars[cid] = selected
            check = ttk.Checkbutton(self.component_frame, text=c["name"], variable=selected)
            check.grid(row=row, column=0, sticky="w", padx=4, pady=5)
            current = next((v for v in self.cat["versions"] if v["id"] == installed.get(cid)), None)
            ttk.Label(self.component_frame, text=(current["version"] + " / " + current["author"]) if current else "原廠／未安裝", foreground=MUTED).grid(row=row, column=1, sticky="w", padx=6)
            choices = [v for v in reversed(self.cat["versions"]) if v["component"] == cid and not v["withdrawn"]]
            unavailable = not c.get("publish_enabled", True)
            if unavailable:
                choices = []
            if not choices:
                selected.set(False); check.configure(state="disabled")
            labels = {v["version"] + " / " + v["author"]: v["id"] for v in choices}
            self.version_ids[cid] = labels
            target = release["components"].get(cid) if release else None
            var = tk.StringVar(value=next((k for k, value in labels.items() if value == target), "")); self.override_vars[cid] = var
            box = ttk.Combobox(self.component_frame, textvariable=var, values=list(labels), state="readonly", width=30)
            box.grid(row=row, column=2, sticky="ew", padx=6); self.component_boxes[cid] = box
            state_label = ttk.Label(self.component_frame, foreground=GOLD)
            state_label.grid(row=row, column=3, sticky="w", padx=6)
            def update_label(e=None, label=state_label, v=var, mapping=labels, now=installed.get(cid), disabled=unavailable):
                label.configure(text="尚未提供" if disabled else "已是目標版本" if mapping.get(v.get()) is not None and mapping.get(v.get()) == now else "需要更新" if mapping.get(v.get()) else "無可用版本")
            box.bind("<<ComboboxSelected>>", update_label); update_label()
        text = "操作教學\n1. 選擇遊戲根目錄，關閉遊戲後檢查版本。\n2. 選擇整體版本與元件，按安裝／更新。\n3. 回退可選歷史版本；還原會使用對應遊戲版本的原廠備份。\n\n不更動 IES、字型、遊戲 EXE、聊天與玩家 ID 設定。\n"
        if release:
            text += "\n版本：" + release["id"] + "　作者：" + release["author"] + "\n發布：" + time.strftime("%Y-%m-%d %H:%M", time.localtime(release["published_at"])) + "\n" + release["notes"] + "\n包含元件：\n"
            for cid, vid in release["components"].items():
                v = next(v for v in self.cat["versions"] if v["id"] == vid)
                text += "  " + self.cat["components"][cid]["name"] + "：" + v["version"] + " / " + v["author"] + "\n"
        self.details.configure(state="normal"); self.details.delete("1.0", "end"); self.details.insert("1.0", text); self.details.configure(state="disabled")

    def require_catalog(self):
        require(self.cat is not None, "請先檢查並驗證版本清單")
        require(self.path_var.get(), "請選擇遊戲目錄")

    def inspect_game(self):
        self.require_catalog(); root, cat = self.path_var.get(), self.cat
        def work():
            installer = Installer(root, cat)
            with installer.lock():
                installer.check(); installer.recover()
            return installer.build, installer.state()
        def done(result):
            build, state = result
            self.build_label.configure(text="原廠版本：" + build + "　｜　已安裝元件：" + str(len(state["components"])))
            self.render_components()
        self.job("辨識遊戲 EXE 指紋與安裝狀態…", work, done)

    def install(self):
        self.require_catalog()
        selected = [c for c, v in self.component_vars.items() if v.get()]
        require(selected, "請至少選擇一個元件")
        overrides = {cid: self.version_ids[cid].get(self.override_vars[cid].get()) for cid in selected}
        root, cat, rid = self.path_var.get(), self.cat, self.release_var.get()
        def work():
            # Always revalidate online to honor withdrawals and permission changes.
            latest = self.client.catalog()
            return Installer(root, latest).install(rid, selected, self.client.fetch, overrides)
        def done(changed):
            self.render_components(); self.status.set("安裝完成，更新 " + str(len(changed)) + " 個元件；未勾選元件已保留。")
        self.job("驗證相容性、下載與備份後安裝…", work, done)

    def restore(self):
        self.require_catalog()
        root = self.path_var.get(); selected = [c for c, v in self.component_vars.items() if v.get()]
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

    def open_url(self, url):
        p = urlsplit(url)
        require(p.scheme == "https" and p.hostname and not p.username and not p.password, "只允許 HTTPS 網址")
        webbrowser.open(url)

    def build_settings(self):
        ttk.Label(self.settings, text="作者與管理者登入", foreground=GOLD, font=("Microsoft JhengHei UI", 14)).pack(anchor="w", pady=(0, 10))
        row = ttk.Frame(self.settings); row.pack(fill="x")
        self.button(row, "Discord 登入", lambda: self.login("discord")); self.button(row, "Google 登入", lambda: self.login("google"))
        self.button(row, "連結 Discord", lambda: self.login("discord", True)); self.button(row, "連結 Google", lambda: self.login("google", True)); self.button(row, "登出", self.logout)
        ttk.Button(row, text="取消登入", command=self.login_cancel.set).pack(side="left")
        ttk.Label(self.settings, text="連結帳號需分別完成登入驗證；一般玩家無需登入。", foreground=MUTED).pack(anchor="w", pady=10)
        account_row = ttk.Frame(self.settings); account_row.pack(fill="x", pady=(0, 8))
        ttk.Label(account_row, text="帳號代碼").pack(side="left", padx=(0, 8))
        ttk.Entry(account_row, textvariable=self.account_code, state="readonly", width=38).pack(side="left")
        row = ttk.Frame(self.settings); row.pack(fill="x")
        ttk.Label(row, text="一次性作者授權碼").pack(side="left")
        self.code = ttk.Entry(row, width=36, show="•"); self.code.pack(side="left", padx=8)
        self.button(row, "兌換", self.redeem)
        ttk.Separator(self.settings).pack(fill="x", pady=18)
        ttk.Label(self.settings, text="發布來源與安全", foreground=GOLD, font=("Microsoft JhengHei UI", 14)).pack(anchor="w")
        ttk.Label(self.settings, text="服務：" + (self.client.base or "尚未部署") + "\n版本清單使用內建 Ed25519 公鑰驗證。登入憑證只保存在記憶體。\n遊戲版本由原廠 EXE 的 SHA-256 自動識別；未知版本會停止安裝。", foreground=MUTED, wraplength=730).pack(anchor="w", pady=10)
        row = ttk.Frame(self.settings); row.pack(fill="x")
        self.button(row, "檢查管理器更新", self.manager_update)
        self.button(row, "開啟資料目錄", lambda: os.startfile(self.client.home))
        ttk.Label(self.settings, text="漢化需通過檔案與遊戲相容性驗證，才會提供安裝。\n本版只提供文字漢化；中文地圖圖片尚未製作。", foreground=MUTED, wraplength=730).pack(anchor="w", pady=18)

    def login(self, provider, link=False):
        require(not link or self.user, "請先登入目前帳號再連結另一身分")
        def done(result):
            flow, verifier = result
            allowed = {"discord.com", "accounts.google.com"}
            require(urlsplit(flow["url"]).hostname in allowed, "登入網址來源無效")
            webbrowser.open(flow["url"])
            deadline = time.time() + 300
            self.login_cancel.clear()
            def poll():
                while time.time() < deadline and not self.login_cancel.is_set():
                    response = self.client.request("/auth/poll", {"flow": flow["flow"], "verifier": verifier})
                    if response.get("token"):
                        self.client.token = response["token"]
                        return self.client.request("/me")
                    self.login_cancel.wait(2)
                if self.login_cancel.is_set():
                    raise SafetyError("已取消登入")
                raise SafetyError("登入已逾時，請重新登入")
            self.job("請在瀏覽器完成登入，管理器會自動接收結果…", poll, self.logged_in)
        self.job("建立安全登入流程…", lambda: self.client.start_login(provider, link), done)

    def logged_in(self, user):
        self.user = user
        self.account_code.set(user["uid"])
        name = "最高管理者" if user["admin"] else user["grant"].get("name", "尚未授權的帳號")
        self.identity.configure(text=name)
        self.status.set("登入成功：" + name)
        if (user["admin"] or user["grant"].get("components")) and self.cat is None:
            self.refresh(); return
        if (user["admin"] or user["grant"].get("components")) and not hasattr(self, "author_tab"):
            self.author_tab = ttk.Frame(self.tabs, padding=12); self.tabs.add(self.author_tab, text="發布管理")
            self.build_author()

    def logout(self):
        def done(result):
            self.client.token = ""; self.user = None; self.identity.configure(text="玩家免登入")
            self.account_code.set("尚未登入")
            if hasattr(self, "author_tab"):
                self.tabs.forget(self.author_tab); self.author_tab.destroy(); del self.author_tab
        self.job("登出…", lambda: self.client.request("/logout", {}), done)

    def redeem(self):
        code = self.code.get().strip()
        def work():
            self.client.request("/redeem", {"code": code})
            return self.client.request("/me")
        def done(user):
            self.code.delete(0, "end"); self.logged_in(user)
        self.job("兌換一次性授權碼…", work, done)

    def build_author(self):
        inner = ttk.Notebook(self.author_tab); inner.pack(fill="both", expand=True)
        publish = ttk.Frame(inner, padding=10); inner.add(publish, text="發布版本")
        history = ttk.Frame(inner, padding=10); inner.add(history, text="歷史管理")
        row = ttk.Frame(publish); row.pack(fill="x")
        self.button(row, "匯入整合 ZIP／IPF", self.pick_bundle)
        self.button(row, "附加修改明細 XLSX", self.pick_details)
        self.button(row, "清空匯入", self.clear_import)
        self.bundle_label = ttk.Label(row, text="尚未匯入", foreground=MUTED); self.bundle_label.pack(side="left")
        self.publish_component_frame = ttk.Frame(publish); self.publish_component_frame.pack(fill="x", pady=(6, 0))
        form = ttk.Frame(publish); form.pack(fill="x", pady=10)
        self.pub_vars = {k: tk.StringVar() for k in ("id", "base", "game_builds", "compatibility")}
        for i, (key, label) in enumerate((("id", "發布版本"), ("base", "沿用整體版本"), ("game_builds", "適用遊戲版本（逗號分隔）"), ("compatibility", "相容群組"))):
            rownum, col = divmod(i, 2)
            ttk.Label(form, text=label).grid(row=rownum * 2, column=col, sticky="w", padx=4)
            ttk.Entry(form, textvariable=self.pub_vars[key]).grid(row=rownum * 2 + 1, column=col, sticky="ew", padx=4, pady=(3, 8)); form.columnconfigure(col, weight=1)
        ttk.Label(publish, text="發布備註", foreground=GOLD).pack(anchor="w")
        self.pub_notes = tk.Text(publish, height=4, bg=SURFACE, fg=TEXT, insertbackground=TEXT, relief="flat", wrap="word"); self.pub_notes.pack(fill="x", pady=5)
        self.preview = tk.Text(publish, height=5, bg=PANEL, fg=MUTED, relief="flat", wrap="word"); self.preview.pack(fill="both", expand=True, pady=5)
        row = ttk.Frame(publish); row.pack(fill="x", pady=6)
        self.button(row, "預覽元件與沿用版本", self.preview_publish); self.button(row, "確認發布", self.publish)
        self.publish_ready = None; self.extra_details = None
        self.history_tree = ttk.Treeview(history, columns=("author", "state", "components"), show="tree headings", height=10)
        self.history_tree.heading("#0", text="版本"); self.history_tree.column("#0", width=210)
        for key, title in (("author", "作者"), ("state", "狀態"), ("components", "元件")):
            self.history_tree.heading(key, text=title); self.history_tree.column(key, width=150)
        self.history_tree.pack(fill="both", expand=True)
        row = ttk.Frame(history); row.pack(fill="x", pady=8)
        self.button(row, "重新整理", self.refresh)
        self.button(row, "撤回所選版本", lambda: self.act_release("withdraw"))
        self.button(row, "修改所選備註", lambda: self.act_release("notes"))
        if self.user["admin"]:
            self.button(row, "核准發布", lambda: self.act_release("approve"))
            self.button(row, "設為推薦", lambda: self.act_release("recommend"))
            self.build_admin(inner)
        ttk.Label(history, text="修改備註會使用「發布版本」頁籤的備註欄內容。", foreground=MUTED).pack(anchor="w")
        self.render_release_admin()

    def pick_bundle(self):
        path = filedialog.askopenfilename(filetypes=[("漢化封包", "*.zip *.ipf")])
        if not path:
            return
        self.import_path(path)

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
        if len(paths) != 1:
            self.status.set("請一次拖入一個整合 ZIP 或 IPF。")
            return
        self.tabs.select(self.author_tab)
        self.guard(lambda: self.import_path(paths[0]))()

    def import_path(self, path):
        def done(bundle):
            previous = self.bundle or {"files": {}, "details": None, "version": None}
            self.bundle = {"files": {**previous["files"], **bundle["files"]}, "details": bundle["details"] or previous["details"], "version": bundle["version"] or previous["version"]}
            self.publish_ready = None
            self.bundle_label.configure(text="、".join(self.bundle["files"]))
            for child in self.publish_component_frame.winfo_children(): child.destroy()
            self.publish_component_vars = {}
            ttk.Label(self.publish_component_frame, text="本次更新：", foreground=GOLD).pack(side="left")
            for name in self.bundle["files"]:
                var = tk.BooleanVar(value=True); self.publish_component_vars[name] = var
                ttk.Checkbutton(self.publish_component_frame, text=name, variable=var).pack(side="left", padx=5)
            if bundle["version"]:
                self.pub_vars["id"].set(bundle["version"])
            if self.cat and self.cat.get("recommended"):
                self.pub_vars["base"].set(self.cat["recommended"])
            self.status.set("匯入成功，僅辨識安裝 IPF；日期備存檔與 XLSX 不會裝入遊戲。")
        allowed = [Path(c["target"]).name for c in self.cat["components"].values()]
        self.job("檢查封包結構與版本…", lambda: import_bundle(path, allowed), done)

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
        require(self.bundle and self.cat, "請先取得版本清單並匯入 ZIP／IPF")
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
        require(r["id"] and r["game_builds"] and r["compatibility"], "請填寫版本、適用遊戲版本與相容群組")
        lines = ["更新：" + self.cat["components"][cid]["name"] for cid in updates]
        if base:
            for cid, vid in base["components"].items():
                if cid not in updates:
                    v = next(v for v in self.cat["versions"] if v["id"] == vid)
                    require(not v["withdrawn"] and v["compatibility"] == r["compatibility"] and all(b in v["game_builds"] for b in r["game_builds"]), "沿用元件相容性不符")
                    lines.append("沿用：" + self.cat["components"][cid]["name"] + " / " + v["version"] + " / " + v["author"])
        lines.append("修改明細：" + ("已附加" if self.extra_details or self.bundle.get("details") else "無"))
        self.preview.delete("1.0", "end"); self.preview.insert("1.0", "\n".join(lines))
        self.publish_ready = (r, updates)
        self.status.set("預覽完成，確認內容後可發布。伺服器會再次驗證權限與相容性。")

    def publish(self):
        self.preview_publish()
        r, updates = self.publish_ready
        details = self.extra_details or self.bundle.get("details")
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
        if not self.cat or not hasattr(self, "history_tree"):
            return
        self.history_tree.delete(*self.history_tree.get_children())
        for r in reversed(self.cat["releases"]):
            if self.user["admin"] or r["author_id"] == self.user["uid"]:
                state = "待審核" if r.get("pending") else "已下架" if r["withdrawn"] else "推薦" if r["id"] == self.cat["recommended"] else "已發布"
                self.history_tree.insert("", "end", iid=r["id"], text=r["id"], values=(r["author"], state, ", ".join(r["components"])))
        phases = {"validating": "自動驗證中", "awaiting_review": "待管理者審核", "publishing": "正在發布", "failed": "驗證／發布失敗", "withdrawn": "已撤回"}
        for publication in self.publications:
            if publication["status"] == "published" or self.history_tree.exists(publication["id"]):
                continue
            self.history_tree.insert("", "end", iid=publication["id"], text=publication["id"], values=("自己的版本" if publication["author_id"] == self.user["uid"] else "作者提交", phases.get(publication["status"], publication["status"]), publication.get("error") or "等待處理"))

    def act_release(self, action):
        selection = self.history_tree.selection(); require(selection, "請選擇版本")
        b = {"id": selection[0], "action": action, "notes": self.pub_notes.get("1.0", "end").strip()}
        self.job("更新版本狀態…", lambda: self.client.request("/release", b), lambda _: self.refresh())

    def build_admin(self, inner):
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

    def manager_update(self):
        def work():
            from .core import download
            cat = self.client.catalog()
            v = cat.get("manager_update")
            if not v or v["version"] == __version__:
                return None
            data = download(v["url"], self.client.hosts, v["sha256"], v["size"])
            require(data.startswith(b"MZ"), "更新不是 Windows EXE")
            target = self.client.home / "updates" / "GElandManager.exe"
            target.parent.mkdir(exist_ok=True)
            temp = target.with_suffix(".download")
            temp.write_bytes(data); os.replace(temp, target)
            return target
        def done(path):
            if path:
                self.status.set("管理器更新已驗證並下載。請關閉此版後，開啟資料目錄 updates 內的新 EXE。")
                os.startfile(path.parent)
            else:
                self.status.set("目前沒有已發布的管理器更新。")
        self.job("檢查管理器簽章清單與更新檔…", work, done)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        app = App(); app.withdraw()
        def finish():
            app.enable_file_drop()
            atomic_json(sys.argv[2], {"version": __version__, "tk_started": True, "menu": [app.tabs.tab(t, "text") for t in app.tabs.tabs()], "windows_drop_hook_enabled": bool(app.drop_binding), "production_api_configured": bool(app.client.base), "frozen": bool(getattr(sys, "frozen", False))})
            app.destroy()
        app.after(50, finish); app.mainloop()
    else:
        App().mainloop()
