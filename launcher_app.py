"""FudanBot Control Panel & Quick Launcher (Traditional Chinese default + Auto-Update + Uninstall)."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from config_schema import (
    CONFIG_FILENAME,
    LEGACY_CONFIG_FILENAMES,
    export_config_file,
    load_config_file,
    normalize_config,
    save_config_json,
)
from runtime_manager import (
    get_latest_github_commit,
    perform_self_update,
    read_version_info,
    remove_shortcuts,
)


FONT_FAMILY = "Microsoft JhengHei UI" if os.name == "nt" else "Segoe UI"
ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / CONFIG_FILENAME
BOT_CONFIG_PATH = ROOT / "fudanbot" / CONFIG_FILENAME
SUPERVISOR_SCRIPT = ROOT / "bot_supervisor.py"
PID_FILE = ROOT / "fudanbot" / "bot_supervisor.pid"
STOP_FILE = ROOT / "fudanbot" / "bot_supervisor.stop"
BOT_LOG_FILE = ROOT / "fudanbot" / "bot.log"
SUPERVISOR_LOG_FILE = ROOT / "fudanbot" / "bot_supervisor.log"
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0

STRINGS = {
    "zh_TW": {
        "title": "FudanBot 控制台",
        "header": "FudanBot 控制台",
        "lang_btn": "🌐 English",
        "running": "● 執行中 (PID {pid})",
        "stopped": "○ 已停止",
        "info": "已啟用功能：{features}  |  版本：{ver}  |  設定檔：{path}",
        "start": "▶ 啟動機器人",
        "stop": "⏹ 停止機器人",
        "restart": "🔄 重新啟動",
        "import": "📂 匯入設定",
        "export": "💾 匯出備份",
        "settings": "⚙️ 編輯設定",
        "update": "☁️ 檢查更新",
        "uninstall": "🗑️ 解除安裝",
        "logs_lbl": "最近執行日誌 (bot.log)",
        "refresh_logs": "🔄 重新整理日誌",
        "no_logs": "目前尚無日誌紀錄。",
        "missing_tok_t": "缺少 Token",
        "missing_tok": "尚未設定 Discord Bot Token，請先點擊「編輯設定」或「匯入設定」。",
        "imported_t": "匯入成功",
        "imported": "已匯入並儲存設定，若機器人正在執行請點擊「重新啟動」以套用。",
        "exported_t": "匯出成功",
        "exported": "已儲存設定檔備份至：\n{path}",
        "dlg_title": "FudanBot 設定",
        "save": "儲存",
        "cancel": "取消",
        "f_bc": "廣播監控",
        "f_hw": "功課截圖",
        "f_ai": "Gemini AI",
        "f_winai": "AI 視窗控制(實驗)",
        "f_log": "Discord 日誌",
        "f_wd": "異常告警",
        "none": "無",
        "upd_checking": "正在檢查 GitHub 更新...",
        "upd_latest_t": "已是最新版本",
        "upd_latest": "您目前使用的已經是最新版本 ({sha})。",
        "upd_avail_t": "發現新版本",
        "upd_avail": "GitHub 上有新版本可用！\n\n目前版本：{cur}\n最新版本：{new_sha} ({date})\n更新內容：{msg}\n\n要立即下載並自動更新嗎？（設定檔與資料將會完整保留）",
        "upd_done_t": "更新完成",
        "upd_done": "已成功更新至版本 {sha}！\n建議重新開啟控制台視窗以套用最新介面。",
        "upd_err_t": "檢查更新失敗",
        "uninst_t": "解除安裝 FudanBot",
        "uninst_ask": "確定要解除安裝 FudanBot 嗎？\n這將會停止機器人、移除桌面/開始功能表捷徑，並刪除安裝資料夾：\n{path}",
        "uninst_bak": "解除安裝前，要先儲存一份設定檔備份嗎？（強烈建議）",
        "uninst_done_t": "已排程解除安裝",
        "uninst_done": "FudanBot 已停止並移除捷徑，程式資料夾將在視窗關閉後自動清除。",
    },
    "en": {
        "title": "FudanBot Control Panel",
        "header": "FudanBot Control Panel",
        "lang_btn": "🌐 繁體中文",
        "running": "● Running (PID {pid})",
        "stopped": "○ Stopped",
        "info": "Features: {features}  |  Version: {ver}  |  Config: {path}",
        "start": "▶ Start Bot",
        "stop": "⏹ Stop Bot",
        "restart": "🔄 Restart",
        "import": "📂 Import Config",
        "export": "💾 Export Backup",
        "settings": "⚙️ Edit Settings",
        "update": "☁️ Check Updates",
        "uninstall": "🗑️ Uninstall",
        "logs_lbl": "Recent Logs (bot.log)",
        "refresh_logs": "🔄 Refresh Logs",
        "no_logs": "No logs recorded yet.",
        "missing_tok_t": "Missing Token",
        "missing_tok": "No Discord Bot Token is configured. Please Edit Settings or Import Config first.",
        "imported_t": "Imported",
        "imported": "Configuration imported and saved. Restart the bot to apply changes.",
        "exported_t": "Exported",
        "exported": "Saved config backup to:\n{path}",
        "dlg_title": "FudanBot Settings",
        "save": "Save",
        "cancel": "Cancel",
        "f_bc": "Broadcast",
        "f_hw": "Homework",
        "f_ai": "AI",
        "f_winai": "AI Window Use (Exp)",
        "f_log": "Logging",
        "f_wd": "Watchdog",
        "none": "None",
        "upd_checking": "Checking GitHub for updates...",
        "upd_latest_t": "Up to Date",
        "upd_latest": "You are already running the latest version ({sha}).",
        "upd_avail_t": "Update Available",
        "upd_avail": "A new update is available on GitHub!\n\nCurrent: {cur}\nLatest: {new_sha} ({date})\nMessage: {msg}\n\nDownload and auto-update now? (Your config and data will be preserved.)",
        "upd_done_t": "Update Complete",
        "upd_done": "Successfully updated to {sha}!\nPlease reopen the Control Panel to load any UI updates.",
        "upd_err_t": "Update Check Failed",
        "uninst_t": "Uninstall FudanBot",
        "uninst_ask": "Are you sure you want to uninstall FudanBot?\nThis will stop the bot, remove shortcuts, and delete:\n{path}",
        "uninst_bak": "Save a backup of your config file before uninstalling? (Recommended)",
        "uninst_done_t": "Uninstall Complete",
        "uninst_done": "FudanBot has been stopped and shortcuts removed. The install folder will be cleaned up after this window closes.",
    },
}


def _resolve_asset(filename: str) -> Path | None:
    for base in (ROOT / "assets", Path(__file__).resolve().parent / "assets"):
        candidate = base / filename
        if candidate.is_file():
            return candidate
    return None


def _get_runtime_python(*, windowless: bool = True) -> str:
    runtime_dir = ROOT / "runtime" / "python"
    if windowless:
        pyw = runtime_dir / "pythonw.exe"
        if pyw.is_file():
            return str(pyw)
    py = runtime_dir / "python.exe"
    if py.is_file():
        return str(py)
    return sys.executable


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        res = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True,
            text=True,
            creationflags=_NO_WINDOW,
            check=False,
        )
        return str(pid) in res.stdout
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _read_supervisor_pid() -> int | None:
    try:
        text = PID_FILE.read_text(encoding="utf-8").strip()
        pid = int(text)
        return pid if _is_pid_running(pid) else None
    except (OSError, ValueError):
        return None


def start_supervisor() -> None:
    if _read_supervisor_pid() is not None:
        return
    STOP_FILE.unlink(missing_ok=True)
    exe = _get_runtime_python(windowless=True)
    popen_kwargs: dict = {
        "cwd": str(ROOT),
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "creationflags": _NO_WINDOW,
    }
    portable_browsers = ROOT / "runtime" / "playwright-browsers"
    if portable_browsers.is_dir():
        env = dict(os.environ)
        env["PLAYWRIGHT_BROWSERS_PATH"] = str(portable_browsers)
        popen_kwargs["env"] = env
    subprocess.Popen([exe, str(SUPERVISOR_SCRIPT)], **popen_kwargs)


def stop_supervisor() -> None:
    STOP_FILE.parent.mkdir(parents=True, exist_ok=True)
    STOP_FILE.write_text("stopped from FudanBot Launcher\n", encoding="utf-8")
    pid = _read_supervisor_pid()
    if pid is not None and os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_NO_WINDOW,
            check=False,
        )
    PID_FILE.unlink(missing_ok=True)


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent: tk.Tk, current_cfg: dict, lang: str, on_saved) -> None:
        super().__init__(parent)
        self.title(STRINGS[lang]["dlg_title"])
        self.geometry("540x540")
        self.transient(parent)
        self.grab_set()
        self.cfg = dict(current_cfg)
        self.on_saved = on_saved

        body = ttk.Frame(self, padding=14)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)

        self.vars = {
            "DISCORD_TOKEN": tk.StringVar(value=self.cfg.get("DISCORD_TOKEN", "")),
            "OWNER_USER_ID": tk.StringVar(value=str(self.cfg.get("OWNER_USER_ID", 0) or "")),
            "BOT_PREFIX": tk.StringVar(value=self.cfg.get("BOT_PREFIX", "/")),
            "ENABLE_BROADCAST": tk.BooleanVar(value=bool(self.cfg.get("ENABLE_BROADCAST", True))),
            "ENABLE_HOMEWORK": tk.BooleanVar(value=bool(self.cfg.get("ENABLE_HOMEWORK", False))),
            "ENABLE_AI": tk.BooleanVar(value=bool(self.cfg.get("ENABLE_AI", False))),
            "ENABLE_AI_WINDOW_USE": tk.BooleanVar(value=bool(self.cfg.get("ENABLE_AI_WINDOW_USE", False))),
            "ENABLE_DISCORD_LOGGING": tk.BooleanVar(value=bool(self.cfg.get("ENABLE_DISCORD_LOGGING", True))),
            "ENABLE_WATCHDOG_ALERTS": tk.BooleanVar(value=bool(self.cfg.get("ENABLE_WATCHDOG_ALERTS", False))),
            "WEB_USERNAME": tk.StringVar(value=self.cfg.get("WEB_USERNAME", "")),
            "WEB_PASSWORD": tk.StringVar(value=self.cfg.get("WEB_PASSWORD", "")),
            "BROADCAST_PAGE": tk.StringVar(value=self.cfg.get("BROADCAST_PAGE", "")),
            "CHECK_INTERVAL": tk.StringVar(value=str(self.cfg.get("CHECK_INTERVAL", 300))),
            "HEADLESS": tk.BooleanVar(value=bool(self.cfg.get("HEADLESS", True))),
            "AI_ACCESS_ROLE_ID": tk.StringVar(value=str(self.cfg.get("AI_ACCESS_ROLE_ID", 0) or "")),
            "AI_MODEL": tk.StringVar(value=self.cfg.get("AI_MODEL", "gemini-3.5-flash-lite")),
        }

        rows = [
            ("Discord Token:", "DISCORD_TOKEN"),
            ("擁有者 User ID:" if lang == "zh_TW" else "Owner User ID:", "OWNER_USER_ID"),
            ("指令前綴:" if lang == "zh_TW" else "Command Prefix:", "BOT_PREFIX"),
            ("登入帳號:" if lang == "zh_TW" else "Web Username:", "WEB_USERNAME"),
            ("登入密碼:" if lang == "zh_TW" else "Web Password:", "WEB_PASSWORD"),
            ("廣播列表網址:" if lang == "zh_TW" else "Broadcast URL:", "BROADCAST_PAGE"),
            ("檢查間隔(秒):" if lang == "zh_TW" else "Check Interval (s):", "CHECK_INTERVAL"),
            ("AI 身分組 ID:" if lang == "zh_TW" else "AI Access Role ID:", "AI_ACCESS_ROLE_ID"),
            ("Gemini 模型:" if lang == "zh_TW" else "AI Model:", "AI_MODEL"),
        ]
        for idx, (label, key) in enumerate(rows):
            ttk.Label(body, text=label).grid(row=idx, column=0, sticky="w", pady=3, padx=(0, 8))
            ttk.Entry(body, textvariable=self.vars[key]).grid(row=idx, column=1, sticky="ew", pady=3)

        r = len(rows)
        checks = (
            ("ENABLE_BROADCAST", "啟用校內廣播監控" if lang == "zh_TW" else "Enable Broadcast Monitor"),
            ("ENABLE_HOMEWORK", "啟用功課定時截圖" if lang == "zh_TW" else "Enable Homework Screenshots"),
            ("ENABLE_AI", "啟用 Gemini AI 助理" if lang == "zh_TW" else "Enable Gemini AI Assistant"),
            ("ENABLE_AI_WINDOW_USE", "啟用 AI 視窗控制 [實驗性 / 僅管理員]" if lang == "zh_TW" else "Enable AI Window Use [Experimental / Admin Only]"),
            ("ENABLE_DISCORD_LOGGING", "啟用 Discord 日誌 (bot-log)" if lang == "zh_TW" else "Enable Discord bot-log"),
            ("ENABLE_WATCHDOG_ALERTS", "啟用異常主動告警 (@通知管理員)" if lang == "zh_TW" else "Enable Watchdog Alerts"),
            ("HEADLESS", "使用無頭背景模式執行瀏覽器" if lang == "zh_TW" else "Run browser headless"),
        )
        for key, label in checks:
            ttk.Checkbutton(body, text=label, variable=self.vars[key]).grid(
                row=r, column=0, columnspan=2, sticky="w", pady=2
            )
            r += 1

        btns = ttk.Frame(body)
        btns.grid(row=r, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(btns, text=STRINGS[lang]["cancel"], command=self.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(btns, text=STRINGS[lang]["save"], command=self._save).pack(side="right")

    def _save(self) -> None:
        updated = dict(self.cfg)
        for key, var in self.vars.items():
            updated[key] = var.get()
        normalized = normalize_config(updated)
        save_config_json(CONFIG_PATH, normalized)
        if BOT_CONFIG_PATH.parent.is_dir():
            save_config_json(BOT_CONFIG_PATH, normalized)
        self.on_saved(normalized)
        self.destroy()


class LauncherApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.lang = "zh_TW"
        self.root.geometry("820x570")
        self.root.minsize(720, 480)
        self.root.configure(bg="#F7F9FC")
        self._header_logo_img = None
        self._apply_window_icon()

        style = ttk.Style(self.root)
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure(".", font=(FONT_FAMILY, 9))

        self.cfg = self._load_current_config()
        self.var_status = tk.StringVar(value="")
        self.var_info = tk.StringVar(value="")

        self._build_ui()
        self._apply_language()
        self._refresh_status()
        self._refresh_logs()

    def _apply_window_icon(self) -> None:
        ico_path = _resolve_asset("fudanbot.ico")
        if ico_path and os.name == "nt":
            try:
                self.root.iconbitmap(str(ico_path))
            except Exception:
                pass
        png_path = _resolve_asset("fudanbot.png")
        if png_path:
            try:
                full = tk.PhotoImage(file=str(png_path))
                self.root.iconphoto(True, full)
                self._icon_full_ref = full
                self._header_logo_img = full.subsample(7, 7)
            except Exception:
                self._header_logo_img = None

    def _tr(self, key: str, **kwargs) -> str:
        text = STRINGS[self.lang].get(key, key)
        return text.format(**kwargs) if kwargs else text

    def _load_current_config(self) -> dict:
        candidates = [CONFIG_PATH, BOT_CONFIG_PATH]
        for legacy_name in LEGACY_CONFIG_FILENAMES:
            candidates.append(ROOT / legacy_name)
            candidates.append(ROOT / "fudanbot" / legacy_name)
        for candidate in candidates:
            if candidate.is_file():
                try:
                    return load_config_file(candidate)
                except Exception:
                    pass
        return normalize_config({})

    def _build_ui(self) -> None:
        top = tk.Frame(self.root, bg="#FFFFFF", padx=16, pady=14)
        top.pack(fill="x")

        title_row = tk.Frame(top, bg="#FFFFFF")
        title_row.pack(fill="x")
        if self._header_logo_img is not None:
            tk.Label(title_row, image=self._header_logo_img, bg="#FFFFFF").pack(side="left", padx=(0, 10))
        self.lbl_header = tk.Label(
            title_row,
            text="",
            bg="#FFFFFF",
            fg="#1E293B",
            font=(FONT_FAMILY, 14, "bold"),
        )
        self.lbl_header.pack(side="left")
        self.btn_lang = ttk.Button(title_row, text="", command=self._toggle_language)
        self.btn_lang.pack(side="right")
        self.lbl_status = tk.Label(
            title_row,
            textvariable=self.var_status,
            bg="#FFFFFF",
            font=(FONT_FAMILY, 10, "bold"),
        )
        self.lbl_status.pack(side="right", padx=(0, 12))

        tk.Label(
            top,
            textvariable=self.var_info,
            bg="#FFFFFF",
            fg="#64748B",
            font=(FONT_FAMILY, 9),
        ).pack(anchor="w", pady=(6, 10))

        ctrl_row = tk.Frame(top, bg="#FFFFFF")
        ctrl_row.pack(fill="x")
        self.btn_start = ttk.Button(ctrl_row, text="", command=self._on_start)
        self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(ctrl_row, text="", command=self._on_stop)
        self.btn_stop.pack(side="left", padx=(6, 0))
        self.btn_restart = ttk.Button(ctrl_row, text="", command=self._on_restart)
        self.btn_restart.pack(side="left", padx=(6, 0))

        self.btn_uninstall = ttk.Button(ctrl_row, text="", command=self._on_uninstall)
        self.btn_uninstall.pack(side="right")
        self.btn_update = ttk.Button(ctrl_row, text="", command=self._on_check_updates)
        self.btn_update.pack(side="right", padx=(0, 6))
        self.btn_settings = ttk.Button(ctrl_row, text="", command=self._on_edit_settings)
        self.btn_settings.pack(side="right", padx=(0, 6))
        self.btn_export = ttk.Button(ctrl_row, text="", command=self._on_export)
        self.btn_export.pack(side="right", padx=(0, 6))
        self.btn_import = ttk.Button(ctrl_row, text="", command=self._on_import)
        self.btn_import.pack(side="right", padx=(0, 6))

        tk.Frame(self.root, bg="#DCE3EE", height=1).pack(fill="x")

        log_frame = ttk.Frame(self.root, padding=14)
        log_frame.pack(fill="both", expand=True)
        log_hdr = ttk.Frame(log_frame)
        log_hdr.pack(fill="x", pady=(0, 6))
        self.lbl_logs = ttk.Label(log_hdr, text="", font=(FONT_FAMILY, 9, "bold"))
        self.lbl_logs.pack(side="left")
        self.btn_refresh_logs = ttk.Button(log_hdr, text="", command=self._refresh_logs)
        self.btn_refresh_logs.pack(side="right")

        self.txt_logs = scrolledtext.ScrolledText(log_frame, state="disabled", font=("Consolas", 9))
        self.txt_logs.pack(fill="both", expand=True)

    def _toggle_language(self) -> None:
        self.lang = "en" if self.lang == "zh_TW" else "zh_TW"
        self._apply_language()

    def _apply_language(self) -> None:
        self.root.title(self._tr("title"))
        self.lbl_header.configure(text=self._tr("header"))
        self.btn_lang.configure(text=self._tr("lang_btn"))
        self.btn_start.configure(text=self._tr("start"))
        self.btn_stop.configure(text=self._tr("stop"))
        self.btn_restart.configure(text=self._tr("restart"))
        self.btn_import.configure(text=self._tr("import"))
        self.btn_export.configure(text=self._tr("export"))
        self.btn_settings.configure(text=self._tr("settings"))
        self.btn_update.configure(text=self._tr("update"))
        self.btn_uninstall.configure(text=self._tr("uninstall"))
        self.lbl_logs.configure(text=self._tr("logs_lbl"))
        self.btn_refresh_logs.configure(text=self._tr("refresh_logs"))
        self._update_status_labels(_read_supervisor_pid())

    def _update_status_labels(self, pid: int | None) -> None:
        self.cfg = self._load_current_config()
        if pid is not None:
            self.var_status.set(self._tr("running", pid=pid))
            self.lbl_status.configure(foreground="#16A34A")
            self.btn_start.configure(state="disabled")
            self.btn_stop.configure(state="normal")
            self.btn_restart.configure(state="normal")
        else:
            self.var_status.set(self._tr("stopped"))
            self.lbl_status.configure(foreground="#DC2626")
            self.btn_start.configure(state="normal")
            self.btn_stop.configure(state="disabled")
            self.btn_restart.configure(state="disabled")

        features = []
        if self.cfg.get("ENABLE_BROADCAST"):
            features.append(self._tr("f_bc"))
        if self.cfg.get("ENABLE_HOMEWORK"):
            features.append(self._tr("f_hw"))
        if self.cfg.get("ENABLE_AI"):
            features.append(self._tr("f_ai"))
        if self.cfg.get("ENABLE_AI_WINDOW_USE"):
            features.append(self._tr("f_winai"))
        if self.cfg.get("ENABLE_DISCORD_LOGGING"):
            features.append(self._tr("f_log"))
        if self.cfg.get("ENABLE_WATCHDOG_ALERTS"):
            features.append(self._tr("f_wd"))
        ver_info = read_version_info(ROOT)
        ver = ver_info.get("short_sha") or "unknown"
        self.var_info.set(
            self._tr("info", features=", ".join(features) or self._tr("none"), ver=ver, path=CONFIG_PATH)
        )

    def _refresh_status(self) -> None:
        self._update_status_labels(_read_supervisor_pid())
        self.root.after(3000, self._refresh_status)

    def _refresh_logs(self) -> None:
        lines: list[str] = []
        for path in (BOT_LOG_FILE, SUPERVISOR_LOG_FILE):
            if path.is_file():
                try:
                    content = path.read_text(encoding="utf-8", errors="replace").splitlines()
                    lines.append(f"=== {path.name} (last 80 lines) ===")
                    lines.extend(content[-80:])
                    lines.append("")
                except OSError:
                    pass
        self.txt_logs.configure(state="normal")
        self.txt_logs.delete("1.0", "end")
        self.txt_logs.insert("1.0", "\n".join(lines) if lines else self._tr("no_logs"))
        self.txt_logs.see("end")
        self.txt_logs.configure(state="disabled")

    def _append_log_line(self, line: str) -> None:
        self.txt_logs.configure(state="normal")
        self.txt_logs.insert("end", "\n" + line)
        self.txt_logs.see("end")
        self.txt_logs.configure(state="disabled")

    def _on_start(self) -> None:
        if not self.cfg.get("DISCORD_TOKEN"):
            messagebox.showwarning(self._tr("missing_tok_t"), self._tr("missing_tok"))
            return
        start_supervisor()
        self.root.after(800, lambda: self._update_status_labels(_read_supervisor_pid()))

    def _on_stop(self) -> None:
        stop_supervisor()
        self.root.after(500, lambda: self._update_status_labels(_read_supervisor_pid()))

    def _on_restart(self) -> None:
        stop_supervisor()
        time.sleep(0.5)
        start_supervisor()
        self.root.after(800, lambda: self._update_status_labels(_read_supervisor_pid()))

    def _on_edit_settings(self) -> None:
        SettingsDialog(self.root, self.cfg, self.lang, lambda new_cfg: setattr(self, "cfg", new_cfg))

    def _on_import(self) -> None:
        path = filedialog.askopenfilename(
            title=self._tr("import"),
            filetypes=[
                ("FudanBot Config Files", "*.json *.py"),
                ("JSON Config", "*.json"),
                ("Python Config", "*.py"),
            ],
        )
        if not path:
            return
        try:
            loaded = load_config_file(Path(path))
            save_config_json(CONFIG_PATH, loaded)
            if BOT_CONFIG_PATH.parent.is_dir():
                save_config_json(BOT_CONFIG_PATH, loaded)
            self.cfg = loaded
            messagebox.showinfo(self._tr("imported_t"), self._tr("imported"))
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _on_export(self) -> None:
        path = filedialog.asksaveasfilename(
            title=self._tr("export"),
            initialfile="fudanbot_config.json",
            defaultextension=".json",
            filetypes=[
                ("FudanBot JSON Config", "*.json"),
                ("Python Config File", "*.py"),
            ],
        )
        if not path:
            return
        try:
            export_config_file(Path(path), self.cfg)
            messagebox.showinfo(self._tr("exported_t"), self._tr("exported", path=path))
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _on_check_updates(self) -> None:
        self.btn_update.configure(state="disabled")
        self._append_log_line(self._tr("upd_checking"))

        def worker():
            try:
                latest = get_latest_github_commit()
                self.root.after(0, lambda: self._on_update_checked(latest, None))
            except Exception as exc:
                self.root.after(0, lambda e=exc: self._on_update_checked(None, e))

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_checked(self, latest: dict | None, error: Exception | None) -> None:
        self.btn_update.configure(state="normal")
        if error is not None or not latest:
            messagebox.showerror(self._tr("upd_err_t"), str(error or "Unknown error"))
            return

        current = read_version_info(ROOT)
        cur_sha = current.get("sha", "")
        new_sha = latest.get("sha", "")
        if cur_sha and new_sha and cur_sha == new_sha:
            messagebox.showinfo(self._tr("upd_latest_t"), self._tr("upd_latest", sha=latest.get("short_sha", "")))
            return

        confirm = messagebox.askyesno(
            self._tr("upd_avail_t"),
            self._tr(
                "upd_avail",
                cur=current.get("short_sha") or "unknown",
                new_sha=latest.get("short_sha") or "latest",
                date=(latest.get("date") or "")[:10],
                msg=latest.get("message") or "",
            ),
        )
        if not confirm:
            return

        was_running = _read_supervisor_pid() is not None
        if was_running:
            stop_supervisor()
            time.sleep(0.5)

        self.btn_update.configure(state="disabled")

        def log_cb(msg: str) -> None:
            self.root.after(0, lambda m=msg: self._append_log_line(m))

        def update_worker():
            try:
                info = perform_self_update(ROOT, log_cb)
                self.root.after(0, lambda: self._on_update_applied(info, was_running, None))
            except Exception as exc:
                self.root.after(0, lambda e=exc: self._on_update_applied(None, was_running, e))

        threading.Thread(target=update_worker, daemon=True).start()

    def _on_update_applied(self, info: dict | None, was_running: bool, error: Exception | None) -> None:
        self.btn_update.configure(state="normal")
        if error is not None:
            messagebox.showerror(self._tr("upd_err_t"), str(error))
            return
        if was_running:
            start_supervisor()
        self._update_status_labels(_read_supervisor_pid())
        messagebox.showinfo(
            self._tr("upd_done_t"),
            self._tr("upd_done", sha=(info or {}).get("short_sha", "")),
        )

    def _on_uninstall(self) -> None:
        if not messagebox.askyesno(self._tr("uninst_t"), self._tr("uninst_ask", path=ROOT)):
            return
        if messagebox.askyesno(self._tr("uninst_t"), self._tr("uninst_bak")):
            self._on_export()

        stop_supervisor()
        remove_shortcuts()
        if os.name == "nt":
            escaped = str(ROOT).replace("'", "''")
            ps_cmd = (
                f"Start-Sleep -Seconds 2; "
                f"Remove-Item -LiteralPath '{escaped}' -Recurse -Force -ErrorAction SilentlyContinue"
            )
            subprocess.Popen(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
                creationflags=_NO_WINDOW,
            )
        messagebox.showinfo(self._tr("uninst_done_t"), self._tr("uninst_done"))
        self.root.destroy()


def main() -> None:
    if "--start" in sys.argv:
        start_supervisor()
        return
    if "--stop" in sys.argv:
        stop_supervisor()
        return
    root = tk.Tk()
    LauncherApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
