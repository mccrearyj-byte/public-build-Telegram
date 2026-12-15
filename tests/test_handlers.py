"""Handler tests. They call the coroutines directly and do not connect."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from bot.handlers import (
    COMMANDS,
    TELEGRAM_MESSAGE_LIMIT,
    about,
    echo,
    help_command,
    set_option,
    settings,
    split_for_telegram,
    start,
    utf16_len,
)
from bot.main import build_application


class _Message:
    def __init__(self, text: str | None = None) -> None:
        self.text = text
        self.replies: list[str] = []

    async def reply_text(self, text: str, **kwargs: object) -> None:
        self.replies.append(text)


def _update(text: str | None = None) -> SimpleNamespace:
    message = _Message(text)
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
    update = _update("/echo")
    _run(echo(update, _context()))
    assert update.effective_message.replies == ["Usage: /echo <text>"]

    update = _update("/echo hello there")
    _run(echo(update, _context()))
    assert update.effective_message.replies == ["hello there"]


def test_echo_preserves_internal_whitespace() -> None:
    spaced = _update("/echo first  second")
    _run(echo(spaced, _context()))
    assert spaced.effective_message.replies == ["first  second"]

    multiline = _update("/echo first\nsecond")
    _run(echo(multiline, _context()))
    assert multiline.effective_message.replies == ["first\nsecond"]

    mentioned = _update("/echo@SampleBot  keep")
    _run(echo(mentioned, _context()))
    assert mentioned.effective_message.replies == [" keep"]


def test_echo_uppercase_and_timestamp(monkeypatch: pytest.MonkeyPatch) -> None:
    frozen = datetime(2026, 12, 15, 21, 30, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("bot.handlers.utc_now", lambda: frozen)
    chat_data = {"options": {"uppercase": True, "timestamps": True}}
    update = _update("/echo Hello")
    _run(echo(update, _context(chat_data=chat_data)))
    assert update.effective_message.replies == ["2026-12-15 21:30:00 UTC HELLO"]


def test_echo_splits_when_transform_exceeds_telegram_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    frozen = datetime(2026, 12, 15, 21, 30, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("bot.handlers.utc_now", lambda: frozen)
    payload = "a" * 4090
    chat_data = {"options": {"timestamps": True}}
    update = _update("/echo " + payload)
    _run(echo(update, _context(chat_data=chat_data)))
    replies = update.effective_message.replies
    assert len(replies) == 2
    assert "".join(replies) == f"2026-12-15 21:30:00 UTC {payload}"
    assert all(utf16_len(part) <= TELEGRAM_MESSAGE_LIMIT for part in replies)

    expanded = _update("/echo " + ("ß" * 3000))
    _run(echo(expanded, _context(chat_data={"options": {"uppercase": True}})))
    parts = expanded.effective_message.replies
    assert "".join(parts) == "SS" * 3000
    assert len(parts) > 1
    assert all(utf16_len(part) <= TELEGRAM_MESSAGE_LIMIT for part in parts)


def test_echo_split_does_not_land_on_whitespace(monkeypatch: pytest.MonkeyPatch) -> None:
    frozen = datetime(2026, 12, 15, 21, 30, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("bot.handlers.utc_now", lambda: frozen)
    payload = ("a" * 4071) + "  " + "b"
    update = _update("/echo " + payload)
    _run(echo(update, _context(chat_data={"options": {"timestamps": True}})))
    replies = update.effective_message.replies
    assert len(replies) >= 2
    assert "".join(replies) == f"2026-12-15 21:30:00 UTC {payload}"
    assert all(utf16_len(part) <= TELEGRAM_MESSAGE_LIMIT for part in replies)
    assert all(part and not part[0].isspace() and not part[-1].isspace() for part in replies)

    pieces = split_for_telegram(("a" * 10) + "  " + "b", limit=11)
    assert "".join(pieces) == ("a" * 10) + "  " + "b"
    assert all(utf16_len(part) <= 11 for part in pieces)
    assert all(part and not part[0].isspace() and not part[-1].isspace() for part in pieces)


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

    echoed = _update("/echo hi")
    _run(echo(echoed, _context(chat_data=chat_data)))
    assert echoed.effective_message.replies == ["HI"]


def test_set_rejects_bad_input() -> None:
    chat_data: dict = {}
    unknown = _update()
    _run(set_option(unknown, _context(args=["volume", "on"], chat_data=chat_data)))
    assert unknown.effective_message.replies == [
        "Unknown option 'volume'. Known options: timestamps, uppercase."
    ]

    huge = "n" * 4088
    long_name = _update()
    _run(set_option(long_name, _context(args=[huge, "on"], chat_data=chat_data)))
    error = long_name.effective_message.replies[0]
    assert huge not in error
    assert error.startswith("Unknown option 'nnn")
    assert "…" in error
    assert utf16_len(error) <= TELEGRAM_MESSAGE_LIMIT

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
