"""Dynamic configuration loader for FudanBot (reads fudanbot_config.json)."""
from __future__ import annotations

import sys
from pathlib import Path

_BOT_DIR = Path(__file__).resolve().parent
_ROOT_DIR = _BOT_DIR.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from config_schema import CONFIG_FILENAME, LEGACY_CONFIG_FILENAMES, load_config_file, normalize_config  # noqa: E402


def _load_active_config() -> dict:
    names = (CONFIG_FILENAME, *LEGACY_CONFIG_FILENAMES)
    for base in (_BOT_DIR, _ROOT_DIR):
        for name in names:
            candidate = base / name
            if candidate.is_file():
                try:
                    return load_config_file(candidate)
                except Exception:
                    pass
    return normalize_config({})


_CFG = _load_active_config()

DISCORD_TOKEN: str = _CFG["DISCORD_TOKEN"]
OWNER_USER_ID: int = _CFG["OWNER_USER_ID"]
BOT_PREFIX: str = _CFG["BOT_PREFIX"]

ENABLE_BROADCAST: bool = _CFG["ENABLE_BROADCAST"]
ENABLE_HOMEWORK: bool = _CFG["ENABLE_HOMEWORK"]
ENABLE_AI: bool = _CFG["ENABLE_AI"]
ENABLE_AI_WINDOW_USE: bool = _CFG["ENABLE_AI_WINDOW_USE"]
ENABLE_DISCORD_LOGGING: bool = _CFG["ENABLE_DISCORD_LOGGING"]
ENABLE_WATCHDOG_ALERTS: bool = _CFG["ENABLE_WATCHDOG_ALERTS"]
PORTABLE_MODE: bool = _CFG["PORTABLE_MODE"]

WEB_USERNAME: str = _CFG["WEB_USERNAME"]
WEB_PASSWORD: str = _CFG["WEB_PASSWORD"]
BROADCAST_PAGE: str = _CFG["BROADCAST_PAGE"]
CHECK_INTERVAL: int = _CFG["CHECK_INTERVAL"]
HEADLESS: bool = _CFG["HEADLESS"]

SEPARATE_SERVERS: bool = _CFG["SEPARATE_SERVERS"]
PUBLIC_GUILD_ID: int = _CFG["PUBLIC_GUILD_ID"]
PRIVATE_GUILD_ID: int = _CFG["PRIVATE_GUILD_ID"]

TARGET_CHANNEL_NAME: str = _CFG["TARGET_CHANNEL_NAME"]
TARGET_CHANNEL_ID: int = _CFG["TARGET_CHANNEL_ID"]
HOMEWORK_CHANNEL_NAME: str = _CFG["HOMEWORK_CHANNEL_NAME"]
HOMEWORK_CHANNEL_ID: int = _CFG["HOMEWORK_CHANNEL_ID"]
LOG_CHANNEL_NAME: str = _CFG["LOG_CHANNEL_NAME"]
LOG_CHANNEL_ID: int = _CFG["LOG_CHANNEL_ID"]

USER_REFERENCES_CHANNEL_ID: int = _CFG["USER_REFERENCES_CHANNEL_ID"]
HOMEWORK_SETTINGS_CHANNEL_ID: int = _CFG["HOMEWORK_SETTINGS_CHANNEL_ID"]
AI_API_KEY_CHANNEL_ID: int = _CFG["AI_API_KEY_CHANNEL_ID"]
AI_ACCESS_ROLE_ID: int = _CFG["AI_ACCESS_ROLE_ID"]
AI_MODEL: str = _CFG["AI_MODEL"]
