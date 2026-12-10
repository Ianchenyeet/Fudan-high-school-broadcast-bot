"""Admin-only experimental Windows GUI automation agent powered by Gemini Vision."""
from __future__ import annotations

import asyncio
import ctypes
import ctypes.wintypes as wintypes
import hashlib
import inspect
import io
import json
import os
import re
import time
import webbrowser
from typing import Awaitable, Callable

from PIL import Image, ImageDraw, ImageGrab


_DPI_INITIALIZED = False

_INPUT_MOUSE = 0
_INPUT_KEYBOARD = 1

_MOUSEEVENTF_MOVE = 0x0001
_MOUSEEVENTF_LEFTDOWN = 0x0002
_MOUSEEVENTF_LEFTUP = 0x0004
_MOUSEEVENTF_RIGHTDOWN = 0x0008
_MOUSEEVENTF_RIGHTUP = 0x0010
_MOUSEEVENTF_WHEEL = 0x0800
_MOUSEEVENTF_ABSOLUTE = 0x8000

_KEYEVENTF_KEYUP = 0x0002
_KEYEVENTF_UNICODE = 0x0004

_ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", _ULONG_PTR),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", _ULONG_PTR),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", _MOUSEINPUT),
        ("ki", _KEYBDINPUT),
        ("hi", _HARDWAREINPUT),
    ]


class _INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("u", _INPUT_UNION),
    ]


_VK_MAP: dict[str, int] = {
    "backspace": 0x08,
    "bksp": 0x08,
    "tab": 0x09,
    "enter": 0x0D,
    "return": 0x0D,
    "shift": 0x10,
    "ctrl": 0x11,
    "control": 0x11,
    "alt": 0x12,
    "pause": 0x13,
    "capslock": 0x14,
    "esc": 0x1B,
    "escape": 0x1B,
    "space": 0x20,
    "pgup": 0x21,
    "pageup": 0x21,
    "pgdn": 0x22,
    "pagedown": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "printscreen": 0x2C,
    "prtsc": 0x2C,
    "insert": 0x2D,
    "ins": 0x2D,
    "delete": 0x2E,
    "del": 0x2E,
    "win": 0x5B,
    "lwin": 0x5B,
    "super": 0x5B,
    "rwin": 0x5C,
}
for _i in range(1, 13):
    _VK_MAP[f"f{_i}"] = 0x6F + _i
for _ch in "abcdefghijklmnopqrstuvwxyz":
    _VK_MAP[_ch] = ord(_ch.upper())
for _d in "0123456789":
    _VK_MAP[_d] = ord(_d)


def _ensure_dpi_aware() -> None:
    """Enable per-process DPI awareness so pixel and normalized coordinates align."""
    global _DPI_INITIALIZED
    if _DPI_INITIALIZED or os.name != "nt":
        return
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
    _DPI_INITIALIZED = True


def norm_to_screen(norm_x: int | float, norm_y: int | float, screen_w: int, screen_h: int) -> tuple[int, int]:
    """Convert normalized (0..1000) coordinates to clamped screen pixels."""
    nx = max(0.0, min(1000.0, float(norm_x)))
    ny = max(0.0, min(1000.0, float(norm_y)))
    w = max(1, int(screen_w))
    h = max(1, int(screen_h))
    px = min(w - 1, max(0, round((nx / 1000.0) * (w - 1))))
    py = min(h - 1, max(0, round((ny / 1000.0) * (h - 1))))
    return px, py


def capture_screen_jpeg(max_width: int = 1440) -> tuple[bytes, int, int]:
    """Capture the primary Windows desktop and return (jpeg_bytes, screen_w, screen_h)."""
    if os.name != "nt":
        raise RuntimeError("AI Window Use requires a Windows host OS.")
    _ensure_dpi_aware()
    img = ImageGrab.grab()
    screen_w, screen_h = img.size
    if img.mode != "RGB":
        img = img.convert("RGB")
    if max_width > 0 and screen_w > max_width:
        scaled_h = max(1, round(screen_h * (max_width / screen_w)))
        img = img.resize((max_width, scaled_h), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80, optimize=True)
    return buf.getvalue(), screen_w, screen_h


def _make_thumbnail_jpeg(jpeg_bytes: bytes, *, max_width: int = 480, quality: int = 65) -> bytes:
    """Resize a JPEG frame cleanly for lightweight previous-step or Gemma 4 context."""
    img = Image.open(io.BytesIO(jpeg_bytes)).convert("RGB")
    w, h = img.size
    if max_width > 0 and w > max_width:
        scaled_h = max(1, round(h * (max_width / w)))
        img = img.resize((max_width, scaled_h), Image.Resampling.BILINEAR)
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=quality, optimize=True)
    return out.getvalue()


def compute_screen_diff(prev_jpeg: bytes, cur_jpeg: bytes) -> dict[str, object]:
    """Compare two screenshots and return changed percentage, bounding box (0..1000), and summary."""
    dw, dh = 160, 90
    prev_px = Image.open(io.BytesIO(prev_jpeg)).convert("L").resize((dw, dh), Image.Resampling.BILINEAR).tobytes()
    cur_px = Image.open(io.BytesIO(cur_jpeg)).convert("L").resize((dw, dh), Image.Resampling.BILINEAR).tobytes()
    changed = 0
    min_x, min_y = dw, dh
    max_x, max_y = -1, -1
    total = dw * dh
    for idx in range(total):
        if abs(prev_px[idx] - cur_px[idx]) > 12:
            changed += 1
            col = idx % dw
            row = idx // dw
            if col < min_x:
                min_x = col
            if col > max_x:
                max_x = col
            if row < min_y:
                min_y = row
            if row > max_y:
                max_y = row
    pct = round((changed / total) * 100.0, 1)
    if max_x < min_x or pct < 0.3:
        return {"changed_pct": pct, "bbox": None, "summary": f"{pct:.1f}% changed (virtually identical)"}
    bx0 = round((min_x / max(1, dw - 1)) * 1000)
    by0 = round((min_y / max(1, dh - 1)) * 1000)
    bx1 = round((max_x / max(1, dw - 1)) * 1000)
    by1 = round((max_y / max(1, dh - 1)) * 1000)
    return {
        "changed_pct": pct,
        "bbox": (bx0, by0, bx1, by1),
        "summary": f"{pct:.1f}% changed around region ({bx0}..{bx1}, {by0}..{by1})",
    }


def _screen_signature(jpeg_bytes: bytes) -> str:
    """Compute a fast perceptual hash so unchanged consecutive screens are detected."""
    img = Image.open(io.BytesIO(jpeg_bytes)).convert("L").resize((64, 36), Image.Resampling.BILINEAR)
    return hashlib.blake2b(img.tobytes(), digest_size=8).hexdigest()


def add_coordinate_grid(
    jpeg_bytes: bytes,
    *,
    prev_click: tuple[float, float] | None = None,
    draw_minor: bool = True,
) -> bytes:
    """Overlay a 0..1000 coordinate grid (with 4-edge labels and optional PREV marker) for Gemini Vision."""
    base = Image.open(io.BytesIO(jpeg_bytes)).convert("RGBA")
    w, h = base.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    minor_color = (255, 64, 64, 42)
    major_color = (255, 64, 64, 105)
    pill_bg = (15, 23, 42, 185)
    label_fg = (255, 255, 255, 240)

    if draw_minor:
        for pct in range(50, 1000, 100):
            vx = round((pct / 1000.0) * (w - 1))
            hy = round((pct / 1000.0) * (h - 1))
            draw.line((vx, 0, vx, h - 1), fill=minor_color, width=1)
            draw.line((0, hy, w - 1, hy), fill=minor_color, width=1)

    for pct in range(100, 1000, 100):
        vx = round((pct / 1000.0) * (w - 1))
        hy = round((pct / 1000.0) * (h - 1))
        draw.line((vx, 0, vx, h - 1), fill=major_color, width=1)
        draw.line((0, hy, w - 1, hy), fill=major_color, width=1)

        label = str(pct)
        # Top & Bottom edges
        draw.rectangle((vx + 2, 2, vx + 28, 15), fill=pill_bg)
        draw.text((vx + 4, 3), label, fill=label_fg)
        draw.rectangle((vx + 2, max(0, h - 16), vx + 28, max(0, h - 3)), fill=pill_bg)
        draw.text((vx + 4, max(0, h - 15)), label, fill=label_fg)
        # Left & Right edges
        draw.rectangle((2, hy + 2, 28, hy + 15), fill=pill_bg)
        draw.text((4, hy + 3), label, fill=label_fg)
        draw.rectangle((max(0, w - 29), hy + 2, max(0, w - 3), hy + 15), fill=pill_bg)
        draw.text((max(0, w - 27), hy + 3), label, fill=label_fg)

    if prev_click is not None:
        px, py = norm_to_screen(prev_click[0], prev_click[1], w, h)
        cyan = (0, 229, 255, 235)
        r = max(10, round(min(w, h) * 0.018))
        draw.ellipse((px - r, py - r, px + r, py + r), outline=cyan, width=3)
        draw.line((px - r - 5, py, px + r + 5, py), fill=cyan, width=2)
        draw.line((px, py - r - 5, px, py + r + 5), fill=cyan, width=2)
        bx = min(max(2, px + r + 4), max(2, w - 38))
        by = max(2, min(h - 16, py - 8))
        draw.rectangle((bx, by, bx + 34, by + 13), fill=(0, 80, 110, 220))
        draw.text((bx + 3, by + 1), "PREV", fill=(224, 255, 255, 255))

    combined = Image.alpha_composite(base, overlay).convert("RGB")
    out = io.BytesIO()
    combined.save(out, format="JPEG", quality=85, optimize=True)
    return out.getvalue()


def map_zoom_to_global(
    local_x: float,
    local_y: float,
    bounds: tuple[float, float, float, float],
) -> tuple[float, float]:
    """Map zoomed crop local (0..1000) coordinates back to global (0..1000) coordinates."""
    x0, y0, x1, y1 = bounds
    lx = max(0.0, min(1000.0, float(local_x)))
    ly = max(0.0, min(1000.0, float(local_y)))
    gx = x0 + (lx / 1000.0) * (x1 - x0)
    gy = y0 + (ly / 1000.0) * (y1 - y0)
    return max(0.0, min(1000.0, gx)), max(0.0, min(1000.0, gy))


def crop_zoom_region(
    jpeg_bytes: bytes,
    norm_x: float,
    norm_y: float,
    *,
    half_span: float = 120.0,
    out_width: int = 640,
) -> tuple[bytes, tuple[float, float, float, float]]:
    """Crop a zoomed region around (norm_x, norm_y) and overlay a fine local 0..1000 grid."""
    base = Image.open(io.BytesIO(jpeg_bytes)).convert("RGBA")
    w, h = base.size
    span = min(1000.0, max(40.0, float(half_span) * 2.0))
    nx = max(0.0, min(1000.0, float(norm_x)))
    ny = max(0.0, min(1000.0, float(norm_y)))

    x0 = max(0.0, min(1000.0 - span, nx - span / 2.0))
    y0 = max(0.0, min(1000.0 - span, ny - span / 2.0))
    x1 = x0 + span
    y1 = y0 + span

    px0 = max(0, min(w - 2, round((x0 / 1000.0) * w)))
    py0 = max(0, min(h - 2, round((y0 / 1000.0) * h)))
    px1 = max(px0 + 2, min(w, round((x1 / 1000.0) * w)))
    py1 = max(py0 + 2, min(h, round((y1 / 1000.0) * h)))

    actual_bounds = (
        (px0 / w) * 1000.0,
        (py0 / h) * 1000.0,
        (px1 / w) * 1000.0,
        (py1 / h) * 1000.0,
    )

    cropped = base.crop((px0, py0, px1, py1))
    cw, ch = cropped.size
    if out_width > 0 and cw != out_width:
        out_h = max(1, round(ch * (out_width / cw)))
        cropped = cropped.resize((out_width, out_h), Image.Resampling.BILINEAR)

    # Mark initial guess inside the crop in faint yellow so Gemini can see its first estimate
    overlay = Image.new("RGBA", cropped.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    ax0, ay0, ax1, ay1 = actual_bounds
    guess_lx = ((nx - ax0) / max(1e-6, ax1 - ax0)) * 1000.0
    guess_ly = ((ny - ay0) / max(1e-6, ay1 - ay0)) * 1000.0
    gx_px, gy_px = norm_to_screen(guess_lx, guess_ly, cropped.size[0], cropped.size[1])
    draw.ellipse((gx_px - 6, gy_px - 6, gx_px + 6, gy_px + 6), outline=(250, 204, 21, 220), width=2)
    cropped = Image.alpha_composite(cropped, overlay).convert("RGB")

    buf = io.BytesIO()
    cropped.save(buf, format="JPEG", quality=88, optimize=True)
    gridded = add_coordinate_grid(buf.getvalue(), draw_minor=True)
    return gridded, actual_bounds


def get_desktop_context(screen_w: int, screen_h: int) -> dict[str, object]:
    """Read active window title and normalized cursor position on Windows."""
    ctx: dict[str, object] = {"active_window": "", "cursor_x": None, "cursor_y": None}
    if os.name != "nt":
        return ctx
    _ensure_dpi_aware()
    user32 = ctypes.windll.user32
    try:
        hwnd = user32.GetForegroundWindow()
        if hwnd:
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                ctx["active_window"] = buf.value.strip()
    except Exception:
        pass
    try:
        pt = wintypes.POINT()
        if user32.GetCursorPos(ctypes.byref(pt)):
            w = max(1, int(screen_w))
            h = max(1, int(screen_h))
            ctx["cursor_x"] = max(0, min(1000, round((pt.x / max(1, w - 1)) * 1000)))
            ctx["cursor_y"] = max(0, min(1000, round((pt.y / max(1, h - 1)) * 1000)))
    except Exception:
        pass
    return ctx


def annotate_click(jpeg_bytes: bytes, norm_x: int | float, norm_y: int | float) -> bytes:
    """Draw a high-visibility red target ring and crosshair on a JPEG screenshot."""
    img = Image.open(io.BytesIO(jpeg_bytes)).convert("RGB")
    w, h = img.size
    cx, cy = norm_to_screen(norm_x, norm_y, w, h)
    draw = ImageDraw.Draw(img)
    r_outer = max(10, round(min(w, h) * 0.022))
    r_inner = max(4, r_outer // 3)
    draw.ellipse((cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer), outline=(220, 38, 38), width=3)
    draw.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner), fill=(220, 38, 38))
    arm = r_outer + 6
    draw.line((cx - arm, cy, cx + arm, cy), fill=(250, 204, 21), width=2)
    draw.line((cx, cy - arm, cx, cy + arm), fill=(250, 204, 21), width=2)
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=84, optimize=True)
    return out.getvalue()


def parse_hotkey(keys: str) -> list[int]:
    """Parse key names like 'ctrl+l' or 'alt+tab' into Win32 virtual-key codes."""
    raw = str(keys or "").strip()
    if not raw:
        raise ValueError("Missing key name for 'key' action.")
    parts = [p.strip().lower() for p in re.split(r"[+\s]+", raw) if p.strip()]
    if not parts:
        raise ValueError(f"Invalid key specification: {keys!r}")
    vks: list[int] = []
    for part in parts:
        vk = _VK_MAP.get(part)
        if vk is None:
            raise ValueError(f"Unsupported key name: {part!r}")
        vks.append(vk)
    vk_set = set(vks)
    if {0x11, 0x12, 0x2E}.issubset(vk_set):
        raise ValueError("Blocked dangerous hotkey: ctrl+alt+del")
    return vks


def _send_inputs(items: list[_INPUT]) -> None:
    if not items:
        return
    arr = (_INPUT * len(items))(*items)
    sent = ctypes.windll.user32.SendInput(len(items), arr, ctypes.sizeof(_INPUT))
    if sent != len(items):
        raise OSError(f"Win32 SendInput sent {sent}/{len(items)} events.")


def _move_cursor_abs(px: int, py: int, screen_w: int, screen_h: int) -> None:
    ctypes.windll.user32.SetCursorPos(int(px), int(py))
    abs_x = int((px * 65535) / max(1, screen_w - 1))
    abs_y = int((py * 65535) / max(1, screen_h - 1))
    ev = _INPUT(
        type=_INPUT_MOUSE,
        u=_INPUT_UNION(mi=_MOUSEINPUT(dx=abs_x, dy=abs_y, mouseData=0, dwFlags=_MOUSEEVENTF_MOVE | _MOUSEEVENTF_ABSOLUTE)),
    )
    _send_inputs([ev])


def _mouse_flags(button: str) -> tuple[int, int]:
    btn = str(button or "left").strip().lower()
    if btn == "right":
        return _MOUSEEVENTF_RIGHTDOWN, _MOUSEEVENTF_RIGHTUP
    return _MOUSEEVENTF_LEFTDOWN, _MOUSEEVENTF_LEFTUP


def _type_unicode_text(text: str) -> None:
    events: list[_INPUT] = []
    for ch in text:
        if ch == "\r":
            continue
        if ch == "\n":
            vk_enter = _VK_MAP["enter"]
            events.append(_INPUT(type=_INPUT_KEYBOARD, u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk_enter, dwFlags=0))))
            events.append(
                _INPUT(type=_INPUT_KEYBOARD, u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk_enter, dwFlags=_KEYEVENTF_KEYUP)))
            )
            continue
        for code_unit in _utf16_units(ch):
            events.append(
                _INPUT(type=_INPUT_KEYBOARD, u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=code_unit, dwFlags=_KEYEVENTF_UNICODE)))
            )
            events.append(
                _INPUT(
                    type=_INPUT_KEYBOARD,
                    u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=code_unit, dwFlags=_KEYEVENTF_UNICODE | _KEYEVENTF_KEYUP)),
                )
            )
    _send_inputs(events)


def _utf16_units(ch: str) -> list[int]:
    raw = ch.encode("utf-16-le")
    return [int.from_bytes(raw[i : i + 2], "little") for i in range(0, len(raw), 2)]


def _press_hotkey(keys: str) -> None:
    vks = parse_hotkey(keys)
    events = [_INPUT(type=_INPUT_KEYBOARD, u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, dwFlags=0))) for vk in vks]
    events.extend(
        _INPUT(type=_INPUT_KEYBOARD, u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, dwFlags=_KEYEVENTF_KEYUP)))
        for vk in reversed(vks)
    )
    _send_inputs(events)


def _clear_focused_input() -> None:
    _press_hotkey("ctrl+a")
    time.sleep(0.04)
    _press_hotkey("backspace")
    time.sleep(0.04)


_BATCH_ALLOWED_ACTIONS = {
    "click",
    "click_type",
    "type",
    "key",
    "hold_key",
    "hold_mouse",
    "move",
    "drag",
    "scroll",
    "wait",
    "open_url",
}


def _execute_single_action(action: dict, screen_w: int, screen_h: int, *, max_hold: float = 5.0) -> tuple[str, float]:
    """Execute one non-batch GUI action and return (summary, seconds_slept)."""
    kind = str(action.get("action", "")).strip().lower()

    if kind == "open_url":
        url = str(action.get("url", "")).strip()
        if not url.startswith(("http://", "https://")):
            raise ValueError(f"Blocked invalid URL scheme (must be http/https): {url!r}")
        if not webbrowser.open(url):
            raise RuntimeError(f"Failed to open browser URL: {url}")
        return f"open_url {url}", 0.0

    if os.name != "nt":
        raise RuntimeError("AI Window Use can only execute actions on Windows.")
    _ensure_dpi_aware()

    if kind == "click":
        px, py = norm_to_screen(action.get("x", 500), action.get("y", 500), screen_w, screen_h)
        button = str(action.get("button", "left")).strip().lower()
        double = bool(action.get("double", False))
        down_f, up_f = _mouse_flags(button)
        _move_cursor_abs(px, py, screen_w, screen_h)
        clicks = 2 if double else 1
        events = []
        for _ in range(clicks):
            events.append(_INPUT(type=_INPUT_MOUSE, u=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=down_f))))
            events.append(_INPUT(type=_INPUT_MOUSE, u=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=up_f))))
        _send_inputs(events)
        return f"{'double-' if double else ''}{button} click at ({px}, {py})", 0.0

    if kind == "click_type":
        px, py = norm_to_screen(action.get("x", 500), action.get("y", 500), screen_w, screen_h)
        text = str(action.get("text", ""))
        if not text:
            raise ValueError("Missing non-empty 'text' for 'click_type' action.")
        button = str(action.get("button", "left")).strip().lower()
        double = bool(action.get("double", False))
        down_f, up_f = _mouse_flags(button)
        _move_cursor_abs(px, py, screen_w, screen_h)
        events = []
        for _ in range(2 if double else 1):
            events.append(_INPUT(type=_INPUT_MOUSE, u=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=down_f))))
            events.append(_INPUT(type=_INPUT_MOUSE, u=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=up_f))))
        _send_inputs(events)
        time.sleep(0.15)
        if action.get("clear"):
            _clear_focused_input()
        _type_unicode_text(text)
        if action.get("enter"):
            _press_hotkey("enter")
        preview = text if len(text) <= 32 else text[:29] + "..."
        suffix = "+Enter" if action.get("enter") else ""
        return f"click ({px}, {py}) & type {preview!r}{suffix}", 0.15

    if kind == "hold_key":
        keys = str(action.get("keys", ""))
        vks = parse_hotkey(keys)
        secs = max(0.05, min(max_hold, float(action.get("duration", 1.0))))
        down_events = [_INPUT(type=_INPUT_KEYBOARD, u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, dwFlags=0))) for vk in vks]
        up_events = [
            _INPUT(type=_INPUT_KEYBOARD, u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, dwFlags=_KEYEVENTF_KEYUP)))
            for vk in reversed(vks)
        ]
        _send_inputs(down_events)
        try:
            time.sleep(secs)
        finally:
            _send_inputs(up_events)
        return f"hold {keys!r} {secs:.2f}s", secs

    if kind == "hold_mouse":
        button = str(action.get("button", "left")).strip().lower()
        down_f, up_f = _mouse_flags(button)
        secs = max(0.05, min(max_hold, float(action.get("duration", 1.0))))
        if "x" in action and "y" in action:
            px, py = norm_to_screen(action["x"], action["y"], screen_w, screen_h)
            _move_cursor_abs(px, py, screen_w, screen_h)
            pos_label = f" at ({px}, {py})"
        else:
            pos_label = ""
        _send_inputs([_INPUT(type=_INPUT_MOUSE, u=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=down_f)))])
        try:
            time.sleep(secs)
        finally:
            _send_inputs([_INPUT(type=_INPUT_MOUSE, u=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=up_f)))])
        return f"hold {button} mouse{pos_label} {secs:.2f}s", secs

    if kind == "move":
        px, py = norm_to_screen(action.get("x", 500), action.get("y", 500), screen_w, screen_h)
        _move_cursor_abs(px, py, screen_w, screen_h)
        return f"move cursor to ({px}, {py})", 0.0

    if kind == "drag":
        sx, sy = norm_to_screen(action.get("x", 500), action.get("y", 500), screen_w, screen_h)
        tx, ty = norm_to_screen(action.get("to_x", 500), action.get("to_y", 500), screen_w, screen_h)
        _move_cursor_abs(sx, sy, screen_w, screen_h)
        _send_inputs([_INPUT(type=_INPUT_MOUSE, u=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=_MOUSEEVENTF_LEFTDOWN)))])
        steps = 8
        for i in range(1, steps + 1):
            ix = round(sx + (tx - sx) * (i / steps))
            iy = round(sy + (ty - sy) * (i / steps))
            _move_cursor_abs(ix, iy, screen_w, screen_h)
            time.sleep(0.02)
        _send_inputs([_INPUT(type=_INPUT_MOUSE, u=_INPUT_UNION(mi=_MOUSEINPUT(dwFlags=_MOUSEEVENTF_LEFTUP)))])
        return f"drag ({sx}, {sy}) -> ({tx}, {ty})", 0.16

    if kind == "type":
        text = str(action.get("text", ""))
        if not text:
            raise ValueError("Missing non-empty 'text' for 'type' action.")
        if action.get("clear"):
            _clear_focused_input()
        _type_unicode_text(text)
        if action.get("enter"):
            _press_hotkey("enter")
        preview = text if len(text) <= 40 else text[:37] + "..."
        suffix = "+Enter" if action.get("enter") else ""
        return f"type {preview!r}{suffix}", 0.0

    if kind == "key":
        keys = str(action.get("keys", ""))
        _press_hotkey(keys)
        return f"press {keys!r}", 0.0

    if kind == "scroll":
        px, py = norm_to_screen(action.get("x", 500), action.get("y", 500), screen_w, screen_h)
        delta = int(action.get("delta", -3))
        wheel_units = max(-10, min(10, delta)) * 120
        _move_cursor_abs(px, py, screen_w, screen_h)
        _send_inputs(
            [_INPUT(type=_INPUT_MOUSE, u=_INPUT_UNION(mi=_MOUSEINPUT(mouseData=wheel_units & 0xFFFFFFFF, dwFlags=_MOUSEEVENTF_WHEEL)))]
        )
        return f"scroll delta={delta} at ({px}, {py})", 0.0

    if kind == "wait":
        secs = max(0.05, min(max_hold, float(action.get("seconds", 1.0))))
        time.sleep(secs)
        return f"wait {secs:.1f}s", secs

    raise ValueError(f"Unsupported window action: {kind!r}")


def execute_action(action: dict, screen_w: int, screen_h: int) -> str:
    """Execute a single parsed GUI action or a validated batch on Windows."""
    kind = str(action.get("action", "")).strip().lower()
    if kind != "batch":
        desc, _ = _execute_single_action(action, screen_w, screen_h, max_hold=5.0)
        return desc

    raw_steps = action.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise ValueError("Batch action requires a non-empty 'steps' list.")
    steps = raw_steps[:5]
    delay = max(0.02, min(1.5, float(action.get("delay", 0.08))))

    # Pre-validate every sub-action cleanly before executing anything
    for sub in steps:
        if not isinstance(sub, dict):
            raise ValueError("Each batch step must be a JSON object.")
        sub_kind = str(sub.get("action", "")).strip().lower()
        if sub_kind not in _BATCH_ALLOWED_ACTIONS:
            raise ValueError(f"Disallowed action inside batch: {sub_kind!r}")
        if sub_kind in ("key", "hold_key"):
            parse_hotkey(str(sub.get("keys", "")))
        elif sub_kind == "open_url":
            url = str(sub.get("url", "")).strip()
            if not url.startswith(("http://", "https://")):
                raise ValueError(f"Blocked invalid URL scheme in batch: {url!r}")

    remaining_budget = 8.0
    summaries: list[str] = []
    for idx, sub in enumerate(steps):
        if idx > 0 and delay > 0 and remaining_budget > 0.02:
            d = min(delay, remaining_budget)
            time.sleep(d)
            remaining_budget = max(0.0, remaining_budget - d)
        sub_desc, slept = _execute_single_action(
            sub,
            screen_w,
            screen_h,
            max_hold=max(0.05, min(5.0, remaining_budget)),
        )
        remaining_budget = max(0.0, remaining_budget - slept)
        summaries.append(sub_desc)
    return f"batch ({len(summaries)}): " + " -> ".join(summaries)


def parse_action_json(raw_text: str) -> dict:
    """Extract and validate a JSON action dict from Gemini's response."""
    text = str(raw_text or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
    data = json.loads(text)
    if not isinstance(data, dict) or not str(data.get("action", "")).strip():
        raise ValueError("Model JSON must be an object containing a non-empty 'action' field.")
    data["action"] = str(data["action"]).strip().lower()
    return data


def parse_point_json(raw_text: str) -> tuple[float, float]:
    """Extract numeric (x, y) coordinates (0..1000) from a zoom-refinement JSON reply."""
    text = str(raw_text or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL | re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
    data = json.loads(text)
    if not isinstance(data, dict) or "x" not in data or "y" not in data:
        raise ValueError("Refinement JSON must contain 'x' and 'y'.")
    x = max(0.0, min(1000.0, float(data["x"])))
    y = max(0.0, min(1000.0, float(data["y"])))
    return x, y


def build_zoom_refine_prompt(task: str, thought: str, target_desc: str = "") -> str:
    """Build the zoomed-in Stage 2 coordinate refinement prompt."""
    intent = f"Target action: {target_desc}\n" if target_desc else ""
    if thought:
        intent += f"Reason: {thought}\n"
    return (
        "You are refining a desktop mouse click coordinate using this ZOOMED-IN crop of the target area.\n"
        f"Overall goal: {task}\n"
        f"{intent}"
        "The image shows ONLY the zoomed crop with a local 0..1000 red coordinate grid (labels on all 4 edges).\n"
        "A small yellow circle marks your rough initial guess.\n"
        "Look closely at the exact button, icon, link, checkbox, or text input center inside this zoomed image, "
        "and return ONLY valid JSON with its precise local coordinates:\n"
        '{"x": 500, "y": 500}'
    )


def build_step_prompt(
    task: str,
    step: int,
    max_steps: int,
    history: list[str],
    screen_w: int,
    screen_h: int,
    *,
    desktop_ctx: dict[str, object] | None = None,
    prev_click: tuple[float, float] | None = None,
    diff_summary: str = "",
    has_prev_image: bool = False,
    notice: str = "",
) -> str:
    """Build the vision-action prompt for Gemini."""
    start_idx = max(1, len(history) - 14)
    hist_text = "\n".join(f"  {idx}. {item}" for idx, item in enumerate(history[-15:], start=start_idx))
    if not hist_text:
        hist_text = "  (none yet — this is step 1)"

    ctx_lines = [f"Screen resolution: {screen_w}x{screen_h}"]
    if desktop_ctx:
        win_title = str(desktop_ctx.get("active_window") or "").strip()
        cx = desktop_ctx.get("cursor_x")
        cy = desktop_ctx.get("cursor_y")
        if win_title:
            ctx_lines.append(f"Active foreground window: {win_title}")
        if cx is not None and cy is not None:
            ctx_lines.append(f"Current cursor (0..1000): ({cx}, {cy})")
    if prev_click is not None:
        ctx_lines.append(f"Cyan 'PREV' marker on screenshot = previous click at ({prev_click[0]:.0f}, {prev_click[1]:.0f})")
    if diff_summary:
        ctx_lines.append(f"Visual diff vs previous step: {diff_summary}")
    ctx_block = " | ".join(ctx_lines)
    notice_block = f"\n[NOTICE]: {notice}\n" if notice else ""
    prev_img_note = (
        "Two screenshots are attached: first is BEFORE your last action; second is the CURRENT live screen.\n"
        if has_prev_image
        else ""
    )

    return (
        "You are an expert Windows desktop automation operator helping the server administrator.\n"
        f"Goal: {task}\n"
        f"Step: {step}/{max_steps} | {ctx_block}\n"
        f"Recent steps:\n{hist_text}\n"
        f"{notice_block}\n"
        f"{prev_img_note}"
        "Re-evaluate the CURRENT desktop screenshot fresh before every move (check what changed or moved since the last step).\n"
        "The current screenshot has a 0..1000 red coordinate grid (major lines every 100 labeled on all 4 edges, faint minor lines every 50).\n"
        "Use NORMALIZED coordinates from 0 to 1000 for x (left=0, right=1000) and y (top=0, bottom=1000).\n"
        "Reply with ONLY a single valid JSON object (no markdown outside JSON) using ONE of these shapes:\n"
        '1. {"thought": "short reason", "action": "click", "x": 500, "y": 500, "button": "left", "double": false}\n'
        '2. {"thought": "short reason", "action": "click_type", "x": 500, "y": 500, "text": "hello", "clear": false, "enter": true}\n'
        '3. {"thought": "short reason", "action": "type", "text": "text to type", "clear": false, "enter": false}\n'
        '4. {"thought": "short reason", "action": "key", "keys": "ctrl+l"}\n'
        '5. {"thought": "short reason", "action": "hold_key", "keys": "up", "duration": 1.2}\n'
        '6. {"thought": "short reason", "action": "hold_mouse", "x": 500, "y": 500, "button": "left", "duration": 1.0}\n'
        '7. {"thought": "short reason", "action": "batch", "steps": [{"action": "key", "keys": "tab"}, {"action": "hold_key", "keys": "up", "duration": 0.8}], "delay": 0.08}\n'
        '8. {"thought": "short reason", "action": "open_url", "url": "https://..."}\n'
        '9. {"thought": "short reason", "action": "scroll", "x": 500, "y": 500, "delta": -3}\n'
        '10. {"thought": "short reason", "action": "move", "x": 500, "y": 500}\n'
        '11. {"thought": "short reason", "action": "drag", "x": 200, "y": 200, "to_x": 600, "to_y": 200}\n'
        '12. {"thought": "short reason", "action": "wait", "seconds": 1.5}\n'
        '13. {"thought": "short reason", "action": "done", "summary": "what was accomplished"}\n'
        '14. {"thought": "short reason", "action": "fail", "reason": "why it cannot be completed"}\n\n'
        "Efficiency & situational awareness tips:\n"
        "- Always judge what the CURRENT screenshot actually shows right now; repeating the same action (e.g. hold_key or clicking again) is good when the scene is actively changing, whereas if the screen is static (<0.3% diff), change strategy.\n"
        "- Use 'hold_key' or 'hold_mouse' for continuous steering, scrolling, or press-and-hold controls (0.05..5.0s).\n"
        "- Use 'batch' (up to 5 quick sequential sub-actions) for deterministic sequences like steering + boost or form fields, then re-observe.\n"
        "- Prefer 'click_type' over separate click and type steps, and 'open_url' for websites.\n"
        "- If a cyan 'PREV' marker is visible and the previous click missed, adjust coordinates relative to that marker.\n"
        "- Only return 'done' when the goal is visibly complete on screen.\n"
        "- Never attempt destructive OS actions (formatting drives, deleting system files, or shutting down)."
    )


def _action_signature(action: dict) -> str:
    kind = str(action.get("action", "")).strip().lower()
    if kind in ("click", "click_type", "hold_mouse", "move", "scroll"):
        x = round(float(action.get("x", -1)) / 5.0) * 5
        y = round(float(action.get("y", -1)) / 5.0) * 5
        return f"{kind}:{x},{y}:{action.get('text', '')}"
    return f"{kind}:{action.get('keys', '')}:{action.get('text', '')}:{action.get('url', '')}"


async def _maybe_await(res) -> None:
    if inspect.isawaitable(res):
        await res


def _preview_coords(action: dict) -> tuple[float, float] | None:
    kind = str(action.get("action", "")).strip().lower()
    if kind in ("click", "click_type", "hold_mouse", "move", "drag", "scroll") and "x" in action and "y" in action:
        return float(action["x"]), float(action["y"])
    if kind == "batch":
        for sub in action.get("steps") or []:
            if isinstance(sub, dict) and "x" in sub and "y" in sub:
                return float(sub["x"]), float(sub["y"])
    return None


async def run_window_ai_task(
    task: str,
    *,
    request_ai_fn: Callable[..., Awaitable[str]],
    api_keys: list[str],
    session,
    cooldowns: dict[str, float] | None,
    max_steps: int = 15,
    model: str | None = None,
    on_step: Callable[[int, int, dict, str, bytes], Awaitable[None] | None] | None = None,
    capture_fn: Callable[[], tuple[bytes, int, int]] | None = None,
    execute_fn: Callable[[dict, int, int], str] | None = None,
    settle_seconds: float = 0.5,
    refine_clicks: str | bool = "smart",
) -> tuple[bool, str, bytes | None]:
    """Run the iterative Gemini Vision -> Windows GUI action loop."""
    cap = capture_fn or capture_screen_jpeg
    exec_fn = execute_fn or execute_action
    history: list[str] = []
    last_shot: bytes | None = None
    prev_jpeg: bytes | None = None
    prev_action_sig: str | None = None
    prev_click: tuple[float, float] | None = None
    is_gemma = bool(model and model.strip().lower().startswith("gemma-"))

    try:
        req_params = set(inspect.signature(request_ai_fn).parameters.keys())
        accepts_varkw = any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in inspect.signature(request_ai_fn).parameters.values()
        )
    except Exception:
        req_params = set()
        accepts_varkw = True

    for step in range(1, max(1, int(max_steps)) + 1):
        jpeg_bytes, screen_w, screen_h = await asyncio.to_thread(cap)
        last_shot = jpeg_bytes
        desktop_ctx = await asyncio.to_thread(get_desktop_context, screen_w, screen_h)
        try:
            grid_jpeg = await asyncio.to_thread(add_coordinate_grid, jpeg_bytes, prev_click=prev_click)
        except Exception:
            grid_jpeg = jpeg_bytes

        diff_summary = ""
        screen_unchanged = False
        if prev_jpeg is not None:
            diff_info = await asyncio.to_thread(compute_screen_diff, prev_jpeg, jpeg_bytes)
            diff_summary = str(diff_info.get("summary") or "")
            screen_unchanged = float(diff_info.get("changed_pct") or 0.0) < 0.3

        model_jpeg = grid_jpeg
        extra_images_arg: list[tuple[bytes, str, str]] | None = None
        if is_gemma:
            try:
                model_jpeg = await asyncio.to_thread(_make_thumbnail_jpeg, grid_jpeg, max_width=896, quality=72)
            except Exception:
                model_jpeg = grid_jpeg
        elif prev_jpeg is not None and (accepts_varkw or "extra_images" in req_params):
            try:
                prev_thumb = await asyncio.to_thread(_make_thumbnail_jpeg, prev_jpeg, max_width=480, quality=65)
                extra_images_arg = [(prev_thumb, "image/jpeg", "Previous screenshot (BEFORE your last action):")]
            except Exception:
                extra_images_arg = None

        notices: list[str] = []
        if screen_unchanged:
            notices.append(
                "The screen changed <0.3% since the previous step. "
                "Your last action may have missed focus or needed a double-click, hotkey, hold, wait, or different coordinates."
            )
        notice_str = " ".join(notices)

        prompt = build_step_prompt(
            task,
            step,
            max_steps,
            history,
            screen_w,
            screen_h,
            desktop_ctx=desktop_ctx,
            prev_click=prev_click,
            diff_summary=diff_summary,
            has_prev_image=bool(extra_images_arg),
            notice=notice_str,
        )

        ai_kwargs: dict = {}
        if model and (accepts_varkw or "model" in req_params):
            ai_kwargs["model"] = model
        if accepts_varkw or "response_mime_type" in req_params:
            ai_kwargs["response_mime_type"] = "application/json"
        if accepts_varkw or "fast_thinking" in req_params:
            ai_kwargs["fast_thinking"] = True
        if accepts_varkw or "max_output_tokens" in req_params:
            ai_kwargs["max_output_tokens"] = 200 if is_gemma else 300
        if extra_images_arg and (accepts_varkw or "extra_images" in req_params):
            ai_kwargs["extra_images"] = extra_images_arg

        action: dict | None = None
        last_parse_err: Exception | None = None
        for attempt in range(2):
            cur_prompt = (
                prompt
                if attempt == 0
                else prompt + "\n\nIMPORTANT: Your previous output was not valid JSON. Output ONLY raw JSON."
            )
            raw_reply = await request_ai_fn(
                api_keys,
                cur_prompt,
                session=session,
                cooldowns=cooldowns,
                image_bytes=model_jpeg,
                image_mime_type="image/jpeg",
                **ai_kwargs,
            )
            try:
                action = parse_action_json(raw_reply)
                break
            except Exception as exc:
                last_parse_err = exc
        if action is None:
            return False, f"Step {step}: failed to parse Gemini JSON action ({last_parse_err}).", last_shot

        kind = action["action"]
        if kind == "done":
            summary = str(action.get("summary") or action.get("thought") or "Task completed.")
            return True, summary, last_shot
        if kind == "fail":
            reason = str(action.get("reason") or action.get("thought") or "Task could not be completed.")
            return False, reason, last_shot

        # Stage 2 Zoom-and-Refine for click / click_type coordinates
        should_refine = (
            refine_clicks in (True, "always")
            or (refine_clicks == "smart" and (screen_unchanged or action.get("refine") is True))
        )
        if (
            should_refine
            and refine_clicks not in (False, "never")
            and kind in ("click", "click_type")
            and "x" in action
            and "y" in action
            and action.get("refine", True) is not False
        ):
            try:
                orig_x = float(action["x"])
                orig_y = float(action["y"])
                zoom_jpeg, zoom_bounds = await asyncio.to_thread(crop_zoom_region, jpeg_bytes, orig_x, orig_y)
                refine_prompt = build_zoom_refine_prompt(
                    task,
                    str(action.get("thought", "")).strip(),
                    target_desc=f"{kind} at ({orig_x:.0f}, {orig_y:.0f})",
                )
                refine_kwargs = {k: v for k, v in ai_kwargs.items() if k != "extra_images"}
                refine_reply = await request_ai_fn(
                    api_keys,
                    refine_prompt,
                    session=session,
                    cooldowns=cooldowns,
                    image_bytes=zoom_jpeg,
                    image_mime_type="image/jpeg",
                    **refine_kwargs,
                )
                lx, ly = parse_point_json(refine_reply)
                gx, gy = map_zoom_to_global(lx, ly, zoom_bounds)
                action["x"] = round(gx, 1)
                action["y"] = round(gy, 1)
            except asyncio.CancelledError:
                raise
            except Exception:
                pass

        cur_action_sig = _action_signature(action)
        repeated_note = (
            " [repeated on static screen]"
            if (screen_unchanged and cur_action_sig == prev_action_sig)
            else ""
        )
        prev_action_sig = cur_action_sig
        prev_jpeg = jpeg_bytes

        if kind in ("click", "click_type", "hold_mouse") and "x" in action and "y" in action:
            prev_click = (float(action["x"]), float(action["y"]))
        else:
            prev_click = None

        preview = jpeg_bytes
        pcoords = _preview_coords(action)
        if pcoords is not None:
            try:
                preview = await asyncio.to_thread(annotate_click, jpeg_bytes, pcoords[0], pcoords[1])
            except Exception:
                preview = jpeg_bytes

        desc = await asyncio.to_thread(exec_fn, action, screen_w, screen_h)
        thought = str(action.get("thought", "")).strip()
        history.append(f"{desc}{repeated_note}" + (f" ({thought})" if thought else ""))

        coros = []
        if on_step is not None:
            coros.append(_maybe_await(on_step(step, max_steps, action, desc, preview)))
        if settle_seconds > 0:
            coros.append(asyncio.sleep(settle_seconds))
        if coros:
            await asyncio.gather(*coros)

    try:
        last_shot, _, _ = await asyncio.to_thread(cap)
    except Exception:
        pass
    return False, f"Reached maximum step limit ({max_steps}) without completing.", last_shot
