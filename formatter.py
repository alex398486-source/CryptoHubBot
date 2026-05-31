"""
Format Signal objects into Telegram-ready messages.
"""
from strategy import Signal


STARS = {1: "⭐☆☆☆☆", 2: "⭐⭐☆☆☆", 3: "⭐⭐⭐☆☆", 4: "⭐⭐⭐⭐☆", 5: "⭐⭐⭐⭐⭐"}


def _stars(n: int) -> str:
    return STARS.get(n, "⭐☆☆☆☆")


def _fmt_price(p: float) -> str:
    """Smart price formatting."""
    if p == 0:
        return "—"
    if p >= 1000:
        return f"{p:,.2f}"
    if p >= 1:
        return f"{p:.4f}"
    if p >= 0.01:
        return f"{p:.5f}"
    return f"{p:.8f}"


def _symbol_name(symbol: str) -> str:
    return symbol.replace("/USDT", "")


def format_buy_watch(s: Signal) -> str:
    name = _symbol_name(s.symbol)
    lines = [
        f"🟢 *BUY WATCH — {name}/USDT*",
        "",
        f"Цена сейчас: `{_fmt_price(s.current_price)}`",
        "",
        f"Рейтинг: {_stars(s.rating)}",
        "",
        f"*H4:* {s.h4_trend}",
        f"EMA50 {'>' if s.h4_ema_fast > s.h4_ema_slow else '<'} EMA200",
        "",
        f"*H1:* Откат к EMA50",
        f"RSI: `{s.h1_rsi}`",
        "",
        "📥 *Сетка входа*",
    ]
    for i, e in enumerate(s.entries, 1):
        num = ["1️⃣", "2️⃣", "3️⃣"][i - 1]
        lines.append(f"{num} `{_fmt_price(e.price)}` — {e.allocation_pct}%")

    lines += ["", "🎯 *Фиксация*"]
    for i, tp in enumerate(s.take_profits, 1):
        num = ["1️⃣", "2️⃣", "3️⃣"][i - 1]
        lines.append(f"TP{i}: `{_fmt_price(tp.price)}` — {tp.allocation_pct}%")

    lines += [
        "",
        f"❌ *Отмена идеи*",
        f"`{s.cancel_condition}`",
        "",
        f"💬 _{s.comment}_",
    ]
    return "\n".join(lines)


def format_overheated(s: Signal) -> str:
    name = _symbol_name(s.symbol)
    lines = [
        f"🔥 *OVERHEATED — {name}*",
        "",
        f"Изменение за сутки: `{s.change_24h_pct:+.1f}%`",
        f"RSI: `{s.h1_rsi}`",
        "",
        "Цена слишком далеко от EMA50",
        "",
        "📋 *План ожидания*",
    ]
    for i, lvl in enumerate(s.wait_levels, 1):
        num = ["1️⃣", "2️⃣", "3️⃣"][i - 1]
        lines.append(f"{num} `{_fmt_price(lvl)}`")

    lines += [
        "",
        f"💬 _{s.comment}_",
    ]
    return "\n".join(lines)


def format_fire_sale(s: Signal) -> str:
    name = _symbol_name(s.symbol)
    lines = [
        f"🚨 *FIRE SALE — {name}*",
        "",
        f"Падение: `{s.change_24h_pct:.1f}%`",
        f"Цена пришла к EMA50 H4",
        f"RSI: `{s.h1_rsi}`",
        "",
        "📥 *Сетка*",
    ]
    for i, e in enumerate(s.entries, 1):
        num = ["1️⃣", "2️⃣", "3️⃣"][i - 1]
        lines.append(f"{num} `{_fmt_price(e.price)}`")

    lines += [
        "",
        f"Вероятность: {_stars(s.rating)}",
        "",
        f"❌ *Отмена идеи*",
        f"`{s.cancel_condition}`",
        "",
        f"💬 _{s.comment}_",
    ]
    return "\n".join(lines)


def format_no_setup(s: Signal) -> str:
    name = _symbol_name(s.symbol)
    lines = [
        f"⬜ *NO SETUP — {name}*",
        "",
        f"Цена: `{_fmt_price(s.current_price)}`",
    ]
    if s.comment:
        lines += ["", f"_{s.comment}_"]
    return "\n".join(lines)


def format_signal(s: Signal) -> str | None:
    """Return formatted message. Returns None for NO_SETUP/ERROR (no send)."""
    if s.signal_type == "BUY_WATCH":
        return format_buy_watch(s)
    if s.signal_type == "OVERHEATED":
        return format_overheated(s)
    if s.signal_type == "FIRE_SALE":
        return format_fire_sale(s)
    return None


def format_greed_index(index: int, btc_rsi: float, pct_above_ema: float) -> str:
    if index >= 75:
        emoji = "🤑"
        label = "ЖАДНОСТЬ"
        comment = "Алекс опять хочет купить всё подряд, потому что лежат свободные USDC."
    elif index >= 50:
        emoji = "😐"
        label = "НЕЙТРАЛЬНО"
        comment = "Рынок в раздумьях. Смотри сетки, не торопись."
    elif index >= 25:
        emoji = "😰"
        label = "СТРАХ"
        comment = "На рынке паника. Самое время смотреть сетки."
    else:
        emoji = "💀"
        label = "ЭКСТРЕМАЛЬНЫЙ СТРАХ"
        comment = "Дно ищут все. Возможно, оно уже рядом."

    lines = [
        f"{emoji} *Индекс жадности Алекса*",
        "",
        f"`{index}/100` — *{label}*",
        "",
        f"BTC RSI: `{btc_rsi:.0f}`",
        f"Монет выше EMA50: `{pct_above_ema:.0f}%`",
        "",
        f"💬 _{comment}_",
    ]
    return "\n".join(lines)


def format_weekly_report(signals: list, best_symbol: str,
                          best_pct: float, total: int) -> str:
    lines = [
        "📊 *Итоги недели*",
        "",
        f"Лучший сетап: *{best_symbol}*",
        f"Доходность: `+{best_pct:.1f}%`",
        f"Количество сигналов: `{total}`",
    ]
    if signals:
        top = max(signals, key=lambda s: s.rating)
        lines += [
            "",
            f"Лучший сигнал: *{_symbol_name(top.symbol)}* {STARS.get(top.rating, '')}",
        ]
    return "\n".join(lines)
