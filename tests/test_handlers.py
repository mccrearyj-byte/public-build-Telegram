"""Handler tests. They call the coroutines directly and do not connect."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from bot.handlers import (
    COMMANDS,
    about,
    echo,
    help_command,
    set_option,
    settings,
    start,
)
from bot.main import build_application


class _Message:
    def __init__(self) -> None:
        self.replies: list[str] = []

    async def reply_text(self, text: str, **kwargs: object) -> None:
        self.replies.append(text)


def _update(message: _Message | None = None) -> SimpleNamespace:
    message = _Message() if message is None else message
    return SimpleNamespace(message=message, effective_message=message)


_MISSING = object()


def _context(
    args: list[str] | None = None,
    chat_data: dict | None | object = _MISSING,
) -> SimpleNamespace:
    if chat_data is _MISSING:
        chat_data = {}
    return SimpleNamespace(args=args or [], chat_data=chat_data)


def _run(coro: object) -> None:
    asyncio.run(coro)  # type: ignore[arg-type]


def test_build_application_registers_commands_offline() -> None:
    application = build_application("0:test")
    registered: list[str] = []
    for group in application.handlers.values():
        for handler in group:
            registered.extend(handler.commands)
    assert sorted(registered) == ["about", "echo", "help", "set", "settings", "start"]


def test_start_help_and_about() -> None:
    context = _context()
    start_update = _update()
    _run(start(start_update, context))
    assert "/help" in start_update.effective_message.replies[0]

    help_update = _update()
    _run(help_command(help_update, context))
    help_body = help_update.effective_message.replies[0]
    for name, _description in COMMANDS:
        assert f"/{name}" in help_body

    about_update = _update()
    _run(about(about_update, context))
    assert "template" in about_update.effective_message.replies[0].lower()


def test_echo_usage_and_text() -> None:
    update = _update()
    _run(echo(update, _context(args=[])))
    assert update.effective_message.replies == ["Usage: /echo <text>"]

    update = _update()
    _run(echo(update, _context(args=["hello", "there"])))
    assert update.effective_message.replies == ["hello there"]


def test_echo_uppercase_and_timestamp(monkeypatch: pytest.MonkeyPatch) -> None:
    frozen = datetime(2026, 12, 15, 21, 30, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("bot.handlers.utc_now", lambda: frozen)
    chat_data = {"options": {"uppercase": True, "timestamps": True}}
    update = _update()
    _run(echo(update, _context(args=["Hello"], chat_data=chat_data)))
    assert update.effective_message.replies == ["2026-12-15 21:30:00 UTC HELLO"]


def test_settings_and_set_round_trip() -> None:
    chat_data: dict = {}
    context = _context(chat_data=chat_data)
    shown = _update()
    _run(settings(shown, context))
    body = shown.effective_message.replies[0]
    assert "- timestamps: off" in body
    assert "- uppercase: off" in body

    toggled = _update()
    _run(set_option(toggled, _context(args=["uppercase", "on"], chat_data=chat_data)))
    assert toggled.effective_message.replies == ["uppercase is on."]
    assert chat_data["options"]["uppercase"] is True

    echoed = _update()
    _run(echo(echoed, _context(args=["hi"], chat_data=chat_data)))
    assert echoed.effective_message.replies == ["HI"]


def test_set_rejects_bad_input() -> None:
    chat_data: dict = {}
    unknown = _update()
    _run(set_option(unknown, _context(args=["volume", "on"], chat_data=chat_data)))
    assert "Unknown option" in unknown.effective_message.replies[0]

    bad_value = _update()
    _run(set_option(bad_value, _context(args=["uppercase", "maybe"], chat_data=chat_data)))
    assert bad_value.effective_message.replies == ["Usage: /set <option> <on|off>"]

    missing = _update()
    _run(set_option(missing, _context(args=["uppercase"], chat_data=chat_data)))
    assert missing.effective_message.replies == ["Usage: /set <option> <on|off>"]


def test_settings_without_chat_data() -> None:
    update = _update()
    _run(settings(update, _context(chat_data=None)))
    assert update.effective_message.replies == ["Settings are unavailable in this chat."]


def test_handlers_ignore_missing_message() -> None:
    update = SimpleNamespace(message=None, effective_message=None)
    context = _context()
    _run(start(update, context))
    _run(echo(update, context))
    _run(set_option(update, context))
