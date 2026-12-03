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
    "danger": "#DC2626",
    "tip_bg": "#EEF2FF",
    "tip_fg": "#3730A3",
    "tip_hover": "#E0E7FF",
    "guide_bg": "#F0F9FF",
    "guide_border": "#BAE6FD",
    "guide_fg": "#0C4A6E",
    "warn_bg": "#FFF7ED",
    "warn_fg": "#9A3412",
    "text": "#1E293B",
    "muted": "#64748B",
}

DISCORD_DEV_PORTAL_URL = "https://discord.com/developers/applications"
GOOGLE_AI_STUDIO_URL = "https://aistudio.google.com/apikey"

STRINGS: dict[str, dict[str, str]] = {
    "zh_TW": {
        "win_title": "FudanBot 安裝精靈",
        "header_title": "FudanBot 安裝精靈",
        "header_sub": "免預先安裝 Python・自動設定 Discord 頻道・附帶快速啟動控制台",
        "guide_btn": "📖 新手教學",
        "lang_btn": "🌐 English",
        "guide_win_title": "FudanBot 新手完整設定教學",
        "guide_close": "關閉",
        "tip_close": "知道了",
        "required_legend": "* 紅字星號為啟動機器人必填項目",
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
        "p1_tip_banner": (
            "💡 第一次架設嗎？點擊右上角「📖 新手教學」，從零開始教您申請 Discord Bot Token 與設定權限。"
            "所有設定欄位旁都有藍色「?」按鈕可隨時查看說明！若要裝在隨身碟或學校電腦，建議預留約 1.5 GB 空間並勾選「可攜 / USB 模式」。"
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
        "p2_token_guide_btn": "❓ 如何取得 Bot Token？點我看教學",
        "p2_open_dev_portal": "🌐 開啟 Discord Developer Portal",
        "p2_open_ai_studio": "🌐 開啟 Google AI Studio",
        "p2_token_lbl": "Bot Token：",
        "p2_show": "顯示",
        "p2_owner_lbl": "擁有者 User ID：",
        "p2_owner_hint": "提示：在 Discord 開啟「開發者模式」後，對自己的頭像按右鍵 →「複製使用者 ID」。用於擁有者指令與私密頻道權限。",
        "p2_prefix_lbl": "指令前綴：",
        "p2_feat_box": "選擇要啟用的功能",
        "p2_feat_bc": "校內廣播自動監控與 /broadcast 查詢（會下載 Chromium 瀏覽器）",
        "p2_feat_hw": "功課定時螢幕截圖（選用：/hsched、/hnow、/htoday 等）",
        "p2_feat_ai": "Gemini AI 問答助理（選用：/ai、/stop）",
        "p2_feat_winai": "AI 視窗控制（實驗性 / 僅限擁有者管理員：/winai、/stop）",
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
        "p3_tip_banner": (
            "💡 小提示：建議選「同一個伺服器」— 精靈會保持 #廣播 / #功課 公開給同學查看，"
            "並自動將 #bot-log 與設定資料頻道鎖定為「僅擁有者與機器人可見」。若機器人尚未加入任何伺服器，請先點下方邀請連結並按「重新整理伺服器」。"
        ),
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
        "p4_tip_banner": (
            "⏳ 首次安裝會自動下載可攜式 Python（約 15 MB）、套件與 Chromium 瀏覽器（約 250 MB 下載，解壓約 700 MB），"
            "通常需要 1～3 分鐘，請保持網路連線並勿關閉視窗。"
        ),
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
        "p6_quickstart": (
            "🚀 接下來建議這樣測試：\n"
            "  1. 到您的 Discord 伺服器輸入 /status 確認機器人是否已上線。\n"
            "  2. 輸入 /broadcast 測試校內廣播抓取是否正常。\n"
            "  3. 若日後想開關功能（例如功課截圖、異常告警），可使用 /feature 指令或開啟 FudanBot 控制台。\n"
            "  4. 若有勾選可攜 / USB 模式，在換電腦後只要雙擊安裝資料夾內的 FudanBot.bat 即可直接啟動。"
        ),
        "p6_open_guide_btn": "📖 查看安裝後使用與指令教學",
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
        # --- Setup Guide Tabs ---
        "guide_tab_1": "1. 建立 Bot 與 Token",
        "guide_body_1": (
            "【步驟 1】開啟 Discord Developer Portal\n"
            "  網址：https://discord.com/developers/applications （登入您的 Discord 帳號）\n\n"
            "【步驟 2】建立應用程式\n"
            "  1. 點擊右上角「New Application」。\n"
            "  2. 輸入機器人名稱（例如：379 班級機器人）並勾選同意條款後按 Create。\n\n"
            "【步驟 3】取得 Bot Token（必填）\n"
            "  1. 在左側選單點擊「Bot」。\n"
            "  2. 點擊「Reset Token」→ 確認（可能需要輸入 2FA 驗證碼或密碼）。\n"
            "  3. 按下「Copy」複製整串 Token，貼到安裝程式的「Bot Token」欄位。\n"
            "  ⚠️ 注意：Token 就像機器人的密碼，只會顯示一次，請勿公開分享或上傳到網路。\n\n"
            "【步驟 4】開啟必要權限（非常關鍵，漏開會無法運作！）\n"
            "  在同一個「Bot」頁面往下捲動找到「Privileged Gateway Intents」，請將以下兩項打開：\n"
            "  ✅ SERVER MEMBERS INTENT（用於讀取伺服器成員與通知名單）\n"
            "  ✅ MESSAGE CONTENT INTENT（用於讀取一般前綴指令與資料頻道內容）\n"
            "  最後務必點擊右下角綠色的「Save Changes」儲存！\n\n"
            "【步驟 5】設定邀請權限（OAuth2）\n"
            "  步驟 3「Discord 伺服器設定」會自動為您產生包含管理頻道、發送訊息、附加檔案等權限的邀請連結，"
            "到時候直接點按鈕即可把機器人邀進您的伺服器。"
        ),
        "guide_tab_2": "2. 擁有者 ID 與邀請入群",
        "guide_body_2": (
            "【如何取得「擁有者 User ID」？】\n"
            "  1. 開啟電腦版或手機版 Discord → 左下角「齒輪（使用者設定）」。\n"
            "  2. 在左側找到「進階（Advanced）」→ 開啟「開發者模式（Developer Mode）」。\n"
            "  3. 回到任何聊天室或成員清單，對「您自己的頭像或名稱」按右鍵。\n"
            "  4. 點選最下方的「複製使用者 ID（Copy User ID）」。\n"
            "  5. 貼到本精靈的「擁有者 User ID」欄位（會是一串 17~19 位的純數字）。\n\n"
            "  ※ 為什麼需要這個 ID？\n"
            "    • 只有擁有者可以使用 /feature 等敏感管理指令。\n"
            "    • 精靈自動建立 #bot-log、#user-references-data 等私密頻道時，會只開放給「擁有者」與「機器人」查看。\n\n"
            "【如何把機器人邀請到您的 Discord 伺服器？】\n"
            "  1. 填完步驟 2 的 Token 與擁有者 ID 按「下一步」。\n"
            "  2. 如果機器人還沒加入任何伺服器，畫面會出現「🔗 在瀏覽器開啟邀請連結」按鈕。\n"
            "  3. 在瀏覽器選擇您擁有「管理員」權限的伺服器，按「繼續」→「授權」。\n"
            "  4. 回到安裝精靈按下「🔄 重新整理伺服器」，即可選取伺服器並一鍵自動建好所有頻道！"
        ),
        "guide_tab_3": "3. 學校系統、功課與 AI",
        "guide_body_3": (
            "【學校廣播系統設定（啟用廣播監控時必填）】\n"
            "  • 登入帳號 / 密碼：復旦中學班級資訊系統的帳號密碼（預設為 s379 / 0000，請改成自己班級或帳號的密碼）。\n"
            "  • 廣播列表網址：系統預設為 https://web.fhs.tyc.edu.tw/fudan_info/stu_inf.php ，若學校未改網址保留預設即可。\n"
            "  • 檢查間隔：預設 300 秒（每 5 分鐘巡檢一次）。不建議設低於 60 秒，以免對學校伺服器造成負擔。\n"
            "  • 無頭模式：預設勾選，會在背景靜默執行瀏覽器，不會一直跳出 Chrome 視窗。\n\n"
            "【功課定時螢幕截圖（選用）】\n"
            "  • 啟用後可使用 /hsched 設定每天自動截圖功課表的時間，或用 /hnow 立即截圖。\n"
            "  • 需在學校電腦或能連上功課來源頁面時正常截圖。\n\n"
            "【Gemini AI 問答助理（選用）】\n"
            "  • 若不需要 AI，保持不勾選即可（完全不影響廣播與功課功能）。\n"
            "  • 若想啟用：請前往 https://aistudio.google.com/apikey 登入 Google 帳號並建立一組免費 API Key。\n"
            "  • 可把一或多組 Key 貼入設定框，精靈會自動存進僅限您可見的 #ai-api-keys 頻道。"
        ),
        "guide_tab_4": "4. 可攜 / USB 模式",
        "guide_body_4": (
            "【什麼時候需要勾選「可攜 / USB 模式」？】\n"
            "  • 如果您要把機器人裝在「隨身碟」，或裝在「每次重開機 C 槽就會還原的學校電腦（如 D 槽或隨身碟）」，請務必勾選此項！\n\n"
            "【它會做什麼？】\n"
            "  1. 把 Chromium 瀏覽器直接安裝在「<安裝資料夾>\\runtime\\playwright-browsers」，而不是電腦系統槽的 %LOCALAPPDATA%\\ms-playwright。\n"
            "  2. 在安裝資料夾產生「FudanBot.bat」一鍵啟動檔，使用相對路徑 (%~dp0)，換插到不同電腦或隨身碟代號變動時依然能正常啟動。\n\n"
            "【空間需求】\n"
            "  • 完整可攜版（含 Python 套件與 Chromium）大約佔用 1.05 GB，建議在隨身碟預留至少 1.5 ~ 2 GB 空間。\n"
            "  • 建議使用 USB 3.0 以上隨身碟，讀取瀏覽器元件時會更快。"
        ),
        "guide_tab_5": "5. 安裝後啟動與常用指令",
        "guide_body_5": (
            "【如何啟動與管理機器人？】\n"
            "  • 一般電腦：點擊桌面或開始功能表的「FudanBot」控制台圖示，就能一鍵啟動、停止、查看即時日誌、修改設定、檢查 GitHub 更新或解除安裝。\n"
            "  • 隨身碟 / 學校電腦：雙擊安裝資料夾裡的「FudanBot.bat」，就會開啟控制台並自動設定可攜環境。\n\n"
            "【Discord 常用指令一覽】\n"
            "  • /broadcast — 立即從學校系統抓取目前廣播列表。\n"
            "  • /status — 查看機器人運作狀態、上線時間與已啟用功能。\n"
            "  • /feature — （擁有者專用）線上即時開啟或關閉 broadcast / homework / ai / logging / watchdog。\n"
            "  • /hsched、/hnow、/htoday — （啟用功課功能時）設定排程時間、立即截圖或調整今日例外。\n"
            "  • /ai、/stop — （啟用 AI 功能時）向 Gemini 提問或中止回答。\n\n"
            "【換電腦或重灌怎麼辦？】\n"
            "  • 只要保留安裝第 5 步下載的「fudanbot_config.json」，下次開啟安裝精靈在步驟 2 按「📂 匯入設定檔」，全部欄位與頻道 ID 都會自動填好！"
        ),
        # --- 27 Field Tips ---
        "tip_install_dir_title": "安裝資料夾（必填）",
        "tip_install_dir_body": (
            "選擇 FudanBot 要安裝在哪個資料夾。\n\n"
            "• 一般個人電腦：建議保留預設值（%LOCALAPPDATA%\\FudanBot），不需要系統管理員權限即可讀寫與更新。\n"
            "• 隨身碟或學校電腦：請點「瀏覽...」選到隨身碟（例如 E:\\FudanBot）或不被還原的 D 槽，並記得勾選下方「可攜 / USB 模式」。\n"
            "• 注意：完整安裝約需 1.1 GB 空間。"
        ),
        "tip_sc_desktop_title": "在桌面建立捷徑",
        "tip_sc_desktop_body": "在 Windows 桌面建立「FudanBot」捷徑，雙擊即可打開圖形化控制台（啟動、停止、看日誌、檢查更新、改設定）。",
        "tip_sc_start_title": "在開始功能表建立捷徑",
        "tip_sc_start_body": "在 Windows 開始功能表的程式集中加入「FudanBot」資料夾，方便從開始選單搜尋並開啟控制台。",
        "tip_portable_mode_title": "可攜 / USB 模式",
        "tip_portable_mode_body": (
            "適合隨身碟或「重開機就會還原 C 槽」的學校教室電腦。\n\n"
            "勾選後會做兩件事：\n"
            "1. 將 Chromium 瀏覽器儲存在安裝資料夾內的 runtime\\playwright-browsers，不依賴本機 C 槽。\n"
            "2. 建立 FudanBot.bat，日後換到別台電腦時雙擊它就能直接運作。"
        ),
        "tip_import_cfg_title": "匯入設定檔 (.json / config.py)",
        "tip_import_cfg_body": (
            "如果您以前已經安裝過 FudanBot 並備份過 fudanbot_config.json，或從舊版 Bot 資料夾複製出 config.py，"
            "可點擊這裡一次匯入。\n\n"
            "匯入後會自動填寫 Token、擁有者 ID、帳號密碼與頻道 ID，並自動略過第 5 步的備份下載畫面。"
        ),
        "tip_bot_token_title": "Discord Bot Token（必填）",
        "tip_bot_token_body": (
            "機器人登入 Discord 所需的驗證密鑰，必須填寫才能進入下一步與驗證伺服器。\n\n"
            "取得方式：\n"
            "1. 開啟 Discord Developer Portal → 選擇（或建立）您的 Application。\n"
            "2. 左側點選「Bot」→ 點擊「Reset Token」→「Copy」。\n"
            "3. 別忘了在同一頁下方開啟「Server Members Intent」與「Message Content Intent」並按 Save Changes！\n\n"
            "⚠️ Token 形同密碼，請勿截圖或傳給他人。"
        ),
        "tip_owner_id_title": "擁有者 User ID（必填）",
        "tip_owner_id_body": (
            "您的 Discord 個人帳號純數字 ID（約 17～19 位數）。\n\n"
            "取得方式：\n"
            "1. 在 Discord 設定 →「進階」→ 開啟「開發者模式」。\n"
            "2. 對您自己的頭像按右鍵 →「複製使用者 ID」。\n\n"
            "用途：精靈自動建立 #bot-log 與資料頻道時會鎖定為只有您與機器人看得到；此外 /feature 等管理員指令也只會認這個 ID。"
        ),
        "tip_prefix_title": "指令前綴（選填，預設 /）",
        "tip_prefix_body": (
            "傳統文字指令的前綴符號（例如輸入 /broadcast 或 !broadcast）。\n"
            "維持預設「/」即可，Slash 斜線指令（打字時自動彈出選單）一樣會正常註冊運作。"
        ),
        "tip_feat_bc_title": "校內廣播自動監控",
        "tip_feat_bc_body": (
            "FudanBot 的核心功能：定期自動登入學校資訊系統檢查新廣播，並在指定 Discord 頻道通知，同時提供 /broadcast 即時查詢與確認通知按鈕。\n"
            "勾選此項時會一併安裝無頭 Chromium 瀏覽器（約佔 700 MB）。"
        ),
        "tip_feat_hw_title": "功課定時螢幕截圖",
        "tip_feat_hw_body": (
            "選用功能：可透過 /hsched 設定每天指定時間自動截圖功課並發送到功課頻道，也支援 /hnow 手動截圖與 /htoday 單日例外設定。\n"
            "建議在班級電腦或固定主機上啟用；若不需要功課功能可維持不勾選。"
        ),
        "tip_feat_ai_title": "Gemini AI 問答助理",
        "tip_feat_ai_body": (
            "選用功能：讓同學在允許的頻道使用 /ai 向 Google Gemini 提問。\n"
            "勾選後下方會展開「Gemini AI 進階設定」，需至少準備一組免費的 Google AI Studio API Key 才能實際回覆問題。"
        ),
        "tip_feat_winai_title": "AI 視窗控制（實驗性 / 僅限管理員）",
        "tip_feat_winai_body": (
            "實驗性功能（預設關閉，僅設定中的擁有者/管理員可用）：透過 /winai <任務> 讓 Gemini 觀看 Windows 桌面截圖並自動操作滑鼠與鍵盤。\n\n"
            "• 每個操作步驟都會即時回傳標註紅圈的截圖至 Discord。\n"
            "• 執行中隨時可輸入 /stop 立即中止。\n"
            "• 需使用下方「Gemini AI 進階設定」的 API Key（即使未開啟公開 /ai 聊天也能獨立使用）。"
        ),
        "tip_feat_log_title": "Discord 執行日誌轉傳",
        "tip_feat_log_body": (
            "建議開啟：機器人會將重要的登入狀態、檢查紀錄與錯誤訊息同步傳送到僅限擁有者可見的 #bot-log 頻道，"
            "讓您用手機看 Discord 就能掌握機器人運作狀況。"
        ),
        "tip_feat_watchdog_title": "異常主動告警（Watchdog）",
        "tip_feat_watchdog_body": (
            "選用功能（預設關閉）：啟用後，當學校系統連續 3 次以上登入失敗（每 30 分鐘冷卻一次），"
            "或是監督程式偵測到異常閃退重啟時，會在 #bot-log 主動 @ 通知您處理。"
        ),
        "tip_web_user_title": "學校系統登入帳號（啟用廣播時必填）",
        "tip_web_user_body": (
            "登入復旦中學班級資訊系統所使用的帳號（例如 s379）。\n"
            "若您停用了「校內廣播自動監控」，此欄可留空。"
        ),
        "tip_web_pass_title": "學校系統登入密碼（啟用廣播時必填）",
        "tip_web_pass_body": (
            "對應上方學校系統帳號的登入密碼（系統初始密碼常為 0000，若班級有更改請填入新密碼）。\n"
            "此密碼僅儲存在您本機的 config.json，不會上傳至 GitHub。"
        ),
        "tip_bc_url_title": "廣播列表網址（啟用廣播時必填）",
        "tip_bc_url_body": (
            "機器人要前往讀取校內廣播的目標網頁網址。\n"
            "預設為 https://web.fhs.tyc.edu.tw/fudan_info/stu_inf.php ，除非學校系統更換網址，否則保留預設即可。"
        ),
        "tip_interval_title": "檢查間隔（秒）",
        "tip_interval_body": (
            "每隔幾秒自動到學校網站檢查一次是否有新廣播。\n"
            "• 預設為 300 秒（5 分鐘）。\n"
            "• 建議範圍：120 ～ 600 秒。設太短可能會頻繁請求學校網站造成異常。"
        ),
        "tip_headless_title": "無頭模式執行瀏覽器",
        "tip_headless_body": (
            "勾選（建議）：瀏覽器在背景悄悄運行，不會每次檢查都在桌面上彈出 Chrome 視窗打擾操作。\n"
            "取消勾選：只有在您想親眼看機器人怎麼自動輸入帳密或抓網站錯誤（除錯）時才取消。"
        ),
        "tip_ai_role_title": "允許使用 /ai 的身分組 ID（選填）",
        "tip_ai_role_body": (
            "如果您只想讓特定 Discord 身分組使用 /ai，可右鍵複製該身分組 ID 貼在這裡。\n"
            "留空或填 0 代表不限制特定身分組（所有人皆可使用，或依頻道權限決定）。"
        ),
        "tip_ai_model_title": "Gemini 模型名稱",
        "tip_ai_model_body": (
            "要呼叫的 Google Gemini 模型代號（預設為 gemini-3.5-flash-lite）。\n"
            "除非您確定要更換為其他模型名稱，否則維持預設即可。"
        ),
        "tip_ai_keys_title": "Gemini API 金鑰（選填）",
        "tip_ai_keys_body": (
            "從 Google AI Studio（https://aistudio.google.com/apikey）申請的 API Key，每行貼一組（可放多組自動輪替）。\n\n"
            "若在這裡填入，精靈會在下一步建立 #ai-api-keys 私密頻道並幫您自動貼進去；也可以留空，安裝後再手動貼到該頻道。"
        ),
        "tip_auto_setup_title": "自動建立 / 對應 Discord 頻道",
        "tip_auto_setup_body": (
            "勾選（強烈建議）：安裝精靈會直接透過 Discord API 幫您檢查並建立所需頻道，並自動設定好公開/私密權限，完全不用手動去複製 6 個頻道 ID！\n"
            "取消勾選：只有在您已經匯入舊設定，或想手動指定每個現有頻道 ID 時才取消。"
        ),
        "tip_server_mode_title": "同一個伺服器 vs 分開兩個伺服器",
        "tip_server_mode_body": (
            "• 同一個伺服器（最簡單）：所有頻道建在同一個班級伺服器裡。精靈會把 #廣播、#功課 設為公開，並把 #bot-log 與資料頻道權限鎖死，只有「您」與「機器人」看得到。\n"
            "• 分開兩個伺服器：把公開通知放在班級大群，把管理日誌與設定資料頻道放到另一個只有管理員自己的私人伺服器。"
        ),
        "tip_ch_names_title": "自訂頻道名稱",
        "tip_ch_names_body": (
            "精靈要幫您尋找或建立的頻道名稱（預設為：廣播、功課、bot-log）。\n"
            "如果您原本的伺服器已經有同名頻道，精靈會聰明地直接沿用現有頻道，不會重複建立！"
        ),
        "tip_manual_ids_title": "手動頻道 ID",
        "tip_manual_ids_body": (
            "各功能對應的 Discord 文字頻道純數字 ID（右鍵頻道 → 複製頻道 ID）。\n"
            "維持 0 代表啟動時由機器人依頻道名稱自動搜尋，但精靈在「自動設定」完成後會自動幫您填入準確的 ID。"
        ),
        "tip_backup_title": "為什麼建議備份設定檔？",
        "tip_backup_body": (
            "fudanbot_config.json 內包含您的 Bot Token、擁有者 ID、學校帳密與精靈建立的所有頻道 ID。\n\n"
            "把這個檔案存一份在 Google 雲端或隨身碟裡，未來只要換電腦或重灌，在步驟 2 匯入它就能 10 秒鐘還原所有設定！"
        ),
        "tip_launch_now_title": "立即在背景啟動 FudanBot",
        "tip_launch_now_body": (
            "勾選後按下「完成」，機器人就會馬上在背景默默啟動並連上 Discord（不會出現黑色命令提示字元視窗）。\n"
            "如果之後想停止或看日誌，隨時開啟桌面的「FudanBot」控制台即可。"
        ),
    },
    "en": {
        "win_title": "FudanBot Setup Wizard",
        "header_title": "FudanBot Setup Wizard",
        "header_sub": "No Python pre-install needed • Auto Discord channels • Quick Launcher included",
        "guide_btn": "📖 Setup Guide",
        "lang_btn": "🌐 繁體中文",
        "guide_win_title": "FudanBot Complete Setup Guide",
        "guide_close": "Close",
        "tip_close": "Got it",
        "required_legend": "* Red asterisk indicates required fields to start the bot",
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
        "p1_tip_banner": (
            "💡 First time setting up a Discord bot? Click '📖 Setup Guide' at the top-right for step-by-step instructions. "
            "Look for the blue '?' buttons next to every setting for quick tips! For USB or Deep-Freeze school PCs, leave ~1.5 GB free and check Portable / USB Mode."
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
        "p2_token_guide_btn": "❓ How to get a Bot Token?",
        "p2_open_dev_portal": "🌐 Open Discord Developer Portal",
        "p2_open_ai_studio": "🌐 Open Google AI Studio",
        "p2_token_lbl": "Bot Token:",
        "p2_show": "Show",
        "p2_owner_lbl": "Owner User ID:",
        "p2_owner_hint": "Tip: Enable Developer Mode in Discord, right-click yourself → Copy User ID. Used for owner commands & private channels.",
        "p2_prefix_lbl": "Command Prefix:",
        "p2_feat_box": "Features to Enable",
        "p2_feat_bc": "School Broadcast Monitor & /broadcast commands (downloads Chromium)",
        "p2_feat_hw": "Scheduled Homework Screenshots (optional: /hsched, /hnow, /htoday, etc.)",
        "p2_feat_ai": "Gemini AI Assistant (optional: /ai, /stop)",
        "p2_feat_winai": "AI Window Use [Experimental / Owner Admin only: /winai, /stop]",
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
        "p3_tip_banner": (
            "💡 Tip: 'Same server' is the easiest option — public channels (#broadcast/#homework) stay open to members, "
            "while #bot-log and data channels are auto-locked to Owner + Bot only. If the bot isn't in a server yet, click the invite button below then hit Refresh Servers."
        ),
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
        "p4_tip_banner": (
            "⏳ First-time installation downloads portable Python (~15 MB), packages, and Chromium (~250 MB download, ~700 MB extracted). "
            "This usually takes 1–3 minutes — keep your internet connected and leave this window open."
        ),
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
        "p6_quickstart": (
            "🚀 Quick Next Steps:\n"
            "  1. In Discord, run /status to confirm the bot is online.\n"
            "  2. Run /broadcast to test school portal broadcast fetching.\n"
            "  3. Use /feature or the FudanBot Control Panel anytime to toggle features or inspect logs.\n"
            "  4. If Portable / USB Mode was enabled, double-click FudanBot.bat inside the install folder on any PC."
        ),
        "p6_open_guide_btn": "📖 View Post-Install & Commands Guide",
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
        # --- Setup Guide Tabs ---
        "guide_tab_1": "1. Create Bot & Token",
        "guide_body_1": (
            "[Step 1] Open the Discord Developer Portal\n"
            "  URL: https://discord.com/developers/applications (sign in with your Discord account)\n\n"
            "[Step 2] Create a New Application\n"
            "  1. Click 'New Application' at the top right.\n"
            "  2. Give it a name (e.g. '379 Class Bot'), accept the Terms, and click Create.\n\n"
            "[Step 3] Get Your Bot Token (Required)\n"
            "  1. Click 'Bot' in the left sidebar.\n"
            "  2. Click 'Reset Token' -> Confirm (enter password/2FA if prompted).\n"
            "  3. Click 'Copy' and paste the token into the 'Bot Token' field in Step 2.\n"
            "  ⚠️ Never share your Bot Token publicly — it acts as your bot's password.\n\n"
            "[Step 4] Enable Required Intents (CRITICAL — bot will fail without these!)\n"
            "  Still on the 'Bot' page, scroll down to 'Privileged Gateway Intents' and turn ON:\n"
            "  ✅ SERVER MEMBERS INTENT\n"
            "  ✅ MESSAGE CONTENT INTENT\n"
            "  Then click the green 'Save Changes' button at the bottom!\n\n"
            "[Step 5] Inviting the Bot\n"
            "  Step 3 ('Discord Channels') automatically builds the exact invite URL with required permissions — you don't need to configure OAuth2 manually."
        ),
        "guide_tab_2": "2. Owner ID & Invite",
        "guide_body_2": (
            "[How to Find Your Owner User ID]\n"
            "  1. Open Discord -> User Settings (gear icon near bottom-left).\n"
            "  2. Go to 'Advanced' -> turn ON 'Developer Mode'.\n"
            "  3. Close Settings, right-click your own avatar/username anywhere in Discord.\n"
            "  4. Click 'Copy User ID' at the bottom of the menu.\n"
            "  5. Paste that 17–19 digit number into 'Owner User ID'.\n\n"
            "  Why is Owner ID needed?\n"
            "    • Restricts sensitive admin commands (like /feature) to you only.\n"
            "    • Automatically locks #bot-log and internal data channels so only you and the bot can see them.\n\n"
            "[How to Invite the Bot to Your Server]\n"
            "  1. Fill in Bot Token and Owner ID in Step 2, then click 'Next'.\n"
            "  2. If the bot isn't in any server yet, click '🔗 Open Bot Invite Link in Browser'.\n"
            "  3. Choose a server where you have Administrator permission -> Continue -> Authorize.\n"
            "  4. Return here and click '🔄 Refresh Servers' to auto-create all required channels."
        ),
        "guide_tab_3": "3. Portal, Homework & AI",
        "guide_body_3": (
            "[School Broadcast Portal (Required when Broadcast Monitor is enabled)]\n"
            "  • Web Username / Password: Your Fudan school info portal login (default s379 / 0000; change to your own class account).\n"
            "  • Broadcast Page URL: Defaults to https://web.fhs.tyc.edu.tw/fudan_info/stu_inf.php — leave as-is unless changed by school.\n"
            "  • Check Interval: Default 300s (5 minutes). Avoid setting below 60s.\n"
            "  • Headless Mode: Recommended ON so Chrome runs silently in the background.\n\n"
            "[Scheduled Homework Screenshots (Optional)]\n"
            "  • Adds /hsched, /hnow, /htoday to capture and post homework screenshots automatically.\n\n"
            "[Gemini AI Assistant (Optional)]\n"
            "  • Leave unchecked if you don't need AI features.\n"
            "  • To enable, create a free API key at https://aistudio.google.com/apikey and paste one or more keys (one per line)."
        ),
        "guide_tab_4": "4. Portable / USB Mode",
        "guide_body_4": (
            "[When should I check 'Portable / USB Mode'?]\n"
            "  • Whenever installing onto a USB flash drive OR onto a school PC whose C: drive resets on every reboot (e.g. install to USB or D: drive).\n\n"
            "[What it does]\n"
            "  1. Places Chromium inside <install_dir>\\runtime\\playwright-browsers instead of %LOCALAPPDATA%\\ms-playwright.\n"
            "  2. Creates FudanBot.bat using relative paths (%~dp0) so moving between PCs or changing drive letters works with one double-click.\n\n"
            "[Space Required]\n"
            "  • A full portable installation takes ~1.05 GB. Plan for at least 1.5–2 GB free space (USB 3.0+ recommended)."
        ),
        "guide_tab_5": "5. After Install & Commands",
        "guide_body_5": (
            "[Managing FudanBot Later]\n"
            "  • Normal PC: Open 'FudanBot' from Desktop or Start Menu to start/stop the bot, view live logs, edit settings, update from GitHub, or uninstall.\n"
            "  • USB / Deep-Freeze PC: Double-click FudanBot.bat inside the install folder.\n\n"
            "[Essential Discord Commands]\n"
            "  • /broadcast — Fetch current school broadcasts on demand.\n"
            "  • /status — Check bot uptime, status, and active features.\n"
            "  • /feature — (Owner only) Toggle broadcast / homework / ai / logging / watchdog live.\n"
            "  • /hsched, /hnow, /htoday — Manage homework screenshots (when enabled).\n"
            "  • /ai, /stop — Ask Gemini AI or cancel a response (when enabled).\n\n"
            "[Moving to a New PC]\n"
            "  • Keep the fudanbot_config.json backup from Step 5 and import it in Step 2 on the new PC to skip re-entering everything!"
        ),
        # --- 27 Field Tips ---
        "tip_install_dir_title": "Installation Folder (Required)",
        "tip_install_dir_body": (
            "Choose where FudanBot will be installed.\n\n"
            "• Standard PC: Default (%LOCALAPPDATA%\\FudanBot) works without admin rights.\n"
            "• USB / Deep-Freeze school PC: Browse to your USB drive (e.g. E:\\FudanBot) or D: drive, and check 'Portable / USB Mode' below.\n"
            "• Requires ~1.1 GB free disk space when Chromium is included."
        ),
        "tip_sc_desktop_title": "Desktop Shortcut",
        "tip_sc_desktop_body": "Creates a 'FudanBot' shortcut on your Windows Desktop to open the Control Panel (start/stop bot, view logs, edit settings, update).",
        "tip_sc_start_title": "Start Menu Shortcut",
        "tip_sc_start_body": "Adds 'FudanBot' to the Windows Start Menu so you can launch the Control Panel easily from Search.",
        "tip_portable_mode_title": "Portable / USB Mode",
        "tip_portable_mode_body": (
            "Recommended for USB drives or school computers that wipe C: on restart.\n\n"
            "• Stores Playwright Chromium inside <install_dir>\\runtime\\playwright-browsers.\n"
            "• Generates FudanBot.bat using relative paths (%~dp0) for one-click startup on any PC."
        ),
        "tip_import_cfg_title": "Import Saved Config (.json / config.py)",
        "tip_import_cfg_body": (
            "Already ran this installer before or migrating from an older setup?\n"
            "Import your saved fudanbot_config.json or legacy config.py to pre-fill all credentials, features, and channel IDs (also skips the backup step)."
        ),
        "tip_bot_token_title": "Discord Bot Token (Required)",
        "tip_bot_token_body": (
            "Secret authentication token used by your bot to log into Discord.\n\n"
            "How to get it:\n"
            "1. Open Discord Developer Portal -> select/create your Application.\n"
            "2. Go to 'Bot' -> click 'Reset Token' -> 'Copy'.\n"
            "3. Also turn ON 'Server Members Intent' and 'Message Content Intent' under Privileged Gateway Intents and click Save Changes!\n\n"
            "⚠️ Keep your token secret — never share it publicly."
        ),
        "tip_owner_id_title": "Owner User ID (Required)",
        "tip_owner_id_body": (
            "Your numeric Discord User ID (17–19 digits).\n\n"
            "How to find it: Discord Settings -> Advanced -> Developer Mode ON -> right-click your own avatar -> 'Copy User ID'.\n\n"
            "Used to grant access to /feature owner commands and private #bot-log / data channels."
        ),
        "tip_prefix_title": "Command Prefix (Optional, default /)",
        "tip_prefix_body": (
            "Text command prefix (e.g. /broadcast or !broadcast). Leave as '/' unless you specifically want a custom prefix — Discord slash commands work regardless."
        ),
        "tip_feat_bc_title": "School Broadcast Monitor",
        "tip_feat_bc_body": (
            "Core feature: periodically logs into the school portal, checks for new broadcasts, posts alerts to Discord, and enables /broadcast.\n"
            "Downloads headless Chromium (~700 MB extracted)."
        ),
        "tip_feat_hw_title": "Scheduled Homework Screenshots",
        "tip_feat_hw_body": (
            "Optional feature: enables /hsched, /hnow, and /htoday for scheduled and on-demand homework screenshots."
        ),
        "tip_feat_ai_title": "Gemini AI Assistant",
        "tip_feat_ai_body": (
            "Optional feature: enables /ai and /stop powered by Google Gemini. Turning this on reveals the Gemini AI Options section below."
        ),
        "tip_feat_winai_title": "AI Window Use (Experimental / Admin Only)",
        "tip_feat_winai_body": (
            "Experimental admin-only feature (OFF by default): use /winai <task> to let Gemini Vision view the Windows desktop and control mouse/keyboard steps automatically.\n\n"
            "• Posts live step-by-step screenshots with click markers to Discord.\n"
            "• Can be cancelled immediately anytime using /stop.\n"
            "• Uses Gemini API keys from #ai-api-keys (works even if public /ai chat is disabled)."
        ),
        "tip_feat_log_title": "Discord Runtime Logging",
        "tip_feat_log_body": (
            "Recommended: forwards bot startup, broadcast checks, and error logs to your private #bot-log channel so you can monitor health from Discord."
        ),
        "tip_feat_watchdog_title": "Watchdog Health Alerts",
        "tip_feat_watchdog_body": (
            "Optional (OFF by default): @pings the owner in #bot-log after 3+ consecutive school-portal login failures (30-min cooldown) or when recovering from an unexpected crash restart."
        ),
        "tip_web_user_title": "Web Username (Required for Broadcasts)",
        "tip_web_user_body": "Account username for the school broadcast portal (e.g. s379). Can be left blank only if Broadcast Monitor is unchecked.",
        "tip_web_pass_title": "Web Password (Required for Broadcasts)",
        "tip_web_pass_body": "Password for your school broadcast portal account (stored only locally in config.json).",
        "tip_bc_url_title": "Broadcast Page URL (Required for Broadcasts)",
        "tip_bc_url_body": "Target URL of the school broadcast page (default: https://web.fhs.tyc.edu.tw/fudan_info/stu_inf.php). Keep the default unless the school changed URLs.",
        "tip_interval_title": "Check Interval (Seconds)",
        "tip_interval_body": "How often the bot checks the school portal for new broadcasts. Default is 300s (5 minutes); 120–600s is recommended.",
        "tip_headless_title": "Run Browser Headless",
        "tip_headless_body": "Keep checked for normal use so Chrome runs invisibly in the background. Uncheck only when troubleshooting login steps visually.",
        "tip_ai_role_title": "AI Access Role ID (Optional)",
        "tip_ai_role_body": "Right-click a Discord Role -> Copy Role ID to restrict /ai to that role, or leave blank/0 to allow anyone.",
        "tip_ai_model_title": "Gemini Model Name",
        "tip_ai_model_body": "Gemini model identifier to use (default: gemini-3.5-flash-lite). Keep default unless targeting a specific model.",
        "tip_ai_keys_title": "Gemini API Key(s) (Optional)",
        "tip_ai_keys_body": (
            "Paste one or more Google AI Studio API keys (one per line). During Step 3, they are automatically posted into your private #ai-api-keys channel for key rotation."
        ),
        "tip_auto_setup_title": "Auto-Create / Reuse Discord Channels",
        "tip_auto_setup_body": (
            "Recommended: automatically finds or creates every required channel via Discord API and sets private permissions — no manual ID copying needed!"
        ),
        "tip_server_mode_title": "Same Server vs Separate Servers",
        "tip_server_mode_body": (
            "• Same server: keeps #broadcast/#homework public while locking #bot-log and data channels so only Owner + Bot can see them.\n"
            "• Separate servers: puts public notifications in your class server and private logs/data in a second admin-only server."
        ),
        "tip_ch_names_title": "Custom Channel Names",
        "tip_ch_names_body": "Names of the channels to look up or create. Existing channels with matching names are automatically reused.",
        "tip_manual_ids_title": "Manual / Imported Channel IDs",
        "tip_manual_ids_body": "Numeric Discord channel IDs (enable Developer Mode -> right-click channel -> Copy Channel ID). Auto-filled after running Channel Setup, or set to 0 for name lookup.",
        "tip_backup_title": "Save Config Backup",
        "tip_backup_body": (
            "Saves your Token, Owner ID, portal credentials, and newly created Channel IDs into fudanbot_config.json so reinstalling or moving PCs takes seconds later."
        ),
        "tip_launch_now_title": "Start FudanBot Immediately",
        "tip_launch_now_body": (
            "Starts the bot silently in the background as soon as you click Finish. You can stop it or view logs anytime from the FudanBot Control Panel."
        ),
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
        self.var_enable_winai = tk.BooleanVar(value=False)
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
        self.btn_guide = ttk.Button(header, text="", command=self._open_setup_guide)
        self.btn_guide.pack(side="right", anchor="center", padx=(0, 8))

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
        self.lbl_p1_title.pack(anchor="w", pady=(0, 6))

        self.lbl_p1_desc = ttk.Label(frame, text="", justify="left", wraplength=610)
        self.lbl_p1_desc.pack(anchor="w", pady=(0, 10))

        self.p1_banner, self.lbl_p1_banner = self._make_guide_banner(frame, wraplength=590)
        self.p1_banner.pack(fill="x", pady=(0, 10))

        self.box_p1_loc = ttk.LabelFrame(frame, text="", style="Card.TLabelframe", padding=12)
        self.box_p1_loc.pack(fill="x", pady=(0, 10))
        row = ttk.Frame(self.box_p1_loc, style="Card.TFrame")
        row.pack(fill="x")
        ttk.Entry(row, textvariable=self.var_install_dir).pack(side="left", fill="x", expand=True, padx=(0, 4))
        self._make_req_star(row).pack(side="left", padx=(0, 6))
        self._make_tip_btn(row, "install_dir").pack(side="right", padx=(6, 0))
        self.btn_browse = ttk.Button(row, text="", command=self._browse_install_dir)
        self.btn_browse.pack(side="right")

        self.lbl_p1_req_legend = tk.Label(
            frame,
            text="",
            bg=COLORS["bg"],
            fg=COLORS["danger"],
            font=(FONT_FAMILY, 8, "bold"),
            anchor="w",
        )
        self.lbl_p1_req_legend.pack(anchor="w", pady=(0, 8))

        self.box_p1_sc = ttk.LabelFrame(frame, text="", style="Card.TLabelframe", padding=12)
        self.box_p1_sc.pack(fill="x")

        r_desk = ttk.Frame(self.box_p1_sc, style="Card.TFrame")
        r_desk.pack(fill="x", pady=2)
        self.chk_p1_desktop = ttk.Checkbutton(r_desk, text="", variable=self.var_desktop_shortcut)
        self.chk_p1_desktop.pack(side="left")
        self._make_tip_btn(r_desk, "sc_desktop").pack(side="left", padx=(6, 0))

        r_start = ttk.Frame(self.box_p1_sc, style="Card.TFrame")
        r_start.pack(fill="x", pady=2)
        self.chk_p1_start = ttk.Checkbutton(r_start, text="", variable=self.var_startmenu_shortcut)
        self.chk_p1_start.pack(side="left")
        self._make_tip_btn(r_start, "sc_start").pack(side="left", padx=(6, 0))

        r_port = ttk.Frame(self.box_p1_sc, style="Card.TFrame")
        r_port.pack(fill="x", pady=2)
        self.chk_p1_portable = ttk.Checkbutton(r_port, text="", variable=self.var_portable_mode)
        self.chk_p1_portable.pack(side="left")
        self._make_tip_btn(r_port, "portable_mode").pack(side="left", padx=(6, 0))

        self.lbl_p1_src = ttk.Label(frame, text="", style="Muted.TLabel", wraplength=610)
        self.lbl_p1_src.pack(anchor="w", pady=(10, 0))
        return frame

    def _build_page_settings(self) -> ttk.Frame:
        outer = ttk.Frame(self.page_container)

        self.box_p2_import = ttk.LabelFrame(outer, text="", style="Card.TLabelframe", padding=10)
        self.box_p2_import.pack(fill="x", pady=(0, 4))
        self.btn_import = ttk.Button(self.box_p2_import, text="", command=self._import_config_dialog)
        self.btn_import.pack(side="left")
        self._make_tip_btn(self.box_p2_import, "import_cfg").pack(side="left", padx=(6, 0))
        self.lbl_import_badge = ttk.Label(
            self.box_p2_import,
            text="",
            style="CardMuted.TLabel",
            wraplength=360,
        )
        self.lbl_import_badge.pack(side="left", padx=(10, 0))

        self.lbl_p2_req_legend = tk.Label(
            outer,
            text="",
            bg=COLORS["bg"],
            fg=COLORS["danger"],
            font=(FONT_FAMILY, 8, "bold"),
            anchor="w",
        )
        self.lbl_p2_req_legend.pack(anchor="w", pady=(0, 4))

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

        cred_help_row = ttk.Frame(self.box_p2_cred, style="Card.TFrame")
        cred_help_row.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        self.btn_token_guide = ttk.Button(
            cred_help_row,
            text="",
            command=lambda: self._open_setup_guide(0),
        )
        self.btn_token_guide.pack(side="left")
        self.btn_open_dev_portal = ttk.Button(
            cred_help_row,
            text="",
            command=lambda: webbrowser.open(DISCORD_DEV_PORTAL_URL),
        )
        self.btn_open_dev_portal.pack(side="left", padx=(8, 0))

        self.lbl_token = ttk.Label(self.box_p2_cred, text="", style="Card.TLabel")
        self.lbl_token.grid(row=1, column=0, sticky="w", pady=3, padx=(0, 8))
        tok_row = ttk.Frame(self.box_p2_cred, style="Card.TFrame")
        tok_row.grid(row=1, column=1, sticky="ew", pady=3)
        self.entry_token = ttk.Entry(tok_row, textvariable=self.var_token, show="*")
        self.entry_token.pack(side="left", fill="x", expand=True)
        self._make_tip_btn(
            tok_row,
            "bot_token",
            url=DISCORD_DEV_PORTAL_URL,
            url_label_key="p2_open_dev_portal",
        ).pack(side="right", padx=(4, 0))
        self._make_req_star(tok_row).pack(side="right", padx=(4, 2))
        self.chk_show_tok = ttk.Checkbutton(
            tok_row,
            text="",
            variable=self.var_show_token,
            command=self._toggle_token_visibility,
        )
        self.chk_show_tok.pack(side="right", padx=(6, 0))

        self.lbl_owner = ttk.Label(self.box_p2_cred, text="", style="Card.TLabel")
        self.lbl_owner.grid(row=2, column=0, sticky="w", pady=3, padx=(0, 8))
        owner_row = ttk.Frame(self.box_p2_cred, style="Card.TFrame")
        owner_row.grid(row=2, column=1, sticky="ew", pady=3)
        ttk.Entry(owner_row, textvariable=self.var_owner_id).pack(side="left", fill="x", expand=True)
        self._make_tip_btn(owner_row, "owner_id").pack(side="right", padx=(4, 0))
        self._make_req_star(owner_row).pack(side="right", padx=(4, 2))

        self.lbl_owner_hint = ttk.Label(self.box_p2_cred, text="", style="CardMuted.TLabel", wraplength=440)
        self.lbl_owner_hint.grid(row=3, column=1, sticky="w", pady=(0, 4))

        self.lbl_prefix = ttk.Label(self.box_p2_cred, text="", style="Card.TLabel")
        self.lbl_prefix.grid(row=4, column=0, sticky="w", pady=3, padx=(0, 8))
        prefix_row = ttk.Frame(self.box_p2_cred, style="Card.TFrame")
        prefix_row.grid(row=4, column=1, sticky="w", pady=3)
        ttk.Entry(prefix_row, textvariable=self.var_prefix, width=10).pack(side="left")
        self._make_tip_btn(prefix_row, "prefix").pack(side="left", padx=(6, 0))

        # Features
        self.box_p2_feat = ttk.LabelFrame(scroll_body, text="", style="Card.TLabelframe", padding=10)
        self.box_p2_feat.pack(fill="x", pady=(0, 8))

        r_bc = ttk.Frame(self.box_p2_feat, style="Card.TFrame")
        r_bc.pack(fill="x", pady=2)
        self.chk_feat_bc = ttk.Checkbutton(
            r_bc,
            text="",
            variable=self.var_enable_broadcast,
            command=self._on_broadcast_toggle,
        )
        self.chk_feat_bc.pack(side="left")
        self._make_tip_btn(r_bc, "feat_bc").pack(side="left", padx=(6, 0))

        r_hw = ttk.Frame(self.box_p2_feat, style="Card.TFrame")
        r_hw.pack(fill="x", pady=2)
        self.chk_feat_hw = ttk.Checkbutton(
            r_hw,
            text="",
            variable=self.var_enable_homework,
            command=self._update_channel_preview,
        )
        self.chk_feat_hw.pack(side="left")
        self._make_tip_btn(r_hw, "feat_hw").pack(side="left", padx=(6, 0))

        r_ai = ttk.Frame(self.box_p2_feat, style="Card.TFrame")
        r_ai.pack(fill="x", pady=2)
        self.chk_feat_ai = ttk.Checkbutton(
            r_ai,
            text="",
            variable=self.var_enable_ai,
            command=self._on_ai_toggle,
        )
        self.chk_feat_ai.pack(side="left")
        self._make_tip_btn(r_ai, "feat_ai").pack(side="left", padx=(6, 0))

        r_winai = ttk.Frame(self.box_p2_feat, style="Card.TFrame")
        r_winai.pack(fill="x", pady=2)
        self.chk_feat_winai = ttk.Checkbutton(
            r_winai,
            text="",
            variable=self.var_enable_winai,
            command=self._on_ai_toggle,
        )
        self.chk_feat_winai.pack(side="left")
        self._make_tip_btn(r_winai, "feat_winai").pack(side="left", padx=(6, 0))

        r_log = ttk.Frame(self.box_p2_feat, style="Card.TFrame")
        r_log.pack(fill="x", pady=2)
        self.chk_feat_log = ttk.Checkbutton(
            r_log,
            text="",
            variable=self.var_enable_logging,
            command=self._update_channel_preview,
        )
        self.chk_feat_log.pack(side="left")
        self._make_tip_btn(r_log, "feat_log").pack(side="left", padx=(6, 0))

        r_wd = ttk.Frame(self.box_p2_feat, style="Card.TFrame")
        r_wd.pack(fill="x", pady=2)
        self.chk_feat_watchdog = ttk.Checkbutton(
            r_wd,
            text="",
            variable=self.var_enable_watchdog,
        )
        self.chk_feat_watchdog.pack(side="left")
        self._make_tip_btn(r_wd, "feat_watchdog").pack(side="left", padx=(6, 0))

        # Portal settings
        self.box_p2_portal = ttk.LabelFrame(scroll_body, text="", style="Card.TLabelframe", padding=10)
        self.box_p2_portal.pack(fill="x", pady=(0, 8))
        self.box_p2_portal.columnconfigure(1, weight=1)

        self.lbl_web_user = ttk.Label(self.box_p2_portal, text="", style="Card.TLabel")
        self.lbl_web_user.grid(row=0, column=0, sticky="w", pady=2, padx=(0, 8))
        wuser_row = ttk.Frame(self.box_p2_portal, style="Card.TFrame")
        wuser_row.grid(row=0, column=1, sticky="ew", pady=2)
        ttk.Entry(wuser_row, textvariable=self.var_web_user).pack(side="left", fill="x", expand=True)
        self._make_tip_btn(wuser_row, "web_user").pack(side="right", padx=(4, 0))
        self.star_web_user = self._make_req_star(wuser_row)
        self.star_web_user.pack(side="right", padx=(4, 2))

        self.lbl_web_pass = ttk.Label(self.box_p2_portal, text="", style="Card.TLabel")
        self.lbl_web_pass.grid(row=1, column=0, sticky="w", pady=2, padx=(0, 8))
        wpass_row = ttk.Frame(self.box_p2_portal, style="Card.TFrame")
        wpass_row.grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Entry(wpass_row, textvariable=self.var_web_pass).pack(side="left", fill="x", expand=True)
        self._make_tip_btn(wpass_row, "web_pass").pack(side="right", padx=(4, 0))
        self.star_web_pass = self._make_req_star(wpass_row)
        self.star_web_pass.pack(side="right", padx=(4, 2))

        self.lbl_bc_url = ttk.Label(self.box_p2_portal, text="", style="Card.TLabel")
        self.lbl_bc_url.grid(row=2, column=0, sticky="w", pady=2, padx=(0, 8))
        bcurl_row = ttk.Frame(self.box_p2_portal, style="Card.TFrame")
        bcurl_row.grid(row=2, column=1, sticky="ew", pady=2)
        ttk.Entry(bcurl_row, textvariable=self.var_broadcast_page).pack(side="left", fill="x", expand=True)
        self._make_tip_btn(bcurl_row, "bc_url").pack(side="right", padx=(4, 0))
        self.star_bc_url = self._make_req_star(bcurl_row)
        self.star_bc_url.pack(side="right", padx=(4, 2))

        self.lbl_interval = ttk.Label(self.box_p2_portal, text="", style="Card.TLabel")
        self.lbl_interval.grid(row=3, column=0, sticky="w", pady=2, padx=(0, 8))
        interval_row = ttk.Frame(self.box_p2_portal, style="Card.TFrame")
        interval_row.grid(row=3, column=1, sticky="w", pady=2)
        ttk.Entry(interval_row, textvariable=self.var_check_interval, width=12).pack(side="left")
        self._make_tip_btn(interval_row, "interval").pack(side="left", padx=(6, 0))

        headless_row = ttk.Frame(self.box_p2_portal, style="Card.TFrame")
        headless_row.grid(row=4, column=1, sticky="w", pady=2)
        self.chk_headless = ttk.Checkbutton(headless_row, text="", variable=self.var_headless)
        self.chk_headless.pack(side="left")
        self._make_tip_btn(headless_row, "headless").pack(side="left", padx=(6, 0))

        self._update_portal_required_stars()

        # AI Box (shown only when AI enabled)
        self.ai_box = ttk.LabelFrame(scroll_body, text="", style="Card.TLabelframe", padding=10)
        self.ai_box.columnconfigure(1, weight=1)

        self.lbl_ai_role = ttk.Label(self.ai_box, text="", style="Card.TLabel")
        self.lbl_ai_role.grid(row=0, column=0, sticky="w", pady=2, padx=(0, 8))
        ai_role_row = ttk.Frame(self.ai_box, style="Card.TFrame")
        ai_role_row.grid(row=0, column=1, sticky="ew", pady=2)
        ttk.Entry(ai_role_row, textvariable=self.var_ai_role_id).pack(side="left", fill="x", expand=True)
        self._make_tip_btn(ai_role_row, "ai_role").pack(side="right", padx=(4, 0))

        self.lbl_ai_model = ttk.Label(self.ai_box, text="", style="Card.TLabel")
        self.lbl_ai_model.grid(row=1, column=0, sticky="w", pady=2, padx=(0, 8))
        ai_model_row = ttk.Frame(self.ai_box, style="Card.TFrame")
        ai_model_row.grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Entry(ai_model_row, textvariable=self.var_ai_model).pack(side="left", fill="x", expand=True)
        self._make_tip_btn(ai_model_row, "ai_model").pack(side="right", padx=(4, 0))

        ai_keys_hdr = ttk.Frame(self.ai_box, style="Card.TFrame")
        ai_keys_hdr.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 2))
        self.lbl_ai_keys = ttk.Label(ai_keys_hdr, text="", style="Card.TLabel", wraplength=500)
        self.lbl_ai_keys.pack(side="left", fill="x", expand=True)
        self._make_tip_btn(
            ai_keys_hdr,
            "ai_keys",
            url=GOOGLE_AI_STUDIO_URL,
            url_label_key="p2_open_ai_studio",
        ).pack(side="right", padx=(6, 0))
        self.txt_gemini_keys = tk.Text(self.ai_box, height=3, width=50, font=(FONT_FAMILY, 9))
        self.txt_gemini_keys.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, 2))

        self._update_portal_required_stars()
        self._on_ai_toggle()
        return outer

    def _build_page_discord(self) -> ttk.Frame:
        frame = ttk.Frame(self.page_container)
        self.lbl_p3_title = ttk.Label(frame, text="", font=(FONT_FAMILY, 13, "bold"))
        self.lbl_p3_title.pack(anchor="w", pady=(0, 6))

        self.p3_banner, self.lbl_p3_banner = self._make_guide_banner(frame, wraplength=590)
        self.p3_banner.pack(fill="x", pady=(0, 6))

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
        auto_row = ttk.Frame(self.setup_box, style="Card.TFrame")
        auto_row.pack(fill="x", pady=(0, 6))
        self.chk_auto_setup = ttk.Checkbutton(
            auto_row,
            text="",
            variable=self.var_auto_setup,
            command=self._refresh_discord_mode_widgets,
        )
        self.chk_auto_setup.pack(side="left")
        self._make_tip_btn(auto_row, "auto_setup").pack(side="left", padx=(6, 0))

        self.mode_frame = ttk.Frame(self.setup_box, style="Card.TFrame")
        self.mode_frame.pack(fill="x")

        same_row = ttk.Frame(self.mode_frame, style="Card.TFrame")
        same_row.pack(fill="x", pady=2)
        self.rad_same = ttk.Radiobutton(
            same_row,
            text="",
            variable=self.var_server_mode,
            value="same",
            command=self._refresh_discord_mode_widgets,
        )
        self.rad_same.pack(side="left")
        self._make_tip_btn(same_row, "server_mode").pack(side="left", padx=(6, 0))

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
        ttk.Entry(names_row, textvariable=self.var_log_ch_name, width=10).pack(side="left", padx=(4, 6))
        self._make_tip_btn(names_row, "ch_names").pack(side="left")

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
        self._make_tip_btn(self.manual_box, "manual_ids").grid(row=0, column=4, sticky="e", padx=(4, 0), pady=2)

        self.txt_discord_log = scrolledtext.ScrolledText(frame, height=6, state="disabled", font=("Consolas", 9))
        self.txt_discord_log.pack(fill="both", expand=True, pady=(8, 0))
        return frame

    def _build_page_install(self) -> ttk.Frame:
        frame = ttk.Frame(self.page_container)
        self.lbl_p4_title = ttk.Label(frame, text="", font=(FONT_FAMILY, 13, "bold"))
        self.lbl_p4_title.pack(anchor="w", pady=(0, 6))

        self.p4_banner, self.lbl_p4_banner = self._make_guide_banner(frame, wraplength=590)
        self.p4_banner.pack(fill="x", pady=(0, 8))

        ttk.Label(frame, textvariable=self.var_install_status).pack(anchor="w", pady=(0, 6))
        ttk.Progressbar(frame, variable=self.var_progress, maximum=100.0, mode="determinate").pack(
            fill="x", pady=(0, 10)
        )
        self.txt_install_log = scrolledtext.ScrolledText(frame, height=16, state="disabled", font=("Consolas", 9))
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

        save_row = ttk.Frame(card, style="Card.TFrame")
        save_row.pack(fill="x")
        self.btn_save_backup = ttk.Button(save_row, text="", command=self._download_config_backup)
        self.btn_save_backup.pack(side="left")
        self._make_tip_btn(save_row, "backup").pack(side="left", padx=(6, 0))

        self.lbl_backup_saved = ttk.Label(card, text="", style="Card.TLabel", foreground=COLORS["success"])
        self.lbl_backup_saved.pack(anchor="w", pady=(10, 0))
        return frame

    def _build_page_finish(self) -> ttk.Frame:
        frame = ttk.Frame(self.page_container)
        self.lbl_p6_title = ttk.Label(frame, text="", font=(FONT_FAMILY, 14, "bold"), foreground=COLORS["success"])
        self.lbl_p6_title.pack(anchor="w", pady=(0, 10))

        card = ttk.Frame(frame, style="Card.TFrame", padding=16)
        card.pack(fill="x", pady=(0, 10))
        self.lbl_finish_summary = ttk.Label(card, text="", style="Card.TLabel", wraplength=580, justify="left")
        self.lbl_finish_summary.pack(anchor="w", pady=(0, 12))

        launch_row = ttk.Frame(card, style="Card.TFrame")
        launch_row.pack(fill="x")
        self.chk_launch_now = ttk.Checkbutton(launch_row, text="", variable=self.var_launch_now)
        self.chk_launch_now.pack(side="left")
        self._make_tip_btn(launch_row, "launch_now").pack(side="left", padx=(6, 0))

        self.p6_quick_banner, self.lbl_p6_quickstart = self._make_guide_banner(frame, wraplength=590)
        self.p6_quick_banner.pack(fill="x", pady=(0, 10))

        self.btn_p6_guide = ttk.Button(frame, text="", command=lambda: self._open_setup_guide(4))
        self.btn_p6_guide.pack(anchor="w")
        return frame

    # ------------------------------------------------------------------ Guides & Field Tips

    def _make_tip_btn(
        self,
        parent: tk.Widget,
        tip_key: str,
        *,
        url: str | None = None,
        url_label_key: str | None = None,
    ) -> tk.Button:
        btn = tk.Button(
            parent,
            text="?",
            width=2,
            font=(FONT_FAMILY, 8, "bold"),
            bg=COLORS["tip_bg"],
            fg=COLORS["tip_fg"],
            activebackground=COLORS["tip_hover"],
            activeforeground=COLORS["tip_fg"],
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=3,
            pady=0,
            command=lambda k=tip_key, u=url, uk=url_label_key: self._show_tip_dialog(
                k, url=u, url_label_key=uk
            ),
        )
        return btn

    def _make_req_star(self, parent: tk.Widget, bg: str = COLORS["card"]) -> tk.Label:
        return tk.Label(
            parent,
            text="*",
            bg=bg,
            fg=COLORS["danger"],
            font=(FONT_FAMILY, 11, "bold"),
        )

    def _make_guide_banner(self, parent: tk.Widget, wraplength: int = 585) -> tuple[tk.Frame, tk.Label]:
        banner = tk.Frame(
            parent,
            bg=COLORS["guide_bg"],
            highlightbackground=COLORS["guide_border"],
            highlightthickness=1,
            padx=10,
            pady=6,
        )
        lbl = tk.Label(
            banner,
            text="",
            bg=COLORS["guide_bg"],
            fg=COLORS["guide_fg"],
            font=(FONT_FAMILY, 8),
            justify="left",
            wraplength=wraplength,
            anchor="w",
        )
        lbl.pack(fill="x", expand=True)
        return banner, lbl

    def _center_toplevel(self, win: tk.Toplevel, width: int, height: int) -> None:
        win.update_idletasks()
        try:
            rx = self.root.winfo_rootx()
            ry = self.root.winfo_rooty()
            rw = self.root.winfo_width() or 900
            rh = self.root.winfo_height() or 670
            x = max(20, rx + (rw - width) // 2)
            y = max(20, ry + (rh - height) // 2)
            win.geometry(f"{width}x{height}+{x}+{y}")
        except Exception:
            win.geometry(f"{width}x{height}")

    def _show_tip_dialog(
        self,
        tip_key: str,
        *,
        url: str | None = None,
        url_label_key: str | None = None,
    ) -> tk.Toplevel:
        win = tk.Toplevel(self.root)
        self._last_tip_win = win
        title = self._tr(f"tip_{tip_key}_title")
        body = self._tr(f"tip_{tip_key}_body")
        win.title(title)
        win.configure(bg=COLORS["card"])
        win.transient(self.root)
        win.resizable(False, False)

        container = tk.Frame(win, bg=COLORS["card"], padx=18, pady=14)
        container.pack(fill="both", expand=True)

        tk.Label(
            container,
            text=f"💡 {title}",
            bg=COLORS["card"],
            fg=COLORS["accent"],
            font=(FONT_FAMILY, 11, "bold"),
            anchor="w",
            justify="left",
            wraplength=420,
        ).pack(fill="x", pady=(0, 8))

        tk.Label(
            container,
            text=body,
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=(FONT_FAMILY, 9),
            anchor="w",
            justify="left",
            wraplength=420,
        ).pack(fill="x", pady=(0, 12))

        btn_row = tk.Frame(container, bg=COLORS["card"])
        btn_row.pack(fill="x")
        if url:
            lbl_text = self._tr(url_label_key) if url_label_key else url
            ttk.Button(btn_row, text=lbl_text, command=lambda u=url: webbrowser.open(u)).pack(side="left")

        close_btn = tk.Button(
            btn_row,
            text=self._tr("tip_close"),
            command=win.destroy,
            bg=COLORS["accent"],
            fg="#FFFFFF",
            activebackground=COLORS["accent_hover"],
            activeforeground="#FFFFFF",
            relief="flat",
            font=(FONT_FAMILY, 9, "bold"),
            padx=14,
            pady=4,
            cursor="hand2",
        )
        close_btn.pack(side="right")

        win.bind("<Escape>", lambda _e: win.destroy())
        win.bind("<Return>", lambda _e: win.destroy())
        win.update_idletasks()
        w = max(420, min(480, win.winfo_reqwidth()))
        h = max(165, win.winfo_reqheight())
        self._center_toplevel(win, w, h)
        try:
            win.grab_set()
            close_btn.focus_set()
        except Exception:
            pass
        return win

    def _open_setup_guide(self, initial_tab: int | None = None) -> tk.Toplevel:
        existing = getattr(self, "_guide_win", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.destroy()
            except Exception:
                pass

        if initial_tab is None:
            step_to_tab = {0: 0, 1: 0, 2: 1, 3: 3, 4: 4, 5: 4}
            initial_tab = step_to_tab.get(self.current_step, 0)

        win = tk.Toplevel(self.root)
        self._guide_win = win
        win.title(self._tr("guide_win_title"))
        win.configure(bg=COLORS["bg"])
        win.transient(self.root)
        win.minsize(640, 460)

        top_bar = tk.Frame(win, bg=COLORS["card"], padx=16, pady=10)
        top_bar.pack(fill="x")
        tk.Label(
            top_bar,
            text=f"📖 {self._tr('guide_win_title')}",
            bg=COLORS["card"],
            fg=COLORS["text"],
            font=(FONT_FAMILY, 12, "bold"),
            anchor="w",
        ).pack(side="left")

        tk.Frame(win, bg=COLORS["border"], height=1).pack(fill="x")

        nb_wrap = ttk.Frame(win, padding=12)
        nb_wrap.pack(fill="both", expand=True)
        nb = ttk.Notebook(nb_wrap)
        nb.pack(fill="both", expand=True)

        tab_specs = [
            ("guide_tab_1", "guide_body_1", DISCORD_DEV_PORTAL_URL, "p2_open_dev_portal"),
            ("guide_tab_2", "guide_body_2", DISCORD_DEV_PORTAL_URL, "p2_open_dev_portal"),
            ("guide_tab_3", "guide_body_3", GOOGLE_AI_STUDIO_URL, "p2_open_ai_studio"),
            ("guide_tab_4", "guide_body_4", None, None),
            ("guide_tab_5", "guide_body_5", None, None),
        ]
        for tab_key, body_key, link_url, link_lbl_key in tab_specs:
            tab_frame = ttk.Frame(nb, padding=8)
            nb.add(tab_frame, text=self._tr(tab_key))
            txt = scrolledtext.ScrolledText(
                tab_frame,
                wrap="word",
                font=(FONT_FAMILY, 10),
                bg=COLORS["card"],
                fg=COLORS["text"],
                relief="solid",
                bd=1,
                padx=12,
                pady=10,
            )
            txt.pack(fill="both", expand=True)
            txt.insert("1.0", self._tr(body_key))
            txt.configure(state="disabled")
            if link_url and link_lbl_key:
                link_bar = ttk.Frame(tab_frame)
                link_bar.pack(fill="x", pady=(8, 0))
                ttk.Button(
                    link_bar,
                    text=self._tr(link_lbl_key),
                    command=lambda u=link_url: webbrowser.open(u),
                ).pack(side="left")

        nb.select(max(0, min(initial_tab, len(tab_specs) - 1)))

        footer = tk.Frame(win, bg=COLORS["card"], padx=16, pady=10)
        footer.pack(fill="x")
        ttk.Button(footer, text=self._tr("guide_close"), command=win.destroy).pack(side="right")

        win.bind("<Escape>", lambda _e: win.destroy())
        self._center_toplevel(win, 720, 540)
        return win

    # ------------------------------------------------------------------ Language

    def _toggle_language(self) -> None:
        self.lang = "en" if self.lang == "zh_TW" else "zh_TW"
        self._apply_language()

    def _apply_language(self) -> None:
        self.root.title(self._tr("win_title"))
        self.lbl_header_title.configure(text=self._tr("header_title"))
        self.lbl_header_sub.configure(text=self._tr("header_sub"))
        self.btn_guide.configure(text=self._tr("guide_btn"))
        self.btn_lang.configure(text=self._tr("lang_btn"))
        self.btn_back.configure(text=self._tr("back"))

        nav_keys = ["step1_nav", "step2_nav", "step3_nav", "step4_nav", "step5_nav", "step6_nav"]
        for lbl, key in zip(self.nav_labels, nav_keys):
            lbl.configure(text=self._tr(key))

        # Page 1
        self.lbl_p1_title.configure(text=self._tr("p1_title"))
        self.lbl_p1_desc.configure(text=self._tr("p1_desc"))
        self.lbl_p1_banner.configure(text=self._tr("p1_tip_banner"))
        self.box_p1_loc.configure(text=self._tr("p1_loc_box"))
        self.btn_browse.configure(text=self._tr("browse"))
        self.lbl_p1_req_legend.configure(text=self._tr("required_legend"))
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
        self.lbl_p2_req_legend.configure(text=self._tr("required_legend"))

        self.box_p2_cred.configure(text=self._tr("p2_cred_box"))
        self.btn_token_guide.configure(text=self._tr("p2_token_guide_btn"))
        self.btn_open_dev_portal.configure(text=self._tr("p2_open_dev_portal"))
        self.lbl_token.configure(text=self._tr("p2_token_lbl"))
        self.chk_show_tok.configure(text=self._tr("p2_show"))
        self.lbl_owner.configure(text=self._tr("p2_owner_lbl"))
        self.lbl_owner_hint.configure(text=self._tr("p2_owner_hint"))
        self.lbl_prefix.configure(text=self._tr("p2_prefix_lbl"))

        self.box_p2_feat.configure(text=self._tr("p2_feat_box"))
        self.chk_feat_bc.configure(text=self._tr("p2_feat_bc"))
        self.chk_feat_hw.configure(text=self._tr("p2_feat_hw"))
        self.chk_feat_ai.configure(text=self._tr("p2_feat_ai"))
        self.chk_feat_winai.configure(text=self._tr("p2_feat_winai"))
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
        self.lbl_p3_banner.configure(text=self._tr("p3_tip_banner"))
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
        self.lbl_p4_banner.configure(text=self._tr("p4_tip_banner"))
        if not self.var_install_status.get():
            self.var_install_status.set(self._tr("p4_ready"))
        self.lbl_p5_title.configure(text=self._tr("p5_title"))
        self.lbl_p5_desc.configure(text=self._tr("p5_desc"))
        self.btn_save_backup.configure(text=self._tr("p5_save_btn"))
        if self.backup_saved_path:
            self.lbl_backup_saved.configure(text=self._tr("p5_saved", path=self.backup_saved_path))
        self.lbl_p6_title.configure(text=self._tr("p6_title"))
        self.chk_launch_now.configure(text=self._tr("p6_launch"))
        self.lbl_p6_quickstart.configure(text=self._tr("p6_quickstart"))
        self.btn_p6_guide.configure(text=self._tr("p6_open_guide_btn"))
        self._populate_finish_summary()
        self._update_nav_chrome()

    # ------------------------------------------------------------------ Helpers

    def _toggle_token_visibility(self) -> None:
        self.entry_token.configure(show="" if self.var_show_token.get() else "*")

    def _update_portal_required_stars(self) -> None:
        if not hasattr(self, "star_web_user"):
            return
        star_text = "*" if self.var_enable_broadcast.get() else ""
        self.star_web_user.configure(text=star_text)
        self.star_web_pass.configure(text=star_text)
        self.star_bc_url.configure(text=star_text)

    def _on_broadcast_toggle(self) -> None:
        self._update_portal_required_stars()
        self._update_channel_preview()

    def _on_ai_toggle(self) -> None:
        if self.var_enable_ai.get() or self.var_enable_winai.get():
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
        if self.var_enable_ai.get() or self.var_enable_winai.get():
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
        self.var_enable_winai.set(bool(c.get("ENABLE_AI_WINDOW_USE", False)))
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
        self._update_portal_required_stars()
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
                "ENABLE_AI_WINDOW_USE": self.var_enable_winai.get(),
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
                self.var_enable_winai.get(),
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
        gemini_keys = (
            self._get_gemini_keys_input()
            if (cfg.get("ENABLE_AI") or cfg.get("ENABLE_AI_WINDOW_USE"))
            else []
        )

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
