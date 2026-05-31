"""
Exchange adapter.
Uses ccxt in read-only mode (no API secret required).
Designed to be easily extended with Hyperliquid, Binance, OKX.
"""
import ccxt
import pandas as pd
from typing import Optional
from config import EXCHANGE_ID


def get_exchange() -> ccxt.Exchange:
    """Return a configured read-only exchange instance."""
    exchange_map = {
        "bybit": ccxt.bybit,
        "binance": ccxt.binance,
        "okx": ccxt.okx,
        # hyperliquid: ccxt.hyperliquid  # add when ccxt supports it
    }
    cls = exchange_map.get(EXCHANGE_ID, ccxt.bybit)
    exchange = cls({
        "enableRateLimit": True,
        "options": {"defaultType": "spot"},
    })
    return exchange


def fetch_ohlcv(symbol: str, timeframe: str, limit: int = 300) -> Optional[pd.DataFrame]:
    """Fetch OHLCV candles and return as DataFrame."""
    exchange = get_exchange()
    try:
        raw = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        if not raw:
            return None
        df = pd.DataFrame(raw, columns=["timestamp", "open", "high", "low", "close", "volume"])
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        df.set_index("timestamp", inplace=True)
        return df
    except Exception as e:
        print(f"[exchange] fetch_ohlcv error for {symbol} {timeframe}: {e}")
        return None


def fetch_ticker(symbol: str) -> Optional[dict]:
    """Fetch 24h ticker data."""
    exchange = get_exchange()
    try:
        ticker = exchange.fetch_ticker(symbol)
        return ticker
    except Exception as e:
        print(f"[exchange] fetch_ticker error for {symbol}: {e}")
        return None


def fetch_order_book(symbol: str, limit: int = 5) -> Optional[dict]:
    """Fetch order book to estimate spread."""
    exchange = get_exchange()
    try:
        ob = exchange.fetch_order_book(symbol, limit=limit)
        return ob
    except Exception as e:
        print(f"[exchange] fetch_order_book error for {symbol}: {e}")
        return None


def get_spread_pct(symbol: str) -> float:
    """Return bid-ask spread as percentage. Returns 999 on error."""
    ob = fetch_order_book(symbol)
    if not ob:
        return 999.0
    bids = ob.get("bids", [])
    asks = ob.get("asks", [])
    if not bids or not asks:
        return 999.0
    best_bid = bids[0][0]
    best_ask = asks[0][0]
    if best_bid <= 0:
        return 999.0
    spread = (best_ask - best_bid) / best_bid * 100
    return spread
