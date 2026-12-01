"""Portable Python runtime installer, GitHub payload fetcher, and Windows shortcut helper."""
from __future__ import annotations

import json
import os
import shutil
import ssl
import subprocess
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable


def _build_ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    try:
        import certifi

        ctx.load_verify_locations(cafile=certifi.where())
    except Exception:
        pass
    return ctx


GITHUB_OWNER = "Ianchenyeet"
GITHUB_REPO = "Fudan-high-school-broadcast-bot"
GITHUB_BRANCH = "main"

GITHUB_RELEASE_ZIP_URL = (
    f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest/download/fudanbot-payload.zip"
)
GITHUB_ARCHIVE_URL = (
    f"https://github.com/{GITHUB_OWNER}/{GITHUB_REPO}/archive/refs/heads/{GITHUB_BRANCH}.zip"
)
GITHUB_COMMIT_API_URL = (
    f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/commits/{GITHUB_BRANCH}"
)
VERSION_FILENAME = "VERSION.json"

PYTHON_STANDALONE_API_URL = (
    "https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest"
)
# Pinned fallback in case GitHub API rate-limits unauthenticated requests
PYTHON_STANDALONE_FALLBACK_URL = (
    "https://github.com/astral-sh/python-build-standalone/releases/download/20261124/"
    "cpython-3.14.10%2B20261124-x86_64-pc-windows-msvc-install_only_stripped.tar.gz"
)

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0

LogCallback = Callable[[str], None]
ProgressCallback = Callable[[float, str], None]


def _curl_download(url: str, dest: Path) -> None:
    curl_exe = shutil.which("curl.exe") or shutil.which("curl")
    if not curl_exe:
        raise RuntimeError("curl.exe is unavailable for TLS fallback.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        curl_exe,
        "--ssl-no-revoke",
        "-fsSL",
        "-A",
        "FudanBot-Installer/1.0",
        "-o",
        str(dest),
        url,
    ]
    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        creationflags=_NO_WINDOW,
        timeout=180,
    )
    if res.returncode != 0:
        detail = (res.stderr or res.stdout or "").strip()
        raise RuntimeError(f"curl failed (exit {res.returncode}): {detail}")


def _download_file(
    url: str,
    dest: Path,
    *,
    progress_cb: ProgressCallback | None = None,
    log_cb: LogCallback | None = None,
    label: str = "Downloading",
    progress_start: float = 0.0,
    progress_span: float = 100.0,
) -> None:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "FudanBot-Installer/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60, context=_build_ssl_context()) as resp:
            total_header = resp.headers.get("Content-Length")
            total = int(total_header) if total_header and total_header.isdigit() else 0
            downloaded = 0
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("wb") as fh:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    fh.write(chunk)
                    downloaded += len(chunk)
                    if progress_cb and total > 0:
                        pct = progress_start + (downloaded / total) * progress_span
                        mb_done = downloaded / (1024 * 1024)
                        mb_tot = total / (1024 * 1024)
                        progress_cb(pct, f"{label}: {mb_done:.1f} / {mb_tot:.1f} MB")
    except (ssl.SSLError, urllib.error.URLError) as exc:
        if isinstance(exc, urllib.error.HTTPError):
            raise
        if log_cb:
            log_cb(f"Python HTTPS failed ({exc}); retrying with Windows native curl TLS...")
        if progress_cb:
            progress_cb(progress_start + progress_span * 0.2, f"{label} (Windows TLS)...")
        _curl_download(url, dest)
        if progress_cb:
            progress_cb(progress_start + progress_span, f"{label} complete")


def _copy_payload_tree(source_root: Path, install_dir: Path, log_cb: LogCallback) -> None:
    """Copy expected bot files from an extracted archive or local github-upload directory."""
    install_dir.mkdir(parents=True, exist_ok=True)
    items_to_copy = [
        "fudanbot",
        "assets",
        "bot_supervisor.py",
        "launcher_app.py",
        "runtime_manager.py",
        "config_schema.py",
        "discord_setup.py",
        "requirements.txt",
        "README.md",
    ]
    copied = 0
    for name in items_to_copy:
        src = source_root / name
        if not src.exists():
            continue
        dst = install_dir / name
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dst)
        copied += 1

    if copied == 0 or not (install_dir / "fudanbot" / "fudan_bot.py").is_file():
        raise RuntimeError(
            f"Downloaded package from {source_root} does not contain fudanbot/fudan_bot.py."
        )
    log_cb(f"Installed {copied} bot package items into {install_dir}")


def _extract_payload_zip(zip_path: Path, install_dir: Path, log_cb: LogCallback) -> None:
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(tmp_path)

        source_root = tmp_path
        if not (source_root / "fudanbot" / "fudan_bot.py").is_file():
            subdirs = [p for p in tmp_path.iterdir() if p.is_dir()]
            if len(subdirs) == 1:
                candidate = subdirs[0]
                if (candidate / "fudanbot" / "fudan_bot.py").is_file():
                    source_root = candidate
                elif (candidate / "github-upload" / "fudanbot" / "fudan_bot.py").is_file():
                    source_root = candidate / "github-upload"
        _copy_payload_tree(source_root, install_dir, log_cb)


def download_bot_payload(
    install_dir: Path,
    log_cb: LogCallback,
    progress_cb: ProgressCallback | None = None,
    *,
    local_fallback_dir: Path | None = None,
) -> str:
    """Fetch FudanBot files from GitHub Release or main branch zip, with optional local fallback."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        zip_path = Path(tmp_dir) / "payload.zip"
        for label, url in (
            ("GitHub Release asset", GITHUB_RELEASE_ZIP_URL),
            ("GitHub main branch archive", GITHUB_ARCHIVE_URL),
        ):
            try:
                log_cb(f"Fetching bot files from {label}: {url}")
                _download_file(
                    url,
                    zip_path,
                    progress_cb=progress_cb,
                    log_cb=log_cb,
                    label="Downloading bot files",
                    progress_start=5.0,
                    progress_span=20.0,
                )
                _extract_payload_zip(zip_path, install_dir, log_cb)
                return label
            except (urllib.error.URLError, urllib.error.HTTPError, ssl.SSLError, RuntimeError, zipfile.BadZipFile) as exc:
                log_cb(f"{label} unavailable ({exc}); trying next source...")

    if local_fallback_dir and (local_fallback_dir / "fudanbot" / "fudan_bot.py").is_file():
        log_cb(f"GitHub download unavailable; using local fallback folder: {local_fallback_dir}")
        _copy_payload_tree(local_fallback_dir, install_dir, log_cb)
        return "Local github-upload folder"

    raise RuntimeError(
        "Could not download bot files from GitHub and no local fallback package was found. "
        f"Verify {GITHUB_ARCHIVE_URL} is reachable and contains fudanbot/fudan_bot.py."
    )


def _resolve_python_standalone_url(log_cb: LogCallback) -> str:
    try:
        req = urllib.request.Request(
            PYTHON_STANDALONE_API_URL,
            headers={
                "User-Agent": "FudanBot-Installer/1.0",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(req, timeout=20, context=_build_ssl_context()) as resp:
            release = json.loads(resp.read().decode("utf-8"))
        assets = release.get("assets", [])
        for asset in assets:
            name = str(asset.get("name", ""))
            if (
                name.startswith("cpython-3.14.")
                and "x86_64-pc-windows-msvc" in name
                and "freethreaded" not in name
                and name.endswith("install_only_stripped.tar.gz")
            ):
                return str(asset["browser_download_url"])
    except Exception as exc:
        log_cb(f"GitHub API lookup skipped ({exc}); using pinned Python 3.14 download URL.")
    return PYTHON_STANDALONE_FALLBACK_URL


def install_portable_python(
    install_dir: Path,
    log_cb: LogCallback,
    progress_cb: ProgressCallback | None = None,
) -> Path:
    """Ensure a self-contained portable Python 3.14 runtime exists under install_dir/runtime."""
    runtime_dir = install_dir / "runtime"
    python_exe = runtime_dir / "python" / "python.exe"
    if python_exe.is_file():
        try:
            res = subprocess.run(
                [str(python_exe), "--version"],
                capture_output=True,
                text=True,
                creationflags=_NO_WINDOW,
                timeout=10,
            )
            if res.returncode == 0:
                log_cb(f"Reusing existing portable Python: {res.stdout.strip()}")
                if progress_cb:
                    progress_cb(55.0, "Portable Python ready")
                return python_exe
        except (OSError, subprocess.SubprocessError):
            pass

    url = _resolve_python_standalone_url(log_cb)
    log_cb(f"Downloading portable Python 3.14 from: {url}")
    with tempfile.TemporaryDirectory() as tmp_dir:
        archive_path = Path(tmp_dir) / "python-standalone.tar.gz"
        _download_file(
            url,
            archive_path,
            progress_cb=progress_cb,
            log_cb=log_cb,
            label="Downloading Python 3.14",
            progress_start=25.0,
            progress_span=25.0,
        )
        if progress_cb:
            progress_cb(52.0, "Extracting Python 3.14...")
        log_cb("Extracting portable Python runtime...")
        if runtime_dir.exists():
            shutil.rmtree(runtime_dir, ignore_errors=True)
        runtime_dir.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive_path, "r:gz") as tf:
            tf.extractall(runtime_dir)

    if not python_exe.is_file():
        raise RuntimeError(f"Portable Python extraction failed; {python_exe} not found.")
    log_cb(f"Portable Python ready at {python_exe}")
    if progress_cb:
        progress_cb(55.0, "Portable Python ready")
    return python_exe


def _run_logged(
    command: list[str],
    cwd: Path,
    log_cb: LogCallback,
    *,
    env: dict[str, str] | None = None,
) -> None:
    log_cb("$ " + subprocess.list2cmdline(command))
    proc = subprocess.Popen(
        command,
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_NO_WINDOW,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        text = line.rstrip()
        if text:
            log_cb(text)
    code = proc.wait()
    if code != 0:
        raise RuntimeError(f"Command failed with exit code {code}: {' '.join(command)}")


def install_dependencies(
    python_exe: Path,
    install_dir: Path,
    *,
    enable_broadcast: bool,
    portable_mode: bool = False,
    log_cb: LogCallback,
    progress_cb: ProgressCallback | None = None,
) -> None:
    """Install pip requirements and (when broadcast is enabled) Playwright Chromium."""
    req_file = install_dir / "requirements.txt"
    if not req_file.is_file():
        raise RuntimeError(f"Missing requirements.txt at {req_file}")

    def _pip_install(extra_args: list[str]) -> None:
        try:
            _run_logged(
                [str(python_exe), "-m", "pip", "install", "--use-feature=truststore", *extra_args],
                install_dir,
                log_cb,
            )
        except RuntimeError:
            log_cb("Retrying pip install without truststore flag...")
            _run_logged([str(python_exe), "-m", "pip", "install", *extra_args], install_dir, log_cb)

    if progress_cb:
        progress_cb(60.0, "Upgrading pip...")
    _pip_install(["--upgrade", "pip"])

    if progress_cb:
        progress_cb(70.0, "Installing Python packages...")
    _pip_install(["--upgrade", "-r", str(req_file)])

    if enable_broadcast:
        if progress_cb:
            progress_cb(85.0, "Installing Playwright Chromium browser...")
        pw_env: dict[str, str] | None = None
        if portable_mode:
            browsers_dir = install_dir / "runtime" / "playwright-browsers"
            browsers_dir.mkdir(parents=True, exist_ok=True)
            pw_env = dict(os.environ)
            pw_env["PLAYWRIGHT_BROWSERS_PATH"] = str(browsers_dir)
            log_cb(f"Portable mode: storing Chromium in {browsers_dir}")
        _run_logged(
            [str(python_exe), "-m", "playwright", "install", "chromium"],
            install_dir,
            log_cb,
            env=pw_env,
        )
    else:
        log_cb("Broadcast feature disabled — skipping Playwright Chromium download.")

    if progress_cb:
        progress_cb(95.0, "Dependencies installed")


def create_portable_launcher_bat(install_dir: Path, log_cb: LogCallback) -> Path:
    """Create a drive-letter-independent FudanBot.bat launcher inside install_dir."""
    bat_path = install_dir / "FudanBot.bat"
    bat_content = (
        "@echo off\r\n"
        "setlocal\r\n"
        "if exist \"%~dp0runtime\\playwright-browsers\" (\r\n"
        "    set \"PLAYWRIGHT_BROWSERS_PATH=%~dp0runtime\\playwright-browsers\"\r\n"
        ")\r\n"
        "start \"\" \"%~dp0runtime\\python\\pythonw.exe\" \"%~dp0launcher_app.py\"\r\n"
        "endlocal\r\n"
    )
    bat_path.write_text(bat_content, encoding="utf-8")
    log_cb(f"Created portable launcher: {bat_path}")
    return bat_path


def _create_windows_shortcut(
    shortcut_path: Path,
    target_path: Path,
    arguments: str,
    working_dir: Path,
    description: str,
    icon_path: Path | None = None,
) -> None:
    shortcut_path.parent.mkdir(parents=True, exist_ok=True)
    icon_line = (
        f"$sc.IconLocation = '{str(icon_path).replace(chr(39), chr(39)*2)}'; "
        if icon_path and icon_path.is_file()
        else ""
    )
    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$sc = $ws.CreateShortcut('{str(shortcut_path).replace(chr(39), chr(39)*2)}'); "
        f"$sc.TargetPath = '{str(target_path).replace(chr(39), chr(39)*2)}'; "
        f"$sc.Arguments = '{arguments.replace(chr(39), chr(39)*2)}'; "
        f"$sc.WorkingDirectory = '{str(working_dir).replace(chr(39), chr(39)*2)}'; "
        f"$sc.Description = '{description.replace(chr(39), chr(39)*2)}'; "
        f"{icon_line}"
        "$sc.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
        check=True,
        capture_output=True,
        creationflags=_NO_WINDOW,
    )


def create_shortcuts(
    install_dir: Path,
    *,
    create_desktop: bool,
    create_start_menu: bool,
    log_cb: LogCallback,
) -> list[Path]:
    """Create FudanBot Control Panel shortcut on Desktop / Start Menu."""
    if os.name != "nt":
        return []

    pythonw = install_dir / "runtime" / "python" / "pythonw.exe"
    if not pythonw.is_file():
        pythonw = install_dir / "runtime" / "python" / "python.exe"

    launcher_script = install_dir / "launcher_app.py"
    icon_path = install_dir / "assets" / "fudanbot.ico"

    created: list[Path] = []
    targets: list[Path] = []
    if create_desktop:
        targets.append(Path.home() / "Desktop")
    if create_start_menu:
        appdata = Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
        targets.append(appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "FudanBot")

    for base_dir in targets:
        launcher_lnk = base_dir / "FudanBot.lnk"
        legacy_quick = base_dir / "Start FudanBot (Quick Start).lnk"
        legacy_quick.unlink(missing_ok=True)
        _create_windows_shortcut(
            launcher_lnk,
            pythonw,
            f'"{launcher_script}"',
            install_dir,
            "FudanBot Control Panel",
            icon_path=icon_path,
        )
        created.append(launcher_lnk)
        log_cb(f"Created shortcut in {base_dir}")

    return created


def remove_shortcuts(log_cb: LogCallback | None = None) -> None:
    """Remove FudanBot shortcuts from Desktop and Start Menu."""
    if os.name != "nt":
        return
    desktop = Path.home() / "Desktop"
    for name in ("FudanBot.lnk", "Start FudanBot (Quick Start).lnk"):
        try:
            (desktop / name).unlink(missing_ok=True)
        except OSError:
            pass
    appdata = Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
    start_dir = appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "FudanBot"
    if start_dir.exists():
        shutil.rmtree(start_dir, ignore_errors=True)
    if log_cb:
        log_cb("Removed Desktop and Start Menu shortcuts.")


def _fetch_json(url: str) -> dict:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "FudanBot-Updater/1.0",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20, context=_build_ssl_context()) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (ssl.SSLError, urllib.error.URLError) as exc:
        if isinstance(exc, urllib.error.HTTPError):
            raise
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_file = Path(tmp_dir) / "api.json"
            _curl_download(url, tmp_file)
            return json.loads(tmp_file.read_text(encoding="utf-8"))


def get_latest_github_commit() -> dict[str, str]:
    """Return latest commit info from GitHub main branch."""
    data = _fetch_json(GITHUB_COMMIT_API_URL)
    sha = str(data.get("sha", "")).strip()
    commit_obj = data.get("commit", {}) if isinstance(data, dict) else {}
    message = str(commit_obj.get("message", "")).splitlines()[0] if commit_obj else ""
    date_str = str(commit_obj.get("committer", {}).get("date", "")) if commit_obj else ""
    return {
        "sha": sha,
        "short_sha": sha[:7] if sha else "",
        "message": message,
        "date": date_str,
    }


def read_version_info(install_dir: Path) -> dict[str, str]:
    path = install_dir / VERSION_FILENAME
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_version_info(install_dir: Path, commit_info: dict[str, str]) -> None:
    path = install_dir / VERSION_FILENAME
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(commit_info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def perform_self_update(
    install_dir: Path,
    log_cb: LogCallback,
    progress_cb: ProgressCallback | None = None,
) -> dict[str, str]:
    """Download latest bot payload from GitHub, update packages, and record version."""
    latest = get_latest_github_commit()
    download_bot_payload(install_dir, log_cb, progress_cb)
    python_exe = install_dir / "runtime" / "python" / "python.exe"
    if python_exe.is_file():
        req_file = install_dir / "requirements.txt"
        if req_file.is_file():
            try:
                _run_logged(
                    [str(python_exe), "-m", "pip", "install", "--use-feature=truststore", "--upgrade", "-r", str(req_file)],
                    install_dir,
                    log_cb,
                )
            except RuntimeError:
                _run_logged(
                    [str(python_exe), "-m", "pip", "install", "--upgrade", "-r", str(req_file)],
                    install_dir,
                    log_cb,
                )
    if latest.get("sha"):
        write_version_info(install_dir, latest)
    return latest
