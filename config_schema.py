"""Shared configuration schema, loader, and exporter (.json and .py) for FudanBot."""
from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any


CONFIG_FILENAME = "fudanbot_config.json"
LEGACY_CONFIG_FILENAMES = ("bot379_config.json",)

DEFAULT_CONFIG: dict[str, Any] = {
    "DISCORD_TOKEN": "",
    "OWNER_USER_ID": 0,
    "BOT_PREFIX": "/",
    "ENABLE_BROADCAST": True,
    "ENABLE_HOMEWORK": False,
    "ENABLE_AI": False,
    "ENABLE_AI_WINDOW_USE": False,
    "ENABLE_DISCORD_LOGGING": True,
    "ENABLE_WATCHDOG_ALERTS": False,
    "PORTABLE_MODE": False,
    "WEB_USERNAME": "s379",
    "WEB_PASSWORD": "0000",
    "BROADCAST_PAGE": "http://netflow.fdhs.tyc.edu.tw/e-fdhs/page/pg_list.php",
    "CHECK_INTERVAL": 300,
    "HEADLESS": True,
    "TARGET_CHANNEL_NAME": "廣播",
    "TARGET_CHANNEL_ID": 0,
    "HOMEWORK_CHANNEL_NAME": "功課",
    "HOMEWORK_CHANNEL_ID": 0,
    "LOG_CHANNEL_NAME": "bot-log",
    "LOG_CHANNEL_ID": 0,
    "USER_REFERENCES_CHANNEL_ID": 0,
    "HOMEWORK_SETTINGS_CHANNEL_ID": 0,
    "AI_API_KEY_CHANNEL_ID": 0,
    "AI_ACCESS_ROLE_ID": 0,
    "AI_MODEL": "gemini-3.5-flash-lite",
    "PUBLIC_GUILD_ID": 0,
    "PRIVATE_GUILD_ID": 0,
    "SEPARATE_SERVERS": False,
}

_INT_KEYS = {
    "OWNER_USER_ID",
    "CHECK_INTERVAL",
    "TARGET_CHANNEL_ID",
    "HOMEWORK_CHANNEL_ID",
    "LOG_CHANNEL_ID",
    "USER_REFERENCES_CHANNEL_ID",
    "HOMEWORK_SETTINGS_CHANNEL_ID",
    "AI_API_KEY_CHANNEL_ID",
    "AI_ACCESS_ROLE_ID",
    "PUBLIC_GUILD_ID",
    "PRIVATE_GUILD_ID",
}

_BOOL_KEYS = {
    "ENABLE_BROADCAST",
    "ENABLE_HOMEWORK",
    "ENABLE_AI",
    "ENABLE_AI_WINDOW_USE",
    "ENABLE_DISCORD_LOGGING",
    "ENABLE_WATCHDOG_ALERTS",
    "PORTABLE_MODE",
    "HEADLESS",
    "SEPARATE_SERVERS",
}


def _coerce_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return default
        try:
            return int(text)
        except ValueError:
            return default
    return default


def _coerce_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"1", "true", "yes", "y", "on"}:
            return True
        if text in {"0", "false", "no", "n", "off", ""}:
            return False
    return default


def normalize_config(data: dict[str, Any] | None) -> dict[str, Any]:
    """Return a clean config dict containing all expected keys with valid types."""
    merged = dict(DEFAULT_CONFIG)
    if isinstance(data, dict):
        for key, default_val in DEFAULT_CONFIG.items():
            if key not in data:
                continue
            val = data[key]
            if key in _INT_KEYS:
                merged[key] = _coerce_int(val, int(default_val))
            elif key in _BOOL_KEYS:
                merged[key] = _coerce_bool(val, bool(default_val))
            else:
                merged[key] = str(val).strip() if val is not None else str(default_val)

    if merged["CHECK_INTERVAL"] < 15:
        merged["CHECK_INTERVAL"] = 15
    if not merged["BOT_PREFIX"]:
        merged["BOT_PREFIX"] = "/"
    if not merged["TARGET_CHANNEL_NAME"]:
        merged["TARGET_CHANNEL_NAME"] = "廣播"
    if not merged["HOMEWORK_CHANNEL_NAME"]:
        merged["HOMEWORK_CHANNEL_NAME"] = "功課"
    if not merged["LOG_CHANNEL_NAME"]:
        merged["LOG_CHANNEL_NAME"] = "bot-log"
    if not merged["AI_MODEL"]:
        merged["AI_MODEL"] = "gemini-3.5-flash-lite"
    return merged


def _parse_python_config(text: str) -> dict[str, Any]:
    """Safely extract top-level literal assignments from a config.py file."""
    tree = ast.parse(text, mode="exec")
    extracted: dict[str, Any] = {}
    for node in tree.body:
        target_name: str | None = None
        value_node: ast.AST | None = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            target_name = node.targets[0].id
            value_node = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            target_name = node.target.id
            value_node = node.value
        if target_name and value_node is not None and target_name in DEFAULT_CONFIG:
            try:
                extracted[target_name] = ast.literal_eval(value_node)
            except (ValueError, SyntaxError):
                continue
    return extracted


def load_config_file(path: Path | str) -> dict[str, Any]:
    """Load configuration from either a .json file or a .py config file."""
    file_path = Path(path)
    raw_text = file_path.read_text(encoding="utf-8-sig")
    if file_path.suffix.lower() == ".py":
        parsed = _parse_python_config(raw_text)
    else:
        parsed = json.loads(raw_text)
        if not isinstance(parsed, dict):
            raise ValueError("JSON config file must contain a top-level object.")
    return normalize_config(parsed)


def save_config_json(path: Path | str, config: dict[str, Any]) -> None:
    """Atomically write a normalized configuration dictionary to JSON."""
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    normalized = normalize_config(config)
    tmp_path = file_path.with_suffix(file_path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(normalized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(file_path)


def render_config_py(config: dict[str, Any]) -> str:
    """Render a standalone Python config.py backup/drop-in file."""
    c = normalize_config(config)
    lines = [
        "# FudanBot Configuration File (exported backup / standalone config)",
        f"DISCORD_TOKEN = {c['DISCORD_TOKEN']!r}",
        f"OWNER_USER_ID = {c['OWNER_USER_ID']!r}",
        f"BOT_PREFIX = {c['BOT_PREFIX']!r}",
        "",
        "# Feature toggles",
        f"ENABLE_BROADCAST = {c['ENABLE_BROADCAST']!r}",
        f"ENABLE_HOMEWORK = {c['ENABLE_HOMEWORK']!r}",
        f"ENABLE_AI = {c['ENABLE_AI']!r}",
        f"ENABLE_AI_WINDOW_USE = {c['ENABLE_AI_WINDOW_USE']!r}",
        f"ENABLE_DISCORD_LOGGING = {c['ENABLE_DISCORD_LOGGING']!r}",
        f"ENABLE_WATCHDOG_ALERTS = {c['ENABLE_WATCHDOG_ALERTS']!r}",
        f"PORTABLE_MODE = {c['PORTABLE_MODE']!r}",
        "",
        "# School broadcast portal settings",
        f"WEB_USERNAME = {c['WEB_USERNAME']!r}",
        f"WEB_PASSWORD = {c['WEB_PASSWORD']!r}",
        f"BROADCAST_PAGE = {c['BROADCAST_PAGE']!r}",
        f"CHECK_INTERVAL = {c['CHECK_INTERVAL']!r}",
        f"HEADLESS = {c['HEADLESS']!r}",
        "",
        "# Discord server & channel settings",
        f"SEPARATE_SERVERS = {c['SEPARATE_SERVERS']!r}",
        f"PUBLIC_GUILD_ID = {c['PUBLIC_GUILD_ID']!r}",
        f"PRIVATE_GUILD_ID = {c['PRIVATE_GUILD_ID']!r}",
        f"TARGET_CHANNEL_NAME = {c['TARGET_CHANNEL_NAME']!r}",
        f"TARGET_CHANNEL_ID = {c['TARGET_CHANNEL_ID']!r}",
        f"HOMEWORK_CHANNEL_NAME = {c['HOMEWORK_CHANNEL_NAME']!r}",
        f"HOMEWORK_CHANNEL_ID = {c['HOMEWORK_CHANNEL_ID']!r}",
        f"LOG_CHANNEL_NAME = {c['LOG_CHANNEL_NAME']!r}",
        f"LOG_CHANNEL_ID = {c['LOG_CHANNEL_ID']!r}",
        f"USER_REFERENCES_CHANNEL_ID = {c['USER_REFERENCES_CHANNEL_ID']!r}",
        f"HOMEWORK_SETTINGS_CHANNEL_ID = {c['HOMEWORK_SETTINGS_CHANNEL_ID']!r}",
        "",
        "# AI settings",
        f"AI_API_KEY_CHANNEL_ID = {c['AI_API_KEY_CHANNEL_ID']!r}",
        f"AI_ACCESS_ROLE_ID = {c['AI_ACCESS_ROLE_ID']!r}",
        f"AI_MODEL = {c['AI_MODEL']!r}",
        "",
    ]
    return "\n".join(lines)


def save_config_py(path: Path | str, config: dict[str, Any]) -> None:
    """Atomically write a standalone Python config.py file."""
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = file_path.with_suffix(file_path.suffix + ".tmp")
    tmp_path.write_text(render_config_py(config), encoding="utf-8")
    tmp_path.replace(file_path)


def export_config_file(path: Path | str, config: dict[str, Any]) -> None:
    """Export configuration as .py or .json based on the target filename suffix."""
    file_path = Path(path)
    if file_path.suffix.lower() == ".py":
        save_config_py(file_path, config)
    else:
        save_config_json(file_path, config)
