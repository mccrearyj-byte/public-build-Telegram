"""Load the bot token from the environment."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Placeholder shipped in .env.example. It is not a usable token.
_PLACEHOLDER_TOKENS = {"your-token-here"}


def load_token() -> str:
    """Return ``TELEGRAM_BOT_TOKEN`` or exit if it is missing.

    Reads a ``.env`` file in the current working directory when one exists.
    Variables already set in the environment are kept.
    """
    load_dotenv(dotenv_path=Path.cwd() / ".env", override=False)
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token or token in _PLACEHOLDER_TOKENS:
        print(
            "Error: TELEGRAM_BOT_TOKEN is not set.\n"
            "Copy .env.example to .env and set your token from @BotFather,\n"
            "or export TELEGRAM_BOT_TOKEN in the environment.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    return token
