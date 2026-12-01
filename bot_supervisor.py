"""Keep the Discord bot running unless it is intentionally stopped with /kill or the Launcher."""
from __future__ import annotations

from datetime import datetime
import os
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BOT_SCRIPT = ROOT / "fudanbot" / "fudan_bot.py"
STOP_FILE = ROOT / "fudanbot" / "bot_supervisor.stop"
RESTART_FILE = ROOT / "fudanbot" / "bot_supervisor.restart"
CRASH_FILE = ROOT / "fudanbot" / "bot_supervisor.crash"
PID_FILE = ROOT / "fudanbot" / "bot_supervisor.pid"
HEARTBEAT_FILE = ROOT / "fudanbot" / "bot_supervisor.heartbeat"
SUPERVISOR_LOG_FILE = ROOT / "fudanbot" / "bot_supervisor.log"
RESTART_DELAY_SECONDS = 10
MAX_RESTART_DELAY_SECONDS = 120
HEARTBEAT_TIMEOUT_SECONDS = 120
STARTUP_HEARTBEAT_TIMEOUT_SECONDS = 180
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def _log(message: str) -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {message}"
    try:
        SUPERVISOR_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with SUPERVISOR_LOG_FILE.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass
    if sys.stdout is not None:
        print(message, flush=True)


def _get_bot_executable() -> str:
    """Prefer portable runtime pythonw.exe when available alongside the install folder."""
    portable_pyw = ROOT / "runtime" / "python" / "pythonw.exe"
    if portable_pyw.is_file():
        return str(portable_pyw)
    if sys.platform == "win32":
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        if pythonw.is_file():
            return str(pythonw)
    return sys.executable


def terminate_process_tree(process: subprocess.Popen) -> None:
    """Terminate the bot process and any child browser processes."""
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_NO_WINDOW,
            check=False,
        )
    else:
        process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def main() -> None:
    STOP_FILE.unlink(missing_ok=True)
    RESTART_FILE.unlink(missing_ok=True)
    HEARTBEAT_FILE.unlink(missing_ok=True)
    try:
        PID_FILE.parent.mkdir(parents=True, exist_ok=True)
        PID_FILE.write_text(str(os.getpid()), encoding="utf-8")
    except OSError:
        pass

    restart_delay = RESTART_DELAY_SECONDS
    bot_executable = _get_bot_executable()
    try:
        while True:
            HEARTBEAT_FILE.unlink(missing_ok=True)
            _log(f"Starting bot: {BOT_SCRIPT} (executable={bot_executable})")
            started_at = time.monotonic()
            popen_kwargs: dict = {
                "cwd": str(ROOT),
                "stdin": subprocess.DEVNULL,
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL,
            }
            portable_browsers = ROOT / "runtime" / "playwright-browsers"
            if portable_browsers.is_dir():
                env = dict(os.environ)
                env["PLAYWRIGHT_BROWSERS_PATH"] = str(portable_browsers)
                popen_kwargs["env"] = env
            if _NO_WINDOW:
                popen_kwargs["creationflags"] = _NO_WINDOW
            process = subprocess.Popen([bot_executable, str(BOT_SCRIPT)], **popen_kwargs)
            while process.poll() is None:
                if STOP_FILE.exists():
                    _log("Stop signal detected; terminating bot.")
                    terminate_process_tree(process)
                    break

                heartbeat_mtime: float | None = None
                try:
                    heartbeat_mtime = HEARTBEAT_FILE.stat().st_mtime
                except OSError:
                    heartbeat_mtime = None

                if heartbeat_mtime is not None:
                    heartbeat_age = time.time() - heartbeat_mtime
                    if heartbeat_age > HEARTBEAT_TIMEOUT_SECONDS:
                        _log("Bot heartbeat expired; restarting the bot.")
                        terminate_process_tree(process)
                        break
                elif time.monotonic() - started_at > STARTUP_HEARTBEAT_TIMEOUT_SECONDS:
                    _log("Bot did not emit an initial heartbeat before startup timeout; restarting.")
                    terminate_process_tree(process)
                    break
                time.sleep(5)
            exit_code = process.wait()
            runtime = time.monotonic() - started_at

            if STOP_FILE.exists():
                _log("Bot stopped intentionally.")
                STOP_FILE.unlink(missing_ok=True)
                return

            if RESTART_FILE.exists():
                _log("Bot requested immediate restart (after /update).")
                RESTART_FILE.unlink(missing_ok=True)
                restart_delay = RESTART_DELAY_SECONDS
                time.sleep(1)
                continue

            if runtime < 60:
                restart_delay = min(restart_delay * 2, MAX_RESTART_DELAY_SECONDS)
            else:
                restart_delay = RESTART_DELAY_SECONDS

            _log(
                f"Bot exited unexpectedly with code {exit_code} after {runtime:.1f}s; "
                f"restarting in {restart_delay} seconds."
            )
            try:
                CRASH_FILE.write_text(
                    f"exit_code={exit_code}, runtime={runtime:.1f}s, delay={restart_delay}s",
                    encoding="utf-8",
                )
            except OSError:
                pass
            time.sleep(restart_delay)
    finally:
        PID_FILE.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
