"""Build and run the Telegram bot."""

from __future__ import annotations

from telegram.ext import Application, CommandHandler

from bot.config import load_token
from bot.handlers import about, echo, help_command, set_option, settings, start


def build_application(token: str) -> Application:
    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("about", about))
    application.add_handler(CommandHandler("echo", echo))
    application.add_handler(CommandHandler("settings", settings))
    application.add_handler(CommandHandler("set", set_option))
    return application


def main() -> None:
    application = build_application(load_token())
    application.run_polling()


if __name__ == "__main__":
    main()
