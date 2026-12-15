"""Command handlers for the template bot.

Per-chat options are stored on ``context.chat_data`` and default to off.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from telegram import Message, Update
from telegram.ext import ContextTypes

DEFAULT_OPTIONS: dict[str, bool] = {
    "uppercase": False,
    "timestamps": False,
}

OPTION_HELP: dict[str, str] = {
    "uppercase": "Reply to /echo in uppercase.",
    "timestamps": "Prefix /echo replies with a UTC timestamp.",
}

COMMANDS: tuple[tuple[str, str], ...] = (
    ("start", "Show the welcome message"),
    ("help", "List commands and options"),
    ("about", "Describe this bot"),
    ("echo", "Echo your text. Usage: /echo <text>"),
    ("settings", "Show this chat's options"),
    ("set", "Change an option. Usage: /set <option> <on|off>"),
)

_TRUE = {"on", "true", "yes", "1"}
_FALSE = {"off", "false", "no", "0"}

# Telegram counts sendMessage text in UTF-16 code units.
TELEGRAM_MESSAGE_LIMIT = 4096
_OPTION_NAME_LIMIT = 64
_COMMAND_RE = re.compile(r"^/(?P<name>[^\s@]+)(?:@[^\s]+)?(?P<rest>[\s\S]*)$")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def help_text() -> str:
    lines = ["Commands:"]
    lines.extend(f"/{name} — {description}" for name, description in COMMANDS)
    lines.append("")
    lines.append("Options (see /settings and /set):")
    lines.extend(f"- {name}: {OPTION_HELP[name]}" for name in sorted(OPTION_HELP))
    return "\n".join(lines)


def ensure_options(context: ContextTypes.DEFAULT_TYPE) -> dict[str, bool] | None:
    """Return the mutable per-chat options, or None when chat data is absent."""
    store = context.chat_data
    if store is None:
        return None
    current = store.get("options")
    if not isinstance(current, dict):
        current = dict(DEFAULT_OPTIONS)
        store["options"] = current
        return current
    for key, value in DEFAULT_OPTIONS.items():
        current.setdefault(key, value)
    return current


def _message(update: Update) -> Message | None:
    return update.effective_message


def _args(context: ContextTypes.DEFAULT_TYPE) -> list[str]:
    return list(context.args or [])


def utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _prefix_end(text: str, limit: int) -> int:
    """Return how many code points fit in ``limit`` UTF-16 code units."""
    size = 0
    end = 0
    for char in text:
        char_size = utf16_len(char)
        if size + char_size > limit:
            break
        size += char_size
        end += 1
    return end


def _whitespace_safe_cut(text: str, end: int) -> int:
    """Largest cut in ``1..end`` that does not land on a whitespace boundary.

    Telegram drops whitespace at either edge of a plain-text message. A cut
    is safe when the character before it and the character after it are both
    non-whitespace, so those spaces stay in the middle of a chunk.
    """
    for cut in range(end, 0, -1):
        if text[cut - 1].isspace():
            continue
        if cut < len(text) and text[cut].isspace():
            continue
        return cut
    return 0


def split_for_telegram(text: str, limit: int = TELEGRAM_MESSAGE_LIMIT) -> list[str]:
    """Split text into pieces Telegram will accept without trimming spaces."""
    if utf16_len(text) <= limit:
        return [text]
    chunks: list[str] = []
    start = 0
    while start < len(text):
        rest = text[start:]
        if utf16_len(rest) <= limit:
            chunks.append(rest)
            break
        end = _prefix_end(rest, limit)
        cut = _whitespace_safe_cut(rest, end)
        if cut <= 0:
            cut = max(end, 1)
        chunks.append(rest[:cut])
        start += cut
    return chunks


def command_payload(text: str | None, command: str) -> str:
    """Return the text after a command, keeping its internal whitespace.

    Only the single whitespace character that separates the command token
    from the payload is removed. ``/echo@BotName`` is recognized too.
    """
    if not text:
        return ""
    match = _COMMAND_RE.match(text)
    if match is None or match.group("name").lower() != command.lower():
        return ""
    rest = match.group("rest")
    if rest[:1].isspace():
        return rest[1:]
    return rest


def _preview(text: str, limit: int = _OPTION_NAME_LIMIT) -> str:
    if utf16_len(text) <= limit:
        return text
    ellipsis = "…"
    budget = limit - utf16_len(ellipsis)
    kept: list[str] = []
    size = 0
    for char in text:
        char_size = utf16_len(char)
        if size + char_size > budget:
            break
        kept.append(char)
        size += char_size
    return "".join(kept) + ellipsis


async def _reply(message: Message, text: str) -> None:
    for chunk in split_for_telegram(text):
        await message.reply_text(chunk)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    await _reply(
        message,
        "Hello. This is a small Telegram bot template.\n"
        "Use /help to see commands and /settings to see this chat's options.",
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    await _reply(message, help_text())


async def about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    await _reply(
        message,
        "Telegram bot template with optional per-chat settings.\n"
        "Command handlers live in bot/handlers.py.\n"
        "Set TELEGRAM_BOT_TOKEN, then run: python -m bot.main",
    )


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    text = command_payload(message.text, "echo")
    if not text:
        await _reply(message, "Usage: /echo <text>")
        return
    options = ensure_options(context) or dict(DEFAULT_OPTIONS)
    if options.get("uppercase"):
        text = text.upper()
    if options.get("timestamps"):
        stamp = utc_now().strftime("%Y-%m-%d %H:%M:%S UTC")
        text = f"{stamp} {text}"
    await _reply(message, text)


async def settings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    options = ensure_options(context)
    if options is None:
        await _reply(message, "Settings are unavailable in this chat.")
        return
    lines = ["Options for this chat:"]
    for name in sorted(DEFAULT_OPTIONS):
        state = "on" if options[name] else "off"
        lines.append(f"- {name}: {state} — {OPTION_HELP[name]}")
    await _reply(message, "\n".join(lines))


async def set_option(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    options = ensure_options(context)
    if options is None:
        await _reply(message, "Settings are unavailable in this chat.")
        return
    args = _args(context)
    if len(args) != 2:
        await _reply(message, "Usage: /set <option> <on|off>")
        return
    key = args[0].lower()
    if key not in DEFAULT_OPTIONS:
        known = ", ".join(sorted(DEFAULT_OPTIONS))
        shown = _preview(args[0])
        await _reply(message, f"Unknown option '{shown}'. Known options: {known}.")
        return
    raw_value = args[1].lower()
    if raw_value in _TRUE:
        value = True
    elif raw_value in _FALSE:
        value = False
    else:
        await _reply(message, "Usage: /set <option> <on|off>")
        return
    options[key] = value
    state = "on" if value else "off"
    await _reply(message, f"{key} is {state}.")
