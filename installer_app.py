"""Standalone GUI Setup Wizard for FudanBot (Traditional Chinese default + English toggle)."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk
import webbrowser

from config_schema import (
    CONFIG_FILENAME,
    DEFAULT_CONFIG,
    export_config_file,
    load_config_file,
    normalize_config,
    save_config_json,
)
from discord_setup import (
    DiscordAPIError,
    build_invite_url,
    list_guilds,
    setup_channels,
    verify_token,
)
from runtime_manager import (
    GITHUB_ARCHIVE_URL,
    create_portable_launcher_bat,
    create_shortcuts,
    download_bot_payload,
    get_latest_github_commit,
    install_dependencies,
    install_portable_python,
    write_version_info,
)


FONT_FAMILY = "Microsoft JhengHei UI" if os.name == "nt" else "Segoe UI"

COLORS = {
    "bg": "#F7F9FC",
    "card": "#FFFFFF",
    "sidebar": "#EDF1F7",
    "border": "#DCE3EE",
    "accent": "#5865F2",
    "accent_hover": "#4752C4",
    "success": "#16A34A",
    "warn_bg": "#FFF7ED",
    "warn_fg": "#9A3412",
    "text": "#1E293B",
    "muted": "#64748B",
}

STRINGS: dict[str, dict[str, str]] = {
    "zh_TW": {
        "win_title": "FudanBot 安裝精靈",
        "header_title": "FudanBot 安裝精靈",
        "header_sub": "免預先安裝 Python・自動設定 Discord 頻道・附帶快速啟動控制台",
        "lang_btn": "🌐 English",
        "step_label": "步驟 {cur} / {tot}",
        "back": "← 上一步",
        "next": "下一步 →",
        "install_btn": "開始安裝 →",
        "finish_btn": "完成",
        "step1_nav": "1. 歡迎與安裝位置",
        "step2_nav": "2. 機器人設定與功能",
        "step3_nav": "3. Discord 伺服器設定",
        "step4_nav": "4. 下載與安裝",
        "step5_nav": "5. 備份設定檔",
        "step6_nav": "6. 安裝完成",
        "p1_title": "歡迎使用 FudanBot 安裝精靈",
        "p1_desc": (
            "本精靈會在您的 Windows 電腦上獨立安裝 FudanBot，不需要事先安裝 Python。\n\n"
            "安裝流程包含：\n"
            "  • 設定 Discord Bot Token、擁有者 User ID 與所需功能（或直接匯入舊設定檔）。\n"
            "  • 自動檢查並建立公開廣播頻道與僅限擁有者可見的私密頻道。\n"
            "  • 自動下載可攜式 Python 3.14、機器人程式與瀏覽器元件。\n"
            "  • 建立桌面與開始功能表捷徑，方便日後一鍵啟動與管理。"
        ),
        "p1_loc_box": "安裝資料夾",
        "browse": "瀏覽...",
        "p1_sc_box": "建立捷徑與可攜選項",
        "p1_sc_desktop": "在桌面建立 FudanBot 控制台捷徑",
        "p1_sc_start": "在開始功能表建立捷徑",
        "p1_portable": "可攜 / USB 模式（將瀏覽器一起存放在安裝資料夾並建立 FudanBot.bat，適合隨身碟或重開機會還原的學校電腦）",
        "p1_src": "程式來源：{url}",
        "p2_import_box": "已經有儲存過的設定檔嗎？",
        "p2_import_btn": "📂 匯入設定檔 (.json / config.py)...",
        "p2_import_hint": "選填 — 匯入後會自動帶入所有欄位，並略過最後的備份下載步驟",
        "p2_import_done": "✓ 已匯入 {name} — 將自動略過備份下載步驟",
        "p2_cred_box": "Discord 機器人基本設定",
        "p2_token_lbl": "Bot Token *：",
        "p2_show": "顯示",
        "p2_owner_lbl": "擁有者 User ID *：",
        "p2_owner_hint": "提示：在 Discord 開啟「開發者模式」後，對自己的頭像按右鍵 →「複製使用者 ID」。用於擁有者指令與私密頻道權限。",
        "p2_prefix_lbl": "指令前綴：",
        "p2_feat_box": "選擇要啟用的功能",
        "p2_feat_bc": "校內廣播自動監控與 /broadcast 查詢（會下載 Chromium 瀏覽器）",
        "p2_feat_hw": "功課定時螢幕截圖（選用：/hsched、/hnow、/htoday 等）",
        "p2_feat_ai": "Gemini AI 問答助理（選用：/ai、/stop）",
        "p2_feat_log": "Discord 執行日誌轉傳（bot-log 頻道）",
        "p2_feat_watchdog": "異常主動告警（選用：登入連續失敗或異常重啟時 @ 通知管理員）",
        "p2_portal_box": "學校廣播系統登入設定",
        "p2_web_user": "登入帳號：",
        "p2_web_pass": "登入密碼：",
        "p2_bc_url": "廣播列表網址：",
        "p2_interval": "檢查間隔（秒）：",
        "p2_headless": "使用無頭模式執行瀏覽器（建議勾選，僅除錯時取消）",
        "p2_ai_box": "Gemini AI 進階設定",
        "p2_ai_role": "允許使用 /ai 的身分組 ID（選填）：",
        "p2_ai_model": "Gemini 模型名稱：",
        "p2_ai_keys": "Gemini API 金鑰（選填，每行一組 — 設定頻道時將自動張貼至 #ai-api-keys）：",
        "p3_title": "Discord 伺服器與頻道自動設定",
        "p3_checking": "正在驗證 Bot Token 並讀取已加入的 Discord 伺服器...",
        "p3_refresh": "🔄 重新整理伺服器",
        "p3_invite_box": "機器人尚未加入任何 Discord 伺服器",
        "p3_invite_desc": (
            "您的 Bot Token 驗證成功，但此機器人目前尚未加入任何 Discord 伺服器。\n"
            "請先點擊下方按鈕將機器人邀請至您的伺服器，完成後再點擊右上角的「🔄 重新整理伺服器」。"
        ),
        "p3_open_invite": "🔗 在瀏覽器開啟邀請連結",
        "p3_copy_invite": "📋 複製邀請連結",
        "p3_setup_box": "頻道設定方式",
        "p3_auto_chk": "自動建立 / 對應所需的 Discord 頻道（首次設定建議勾選）",
        "p3_mode_same": "同一個伺服器 — 公開廣播/功課頻道保持公開，日誌與資料頻道自動鎖定為「僅擁有者與機器人可見」",
        "p3_mode_sep": "分開兩個伺服器 — 公開頻道與私密日誌/資料頻道分別建立在不同伺服器",
        "p3_pub_srv": "公開 / 廣播伺服器：",
        "p3_main_srv": "選擇 Discord 伺服器：",
        "p3_priv_srv": "私密 / 日誌伺服器：",
        "p3_ch_bc": "廣播頻道名稱：",
        "p3_ch_hw": "功課頻道名稱：",
        "p3_ch_log": "日誌頻道名稱：",
        "p3_preview_lbl": "將建立或沿用的頻道：",
        "p3_run_setup": "⚡ 立即建立 / 檢查頻道",
        "p3_run_hint": "（或直接點擊「開始安裝 →」時自動執行）",
        "p3_manual_box": "手動 / 已匯入的頻道 ID（填 0 代表依頻道名稱自動尋找）",
        "p3_m_bc": "廣播頻道 ID：",
        "p3_m_hw": "功課頻道 ID：",
        "p3_m_log": "日誌頻道 ID：",
        "p3_m_refs": "通知名單資料 ID：",
        "p3_m_hwdata": "功課排程資料 ID：",
        "p3_m_aikey": "AI 金鑰頻道 ID：",
        "p4_title": "正在下載並安裝可攜式 Python 與 FudanBot",
        "p4_ready": "準備開始安裝...",
        "p5_title": "建議：下載備份您的設定檔",
        "p5_desc": (
            "您的 FudanBot 設定檔（包含 Bot Token、擁有者 ID、已啟用功能與自動建立的頻道 ID）已經完成。\n\n"
            "強烈建議您立即下載一份備份保存在安全的位置。未來若需重灌或移至其他電腦，"
            "只要在設定第一步「匯入設定檔」，即可略過所有重複輸入與頻道設定！\n\n"
            "⚠️ 注意：設定檔內含您的 Discord Bot Token，請妥善保管並勿公開上傳。"
        ),
        "p5_save_btn": "💾 下載 / 儲存設定檔 (.json 或 .py)...",
        "p5_saved": "✓ 已成功儲存備份至：{path}",
        "p6_title": "FudanBot 安裝完成！",
        "p6_summary": (
            "FudanBot 已成功安裝至：\n  {path}\n\n"
            "日後管理與啟動方式：\n"
            "  • 開啟桌面或開始功能表的「FudanBot」控制台，即可一鍵啟動/停止機器人、查看日誌、匯入/匯出設定、檢查更新或解除安裝。"
        ),
        "p6_launch": "立即在背景啟動 FudanBot（無主控台視窗）",
        "err_path": "請選擇有效的安裝資料夾。",
        "err_token": "請輸入 Discord Bot Token（或匯入先前的設定檔）。",
        "err_owner": "請輸入有效的數字型 Discord 使用者 ID（用於擁有者指令與私密頻道權限）。",
        "err_feat": "請至少勾選一項機器人功能。",
        "err_no_srv_title": "尚未加入伺服器",
        "err_no_srv_ask": "機器人目前尚未加入任何 Discord 伺服器。\n您仍可繼續安裝檔案並稍後再邀請機器人，或按「否」留在此頁先邀請機器人。\n\n確定要繼續安裝嗎？",
        "err_install": "安裝失敗",
        "err_setup": "頻道設定失敗",
        "err_import": "匯入失敗",
        "err_save": "儲存失敗",
    },
    "en": {
        "win_title": "FudanBot Setup Wizard",
        "header_title": "FudanBot Setup Wizard",
        "header_sub": "No Python pre-install needed • Auto Discord channels • Quick Launcher included",
        "lang_btn": "🌐 繁體中文",
        "step_label": "Step {cur} of {tot}",
        "back": "← Back",
        "next": "Next →",
        "install_btn": "Install →",
        "finish_btn": "Finish",
        "step1_nav": "1. Welcome & Folder",
        "step2_nav": "2. Settings & Features",
        "step3_nav": "3. Discord Channels",
        "step4_nav": "4. Download & Install",
        "step5_nav": "5. Config Backup",
        "step6_nav": "6. Complete",
        "p1_title": "Welcome to the FudanBot Setup Wizard",
        "p1_desc": (
            "This wizard installs FudanBot cleanly on Windows without requiring Python beforehand.\n\n"
            "What this wizard does:\n"
            "  • Configure your Bot Token, Owner User ID, and optional features (or import a saved config).\n"
            "  • Optionally auto-create public broadcast channels and owner-only private channels.\n"
            "  • Download portable Python 3.14, bot files from GitHub, and dependencies.\n"
            "  • Install Desktop & Start Menu shortcuts for one-click launch and control."
        ),
        "p1_loc_box": "Installation Folder",
        "browse": "Browse...",
        "p1_sc_box": "Shortcuts & Portability",
        "p1_sc_desktop": "Create Desktop shortcut (FudanBot Control Panel)",
        "p1_sc_start": "Create Start Menu shortcut",
        "p1_portable": "Portable / USB Mode (store Chromium inside install folder + create FudanBot.bat for USB or Deep-Freeze PCs)",
        "p1_src": "Source: {url}",
        "p2_import_box": "Already have a saved config file?",
        "p2_import_btn": "📂 Import Saved Config (.json / config.py)...",
        "p2_import_hint": "Optional — pre-fills all fields and skips the backup download step",
        "p2_import_done": "✓ Imported {name} — backup download step will be skipped",
        "p2_cred_box": "Discord Bot Credentials",
        "p2_token_lbl": "Bot Token *:",
        "p2_show": "Show",
        "p2_owner_lbl": "Owner User ID *:",
        "p2_owner_hint": "Tip: Enable Developer Mode in Discord, right-click yourself → Copy User ID. Used for owner commands & private channels.",
        "p2_prefix_lbl": "Command Prefix:",
        "p2_feat_box": "Features to Enable",
        "p2_feat_bc": "School Broadcast Monitor & /broadcast commands (downloads Chromium)",
        "p2_feat_hw": "Scheduled Homework Screenshots (optional: /hsched, /hnow, /htoday, etc.)",
        "p2_feat_ai": "Gemini AI Assistant (optional: /ai, /stop)",
        "p2_feat_log": "Discord Runtime Logging (bot-log channel)",
        "p2_feat_watchdog": "Watchdog Health Alerts (optional: @ping admin on repeated login failures or crash restarts)",
        "p2_portal_box": "School Broadcast Portal Settings",
        "p2_web_user": "Web Username:",
        "p2_web_pass": "Web Password:",
        "p2_bc_url": "Broadcast Page URL:",
        "p2_interval": "Check Interval (sec):",
        "p2_headless": "Run browser headless (recommended; uncheck only for debugging)",
        "p2_ai_box": "Gemini AI Options",
        "p2_ai_role": "AI Access Role ID (optional):",
        "p2_ai_model": "Gemini Model:",
        "p2_ai_keys": "Gemini API Key(s) (optional, one per line — auto-posted to #ai-api-keys):",
        "p3_title": "Discord Server & Channel Setup",
        "p3_checking": "Validating Bot Token and checking joined Discord servers...",
        "p3_refresh": "🔄 Refresh Servers",
        "p3_invite_box": "Bot Not In Any Discord Server Yet",
        "p3_invite_desc": (
            "Your Bot Token is valid, but this bot hasn't been added to any server yet.\n"
            "Please invite the bot to your Discord server(s) first, then click '🔄 Refresh Servers'."
        ),
        "p3_open_invite": "🔗 Open Bot Invite Link in Browser",
        "p3_copy_invite": "📋 Copy Invite URL",
        "p3_setup_box": "Channel Setup Options",
        "p3_auto_chk": "Automatically create / reuse required Discord channels (recommended for first setup)",
        "p3_mode_same": "Same server — keep broadcast/homework public, lock logging & data channels to Owner + Bot only",
        "p3_mode_sep": "Separate servers — use one server for public channels and another for private logging/data",
        "p3_pub_srv": "Public / Broadcast Server:",
        "p3_main_srv": "Discord Server:",
        "p3_priv_srv": "Private / Logging Server:",
        "p3_ch_bc": "Broadcast channel:",
        "p3_ch_hw": "Homework channel:",
        "p3_ch_log": "Log channel:",
        "p3_preview_lbl": "Channels to create / reuse:",
        "p3_run_setup": "⚡ Run Channel Setup Now",
        "p3_run_hint": "(Or click 'Install →' to run automatically)",
        "p3_manual_box": "Manual / Imported Channel IDs (0 uses channel name lookup)",
        "p3_m_bc": "Broadcast Channel ID:",
        "p3_m_hw": "Homework Channel ID:",
        "p3_m_log": "Log Channel ID:",
        "p3_m_refs": "User Refs Data ID:",
        "p3_m_hwdata": "Homework Data ID:",
        "p3_m_aikey": "AI API Keys Ch ID:",
        "p4_title": "Downloading & Installing Portable Python and FudanBot",
        "p4_ready": "Ready to install...",
        "p5_title": "Recommended: Download Your Config Backup",
        "p5_desc": (
            "Your FudanBot configuration (Bot Token, Owner User ID, enabled features, and Channel IDs) is ready.\n\n"
            "We recommend saving a backup copy of this file. On future reinstalls or new PCs, simply import it "
            "on the settings step to skip re-entering everything.\n\n"
            "⚠️ Keep this file private — it contains your Discord Bot Token."
        ),
        "p5_save_btn": "💾 Download / Save Config File (.json or .py)...",
        "p5_saved": "✓ Saved backup to: {path}",
        "p6_title": "FudanBot Installation Complete!",
        "p6_summary": (
            "FudanBot has been installed to:\n  {path}\n\n"
            "Management & quick restart:\n"
            "  • Open 'FudanBot' from your Desktop or Start Menu to start/stop the bot, view logs, import/export configs, check for updates, or uninstall."
        ),
        "p6_launch": "Start FudanBot now (windowless background mode)",
        "err_path": "Please choose a valid installation folder.",
        "err_token": "Please enter your Discord Bot Token (or import a saved config).",
        "err_owner": "Please enter a valid numeric Discord User ID.",
        "err_feat": "Please enable at least one feature.",
        "err_no_srv_title": "Bot Not In Any Server",
        "err_no_srv_ask": "The bot is not in any server yet.\nContinue installing anyway and invite later, or click No to stay here?\n\nContinue anyway?",
        "err_install": "Installation Failed",
        "err_setup": "Channel Setup Failed",
        "err_import": "Import Failed",
        "err_save": "Save Failed",
    },
}


def _default_install_dir() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "FudanBot"
    return Path.home() / "FudanBot"


def _find_local_fallback() -> Path | None:
    candidates = [
        Path(__file__).resolve().parent.parent / "github-upload",
        Path(sys.executable).resolve().parent.parent / "github-upload",
        Path(sys.executable).resolve().parent / "github-upload",
    ]
    for candidate in candidates:
        if (candidate / "fudanbot" / "fudan_bot.py").is_file():
            return candidate
    return None


def _resolve_asset(filename: str) -> Path | None:
    bases: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bases.append(Path(meipass) / "assets")
    bases.append(Path(__file__).resolve().parent / "assets")
    for base in bases:
        candidate = base / filename
        if candidate.is_file():
            return candidate
    return None


class FudanBotInstallerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.lang = "zh_TW"
        self.root.geometry("900x670")
        self.root.minsize(800, 600)
        self.root.configure(bg=COLORS["bg"])
        self._header_logo_img = None
        self._apply_window_icon()

        self.current_step = 0
        self.imported_config = False
        self.imported_filename = ""
        self.backup_saved_path = ""
        self.install_succeeded = False
        self.bot_user: dict | None = None
        self.guilds: list[dict] = []
        self.channel_setup_done = False

        self.config_data: dict = dict(DEFAULT_CONFIG)

        # Variables
        self.var_install_dir = tk.StringVar(value=str(_default_install_dir()))
        self.var_desktop_shortcut = tk.BooleanVar(value=True)
        self.var_startmenu_shortcut = tk.BooleanVar(value=True)
        self.var_portable_mode = tk.BooleanVar(value=False)

        self.var_token = tk.StringVar()
        self.var_show_token = tk.BooleanVar(value=False)
        self.var_owner_id = tk.StringVar()
        self.var_prefix = tk.StringVar(value="/")
        self.var_enable_broadcast = tk.BooleanVar(value=True)
        self.var_enable_homework = tk.BooleanVar(value=False)
        self.var_enable_ai = tk.BooleanVar(value=False)
        self.var_enable_logging = tk.BooleanVar(value=True)
        self.var_enable_watchdog = tk.BooleanVar(value=False)

        self.var_web_user = tk.StringVar(value=str(DEFAULT_CONFIG["WEB_USERNAME"]))
        self.var_web_pass = tk.StringVar(value=str(DEFAULT_CONFIG["WEB_PASSWORD"]))
        self.var_broadcast_page = tk.StringVar(value=str(DEFAULT_CONFIG["BROADCAST_PAGE"]))
        self.var_check_interval = tk.StringVar(value=str(DEFAULT_CONFIG["CHECK_INTERVAL"]))
        self.var_headless = tk.BooleanVar(value=bool(DEFAULT_CONFIG["HEADLESS"]))

        self.var_ai_role_id = tk.StringVar()
        self.var_ai_model = tk.StringVar(value=str(DEFAULT_CONFIG["AI_MODEL"]))

        self.var_auto_setup = tk.BooleanVar(value=True)
        self.var_server_mode = tk.StringVar(value="same")
        self.var_public_guild = tk.StringVar()
        self.var_private_guild = tk.StringVar()
        self.var_target_ch_name = tk.StringVar(value="廣播")
        self.var_homework_ch_name = tk.StringVar(value="功課")
        self.var_log_ch_name = tk.StringVar(value="bot-log")
        self.var_discord_status = tk.StringVar(value="")

        self.var_target_ch_id = tk.StringVar(value="0")
        self.var_homework_ch_id = tk.StringVar(value="0")
        self.var_log_ch_id = tk.StringVar(value="0")
        self.var_refs_ch_id = tk.StringVar(value="0")
        self.var_hw_data_ch_id = tk.StringVar(value="0")
        self.var_ai_key_ch_id = tk.StringVar(value="0")

        self.var_install_status = tk.StringVar(value="")
        self.var_progress = tk.DoubleVar(value=0.0)
        self.var_launch_now = tk.BooleanVar(value=True)

        self._configure_styles()
        self._build_ui()
        self._apply_language()
        self._show_step(0)

    def _tr(self, key: str, **kwargs) -> str:
        text = STRINGS[self.lang].get(key, key)
        return text.format(**kwargs) if kwargs else text

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure(".", font=(FONT_FAMILY, 9), background=COLORS["bg"], foreground=COLORS["text"])
        style.configure("TFrame", background=COLORS["bg"])
        style.configure("Card.TFrame", background=COLORS["card"])
        style.configure("Card.TLabelframe", background=COLORS["card"], bordercolor=COLORS["border"])
        style.configure(
            "Card.TLabelframe.Label",
            background=COLORS["card"],
            foreground=COLORS["text"],
            font=(FONT_FAMILY, 9, "bold"),
        )
        style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"])
        style.configure("Card.TLabel", background=COLORS["card"], foreground=COLORS["text"])
        style.configure("Muted.TLabel", background=COLORS["bg"], foreground=COLORS["muted"])
        style.configure("CardMuted.TLabel", background=COLORS["card"], foreground=COLORS["muted"])
        style.configure("TCheckbutton", background=COLORS["card"], foreground=COLORS["text"])
        style.configure("TRadiobutton", background=COLORS["card"], foreground=COLORS["text"])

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

    def _build_ui(self) -> None:
        # Top Header
        header = tk.Frame(self.root, bg=COLORS["card"], padx=20, pady=12)
        header.pack(fill="x")
        if self._header_logo_img is not None:
            tk.Label(header, image=self._header_logo_img, bg=COLORS["card"]).pack(side="left", padx=(0, 12))
        hdr_left = tk.Frame(header, bg=COLORS["card"])
        hdr_left.pack(side="left", fill="x", expand=True)
        self.lbl_header_title = tk.Label(
            hdr_left,
            text="",
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=(FONT_FAMILY, 14, "bold"),
            anchor="w",
        )
        self.lbl_header_title.pack(anchor="w")
        self.lbl_header_sub = tk.Label(
            hdr_left,
            text="",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT_FAMILY, 9),
            anchor="w",
        )
        self.lbl_header_sub.pack(anchor="w", pady=(2, 0))

        self.btn_lang = ttk.Button(header, text="", command=self._toggle_language)
        self.btn_lang.pack(side="right", anchor="center")

        tk.Frame(self.root, bg=COLORS["border"], height=1).pack(fill="x")

        # Main Body: Left Sidebar + Right Content
        body = tk.Frame(self.root, bg=COLORS["bg"])
        body.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(body, bg=COLORS["sidebar"], width=200, padx=14, pady=18)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self.nav_labels: list[tk.Label] = []
        for idx in range(6):
            lbl = tk.Label(
                self.sidebar,
                text="",
                bg=COLORS["sidebar"],
                fg=COLORS["muted"],
                font=(FONT_FAMILY, 9),
                anchor="w",
                padx=8,
                pady=7,
            )
            lbl.pack(fill="x", pady=2)
            self.nav_labels.append(lbl)

        tk.Frame(body, bg=COLORS["border"], width=1).pack(side="left", fill="y")

        self.page_container = ttk.Frame(body, padding=(22, 16))
        self.page_container.pack(side="left", fill="both", expand=True)

        # Bottom Footer
        tk.Frame(self.root, bg=COLORS["border"], height=1).pack(fill="x")
        footer = tk.Frame(self.root, bg=COLORS["card"], padx=20, pady=12)
        footer.pack(fill="x")

        self.lbl_step_indicator = tk.Label(
            footer,
            text="",
            bg=COLORS["card"],
            fg=COLORS["muted"],
            font=(FONT_FAMILY, 9),
        )
        self.lbl_step_indicator.pack(side="left")

        self.btn_next = tk.Button(
            footer,
            text="",
            command=self._on_next,
            bg=COLORS["accent"],
            fg="#FFFFFF",
            activebackground=COLORS["accent_hover"],
            activeforeground="#FFFFFF",
            relief="flat",
            font=(FONT_FAMILY, 9, "bold"),
            padx=18,
            pady=6,
            cursor="hand2",
        )
        self.btn_next.pack(side="right", padx=(8, 0))

        self.btn_back = ttk.Button(footer, text="", command=self._on_back)
        self.btn_back.pack(side="right")

        self.pages: list[ttk.Frame] = [
            self._build_page_welcome(),
            self._build_page_settings(),
            self._build_page_discord(),
            self._build_page_install(),
            self._build_page_backup(),
            self._build_page_finish(),
        ]

    def _build_page_welcome(self) -> ttk.Frame:
        frame = ttk.Frame(self.page_container)
        self.lbl_p1_title = ttk.Label(frame, text="", font=(FONT_FAMILY, 13, "bold"))
        self.lbl_p1_title.pack(anchor="w", pady=(0, 8))

        self.lbl_p1_desc = ttk.Label(frame, text="", justify="left", wraplength=610)
        self.lbl_p1_desc.pack(anchor="w", pady=(0, 14))

        self.box_p1_loc = ttk.LabelFrame(frame, text="", style="Card.TLabelframe", padding=12)
        self.box_p1_loc.pack(fill="x", pady=(0, 12))
        row = ttk.Frame(self.box_p1_loc, style="Card.TFrame")
        row.pack(fill="x")
        ttk.Entry(row, textvariable=self.var_install_dir).pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.btn_browse = ttk.Button(row, text="", command=self._browse_install_dir)
        self.btn_browse.pack(side="right")

        self.box_p1_sc = ttk.LabelFrame(frame, text="", style="Card.TLabelframe", padding=12)
        self.box_p1_sc.pack(fill="x")
        self.chk_p1_desktop = ttk.Checkbutton(self.box_p1_sc, text="", variable=self.var_desktop_shortcut)
        self.chk_p1_desktop.pack(anchor="w", pady=2)
        self.chk_p1_start = ttk.Checkbutton(self.box_p1_sc, text="", variable=self.var_startmenu_shortcut)
        self.chk_p1_start.pack(anchor="w", pady=2)
        self.chk_p1_portable = ttk.Checkbutton(self.box_p1_sc, text="", variable=self.var_portable_mode)
        self.chk_p1_portable.pack(anchor="w", pady=2)

        self.lbl_p1_src = ttk.Label(frame, text="", style="Muted.TLabel", wraplength=610)
        self.lbl_p1_src.pack(anchor="w", pady=(14, 0))
        return frame

    def _build_page_settings(self) -> ttk.Frame:
        outer = ttk.Frame(self.page_container)

        self.box_p2_import = ttk.LabelFrame(outer, text="", style="Card.TLabelframe", padding=10)
        self.box_p2_import.pack(fill="x", pady=(0, 8))
        self.btn_import = ttk.Button(self.box_p2_import, text="", command=self._import_config_dialog)
        self.btn_import.pack(side="left")
        self.lbl_import_badge = ttk.Label(
            self.box_p2_import,
            text="",
            style="CardMuted.TLabel",
            wraplength=390,
        )
        self.lbl_import_badge.pack(side="left", padx=(10, 0))

        canvas = tk.Canvas(outer, highlightthickness=0, bg=COLORS["bg"])
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        scroll_body = ttk.Frame(canvas, padding=(2, 2, 10, 4))
        scroll_body.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_win = canvas.create_window((0, 0), window=scroll_body, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(canvas_win, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def _on_wheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", _on_wheel))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

        # Credentials
        self.box_p2_cred = ttk.LabelFrame(scroll_body, text="", style="Card.TLabelframe", padding=10)
        self.box_p2_cred.pack(fill="x", pady=(0, 8))
        self.box_p2_cred.columnconfigure(1, weight=1)

        self.lbl_token = ttk.Label(self.box_p2_cred, text="", style="Card.TLabel")
        self.lbl_token.grid(row=0, column=0, sticky="w", pady=3, padx=(0, 8))
        tok_row = ttk.Frame(self.box_p2_cred, style="Card.TFrame")
        tok_row.grid(row=0, column=1, sticky="ew", pady=3)
        self.entry_token = ttk.Entry(tok_row, textvariable=self.var_token, show="*")
        self.entry_token.pack(side="left", fill="x", expand=True)
        self.chk_show_tok = ttk.Checkbutton(
            tok_row,
            text="",
            variable=self.var_show_token,
            command=self._toggle_token_visibility,
        )
        self.chk_show_tok.pack(side="right", padx=(6, 0))

        self.lbl_owner = ttk.Label(self.box_p2_cred, text="", style="Card.TLabel")
        self.lbl_owner.grid(row=1, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Entry(self.box_p2_cred, textvariable=self.var_owner_id).grid(row=1, column=1, sticky="ew", pady=3)
        self.lbl_owner_hint = ttk.Label(self.box_p2_cred, text="", style="CardMuted.TLabel", wraplength=440)
        self.lbl_owner_hint.grid(row=2, column=1, sticky="w", pady=(0, 4))

        self.lbl_prefix = ttk.Label(self.box_p2_cred, text="", style="Card.TLabel")
        self.lbl_prefix.grid(row=3, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Entry(self.box_p2_cred, textvariable=self.var_prefix, width=10).grid(row=3, column=1, sticky="w", pady=3)

        # Features
        self.box_p2_feat = ttk.LabelFrame(scroll_body, text="", style="Card.TLabelframe", padding=10)
        self.box_p2_feat.pack(fill="x", pady=(0, 8))
        self.chk_feat_bc = ttk.Checkbutton(
            self.box_p2_feat,
            text="",
            variable=self.var_enable_broadcast,
            command=self._update_channel_preview,
        )
        self.chk_feat_bc.pack(anchor="w", pady=2)
        self.chk_feat_hw = ttk.Checkbutton(
            self.box_p2_feat,
            text="",
            variable=self.var_enable_homework,
            command=self._update_channel_preview,
        )
        self.chk_feat_hw.pack(anchor="w", pady=2)
        self.chk_feat_ai = ttk.Checkbutton(
            self.box_p2_feat,
            text="",
            variable=self.var_enable_ai,
            command=self._on_ai_toggle,
        )
        self.chk_feat_ai.pack(anchor="w", pady=2)
        self.chk_feat_log = ttk.Checkbutton(
            self.box_p2_feat,
            text="",
            variable=self.var_enable_logging,
            command=self._update_channel_preview,
        )
        self.chk_feat_log.pack(anchor="w", pady=2)
        self.chk_feat_watchdog = ttk.Checkbutton(
            self.box_p2_feat,
            text="",
            variable=self.var_enable_watchdog,
        )
        self.chk_feat_watchdog.pack(anchor="w", pady=2)

        # Portal settings
        self.box_p2_portal = ttk.LabelFrame(scroll_body, text="", style="Card.TLabelframe", padding=10)
        self.box_p2_portal.pack(fill="x", pady=(0, 8))
        self.box_p2_portal.columnconfigure(1, weight=1)

        self.lbl_web_user = ttk.Label(self.box_p2_portal, text="", style="Card.TLabel")
        self.lbl_web_user.grid(row=0, column=0, sticky="w", pady=2, padx=(0, 8))
        ttk.Entry(self.box_p2_portal, textvariable=self.var_web_user).grid(row=0, column=1, sticky="ew", pady=2)

        self.lbl_web_pass = ttk.Label(self.box_p2_portal, text="", style="Card.TLabel")
        self.lbl_web_pass.grid(row=1, column=0, sticky="w", pady=2, padx=(0, 8))
        ttk.Entry(self.box_p2_portal, textvariable=self.var_web_pass).grid(row=1, column=1, sticky="ew", pady=2)

        self.lbl_bc_url = ttk.Label(self.box_p2_portal, text="", style="Card.TLabel")
        self.lbl_bc_url.grid(row=2, column=0, sticky="w", pady=2, padx=(0, 8))
        ttk.Entry(self.box_p2_portal, textvariable=self.var_broadcast_page).grid(row=2, column=1, sticky="ew", pady=2)

        self.lbl_interval = ttk.Label(self.box_p2_portal, text="", style="Card.TLabel")
        self.lbl_interval.grid(row=3, column=0, sticky="w", pady=2, padx=(0, 8))
        ttk.Entry(self.box_p2_portal, textvariable=self.var_check_interval, width=12).grid(
            row=3, column=1, sticky="w", pady=2
        )

        self.chk_headless = ttk.Checkbutton(self.box_p2_portal, text="", variable=self.var_headless)
        self.chk_headless.grid(row=4, column=1, sticky="w", pady=2)

        # AI Box (shown only when AI enabled)
        self.ai_box = ttk.LabelFrame(scroll_body, text="", style="Card.TLabelframe", padding=10)
        self.ai_box.columnconfigure(1, weight=1)

        self.lbl_ai_role = ttk.Label(self.ai_box, text="", style="Card.TLabel")
        self.lbl_ai_role.grid(row=0, column=0, sticky="w", pady=2, padx=(0, 8))
        ttk.Entry(self.ai_box, textvariable=self.var_ai_role_id).grid(row=0, column=1, sticky="ew", pady=2)

        self.lbl_ai_model = ttk.Label(self.ai_box, text="", style="Card.TLabel")
        self.lbl_ai_model.grid(row=1, column=0, sticky="w", pady=2, padx=(0, 8))
        ttk.Entry(self.ai_box, textvariable=self.var_ai_model).grid(row=1, column=1, sticky="ew", pady=2)

        self.lbl_ai_keys = ttk.Label(self.ai_box, text="", style="Card.TLabel", wraplength=540)
        self.lbl_ai_keys.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 2))
        self.txt_gemini_keys = tk.Text(self.ai_box, height=3, width=50, font=(FONT_FAMILY, 9))
        self.txt_gemini_keys.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 2))

        self._on_ai_toggle()
        return outer

    def _build_page_discord(self) -> ttk.Frame:
        frame = ttk.Frame(self.page_container)
        self.lbl_p3_title = ttk.Label(frame, text="", font=(FONT_FAMILY, 13, "bold"))
        self.lbl_p3_title.pack(anchor="w", pady=(0, 6))

        status_bar = ttk.Frame(frame)
        status_bar.pack(fill="x", pady=(0, 8))
        ttk.Label(
            status_bar,
            textvariable=self.var_discord_status,
            foreground=COLORS["accent"],
            font=(FONT_FAMILY, 9, "bold"),
            wraplength=470,
        ).pack(side="left", fill="x", expand=True)
        self.btn_refresh_guilds = ttk.Button(status_bar, text="", command=self._refresh_discord_guilds)
        self.btn_refresh_guilds.pack(side="right")

        # Invite box (0 servers)
        self.invite_box = ttk.LabelFrame(frame, text="", style="Card.TLabelframe", padding=12)
        self.lbl_invite_desc = ttk.Label(
            self.invite_box,
            text="",
            style="Card.TLabel",
            wraplength=580,
            justify="left",
        )
        self.lbl_invite_desc.pack(anchor="w", pady=(0, 8))
        inv_btns = ttk.Frame(self.invite_box, style="Card.TFrame")
        inv_btns.pack(fill="x")
        self.btn_open_invite = ttk.Button(inv_btns, text="", command=self._open_invite_url)
        self.btn_open_invite.pack(side="left")
        self.btn_copy_invite = ttk.Button(inv_btns, text="", command=self._copy_invite_url)
        self.btn_copy_invite.pack(side="left", padx=(8, 0))
        self.var_invite_url = tk.StringVar(value="")
        ttk.Entry(self.invite_box, textvariable=self.var_invite_url, state="readonly").pack(fill="x", pady=(8, 0))

        # Auto-setup box
        self.setup_box = ttk.LabelFrame(frame, text="", style="Card.TLabelframe", padding=10)
        self.chk_auto_setup = ttk.Checkbutton(
            self.setup_box,
            text="",
            variable=self.var_auto_setup,
            command=self._refresh_discord_mode_widgets,
        )
        self.chk_auto_setup.pack(anchor="w", pady=(0, 6))

        self.mode_frame = ttk.Frame(self.setup_box, style="Card.TFrame")
        self.mode_frame.pack(fill="x")

        self.rad_same = ttk.Radiobutton(
            self.mode_frame,
            text="",
            variable=self.var_server_mode,
            value="same",
            command=self._refresh_discord_mode_widgets,
        )
        self.rad_same.pack(anchor="w", pady=2)
        self.rad_sep = ttk.Radiobutton(
            self.mode_frame,
            text="",
            variable=self.var_server_mode,
            value="separate",
            command=self._refresh_discord_mode_widgets,
        )
        self.rad_sep.pack(anchor="w", pady=2)

        pick_grid = ttk.Frame(self.mode_frame, style="Card.TFrame", padding=(0, 8, 0, 4))
        pick_grid.pack(fill="x")
        pick_grid.columnconfigure(1, weight=1)

        self.lbl_pub_guild = ttk.Label(pick_grid, text="", style="Card.TLabel")
        self.lbl_pub_guild.grid(row=0, column=0, sticky="w", padx=(0, 8), pady=3)
        self.cmb_pub_guild = ttk.Combobox(pick_grid, textvariable=self.var_public_guild, state="readonly")
        self.cmb_pub_guild.grid(row=0, column=1, sticky="ew", pady=3)

        self.lbl_priv_guild = ttk.Label(pick_grid, text="", style="Card.TLabel")
        self.lbl_priv_guild.grid(row=1, column=0, sticky="w", padx=(0, 8), pady=3)
        self.cmb_priv_guild = ttk.Combobox(pick_grid, textvariable=self.var_private_guild, state="readonly")
        self.cmb_priv_guild.grid(row=1, column=1, sticky="ew", pady=3)

        names_row = ttk.Frame(self.mode_frame, style="Card.TFrame", padding=(0, 4, 0, 4))
        names_row.pack(fill="x")
        self.lbl_ch_bc = ttk.Label(names_row, text="", style="Card.TLabel")
        self.lbl_ch_bc.pack(side="left")
        ttk.Entry(names_row, textvariable=self.var_target_ch_name, width=10).pack(side="left", padx=(4, 10))
        self.lbl_ch_hw = ttk.Label(names_row, text="", style="Card.TLabel")
        self.lbl_ch_hw.pack(side="left")
        ttk.Entry(names_row, textvariable=self.var_homework_ch_name, width=10).pack(side="left", padx=(4, 10))
        self.lbl_ch_log = ttk.Label(names_row, text="", style="Card.TLabel")
        self.lbl_ch_log.pack(side="left")
        ttk.Entry(names_row, textvariable=self.var_log_ch_name, width=10).pack(side="left", padx=(4, 0))

        self.lbl_ch_preview = ttk.Label(
            self.mode_frame,
            text="",
            style="CardMuted.TLabel",
            wraplength=580,
            justify="left",
        )
        self.lbl_ch_preview.pack(anchor="w", pady=(4, 4))

        action_row = ttk.Frame(self.mode_frame, style="Card.TFrame", padding=(0, 4, 0, 0))
        action_row.pack(fill="x")
        self.btn_run_channel_setup = ttk.Button(action_row, text="", command=self._run_channel_setup_async)
        self.btn_run_channel_setup.pack(side="left")
        self.lbl_run_hint = ttk.Label(action_row, text="", style="CardMuted.TLabel")
        self.lbl_run_hint.pack(side="left", padx=(8, 0))

        # Manual box
        self.manual_box = ttk.LabelFrame(frame, text="", style="Card.TLabelframe", padding=8)
        self.manual_box.columnconfigure(1, weight=1)
        self.manual_box.columnconfigure(3, weight=1)
        self.manual_labels: list[tuple[ttk.Label, str]] = []
        fields = [
            ("p3_m_bc", self.var_target_ch_id, 0, 0),
            ("p3_m_hw", self.var_homework_ch_id, 0, 2),
            ("p3_m_log", self.var_log_ch_id, 1, 0),
            ("p3_m_refs", self.var_refs_ch_id, 1, 2),
            ("p3_m_hwdata", self.var_hw_data_ch_id, 2, 0),
            ("p3_m_aikey", self.var_ai_key_ch_id, 2, 2),
        ]
        for key, var, r, c in fields:
            lbl = ttk.Label(self.manual_box, text="", style="Card.TLabel")
            lbl.grid(row=r, column=c, sticky="w", padx=(0, 4), pady=2)
            self.manual_labels.append((lbl, key))
            ttk.Entry(self.manual_box, textvariable=var, width=18).grid(
                row=r, column=c + 1, sticky="ew", padx=(0, 10), pady=2
            )

        self.txt_discord_log = scrolledtext.ScrolledText(frame, height=6, state="disabled", font=("Consolas", 9))
        self.txt_discord_log.pack(fill="both", expand=True, pady=(8, 0))
        return frame

    def _build_page_install(self) -> ttk.Frame:
        frame = ttk.Frame(self.page_container)
        self.lbl_p4_title = ttk.Label(frame, text="", font=(FONT_FAMILY, 13, "bold"))
        self.lbl_p4_title.pack(anchor="w", pady=(0, 6))

        ttk.Label(frame, textvariable=self.var_install_status).pack(anchor="w", pady=(0, 6))
        ttk.Progressbar(frame, variable=self.var_progress, maximum=100.0, mode="determinate").pack(
            fill="x", pady=(0, 10)
        )
        self.txt_install_log = scrolledtext.ScrolledText(frame, height=18, state="disabled", font=("Consolas", 9))
        self.txt_install_log.pack(fill="both", expand=True)
        return frame

    def _build_page_backup(self) -> ttk.Frame:
        frame = ttk.Frame(self.page_container)
        self.lbl_p5_title = ttk.Label(frame, text="", font=(FONT_FAMILY, 13, "bold"))
        self.lbl_p5_title.pack(anchor="w", pady=(0, 10))

        card = ttk.Frame(frame, style="Card.TFrame", padding=16)
        card.pack(fill="x", pady=(0, 12))
        self.lbl_p5_desc = ttk.Label(card, text="", style="Card.TLabel", wraplength=580, justify="left")
        self.lbl_p5_desc.pack(anchor="w", pady=(0, 14))

        self.btn_save_backup = ttk.Button(card, text="", command=self._download_config_backup)
        self.btn_save_backup.pack(anchor="w")

        self.lbl_backup_saved = ttk.Label(card, text="", style="Card.TLabel", foreground=COLORS["success"])
        self.lbl_backup_saved.pack(anchor="w", pady=(10, 0))
        return frame

    def _build_page_finish(self) -> ttk.Frame:
        frame = ttk.Frame(self.page_container)
        self.lbl_p6_title = ttk.Label(frame, text="", font=(FONT_FAMILY, 14, "bold"), foreground=COLORS["success"])
        self.lbl_p6_title.pack(anchor="w", pady=(0, 10))

        card = ttk.Frame(frame, style="Card.TFrame", padding=16)
        card.pack(fill="x", pady=(0, 12))
        self.lbl_finish_summary = ttk.Label(card, text="", style="Card.TLabel", wraplength=580, justify="left")
        self.lbl_finish_summary.pack(anchor="w", pady=(0, 12))

        self.chk_launch_now = ttk.Checkbutton(card, text="", variable=self.var_launch_now)
        self.chk_launch_now.pack(anchor="w")
        return frame

    # ------------------------------------------------------------------ Language

    def _toggle_language(self) -> None:
        self.lang = "en" if self.lang == "zh_TW" else "zh_TW"
        self._apply_language()

    def _apply_language(self) -> None:
        self.root.title(self._tr("win_title"))
        self.lbl_header_title.configure(text=self._tr("header_title"))
        self.lbl_header_sub.configure(text=self._tr("header_sub"))
        self.btn_lang.configure(text=self._tr("lang_btn"))
        self.btn_back.configure(text=self._tr("back"))

        nav_keys = ["step1_nav", "step2_nav", "step3_nav", "step4_nav", "step5_nav", "step6_nav"]
        for lbl, key in zip(self.nav_labels, nav_keys):
            lbl.configure(text=self._tr(key))

        # Page 1
        self.lbl_p1_title.configure(text=self._tr("p1_title"))
        self.lbl_p1_desc.configure(text=self._tr("p1_desc"))
        self.box_p1_loc.configure(text=self._tr("p1_loc_box"))
        self.btn_browse.configure(text=self._tr("browse"))
        self.box_p1_sc.configure(text=self._tr("p1_sc_box"))
        self.chk_p1_desktop.configure(text=self._tr("p1_sc_desktop"))
        self.chk_p1_start.configure(text=self._tr("p1_sc_start"))
        self.chk_p1_portable.configure(text=self._tr("p1_portable"))
        self.lbl_p1_src.configure(text=self._tr("p1_src", url=GITHUB_ARCHIVE_URL))

        # Page 2
        self.box_p2_import.configure(text=self._tr("p2_import_box"))
        self.btn_import.configure(text=self._tr("p2_import_btn"))
        if self.imported_config:
            self.lbl_import_badge.configure(
                text=self._tr("p2_import_done", name=self.imported_filename),
                foreground=COLORS["success"],
            )
        else:
            self.lbl_import_badge.configure(text=self._tr("p2_import_hint"), foreground=COLORS["muted"])

        self.box_p2_cred.configure(text=self._tr("p2_cred_box"))
        self.lbl_token.configure(text=self._tr("p2_token_lbl"))
        self.chk_show_tok.configure(text=self._tr("p2_show"))
        self.lbl_owner.configure(text=self._tr("p2_owner_lbl"))
        self.lbl_owner_hint.configure(text=self._tr("p2_owner_hint"))
        self.lbl_prefix.configure(text=self._tr("p2_prefix_lbl"))

        self.box_p2_feat.configure(text=self._tr("p2_feat_box"))
        self.chk_feat_bc.configure(text=self._tr("p2_feat_bc"))
        self.chk_feat_hw.configure(text=self._tr("p2_feat_hw"))
        self.chk_feat_ai.configure(text=self._tr("p2_feat_ai"))
        self.chk_feat_log.configure(text=self._tr("p2_feat_log"))
        self.chk_feat_watchdog.configure(text=self._tr("p2_feat_watchdog"))

        self.box_p2_portal.configure(text=self._tr("p2_portal_box"))
        self.lbl_web_user.configure(text=self._tr("p2_web_user"))
        self.lbl_web_pass.configure(text=self._tr("p2_web_pass"))
        self.lbl_bc_url.configure(text=self._tr("p2_bc_url"))
        self.lbl_interval.configure(text=self._tr("p2_interval"))
        self.chk_headless.configure(text=self._tr("p2_headless"))

        self.ai_box.configure(text=self._tr("p2_ai_box"))
        self.lbl_ai_role.configure(text=self._tr("p2_ai_role"))
        self.lbl_ai_model.configure(text=self._tr("p2_ai_model"))
        self.lbl_ai_keys.configure(text=self._tr("p2_ai_keys"))

        # Page 3
        self.lbl_p3_title.configure(text=self._tr("p3_title"))
        self.btn_refresh_guilds.configure(text=self._tr("p3_refresh"))
        self.invite_box.configure(text=self._tr("p3_invite_box"))
        self.lbl_invite_desc.configure(text=self._tr("p3_invite_desc"))
        self.btn_open_invite.configure(text=self._tr("p3_open_invite"))
        self.btn_copy_invite.configure(text=self._tr("p3_copy_invite"))
        self.setup_box.configure(text=self._tr("p3_setup_box"))
        self.chk_auto_setup.configure(text=self._tr("p3_auto_chk"))
        self.rad_same.configure(text=self._tr("p3_mode_same"))
        self.rad_sep.configure(text=self._tr("p3_mode_sep"))
        self.lbl_ch_bc.configure(text=self._tr("p3_ch_bc"))
        self.lbl_ch_hw.configure(text=self._tr("p3_ch_hw"))
        self.lbl_ch_log.configure(text=self._tr("p3_ch_log"))
        self.btn_run_channel_setup.configure(text=self._tr("p3_run_setup"))
        self.lbl_run_hint.configure(text=self._tr("p3_run_hint"))
        self.manual_box.configure(text=self._tr("p3_manual_box"))
        for lbl, key in self.manual_labels:
            lbl.configure(text=self._tr(key))
        self._refresh_discord_mode_widgets()
        self._update_channel_preview()

        # Page 4, 5, 6
        self.lbl_p4_title.configure(text=self._tr("p4_title"))
        if not self.var_install_status.get():
            self.var_install_status.set(self._tr("p4_ready"))
        self.lbl_p5_title.configure(text=self._tr("p5_title"))
        self.lbl_p5_desc.configure(text=self._tr("p5_desc"))
        self.btn_save_backup.configure(text=self._tr("p5_save_btn"))
        if self.backup_saved_path:
            self.lbl_backup_saved.configure(text=self._tr("p5_saved", path=self.backup_saved_path))
        self.lbl_p6_title.configure(text=self._tr("p6_title"))
        self.chk_launch_now.configure(text=self._tr("p6_launch"))
        self._populate_finish_summary()
        self._update_nav_chrome()

    # ------------------------------------------------------------------ Helpers

    def _toggle_token_visibility(self) -> None:
        self.entry_token.configure(show="" if self.var_show_token.get() else "*")

    def _on_ai_toggle(self) -> None:
        if self.var_enable_ai.get():
            self.ai_box.pack(fill="x", pady=(0, 8))
        else:
            self.ai_box.pack_forget()
        self._update_channel_preview()

    def _update_channel_preview(self) -> None:
        if not hasattr(self, "lbl_ch_preview"):
            return
        items: list[str] = []
        if self.var_enable_broadcast.get():
            items.append(f"#{self.var_target_ch_name.get().strip() or '廣播'} (公開)")
            items.append("#user-references-data (私密)")
        if self.var_enable_homework.get():
            items.append(f"#{self.var_homework_ch_name.get().strip() or '功課'} (公開)")
            items.append("#homework-schedule-data (私密)")
        if self.var_enable_logging.get():
            items.append(f"#{self.var_log_ch_name.get().strip() or 'bot-log'} (私密)")
        if self.var_enable_ai.get():
            items.append("#ai-api-keys (私密)")
        joined = "、".join(items) if self.lang == "zh_TW" else ", ".join(items)
        self.lbl_ch_preview.configure(text=f"{self._tr('p3_preview_lbl')} {joined}")

    def _browse_install_dir(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.var_install_dir.get())
        if chosen:
            self.var_install_dir.set(chosen)

    def _append_text(self, widget: scrolledtext.ScrolledText, text: str) -> None:
        widget.configure(state="normal")
        widget.insert("end", text + "\n")
        widget.see("end")
        widget.configure(state="disabled")

    def _import_config_dialog(self) -> None:
        path = filedialog.askopenfilename(
            title=self._tr("p2_import_btn"),
            filetypes=[
                ("FudanBot Config Files", "*.json *.py"),
                ("JSON Config", "*.json"),
                ("Python Config", "*.py"),
                ("All Files", "*.*"),
            ],
        )
        if not path:
            return
        try:
            loaded = load_config_file(Path(path))
        except Exception as exc:
            messagebox.showerror(self._tr("err_import"), str(exc))
            return

        self.config_data = loaded
        self.imported_config = True
        self.imported_filename = Path(path).name
        self._apply_config_to_vars(loaded)
        self._apply_language()

    def _apply_config_to_vars(self, c: dict) -> None:
        self.var_token.set(c.get("DISCORD_TOKEN", ""))
        self.var_owner_id.set(str(c.get("OWNER_USER_ID", 0) or ""))
        self.var_prefix.set(c.get("BOT_PREFIX", "/"))
        self.var_enable_broadcast.set(bool(c.get("ENABLE_BROADCAST", True)))
        self.var_enable_homework.set(bool(c.get("ENABLE_HOMEWORK", False)))
        self.var_enable_ai.set(bool(c.get("ENABLE_AI", False)))
        self.var_enable_logging.set(bool(c.get("ENABLE_DISCORD_LOGGING", True)))
        self.var_enable_watchdog.set(bool(c.get("ENABLE_WATCHDOG_ALERTS", False)))
        self.var_portable_mode.set(bool(c.get("PORTABLE_MODE", False)))
        self.var_web_user.set(c.get("WEB_USERNAME", "s379"))
        self.var_web_pass.set(c.get("WEB_PASSWORD", "0000"))
        self.var_broadcast_page.set(c.get("BROADCAST_PAGE", ""))
        self.var_check_interval.set(str(c.get("CHECK_INTERVAL", 300)))
        self.var_headless.set(bool(c.get("HEADLESS", True)))
        self.var_ai_role_id.set(str(c.get("AI_ACCESS_ROLE_ID", 0) or ""))
        self.var_ai_model.set(c.get("AI_MODEL", "gemini-3.5-flash-lite"))
        self.var_target_ch_name.set(c.get("TARGET_CHANNEL_NAME", "廣播"))
        self.var_homework_ch_name.set(c.get("HOMEWORK_CHANNEL_NAME", "功課"))
        self.var_log_ch_name.set(c.get("LOG_CHANNEL_NAME", "bot-log"))
        self.var_server_mode.set("separate" if c.get("SEPARATE_SERVERS") else "same")

        self.var_target_ch_id.set(str(c.get("TARGET_CHANNEL_ID", 0)))
        self.var_homework_ch_id.set(str(c.get("HOMEWORK_CHANNEL_ID", 0)))
        self.var_log_ch_id.set(str(c.get("LOG_CHANNEL_ID", 0)))
        self.var_refs_ch_id.set(str(c.get("USER_REFERENCES_CHANNEL_ID", 0)))
        self.var_hw_data_ch_id.set(str(c.get("HOMEWORK_SETTINGS_CHANNEL_ID", 0)))
        self.var_ai_key_ch_id.set(str(c.get("AI_API_KEY_CHANNEL_ID", 0)))

        if any(
            int(c.get(k, 0) or 0) > 0
            for k in (
                "TARGET_CHANNEL_ID",
                "HOMEWORK_CHANNEL_ID",
                "LOG_CHANNEL_ID",
                "USER_REFERENCES_CHANNEL_ID",
                "HOMEWORK_SETTINGS_CHANNEL_ID",
                "AI_API_KEY_CHANNEL_ID",
            )
        ):
            self.var_auto_setup.set(False)
        self._on_ai_toggle()

    def _collect_vars_to_config(self) -> dict:
        raw = dict(self.config_data)
        raw.update(
            {
                "DISCORD_TOKEN": self.var_token.get().strip(),
                "OWNER_USER_ID": self.var_owner_id.get().strip() or 0,
                "BOT_PREFIX": self.var_prefix.get().strip() or "/",
                "ENABLE_BROADCAST": self.var_enable_broadcast.get(),
                "ENABLE_HOMEWORK": self.var_enable_homework.get(),
                "ENABLE_AI": self.var_enable_ai.get(),
                "ENABLE_DISCORD_LOGGING": self.var_enable_logging.get(),
                "ENABLE_WATCHDOG_ALERTS": self.var_enable_watchdog.get(),
                "PORTABLE_MODE": self.var_portable_mode.get(),
                "WEB_USERNAME": self.var_web_user.get().strip(),
                "WEB_PASSWORD": self.var_web_pass.get().strip(),
                "BROADCAST_PAGE": self.var_broadcast_page.get().strip(),
                "CHECK_INTERVAL": self.var_check_interval.get().strip() or 300,
                "HEADLESS": self.var_headless.get(),
                "AI_ACCESS_ROLE_ID": self.var_ai_role_id.get().strip() or 0,
                "AI_MODEL": self.var_ai_model.get().strip() or "gemini-3.5-flash-lite",
                "TARGET_CHANNEL_NAME": self.var_target_ch_name.get().strip() or "廣播",
                "HOMEWORK_CHANNEL_NAME": self.var_homework_ch_name.get().strip() or "功課",
                "LOG_CHANNEL_NAME": self.var_log_ch_name.get().strip() or "bot-log",
                "SEPARATE_SERVERS": self.var_server_mode.get() == "separate",
                "TARGET_CHANNEL_ID": self.var_target_ch_id.get().strip() or 0,
                "HOMEWORK_CHANNEL_ID": self.var_homework_ch_id.get().strip() or 0,
                "LOG_CHANNEL_ID": self.var_log_ch_id.get().strip() or 0,
                "USER_REFERENCES_CHANNEL_ID": self.var_refs_ch_id.get().strip() or 0,
                "HOMEWORK_SETTINGS_CHANNEL_ID": self.var_hw_data_ch_id.get().strip() or 0,
                "AI_API_KEY_CHANNEL_ID": self.var_ai_key_ch_id.get().strip() or 0,
            }
        )
        self.config_data = normalize_config(raw)
        return self.config_data

    def _get_gemini_keys_input(self) -> list[str]:
        raw = self.txt_gemini_keys.get("1.0", "end").strip()
        if not raw:
            return []
        return [k.strip() for k in raw.replace(",", "\n").replace(";", "\n").splitlines() if k.strip()]

    # ------------------------------------------------------------------ Navigation

    def _update_nav_chrome(self) -> None:
        step = self.current_step
        total_display = 5 if self.imported_config else 6
        display_num = 5 if (self.imported_config and step >= 5) else step + 1
        self.lbl_step_indicator.configure(text=self._tr("step_label", cur=display_num, tot=total_display))

        for idx, lbl in enumerate(self.nav_labels):
            if idx == 4 and self.imported_config:
                lbl.configure(fg=COLORS["muted"], bg=COLORS["sidebar"], font=(FONT_FAMILY, 9, "overstrike"))
                continue
            if idx == step:
                lbl.configure(fg=COLORS["accent"], bg="#E0E7FF", font=(FONT_FAMILY, 9, "bold"))
            elif idx < step:
                lbl.configure(fg=COLORS["success"], bg=COLORS["sidebar"], font=(FONT_FAMILY, 9))
            else:
                lbl.configure(fg=COLORS["muted"], bg=COLORS["sidebar"], font=(FONT_FAMILY, 9))

        self.btn_back.configure(state="normal" if step in (1, 2, 4) else "disabled")
        if step in (0, 1, 4):
            self.btn_next.configure(text=self._tr("next"), state="normal")
        elif step == 2:
            self.btn_next.configure(text=self._tr("install_btn"), state="normal")
        elif step == 3:
            self.btn_next.configure(text=self._tr("next"), state="normal" if self.install_succeeded else "disabled")
        elif step == 5:
            self.btn_next.configure(text=self._tr("finish_btn"), state="normal")

    def _show_step(self, step: int) -> None:
        self.current_step = step
        for idx, page in enumerate(self.pages):
            if idx == step:
                page.pack(fill="both", expand=True)
            else:
                page.pack_forget()

        self._update_nav_chrome()
        if step == 2:
            self._update_channel_preview()
            self._refresh_discord_guilds()
        elif step == 3:
            self.btn_next.configure(state="disabled")
            self.btn_back.configure(state="disabled")
            self._start_installation()
        elif step == 5:
            self._populate_finish_summary()

    def _on_back(self) -> None:
        if self.current_step > 0:
            self._show_step(self.current_step - 1)

    def _on_next(self) -> None:
        if self.current_step == 0:
            if not self.var_install_dir.get().strip():
                messagebox.showwarning(self._tr("err_install"), self._tr("err_path"))
                return
            self._show_step(1)
        elif self.current_step == 1:
            if not self._validate_step2():
                return
            self._show_step(2)
        elif self.current_step == 2:
            self._proceed_from_discord_step()
        elif self.current_step == 3:
            self._show_step(5 if self.imported_config else 4)
        elif self.current_step == 4:
            self._show_step(5)
        elif self.current_step == 5:
            self._finish_and_close()

    def _validate_step2(self) -> bool:
        if not self.var_token.get().strip():
            messagebox.showwarning(self._tr("err_import"), self._tr("err_token"))
            return False
        owner_raw = self.var_owner_id.get().strip()
        if not owner_raw.isdigit() or int(owner_raw) <= 0:
            messagebox.showwarning(self._tr("err_import"), self._tr("err_owner"))
            return False
        if not any(
            [
                self.var_enable_broadcast.get(),
                self.var_enable_homework.get(),
                self.var_enable_ai.get(),
            ]
        ):
            messagebox.showwarning(self._tr("err_import"), self._tr("err_feat"))
            return False
        self._collect_vars_to_config()
        return True

    # ------------------------------------------------------------------ Step 3 (Discord)

    def _guild_label(self, guild: dict) -> str:
        return f"{guild.get('name', 'Unknown')} ({guild.get('id', '')})"

    def _selected_guild_id(self, label: str) -> str:
        for g in self.guilds:
            if self._guild_label(g) == label:
                return str(g["id"])
        return ""

    def _refresh_discord_mode_widgets(self) -> None:
        if self.var_auto_setup.get():
            self.mode_frame.pack(fill="x")
            self.manual_box.pack_forget()
            if self.var_server_mode.get() == "separate":
                self.lbl_pub_guild.configure(text=self._tr("p3_pub_srv"))
                self.lbl_priv_guild.configure(text=self._tr("p3_priv_srv"))
                self.lbl_priv_guild.grid()
                self.cmb_priv_guild.grid()
            else:
                self.lbl_pub_guild.configure(text=self._tr("p3_main_srv"))
                self.lbl_priv_guild.grid_remove()
                self.cmb_priv_guild.grid_remove()
        else:
            self.mode_frame.pack_forget()
            self.manual_box.pack(fill="x", pady=(6, 0))

    def _refresh_discord_guilds(self) -> None:
        token = self.var_token.get().strip()
        self.var_discord_status.set(self._tr("p3_checking"))
        self.btn_refresh_guilds.configure(state="disabled")
        self.invite_box.pack_forget()
        self.setup_box.pack_forget()
        self.manual_box.pack_forget()

        def worker():
            try:
                bot_user = verify_token(token)
                guilds = list_guilds(token)
                self.root.after(0, lambda: self._on_guilds_loaded(bot_user, guilds, None))
            except Exception as exc:
                self.root.after(0, lambda: self._on_guilds_loaded(None, [], exc))

        threading.Thread(target=worker, daemon=True).start()

    def _on_guilds_loaded(self, bot_user: dict | None, guilds: list[dict], error: Exception | None) -> None:
        self.btn_refresh_guilds.configure(state="normal")
        if error is not None:
            msg = error.message if isinstance(error, DiscordAPIError) else str(error)
            self.var_discord_status.set(f"Discord 連線錯誤: {msg}")
            self._append_text(self.txt_discord_log, f"[Error] {msg}")
            return

        self.bot_user = bot_user
        self.guilds = guilds
        bot_name = f"{bot_user.get('username', 'Bot')} (ID: {bot_user.get('id')})"
        self.var_invite_url.set(build_invite_url(str(bot_user["id"])))

        if not guilds:
            self.var_discord_status.set(f"已連線：{bot_name} — 尚未加入任何伺服器 (0)")
            self.invite_box.pack(fill="x", pady=(0, 8))
            self._append_text(self.txt_discord_log, "Bot has not joined any Discord server yet.")
            return

        self.var_discord_status.set(f"已連線：{bot_name} — 已加入 {len(guilds)} 個伺服器")
        labels = [self._guild_label(g) for g in guilds]
        self.cmb_pub_guild["values"] = labels
        self.cmb_priv_guild["values"] = labels

        pub_saved = str(self.config_data.get("PUBLIC_GUILD_ID") or "")
        priv_saved = str(self.config_data.get("PRIVATE_GUILD_ID") or "")
        self.var_public_guild.set(
            next((self._guild_label(g) for g in guilds if str(g["id"]) == pub_saved), labels[0])
        )
        self.var_private_guild.set(
            next((self._guild_label(g) for g in guilds if str(g["id"]) == priv_saved), labels[0])
        )
        self.setup_box.pack(fill="x", pady=(0, 6))
        self._refresh_discord_mode_widgets()

    def _open_invite_url(self) -> None:
        url = self.var_invite_url.get().strip()
        if url:
            webbrowser.open(url)

    def _copy_invite_url(self) -> None:
        url = self.var_invite_url.get().strip()
        if url:
            self.root.clipboard_clear()
            self.root.clipboard_append(url)
            self._append_text(self.txt_discord_log, "Copied invite URL.")

    def _run_channel_setup_async(self, *, advance_after: bool = False) -> None:
        if not self.bot_user or not self.guilds:
            return
        cfg = self._collect_vars_to_config()
        pub_gid = self._selected_guild_id(self.var_public_guild.get())
        separate = self.var_server_mode.get() == "separate"
        priv_gid = self._selected_guild_id(self.var_private_guild.get()) if separate else pub_gid
        if not pub_gid or (separate and not priv_gid):
            return

        self.btn_run_channel_setup.configure(state="disabled")
        self.btn_next.configure(state="disabled")
        gemini_keys = self._get_gemini_keys_input() if cfg.get("ENABLE_AI") else []

        def log_cb(msg: str) -> None:
            self.root.after(0, lambda m=msg: self._append_text(self.txt_discord_log, m))

        def worker():
            try:
                res = setup_channels(
                    token=cfg["DISCORD_TOKEN"],
                    bot_id=str(self.bot_user["id"]),
                    config=cfg,
                    public_guild_id=pub_gid,
                    private_guild_id=priv_gid,
                    separate_servers=separate,
                    owner_user_id=int(cfg["OWNER_USER_ID"]),
                    gemini_keys=gemini_keys,
                    log_cb=log_cb,
                )
                self.root.after(0, lambda: self._on_channel_setup_done(res, None, advance_after))
            except Exception as exc:
                self.root.after(0, lambda: self._on_channel_setup_done(None, exc, advance_after))

        threading.Thread(target=worker, daemon=True).start()

    def _on_channel_setup_done(
        self,
        result: dict | None,
        error: Exception | None,
        advance_after: bool,
    ) -> None:
        self.btn_run_channel_setup.configure(state="normal")
        self.btn_next.configure(state="normal")
        if error is not None:
            msg = error.message if isinstance(error, DiscordAPIError) else str(error)
            self._append_text(self.txt_discord_log, f"[Setup Error] {msg}")
            messagebox.showerror(self._tr("err_setup"), msg)
            return

        assert result is not None
        for key in (
            "SEPARATE_SERVERS",
            "PUBLIC_GUILD_ID",
            "PRIVATE_GUILD_ID",
            "TARGET_CHANNEL_ID",
            "HOMEWORK_CHANNEL_ID",
            "LOG_CHANNEL_ID",
            "USER_REFERENCES_CHANNEL_ID",
            "HOMEWORK_SETTINGS_CHANNEL_ID",
            "AI_API_KEY_CHANNEL_ID",
        ):
            self.config_data[key] = result[key]

        self.var_target_ch_id.set(str(result["TARGET_CHANNEL_ID"]))
        self.var_homework_ch_id.set(str(result["HOMEWORK_CHANNEL_ID"]))
        self.var_log_ch_id.set(str(result["LOG_CHANNEL_ID"]))
        self.var_refs_ch_id.set(str(result["USER_REFERENCES_CHANNEL_ID"]))
        self.var_hw_data_ch_id.set(str(result["HOMEWORK_SETTINGS_CHANNEL_ID"]))
        self.var_ai_key_ch_id.set(str(result["AI_API_KEY_CHANNEL_ID"]))

        self.channel_setup_done = True
        self._append_text(self.txt_discord_log, "✓ Discord 頻道設定完成！")
        if advance_after:
            self._show_step(3)

    def _proceed_from_discord_step(self) -> None:
        if not self.guilds:
            if not messagebox.askyesno(self._tr("err_no_srv_title"), self._tr("err_no_srv_ask")):
                return
            self._collect_vars_to_config()
            self._show_step(3)
            return

        if self.var_auto_setup.get() and not self.channel_setup_done:
            self._run_channel_setup_async(advance_after=True)
            return

        self._collect_vars_to_config()
        self._show_step(3)

    # ------------------------------------------------------------------ Step 4 (Install)

    def _start_installation(self) -> None:
        install_dir = Path(self.var_install_dir.get().strip())
        cfg = self._collect_vars_to_config()
        create_desktop = self.var_desktop_shortcut.get()
        create_start_menu = self.var_startmenu_shortcut.get()
        fallback_dir = _find_local_fallback()

        def log_cb(msg: str) -> None:
            self.root.after(0, lambda m=msg: self._append_text(self.txt_install_log, m))

        def progress_cb(pct: float, status: str) -> None:
            self.root.after(
                0,
                lambda p=pct, s=status: (
                    self.var_progress.set(p),
                    self.var_install_status.set(s),
                ),
            )

        def worker():
            try:
                progress_cb(2.0, "正在下載 FudanBot 程式檔案...")
                source_used = download_bot_payload(
                    install_dir,
                    log_cb,
                    progress_cb,
                    local_fallback_dir=fallback_dir,
                )
                log_cb(f"來源：{source_used}")

                python_exe = install_portable_python(install_dir, log_cb, progress_cb)
                install_dependencies(
                    python_exe,
                    install_dir,
                    enable_broadcast=bool(cfg.get("ENABLE_BROADCAST", True)),
                    portable_mode=bool(cfg.get("PORTABLE_MODE", False)),
                    log_cb=log_cb,
                    progress_cb=progress_cb,
                )

                progress_cb(96.0, "正在儲存設定檔...")
                save_config_json(install_dir / CONFIG_FILENAME, cfg)
                save_config_json(install_dir / "fudanbot" / CONFIG_FILENAME, cfg)
                log_cb(f"已儲存設定檔至 {install_dir / CONFIG_FILENAME}")

                if cfg.get("PORTABLE_MODE", False):
                    create_portable_launcher_bat(install_dir, log_cb)

                try:
                    commit_info = get_latest_github_commit()
                    if commit_info.get("sha"):
                        write_version_info(install_dir, commit_info)
                        log_cb(f"Recorded version: {commit_info['short_sha']}")
                except Exception:
                    pass

                progress_cb(98.0, "正在建立捷徑...")
                create_shortcuts(
                    install_dir,
                    create_desktop=create_desktop,
                    create_start_menu=create_start_menu,
                    log_cb=log_cb,
                )
                progress_cb(100.0, "✓ 安裝完成！")
                log_cb("全部安裝完成！")
                self.root.after(0, self._on_install_success)
            except Exception as exc:
                self.root.after(0, lambda e=exc: self._on_install_error(e))

        threading.Thread(target=worker, daemon=True).start()

    def _on_install_success(self) -> None:
        self.install_succeeded = True
        self._update_nav_chrome()

    def _on_install_error(self, error: Exception) -> None:
        self.var_install_status.set(self._tr("err_install"))
        self._append_text(self.txt_install_log, f"[FAILED] {error}")
        self.btn_back.configure(state="normal")
        messagebox.showerror(self._tr("err_install"), str(error))

    # ------------------------------------------------------------------ Step 5 & 6

    def _download_config_backup(self) -> None:
        cfg = self._collect_vars_to_config()
        chosen = filedialog.asksaveasfilename(
            title=self._tr("p5_save_btn"),
            initialfile="fudanbot_config.json",
            defaultextension=".json",
            filetypes=[
                ("FudanBot JSON Config", "*.json"),
                ("Python Config File", "*.py"),
            ],
        )
        if not chosen:
            return
        try:
            export_config_file(Path(chosen), cfg)
            self.backup_saved_path = chosen
            self.lbl_backup_saved.configure(text=self._tr("p5_saved", path=chosen))
        except Exception as exc:
            messagebox.showerror(self._tr("err_save"), str(exc))

    def _populate_finish_summary(self) -> None:
        self.lbl_finish_summary.configure(text=self._tr("p6_summary", path=self.var_install_dir.get().strip()))

    def _finish_and_close(self) -> None:
        if self.var_launch_now.get():
            install_dir = Path(self.var_install_dir.get().strip())
            pythonw = install_dir / "runtime" / "python" / "pythonw.exe"
            if not pythonw.is_file():
                pythonw = install_dir / "runtime" / "python" / "python.exe"
            supervisor = install_dir / "bot_supervisor.py"
            if pythonw.is_file() and supervisor.is_file():
                creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
                subprocess.Popen(
                    [str(pythonw), str(supervisor)],
                    cwd=str(install_dir),
                    creationflags=creationflags,
                )
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    FudanBotInstallerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
