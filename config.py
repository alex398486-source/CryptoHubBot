import os
from dotenv import load_dotenv

load_dotenv()

# Telegram
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# Exchange
EXCHANGE_ID = os.getenv("EXCHANGE_ID", "bybit")

# Scan interval in minutes
SCAN_INTERVAL_MINUTES = int(os.getenv("SCAN_INTERVAL_MINUTES", "30"))

# Anti-spam: don't resend same signal within N hours
SIGNAL_COOLDOWN_HOURS = int(os.getenv("SIGNAL_COOLDOWN_HOURS", "4"))

# Monitored symbols
WATCHLIST = [
    "HYPE/USDT",
    "FET/USDT",
    "NEAR/USDT",
    "RENDER/USDT",
    "ONDO/USDT",
    "LIT/USDT",
    "SUI/USDT",
    "MNT/USDT",
    "INJ/USDT",
    "SEI/USDT",
    "HBAR/USDT",
    "ETH/USDT",
    "SOL/USDT",
]

# Favorites subset
FAVORITES = [
    "HYPE/USDT",
    "FET/USDT",
    "NEAR/USDT",
    "RENDER/USDT",
    "ONDO/USDT",
    "LIT/USDT",
]

# Anti-trash filter
MIN_VOLUME_24H_USD = 50_000_000  # $50M
MIN_LISTING_AGE_DAYS = 14

# Trend (H4)
TREND_TIMEFRAME = "4h"
ENTRY_TIMEFRAME = "1h"

# EMA periods
EMA_FAST = 50
EMA_SLOW = 200
RSI_PERIOD = 14
VOLUME_SMA_PERIOD = 20

# BUY WATCH conditions
RSI_BUY_MIN = 35
RSI_BUY_MAX = 65
MAX_DISTANCE_FROM_EMA50_PCT = 8.0  # %

# OVERHEATED conditions
RSI_OVERHEAT = 75
GROWTH_24H_OVERHEAT_PCT = 12.0
PRICE_ABOVE_EMA50_OVERHEAT_PCT = 8.0

# FIRE SALE conditions
DROP_24H_FIRESALE_PCT = 8.0

# Grid entry offsets
GRID_ENTRY2_OFFSET_PCT = 4.0   # -4% from Entry1
GRID_ENTRY3_OFFSET_PCT = 10.0  # -10% from Entry1

# Grid allocation
GRID_ALLOC = [30, 40, 30]  # %

# Take profit targets
TP1_PCT = 10.0
TP2_PCT = 21.0
TP3_PCT = 42.0
TP_ALLOC = [30, 40, 30]  # %

# Min risk/reward ratio
MIN_RR_RATIO = 2.0
