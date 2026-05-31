"""
Telegram bot — handlers, menus, auto-scan scheduler.
"""
import asyncio
import logging
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ContextTypes,
)
from telegram.constants import ParseMode

from config import (
    TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, WATCHLIST, FAVORITES,
    SCAN_INTERVAL_MINUTES,
)
from strategy import analyze_symbol, Signal
from formatter import (
    format_signal, format_overheated, format_fire_sale,
    format_no_setup, format_greed_index, format_weekly_report,
)
from storage import can_send_signal, mark_signal_sent, get_recent_signals, get_weekly_signals

logger = logging.getLogger(__name__)


# ─── Greed Index ──────────────────────────────────────────────────────────────

def calc_greed_index(signals: list[Signal]) -> tuple[int, float, float]:
    """
    Simple greed index based on:
    - average RSI of all scanned symbols
    - % of symbols above EMA50
    """
    if not signals:
        return 50, 50.0, 50.0

    rsi_values = [s.h1_rsi for s in signals if s.h1_rsi > 0]
    avg_rsi = sum(rsi_values) / len(rsi_values) if rsi_values else 50.0

    above_ema = sum(
        1 for s in signals
        if s.current_price > s.h1_ema_fast > 0
    )
    pct_above = (above_ema / len(signals)) * 100 if signals else 50.0

    # Combine: 60% RSI weight, 40% pct above EMA50
    raw = (avg_rsi * 0.6) + (pct_above * 0.4)
    index = max(0, min(100, int(raw)))
    return index, avg_rsi, pct_above


# ─── Scan runner ──────────────────────────────────────────────────────────────

async def run_scan(symbols: list[str], send_fn, only_actionable: bool = True) -> list[Signal]:
    """Scan symbols, optionally send actionable signals."""
    results = []
    for sym in symbols:
        try:
            sig = await asyncio.get_event_loop().run_in_executor(None, analyze_symbol, sym)
            results.append(sig)

            if sig.signal_type in ("BUY_WATCH", "OVERHEATED", "FIRE_SALE"):
                if only_actionable and not can_send_signal(sym, sig.signal_type):
                    logger.info(f"[anti-spam] Skipping {sym} {sig.signal_type}")
                    continue

                msg = format_signal(sig)
                if msg:
                    await send_fn(msg)
                    mark_signal_sent(sym, sig.signal_type, {
                        "price": sig.current_price,
                        "rating": sig.rating,
                    })
        except Exception as e:
            logger.error(f"Error scanning {sym}: {e}")
    return results


# ─── Keyboards ────────────────────────────────────────────────────────────────

def main_menu_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔍 Сканировать сейчас", callback_data="scan_all")],
        [InlineKeyboardButton("❤️ Favorites", callback_data="scan_favorites"),
         InlineKeyboardButton("🚨 Fire Sale", callback_data="fire_sale")],
        [InlineKeyboardButton("🔥 Overheated", callback_data="overheated"),
         InlineKeyboardButton("📊 Последние сигналы", callback_data="recent")],
        [InlineKeyboardButton("🤖 Индекс жадности", callback_data="greed"),
         InlineKeyboardButton("📋 Отчёт недели", callback_data="weekly")],
        [InlineKeyboardButton("📈 Watchlist", callback_data="watchlist"),
         InlineKeyboardButton("⚙️ Настройки", callback_data="settings")],
    ])


# ─── Handlers ─────────────────────────────────────────────────────────────────

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 *Alex Spot Scanner Bot*\n\nВыбери действие:",
        reply_markup=main_menu_keyboard(),
        parse_mode=ParseMode.MARKDOWN,
    )


async def button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = query.message.chat_id

    async def send(msg: str):
        await ctx.bot.send_message(chat_id=chat_id, text=msg, parse_mode=ParseMode.MARKDOWN)

    data = query.data

    # ── Scan all ──
    if data == "scan_all":
        await send("⏳ Сканирую все монеты...")
        results = await run_scan(WATCHLIST, send, only_actionable=False)
        actionable = [s for s in results if s.signal_type in ("BUY_WATCH", "OVERHEATED", "FIRE_SALE")]
        if not actionable:
            await send("✅ Сканирование завершено.\nАктивных сетапов не найдено. *NO SETUP* на всех монетах.")
        else:
            await send(f"✅ Найдено сетапов: *{len(actionable)}*")
        await query.message.reply_text("Главное меню:", reply_markup=main_menu_keyboard())

    # ── Favorites ──
    elif data == "scan_favorites":
        await send("❤️ Сканирую Favorites...")
        results = await run_scan(FAVORITES, send, only_actionable=False)
        actionable = [s for s in results if s.signal_type in ("BUY_WATCH", "OVERHEATED", "FIRE_SALE")]
        if not actionable:
            await send("✅ Favorites — активных сетапов нет.")
        await query.message.reply_text("Главное меню:", reply_markup=main_menu_keyboard())

    # ── Fire Sale only ──
    elif data == "fire_sale":
        await send("🚨 Ищу Fire Sale...")
        results = await run_scan(WATCHLIST, send, only_actionable=False)
        fs = [s for s in results if s.signal_type == "FIRE_SALE"]
        if not fs:
            await send("Нет активных Fire Sale сигналов прямо сейчас.")
        await query.message.reply_text("Главное меню:", reply_markup=main_menu_keyboard())

    # ── Overheated only ──
    elif data == "overheated":
        await send("🔥 Проверяю перегретые монеты...")
        results = await run_scan(WATCHLIST, send, only_actionable=False)
        oh = [s for s in results if s.signal_type == "OVERHEATED"]
        if not oh:
            await send("Перегретых монет не найдено.")
        await query.message.reply_text("Главное меню:", reply_markup=main_menu_keyboard())

    # ── Recent signals ──
    elif data == "recent":
        sigs = get_recent_signals(hours=24)
        if not sigs:
            await send("За последние 24ч сигналов не было.")
        else:
            lines = ["📊 *Последние сигналы (24ч):*", ""]
            for s in sigs[-10:]:
                ts = datetime.fromisoformat(s["timestamp"]).strftime("%H:%M")
                lines.append(f"`{ts}` — {s['symbol'].replace('/USDT','')} — {s['type']}")
            await send("\n".join(lines))
        await query.message.reply_text("Главное меню:", reply_markup=main_menu_keyboard())

    # ── Greed index ──
    elif data == "greed":
        await send("⏳ Считаю индекс жадности...")
        results = []
        for sym in WATCHLIST:
            sig = await asyncio.get_event_loop().run_in_executor(None, analyze_symbol, sym)
            results.append(sig)
        idx, btc_rsi, pct_above = calc_greed_index(results)
        await send(format_greed_index(idx, btc_rsi, pct_above))
        await query.message.reply_text("Главное меню:", reply_markup=main_menu_keyboard())

    # ── Weekly report ──
    elif data == "weekly":
        sigs = get_weekly_signals()
        # Mock best performance — real tracking requires price follow-up
        await send(format_weekly_report([], "—", 0.0, len(sigs)))
        await query.message.reply_text("Главное меню:", reply_markup=main_menu_keyboard())

    # ── Watchlist ──
    elif data == "watchlist":
        lines = ["📈 *Watchlist:*", ""]
        for s in WATCHLIST:
            fav = "❤️ " if s in FAVORITES else "   "
            lines.append(f"{fav}`{s}`")
        await send("\n".join(lines))
        await query.message.reply_text("Главное меню:", reply_markup=main_menu_keyboard())

    # ── Settings ──
    elif data == "settings":
        msg = (
            "⚙️ *Настройки*\n\n"
            f"Биржа: `{__import__('config').EXCHANGE_ID}`\n"
            f"Интервал сканирования: `{SCAN_INTERVAL_MINUTES} мин`\n"
            f"Антиспам: `{__import__('config').SIGNAL_COOLDOWN_HOURS} ч`\n"
            f"Монет в списке: `{len(WATCHLIST)}`\n\n"
            "Изменить через `.env` файл и перезапуск."
        )
        await send(msg)
        await query.message.reply_text("Главное меню:", reply_markup=main_menu_keyboard())


# ─── Auto-scan job ─────────────────────────────────────────────────────────────

async def auto_scan_job(ctx: ContextTypes.DEFAULT_TYPE):
    """Scheduled job: scan all symbols and send actionable signals."""
    logger.info("Auto-scan triggered")

    async def send(msg: str):
        await ctx.bot.send_message(
            chat_id=TELEGRAM_CHAT_ID,
            text=msg,
            parse_mode=ParseMode.MARKDOWN,
        )

    await run_scan(WATCHLIST, send, only_actionable=True)


# ─── Weekly report job ─────────────────────────────────────────────────────────

async def weekly_report_job(ctx: ContextTypes.DEFAULT_TYPE):
    """Send weekly summary every Sunday."""
    sigs = get_weekly_signals()
    msg = format_weekly_report([], "—", 0.0, len(sigs))
    await ctx.bot.send_message(
        chat_id=TELEGRAM_CHAT_ID,
        text=msg,
        parse_mode=ParseMode.MARKDOWN,
    )


# ─── App builder ──────────────────────────────────────────────────────────────

def build_app() -> Application:
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button))

    # Auto-scan every N minutes
    interval_seconds = SCAN_INTERVAL_MINUTES * 60
    app.job_queue.run_repeating(auto_scan_job, interval=interval_seconds, first=60)

    # Weekly report every Sunday at 20:00
    app.job_queue.run_daily(
        weekly_report_job,
        time=__import__("datetime").time(hour=20, minute=0),
        days=(6,),  # Sunday
    )

    return app
