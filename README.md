# Telegram Bot Template

A small Python Telegram bot with a few commands and per-chat options.

## Commands

| Command | What it does |
| --- | --- |
| `/start` | Welcome message |
| `/help` | List commands and options |
| `/about` | Short description of this template |
| `/echo <text>` | Send that text back, including line breaks and repeated spaces |
| `/settings` | Show this chat's options |
| `/set <option> <on\|off>` | Turn an option on or off |

## Options

Options are stored in memory for each chat. They reset when the bot process stops.

| Option | Default | Effect |
| --- | --- | --- |
| `uppercase` | off | `/echo` replies in uppercase |
| `timestamps` | off | `/echo` replies start with a UTC timestamp |

Example:

```text
/set uppercase on
/echo hello
```

The bot replies `HELLO`.

A reply longer than Telegram's 4096-character limit is sent as consecutive messages. `/set` shortens an unrecognized option name in its error so that reply stays within the same limit.

## Setup

Use Python 3.12 or newer. Create the bot with [@BotFather](https://t.me/BotFather) and copy the token it gives you. Do not commit that token.

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Open `.env` and replace the placeholder:

```bash
TELEGRAM_BOT_TOKEN=your-token-here
```

`.env` is gitignored. You can skip the file and export the variable instead:

```bash
export TELEGRAM_BOT_TOKEN=your-token-here
```

A value already set in the environment wins over `.env`. The process exits with an error if `TELEGRAM_BOT_TOKEN` is missing or still set to `your-token-here`.

## Run

From the repository root, with the virtual environment active:

```bash
python -m bot.main
```

The process polls Telegram until you stop it with Ctrl+C.

## Tests

The tests import the handlers and call them directly. They do not need a token or a network connection.

```bash
pytest
```
