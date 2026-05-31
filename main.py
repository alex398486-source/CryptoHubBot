"""
Alex Spot Scanner Bot — entry point.
"""
import logging
import sys

from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID
from telegram_bot import build_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("data/bot.log"),
    ],
)
logger = logging.getLogger(__name__)


def main():
    if not TELEGRAM_TOKEN:
        logger.error("TELEGRAM_TOKEN not set in .env")
        sys.exit(1)
    if not TELEGRAM_CHAT_ID:
        logger.error("TELEGRAM_CHAT_ID not set in .env")
        sys.exit(1)

    import os
    os.makedirs("data", exist_ok=True)

    logger.info("Starting Alex Spot Scanner Bot...")
    app = build_app()
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
