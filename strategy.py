"""
Core strategy logic.
Determines signal type for each symbol: BUY_WATCH, OVERHEATED, FIRE_SALE, NO_SETUP.
"""
from dataclasses import dataclass, field
from typing import Literal, Optional, List
import pandas as pd

from config import (
    TREND_TIMEFRAME, ENTRY_TIMEFRAME,
    EMA_FAST, EMA_SLOW, RSI_PERIOD, VOLUME_SMA_PERIOD,
    RSI_BUY_MIN, RSI_BUY_MAX, MAX_DISTANCE_FROM_EMA50_PCT,
    RSI_OVERHEAT, GROWTH_24H_OVERHEAT_PCT, PRICE_ABOVE_EMA50_OVERHEAT_PCT,
    DROP_24H_FIRESALE_PCT,
    GRID_ENTRY2_OFFSET_PCT, GRID_ENTRY3_OFFSET_PCT,
    GRID_ALLOC, TP1_PCT, TP2_PCT, TP3_PCT, TP_ALLOC,
    MIN_RR_RATIO, MIN_VOLUME_24H_USD,
)
from exchange import fetch_ohlcv, fetch_ticker, get_spread_pct
from indicators import add_indicators, latest, price_distance_pct, is_near

SignalType = Literal["BUY_WATCH", "OVERHEATED", "FIRE_SALE", "NO_SETUP", "ERROR"]


@dataclass
class GridLevel:
    price: float
    allocation_pct: int


@dataclass
class TakeProfit:
    price: float
    allocation_pct: int


@dataclass
class Signal:
    symbol: str
    signal_type: SignalType
    current_price: float
    rating: int  # 1-5 stars

    # Trend context
    h4_trend: str = ""          # "Bullish" / "Bearish" / "Neutral"
    h4_ema_fast: float = 0.0
    h4_ema_slow: float = 0.0

    # H1 context
    h1_rsi: float = 0.0
    h1_ema_fast: float = 0.0

    # Change 24h
    change_24h_pct: float = 0.0

    # Grid
    entries: List[GridLevel] = field(default_factory=list)
    take_profits: List[TakeProfit] = field(default_factory=list)
    cancel_condition: str = ""
    comment: str = ""

    # Overheated wait levels
    wait_levels: List[float] = field(default_factory=list)

    # Volume info
    volume_24h_usd: float = 0.0
    volume_above_avg: bool = False


def _calc_rating(h4_bullish: bool, rsi_h1: float, volume_above_avg: bool,
                 near_support: bool, rr_ratio: float) -> int:
    """Score 1-5 based on trend, volume, RSI, support proximity, RR."""
    score = 0
    if h4_bullish:
        score += 1
    if volume_above_avg:
        score += 1
    if RSI_BUY_MIN <= rsi_h1 <= RSI_BUY_MAX:
        score += 1
    if near_support:
        score += 1
    if rr_ratio >= MIN_RR_RATIO:
        score += 1
    return max(1, score)


def _build_grid(entry1: float) -> List[GridLevel]:
    entry2 = entry1 * (1 - GRID_ENTRY2_OFFSET_PCT / 100)
    entry3 = entry1 * (1 - GRID_ENTRY3_OFFSET_PCT / 100)
    return [
        GridLevel(round(entry1, 6), GRID_ALLOC[0]),
        GridLevel(round(entry2, 6), GRID_ALLOC[1]),
        GridLevel(round(entry3, 6), GRID_ALLOC[2]),
    ]


def _build_tps(entry1: float) -> List[TakeProfit]:
    tp1 = entry1 * (1 + TP1_PCT / 100)
    tp2 = entry1 * (1 + TP2_PCT / 100)
    tp3 = entry1 * (1 + TP3_PCT / 100)
    return [
        TakeProfit(round(tp1, 6), TP_ALLOC[0]),
        TakeProfit(round(tp2, 6), TP_ALLOC[1]),
        TakeProfit(round(tp3, 6), TP_ALLOC[2]),
    ]


def _rr_ratio(entry: float, stop: float, tp: float) -> float:
    risk = entry - stop
    reward = tp - entry
    if risk <= 0:
        return 0.0
    return reward / risk


def analyze_symbol(symbol: str) -> Signal:
    """
    Full analysis pipeline for one symbol.
    Returns a Signal with appropriate type.
    """
    # 1. Fetch ticker
    ticker = fetch_ticker(symbol)
    if ticker is None:
        return Signal(symbol=symbol, signal_type="ERROR", current_price=0.0, rating=1)

    current_price = float(ticker.get("last", 0) or 0)
    change_24h_pct = float(ticker.get("percentage", 0) or 0)
    volume_24h_usd = float(ticker.get("quoteVolume", 0) or 0)

    if current_price <= 0:
        return Signal(symbol=symbol, signal_type="ERROR", current_price=0.0, rating=1)

    # 2. Anti-trash filter
    if volume_24h_usd < MIN_VOLUME_24H_USD:
        return Signal(symbol=symbol, signal_type="NO_SETUP", current_price=current_price,
                      rating=1, comment=f"Объём за 24ч = ${volume_24h_usd/1e6:.1f}M — ниже минимума $50M")

    # 3. Check spread
    spread = get_spread_pct(symbol)
    if spread > 1.0:
        return Signal(symbol=symbol, signal_type="NO_SETUP", current_price=current_price,
                      rating=1, comment=f"Высокий спред: {spread:.2f}%")

    # 4. Fetch H4 candles
    df_h4 = fetch_ohlcv(symbol, TREND_TIMEFRAME, limit=300)
    if df_h4 is None or len(df_h4) < 210:
        return Signal(symbol=symbol, signal_type="NO_SETUP", current_price=current_price,
                      rating=1, comment="Недостаточно данных H4")
    df_h4 = add_indicators(df_h4, EMA_FAST, EMA_SLOW, RSI_PERIOD, VOLUME_SMA_PERIOD)
    h4 = latest(df_h4)

    # 5. Fetch H1 candles
    df_h1 = fetch_ohlcv(symbol, ENTRY_TIMEFRAME, limit=300)
    if df_h1 is None or len(df_h1) < 210:
        return Signal(symbol=symbol, signal_type="NO_SETUP", current_price=current_price,
                      rating=1, comment="Недостаточно данных H1")
    df_h1 = add_indicators(df_h1, EMA_FAST, EMA_SLOW, RSI_PERIOD, VOLUME_SMA_PERIOD)
    h1 = latest(df_h1)

    # 6. Determine H4 trend
    h4_bullish = (current_price > h4["ema_slow"]) and (h4["ema_fast"] > h4["ema_slow"])
    h4_bearish = (current_price < h4["ema_slow"]) and (h4["ema_fast"] < h4["ema_slow"])
    h4_trend = "Bullish" if h4_bullish else ("Bearish" if h4_bearish else "Neutral")

    rsi_h1 = float(h1["rsi"])
    ema50_h1 = float(h1["ema_fast"])
    ema50_h4 = float(h4["ema_fast"])
    ema200_h4 = float(h4["ema_slow"])
    vol_h1 = float(h1["volume"])
    vol_sma_h1 = float(h1["vol_sma"]) if h1["vol_sma"] > 0 else 1
    volume_above_avg = vol_h1 > vol_sma_h1

    base_signal = Signal(
        symbol=symbol,
        signal_type="NO_SETUP",
        current_price=current_price,
        rating=1,
        h4_trend=h4_trend,
        h4_ema_fast=round(ema50_h4, 6),
        h4_ema_slow=round(ema200_h4, 6),
        h1_rsi=round(rsi_h1, 1),
        h1_ema_fast=round(ema50_h1, 6),
        change_24h_pct=round(change_24h_pct, 2),
        volume_24h_usd=volume_24h_usd,
        volume_above_avg=volume_above_avg,
    )

    # 7. OVERHEATED check
    price_above_ema50_pct = price_distance_pct(current_price, ema50_h1)
    if (rsi_h1 > RSI_OVERHEAT or
            change_24h_pct > GROWTH_24H_OVERHEAT_PCT or
            price_above_ema50_pct > PRICE_ABOVE_EMA50_OVERHEAT_PCT):
        wait1 = ema50_h1
        wait2 = ema50_h1 * (1 - GRID_ENTRY2_OFFSET_PCT / 100)
        wait3 = ema50_h1 * (1 - GRID_ENTRY3_OFFSET_PCT / 100)
        base_signal.signal_type = "OVERHEATED"
        base_signal.rating = 2
        base_signal.wait_levels = [round(wait1, 6), round(wait2, 6), round(wait3, 6)]
        base_signal.comment = "Не догонять движение. Ждать откат к уровням."
        return base_signal

    # 8. FIRE SALE check
    if change_24h_pct <= -DROP_24H_FIRESALE_PCT:
        h4_structure_ok = not h4_bearish  # H4 not broken = not fully bearish
        near_ema50_h4 = is_near(current_price, ema50_h4, 5.0)
        if h4_structure_ok and (near_ema50_h4 or rsi_h1 < 40):
            entries = _build_grid(ema50_h4 if near_ema50_h4 else current_price)
            tps = _build_tps(entries[0].price)
            near_support = near_ema50_h4
            rating = _calc_rating(h4_bullish, rsi_h1, volume_above_avg, near_support,
                                   _rr_ratio(entries[0].price, entries[-1].price * 0.95, tps[0].price))
            base_signal.signal_type = "FIRE_SALE"
            base_signal.rating = rating
            base_signal.entries = entries
            base_signal.take_profits = tps
            base_signal.cancel_condition = f"H4 закрытие ниже {round(ema200_h4, 6)}"
            base_signal.comment = "Высокая вероятность интересного добора. Ждать сетку."
            return base_signal
        else:
            base_signal.comment = "Падение есть, но H4 сломан или нет поддержки. Ждём."
            return base_signal

    # 9. BUY WATCH check
    if not h4_bullish:
        base_signal.comment = "H4 не бычий. Нет сетапа."
        return base_signal

    near_ema50_h1 = is_near(current_price, ema50_h1, 3.0)
    price_dist = abs(price_distance_pct(current_price, ema50_h1))

    if not near_ema50_h1:
        base_signal.comment = f"Цена далеко от EMA50 H1 ({price_dist:.1f}%). Ждём откат."
        return base_signal

    if not (RSI_BUY_MIN <= rsi_h1 <= RSI_BUY_MAX):
        base_signal.comment = f"RSI H1 = {rsi_h1:.0f} — вне зоны входа [{RSI_BUY_MIN}–{RSI_BUY_MAX}]."
        return base_signal

    if not volume_above_avg:
        base_signal.comment = "Объём ниже среднего. Вход не подтверждён."
        return base_signal

    # Build grid
    entry1 = ema50_h1
    entries = _build_grid(entry1)
    tps = _build_tps(entry1)
    stop = entries[-1].price * 0.95
    rr = _rr_ratio(entry1, stop, tps[0].price)

    if rr < MIN_RR_RATIO:
        base_signal.comment = f"Риск/прибыль {rr:.1f} — ниже минимума 1:{MIN_RR_RATIO}."
        return base_signal

    near_support = is_near(current_price, ema50_h4, 5.0)
    rating = _calc_rating(h4_bullish, rsi_h1, volume_above_avg, near_support, rr)

    base_signal.signal_type = "BUY_WATCH"
    base_signal.rating = rating
    base_signal.entries = entries
    base_signal.take_profits = tps
    base_signal.cancel_condition = (
        f"H4 закрытие ниже EMA200 ({round(ema200_h4, 6)}) "
        f"или ниже Entry 3 на 5% ({round(entries[-1].price * 0.95, 6)})"
    )
    base_signal.comment = "Не покупать по рынку. Ждать откат к сетке."
    return base_signal
