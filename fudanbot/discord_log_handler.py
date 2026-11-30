import logging
import asyncio
import threading
from collections import deque

import discord
from discord.ext import commands


class DiscordLogHandler(logging.Handler):
    def __init__(
        self,
        bot,
        channel_name: str = 'bot-log',
        level: int = logging.INFO,
        *,
        channel_id: int = 0,
    ):
        super().__init__(level)
        self.bot = bot
        self.channel_name = channel_name
        self.channel_id = int(channel_id or 0)
        # Start enabled by default; disable with /stoplog
        self.enabled = True
        self._pending_messages: deque[str] = deque(maxlen=500)
        self._queue_lock = threading.Lock()
        self._flush_scheduled = False

    def emit(self, record: logging.LogRecord) -> None:
        try:
            if not getattr(self, 'enabled', True):
                return
            msg = self.format(record)
            with self._queue_lock:
                self._pending_messages.append(msg)
                if self._flush_scheduled:
                    return
                self._flush_scheduled = True
            loop = getattr(self.bot, 'loop', None)
            if loop and loop.is_running():
                try:
                    # Batch logs for a short window so each log does not create a request.
                    asyncio.run_coroutine_threadsafe(self._flush_after_delay(), loop)
                except Exception:
                    with self._queue_lock:
                        self._flush_scheduled = False
            else:
                with self._queue_lock:
                    self._flush_scheduled = False
        except Exception:
            self.handleError(record)

    async def _flush_after_delay(self) -> None:
        try:
            await asyncio.sleep(5)
            with self._queue_lock:
                messages = list(self._pending_messages)
                self._pending_messages.clear()
            if messages:
                await self._send(self._compact(messages))
        finally:
            reschedule = False
            with self._queue_lock:
                if self._pending_messages and getattr(self, 'enabled', True):
                    self._flush_scheduled = True
                    reschedule = True
                else:
                    self._flush_scheduled = False
            if reschedule:
                loop = getattr(self.bot, 'loop', None)
                if loop and loop.is_running():
                    try:
                        asyncio.run_coroutine_threadsafe(self._flush_after_delay(), loop)
                    except Exception:
                        with self._queue_lock:
                            self._flush_scheduled = False
                else:
                    with self._queue_lock:
                        self._flush_scheduled = False

    @staticmethod
    def _compact(messages: list[str]) -> str:
        max_chars = 1800
        header = f"批次日誌（{len(messages)} 則）\n"
        body = '\n'.join(messages)
        if len(header) + len(body) <= max_chars:
            return header + body

        selected = []
        size = len(header) + 30
        for message in reversed(messages):
            if size + len(message) + 1 > max_chars:
                break
            selected.append(message)
            size += len(message) + 1
        selected.reverse()
        omitted = len(messages) - len(selected)
        return header + f"[省略較早的 {omitted} 則日誌]\n" + '\n'.join(selected)

    async def _send_to_channel(self, channel, msg: str) -> None:
        max_chunk = 1900
        for i in range(0, len(msg), max_chunk):
            chunk = msg[i:i+max_chunk]
            safe_chunk = chunk.replace("```", "'''")
            try:
                await channel.send(f"```\n{safe_chunk}\n```")
            except Exception:
                try:
                    await channel.send(chunk)
                except Exception:
                    pass

    async def _send(self, msg: str) -> None:
        try:
            if self.channel_id > 0:
                channel = self.bot.get_channel(self.channel_id)
                if channel is None:
                    try:
                        channel = await self.bot.fetch_channel(self.channel_id)
                    except Exception:
                        channel = None
                if channel is not None:
                    await self._send_to_channel(channel, msg)
                    return

            # Fallback: send to channel with name self.channel_name in all guilds the bot is in
            for guild in getattr(self.bot, 'guilds', []):
                try:
                    channel = discord.utils.get(guild.text_channels, name=self.channel_name)
                    if not channel:
                        continue
                    await self._send_to_channel(channel, msg)
                except Exception:
                    continue
        except Exception:
            return


def setup(
    bot,
    channel_name: str = 'bot-log',
    *,
    channel_id: int = 0,
    owner_user_id: int = 0,
) -> None:
    """Attach a Discord log handler to the `fudanbot` logger."""
    logger = logging.getLogger('fudanbot')
    handler = DiscordLogHandler(
        bot,
        channel_name=channel_name,
        level=logging.INFO,
        channel_id=channel_id,
    )
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s:%(lineno)d %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    try:
        setattr(bot, '_discord_log_handler', handler)
    except Exception:
        pass

    def _is_log_channel(ctx) -> bool:
        if channel_id and getattr(ctx.channel, 'id', None) == int(channel_id):
            return True
        return getattr(ctx.channel, 'name', None) == channel_name

    def _has_log_perm(ctx) -> bool:
        if owner_user_id and getattr(ctx.author, 'id', None) == int(owner_user_id):
            return True
        perm = getattr(ctx.author, 'guild_permissions', None)
        return bool(perm and (perm.manage_guild or perm.administrator))

    try:
        async def _stoplog_cmd(ctx):
            try:
                if not _is_log_channel(ctx):
                    return
                if not _has_log_perm(ctx):
                    await ctx.send("You don't have permission to toggle logging.")
                    return
                handler.enabled = False
                await ctx.send('Logging paused.')
            except Exception:
                return

        async def _resumelog_cmd(ctx):
            try:
                if not _is_log_channel(ctx):
                    return
                if not _has_log_perm(ctx):
                    await ctx.send("You don't have permission to toggle logging.")
                    return
                handler.enabled = True
                await ctx.send('Logging resumed.')
            except Exception:
                return

        bot.add_command(commands.Command(_stoplog_cmd, name='stoplog'))
        bot.add_command(commands.Command(_resumelog_cmd, name='resumelog'))
    except Exception:
        pass
    logger.info(
        "Discord log handler attached (channel_name=%s, channel_id=%s).",
        channel_name,
        channel_id,
    )
