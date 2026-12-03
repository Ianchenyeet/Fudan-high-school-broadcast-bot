"""Zero-dependency Discord REST API v10 helper for FudanBot setup."""
from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable


def _build_ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    try:
        import certifi

        ctx.load_verify_locations(cafile=certifi.where())
    except Exception:
        pass
    return ctx


DISCORD_API_BASE = "https://discord.com/api/v10"

# Permissions: Manage Channels (1<<4), View Channel (1<<10), Send Messages (1<<11),
# Embed Links (1<<14), Attach Files (1<<15), Read Message History (1<<16),
# Mention Everyone (1<<17), Use Application Commands (1<<31)
BOT_INVITE_PERMISSIONS = (
    (1 << 4)
    | (1 << 10)
    | (1 << 11)
    | (1 << 14)
    | (1 << 15)
    | (1 << 16)
    | (1 << 17)
    | (1 << 31)
)

PRIVATE_CHANNEL_ALLOW = str(
    (1 << 10)  # VIEW_CHANNEL
    | (1 << 11)  # SEND_MESSAGES
    | (1 << 13)  # MANAGE_MESSAGES
    | (1 << 14)  # EMBED_LINKS
    | (1 << 15)  # ATTACH_FILES
    | (1 << 16)  # READ_MESSAGE_HISTORY
)
VIEW_CHANNEL_BIT = str(1 << 10)


class DiscordAPIError(RuntimeError):
    """Raised when a Discord REST API request fails."""

    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _api_request(
    method: str,
    endpoint: str,
    token: str,
    payload: dict[str, Any] | None = None,
    *,
    timeout: float = 20.0,
) -> Any:
    url = f"{DISCORD_API_BASE}{endpoint}"
    headers = {
        "Authorization": f"Bot {token.strip()}",
        "User-Agent": "FudanBot-Installer (https://github.com/Ianchenyeet/Fudan-high-school-broadcast-bot, 1.0)",
    }
    data: bytes | None = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_build_ssl_context()) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        detail = body
        try:
            parsed = json.loads(body)
            if isinstance(parsed, dict) and "message" in parsed:
                detail = str(parsed["message"])
        except ValueError:
            pass
        raise DiscordAPIError(exc.code, f"Discord API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise DiscordAPIError(0, f"Network error contacting Discord: {exc.reason}") from exc


def verify_token(token: str) -> dict[str, Any]:
    """Validate the bot token and return the bot user object."""
    cleaned = token.strip()
    if not cleaned:
        raise DiscordAPIError(401, "Bot token cannot be empty.")
    user = _api_request("GET", "/users/@me", cleaned)
    if not isinstance(user, dict) or "id" not in user:
        raise DiscordAPIError(0, "Unexpected response from Discord /users/@me.")
    return user


def list_guilds(token: str) -> list[dict[str, Any]]:
    """Return the list of Discord guilds the bot is currently a member of."""
    guilds = _api_request("GET", "/users/@me/guilds", token.strip())
    if not isinstance(guilds, list):
        return []
    return guilds


def build_invite_url(bot_id: str) -> str:
    """Build a Discord OAuth2 invite URL with bot + application commands scopes."""
    query = urllib.parse.urlencode(
        {
            "client_id": str(bot_id).strip(),
            "permissions": str(BOT_INVITE_PERMISSIONS),
            "scope": "bot applications.commands",
        }
    )
    return f"https://discord.com/oauth2/authorize?{query}"


def build_private_overwrites(
    guild_id: str,
    bot_id: str,
    owner_user_id: int,
) -> list[dict[str, Any]]:
    """Build Discord permission overwrites hiding a channel/category from @everyone."""
    overwrites: list[dict[str, Any]] = [
        {
            "id": str(guild_id),
            "type": 0,  # role (@everyone has id == guild_id)
            "allow": "0",
            "deny": VIEW_CHANNEL_BIT,
        },
        {
            "id": str(bot_id),
            "type": 1,  # member
            "allow": PRIVATE_CHANNEL_ALLOW,
            "deny": "0",
        },
    ]
    if owner_user_id and int(owner_user_id) > 0:
        overwrites.append(
            {
                "id": str(int(owner_user_id)),
                "type": 1,  # member
                "allow": PRIVATE_CHANNEL_ALLOW,
                "deny": "0",
            }
        )
    return overwrites


def _get_guild_channels(token: str, guild_id: str) -> list[dict[str, Any]]:
    channels = _api_request("GET", f"/guilds/{guild_id}/channels", token)
    return channels if isinstance(channels, list) else []


def _find_channel(
    channels: list[dict[str, Any]],
    name: str,
    channel_type: int,
) -> dict[str, Any] | None:
    target = name.strip().casefold()
    for ch in channels:
        if ch.get("type") == channel_type and str(ch.get("name", "")).casefold() == target:
            return ch
    return None


def _ensure_channel(
    token: str,
    guild_id: str,
    channels_cache: list[dict[str, Any]],
    *,
    name: str,
    channel_type: int = 0,
    parent_id: str | None = None,
    overwrites: list[dict[str, Any]] | None = None,
    topic: str | None = None,
    log_cb: Callable[[str], None] | None = None,
) -> tuple[dict[str, Any], bool]:
    existing = _find_channel(channels_cache, name, channel_type)
    if existing is not None:
        if overwrites is not None:
            try:
                _api_request(
                    "PATCH",
                    f"/channels/{existing['id']}",
                    token,
                    {"permission_overwrites": overwrites},
                )
            except DiscordAPIError as exc:
                if log_cb:
                    log_cb(f"Warning: could not update permissions on #{name}: {exc.message}")
        if log_cb:
            log_cb(f"Reused existing channel #{name} (ID: {existing['id']})")
        return existing, False

    payload: dict[str, Any] = {
        "name": name,
        "type": channel_type,
    }
    if parent_id:
        payload["parent_id"] = parent_id
    if overwrites is not None:
        payload["permission_overwrites"] = overwrites
    if topic and channel_type == 0:
        payload["topic"] = topic

    created = _api_request("POST", f"/guilds/{guild_id}/channels", token, payload)
    channels_cache.append(created)
    if log_cb:
        kind = "category" if channel_type == 4 else "channel"
        log_cb(f"Created {kind} #{name} (ID: {created['id']})")
    return created, True


def post_gemini_keys_to_channel(
    token: str,
    channel_id: int | str,
    gemini_keys: list[str],
) -> None:
    """Post formatted Gemini API keys into the configured private key channel."""
    cleaned = [k.strip() for k in gemini_keys if k and k.strip()]
    if not cleaned:
        return
    content = "Google AI keys:\n" + "\n".join(cleaned)
    _api_request("POST", f"/channels/{channel_id}/messages", token, {"content": content})


def setup_channels(
    token: str,
    bot_id: str,
    config: dict[str, Any],
    public_guild_id: str,
    private_guild_id: str,
    separate_servers: bool,
    owner_user_id: int,
    gemini_keys: list[str] | None = None,
    log_cb: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Create or reuse required public and private channels and return updated IDs."""
    token = token.strip()
    pub_gid = str(public_guild_id).strip()
    priv_gid = str(private_guild_id).strip() if separate_servers else pub_gid

    pub_channels = _get_guild_channels(token, pub_gid)
    priv_channels = pub_channels if priv_gid == pub_gid else _get_guild_channels(token, priv_gid)

    result: dict[str, Any] = {
        "SEPARATE_SERVERS": bool(separate_servers),
        "PUBLIC_GUILD_ID": int(pub_gid),
        "PRIVATE_GUILD_ID": int(priv_gid),
        "TARGET_CHANNEL_ID": 0,
        "HOMEWORK_CHANNEL_ID": 0,
        "LOG_CHANNEL_ID": 0,
        "USER_REFERENCES_CHANNEL_ID": 0,
        "HOMEWORK_SETTINGS_CHANNEL_ID": 0,
        "AI_API_KEY_CHANNEL_ID": 0,
        "summary": [],
    }

    # Public channels
    if config.get("ENABLE_BROADCAST", True):
        ch_name = str(config.get("TARGET_CHANNEL_NAME") or "廣播").strip()
        ch, created = _ensure_channel(
            token,
            pub_gid,
            pub_channels,
            name=ch_name,
            topic="School broadcast notifications from FudanBot",
            log_cb=log_cb,
        )
        result["TARGET_CHANNEL_ID"] = int(ch["id"])
        result["summary"].append(("Public Broadcast", f"#{ch_name}", ch["id"], created))

    if config.get("ENABLE_HOMEWORK", False):
        hw_name = str(config.get("HOMEWORK_CHANNEL_NAME") or "功課").strip()
        ch, created = _ensure_channel(
            token,
            pub_gid,
            pub_channels,
            name=hw_name,
            topic="Scheduled homework screenshots from FudanBot",
            log_cb=log_cb,
        )
        result["HOMEWORK_CHANNEL_ID"] = int(ch["id"])
        result["summary"].append(("Public Homework", f"#{hw_name}", ch["id"], created))

    # Private / logging / data channels
    need_private = any(
        [
            config.get("ENABLE_DISCORD_LOGGING", True),
            config.get("ENABLE_BROADCAST", True),
            config.get("ENABLE_HOMEWORK", False),
            config.get("ENABLE_AI", False),
            config.get("ENABLE_AI_WINDOW_USE", False),
        ]
    )
    if need_private:
        private_overwrites = (
            build_private_overwrites(priv_gid, bot_id, owner_user_id)
            if not separate_servers
            else None
        )
        parent_id: str | None = None
        if not separate_servers:
            cat, _ = _ensure_channel(
                token,
                priv_gid,
                priv_channels,
                name="FudanBot Private",
                channel_type=4,
                overwrites=private_overwrites,
                log_cb=log_cb,
            )
            parent_id = str(cat["id"])

        if config.get("ENABLE_DISCORD_LOGGING", True):
            log_name = str(config.get("LOG_CHANNEL_NAME") or "bot-log").strip()
            ch, created = _ensure_channel(
                token,
                priv_gid,
                priv_channels,
                name=log_name,
                parent_id=parent_id,
                overwrites=private_overwrites,
                topic="FudanBot runtime logs",
                log_cb=log_cb,
            )
            result["LOG_CHANNEL_ID"] = int(ch["id"])
            result["summary"].append(("Private Log", f"#{log_name}", ch["id"], created))

        if config.get("ENABLE_BROADCAST", True):
            ch, created = _ensure_channel(
                token,
                priv_gid,
                priv_channels,
                name="user-references-data",
                parent_id=parent_id,
                overwrites=private_overwrites,
                topic="FudanBot internal storage: broadcast user mention aliases",
                log_cb=log_cb,
            )
            result["USER_REFERENCES_CHANNEL_ID"] = int(ch["id"])
            result["summary"].append(("Private User Refs", "#user-references-data", ch["id"], created))

        if config.get("ENABLE_HOMEWORK", False):
            ch, created = _ensure_channel(
                token,
                priv_gid,
                priv_channels,
                name="homework-schedule-data",
                parent_id=parent_id,
                overwrites=private_overwrites,
                topic="FudanBot internal storage: homework screenshot schedule",
                log_cb=log_cb,
            )
            result["HOMEWORK_SETTINGS_CHANNEL_ID"] = int(ch["id"])
            result["summary"].append(("Private Homework Data", "#homework-schedule-data", ch["id"], created))

        if config.get("ENABLE_AI", False) or config.get("ENABLE_AI_WINDOW_USE", False):
            ch, created = _ensure_channel(
                token,
                priv_gid,
                priv_channels,
                name="ai-api-keys",
                parent_id=parent_id,
                overwrites=private_overwrites,
                topic="FudanBot private channel: Gemini API keys",
                log_cb=log_cb,
            )
            result["AI_API_KEY_CHANNEL_ID"] = int(ch["id"])
            result["summary"].append(("Private AI Keys", "#ai-api-keys", ch["id"], created))

            if gemini_keys:
                post_gemini_keys_to_channel(token, ch["id"], gemini_keys)
                if log_cb:
                    log_cb(f"Posted {len(gemini_keys)} Gemini API key(s) to #ai-api-keys.")

    return result
