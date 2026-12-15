"""Command handlers for the template bot.

Per-chat options are stored on ``context.chat_data`` and default to off.
"""

from __future__ import annotations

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


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    await message.reply_text(
        "Hello. This is a small Telegram bot template.\n"
        "Use /help to see commands and /settings to see this chat's options."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    await message.reply_text(help_text())


async def about(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    await message.reply_text(
        "Telegram bot template with optional per-chat settings.\n"
        "Command handlers live in bot/handlers.py.\n"
        "Set TELEGRAM_BOT_TOKEN, then run: python -m bot.main"
    )


async def echo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    args = _args(context)
    if not args:
        await message.reply_text("Usage: /echo <text>")
        return
    text = " ".join(args)
    options = ensure_options(context) or dict(DEFAULT_OPTIONS)
    if options.get("uppercase"):
        text = text.upper()
    if options.get("timestamps"):
        stamp = utc_now().strftime("%Y-%m-%d %H:%M:%S UTC")
        text = f"{stamp} {text}"
    await message.reply_text(text)


async def settings(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    options = ensure_options(context)
    if options is None:
        await message.reply_text("Settings are unavailable in this chat.")
        return
    lines = ["Options for this chat:"]
    for name in sorted(DEFAULT_OPTIONS):
        state = "on" if options[name] else "off"
        lines.append(f"- {name}: {state} — {OPTION_HELP[name]}")
    await message.reply_text("\n".join(lines))


async def set_option(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = _message(update)
    if message is None:
        return
    options = ensure_options(context)
    if options is None:
        await message.reply_text("Settings are unavailable in this chat.")
        return
    args = _args(context)
    if len(args) != 2:
        await message.reply_text("Usage: /set <option> <on|off>")
        return
    key = args[0].lower()
    if key not in DEFAULT_OPTIONS:
        known = ", ".join(sorted(DEFAULT_OPTIONS))
        await message.reply_text(f"Unknown option '{args[0]}'. Known options: {known}.")
        return
    raw_value = args[1].lower()
    if raw_value in _TRUE:
        value = True
    elif raw_value in _FALSE:
        value = False
    else:
        await message.reply_text("Usage: /set <option> <on|off>")
        return
    options[key] = value
    state = "on" if value else "off"
    await message.reply_text(f"{key} is {state}.")
