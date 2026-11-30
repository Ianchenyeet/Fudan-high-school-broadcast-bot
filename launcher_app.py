"""Quick Launcher & Control Panel for installed FudanBot instances."""
from __future__ import annotations

import os
import subprocess
import sys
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


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / CONFIG_FILENAME
BOT_CONFIG_PATH = ROOT / "fudanbot" / CONFIG_FILENAME
SUPERVISOR_SCRIPT = ROOT / "bot_supervisor.py"
PID_FILE = ROOT / "fudanbot" / "bot_supervisor.pid"
STOP_FILE = ROOT / "fudanbot" / "bot_supervisor.stop"
BOT_LOG_FILE = ROOT / "fudanbot" / "bot.log"
SUPERVISOR_LOG_FILE = ROOT / "fudanbot" / "bot_supervisor.log"
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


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
    subprocess.Popen(
        [exe, str(SUPERVISOR_SCRIPT)],
        cwd=str(ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=_NO_WINDOW,
    )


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
    def __init__(self, parent: tk.Tk, current_cfg: dict, on_saved) -> None:
        super().__init__(parent)
        self.title("FudanBot Settings")
        self.geometry("540x520")
        self.resizable(True, True)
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
            "ENABLE_DISCORD_LOGGING": tk.BooleanVar(value=bool(self.cfg.get("ENABLE_DISCORD_LOGGING", True))),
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
            ("Owner User ID:", "OWNER_USER_ID"),
            ("Command Prefix:", "BOT_PREFIX"),
            ("Web Username:", "WEB_USERNAME"),
            ("Web Password:", "WEB_PASSWORD"),
            ("Broadcast URL:", "BROADCAST_PAGE"),
            ("Check Interval (s):", "CHECK_INTERVAL"),
            ("AI Access Role ID:", "AI_ACCESS_ROLE_ID"),
            ("AI Model:", "AI_MODEL"),
        ]
        for idx, (label, key) in enumerate(rows):
            ttk.Label(body, text=label).grid(row=idx, column=0, sticky="w", pady=3, padx=(0, 8))
            ttk.Entry(body, textvariable=self.vars[key]).grid(row=idx, column=1, sticky="ew", pady=3)

        r = len(rows)
        for key, label in (
            ("ENABLE_BROADCAST", "Enable Broadcast Monitor"),
            ("ENABLE_HOMEWORK", "Enable Homework Screenshots"),
            ("ENABLE_AI", "Enable Gemini AI Assistant"),
            ("ENABLE_DISCORD_LOGGING", "Enable Discord bot-log"),
            ("HEADLESS", "Run browser headless"),
        ):
            ttk.Checkbutton(body, text=label, variable=self.vars[key]).grid(
                row=r, column=0, columnspan=2, sticky="w", pady=2
            )
            r += 1

        btns = ttk.Frame(body)
        btns.grid(row=r, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(btns, text="Save", command=self._save).pack(side="right")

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
        self.root.title("FudanBot Quick Launcher")
        self.root.geometry("720x520")
        self.root.minsize(640, 440)

        self.cfg = self._load_current_config()
        self.var_status = tk.StringVar(value="Checking...")
        self.var_info = tk.StringVar(value="")

        self._build_ui()
        self._refresh_status()
        self._refresh_logs()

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
        top = ttk.Frame(self.root, padding=14)
        top.pack(fill="x")

        title_row = ttk.Frame(top)
        title_row.pack(fill="x")
        ttk.Label(title_row, text="FudanBot Control Panel", font=("Segoe UI", 14, "bold")).pack(side="left")
        self.lbl_status = ttk.Label(
            title_row,
            textvariable=self.var_status,
            font=("Segoe UI", 10, "bold"),
        )
        self.lbl_status.pack(side="right")

        ttk.Label(top, textvariable=self.var_info, foreground="#555555").pack(anchor="w", pady=(4, 10))

        ctrl_row = ttk.Frame(top)
        ctrl_row.pack(fill="x")
        self.btn_start = ttk.Button(ctrl_row, text="Start Bot", command=self._on_start)
        self.btn_start.pack(side="left")
        self.btn_stop = ttk.Button(ctrl_row, text="Stop Bot", command=self._on_stop)
        self.btn_stop.pack(side="left", padx=(6, 0))
        self.btn_restart = ttk.Button(ctrl_row, text="Restart Bot", command=self._on_restart)
        self.btn_restart.pack(side="left", padx=(6, 0))

        ttk.Button(ctrl_row, text="Edit Settings", command=self._on_edit_settings).pack(side="right")
        ttk.Button(ctrl_row, text="Export Config", command=self._on_export).pack(side="right", padx=(0, 6))
        ttk.Button(ctrl_row, text="Import Config", command=self._on_import).pack(side="right", padx=(0, 6))

        ttk.Separator(self.root, orient="horizontal").pack(fill="x")

        log_frame = ttk.Frame(self.root, padding=14)
        log_frame.pack(fill="both", expand=True)
        log_hdr = ttk.Frame(log_frame)
        log_hdr.pack(fill="x", pady=(0, 6))
        ttk.Label(log_hdr, text="Recent Logs (bot.log)").pack(side="left")
        ttk.Button(log_hdr, text="Refresh Logs", command=self._refresh_logs).pack(side="right")

        self.txt_logs = scrolledtext.ScrolledText(log_frame, state="disabled", font=("Consolas", 9))
        self.txt_logs.pack(fill="both", expand=True)

    def _refresh_status(self) -> None:
        pid = _read_supervisor_pid()
        if pid is not None:
            self.var_status.set(f"● Running (PID {pid})")
            self.lbl_status.configure(foreground="#1b7f3b")
            self.btn_start.configure(state="disabled")
            self.btn_stop.configure(state="normal")
            self.btn_restart.configure(state="normal")
        else:
            self.var_status.set("○ Stopped")
            self.lbl_status.configure(foreground="#a1260d")
            self.btn_start.configure(state="normal")
            self.btn_stop.configure(state="disabled")
            self.btn_restart.configure(state="disabled")

        features = []
        if self.cfg.get("ENABLE_BROADCAST"):
            features.append("Broadcast")
        if self.cfg.get("ENABLE_HOMEWORK"):
            features.append("Homework")
        if self.cfg.get("ENABLE_AI"):
            features.append("AI")
        if self.cfg.get("ENABLE_DISCORD_LOGGING"):
            features.append("Logging")
        self.var_info.set(
            f"Features: {', '.join(features) or 'None'}  |  Config: {CONFIG_PATH}"
        )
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
        self.txt_logs.insert("1.0", "\n".join(lines) if lines else "No logs recorded yet.")
        self.txt_logs.see("end")
        self.txt_logs.configure(state="disabled")

    def _on_start(self) -> None:
        if not self.cfg.get("DISCORD_TOKEN"):
            messagebox.showwarning("Missing Token", "No Discord Bot Token is configured. Please Edit Settings or Import Config first.")
            return
        start_supervisor()
        self.root.after(800, self._refresh_status)

    def _on_stop(self) -> None:
        stop_supervisor()
        self.root.after(500, self._refresh_status)

    def _on_restart(self) -> None:
        stop_supervisor()
        time.sleep(0.5)
        start_supervisor()
        self.root.after(800, self._refresh_status)

    def _on_edit_settings(self) -> None:
        SettingsDialog(self.root, self.cfg, lambda new_cfg: setattr(self, "cfg", new_cfg))

    def _on_import(self) -> None:
        path = filedialog.askopenfilename(
            title="Import FudanBot Config",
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
            messagebox.showinfo("Imported", "Configuration imported and saved. Restart the bot to apply changes.")
        except Exception as exc:
            messagebox.showerror("Import Failed", str(exc))

    def _on_export(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Export FudanBot Config Backup",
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
            messagebox.showinfo("Exported", f"Saved config backup to:\n{path}")
        except Exception as exc:
            messagebox.showerror("Export Failed", str(exc))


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
