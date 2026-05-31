# 🤖 Alex Spot Scanner Bot

Telegram-бот для поиска спотовых возможностей на рынке криптовалют.

> Бот **не торгует**. Бот **не использует** API Secret.
> Только анализ и уведомления. Финальное решение — за тобой.

---

## Логика анализа

```
H4  →  определение тренда (EMA50 / EMA200 / RSI)
H1  →  поиск точки входа
Сетка  →  3 уровня набора позиции
TP  →  3 уровня фиксации прибыли
```

### Типы сигналов

| Сигнал | Когда |
|--------|-------|
| 🟢 BUY WATCH | H4 бычий + H1 откат к EMA50 + RSI 35–65 + объём |
| 🔥 OVERHEATED | RSI > 75 или рост > 12% или цена > EMA50 на 8%+ |
| 🚨 FIRE SALE | Падение > 8% + H4 структура цела + возле поддержки |
| ⬜ NO SETUP | Всё остальное |

---

## Быстрый старт

### 1. Клонировать / скопировать проект

```bash
cd spot_scanner_bot
```

### 2. Установить зависимости

```bash
pip install -r requirements.txt
```

### 3. Создать `.env`

```bash
cp .env.example .env
# открой .env и вставь TELEGRAM_TOKEN и TELEGRAM_CHAT_ID
```

**Как получить TELEGRAM_TOKEN:**
1. Открой [@BotFather](https://t.me/BotFather) в Telegram
2. `/newbot` → дай имя → получи токен

**Как получить TELEGRAM_CHAT_ID:**
1. Напиши своему боту любое сообщение
2. Открой: `https://api.telegram.org/bot<TOKEN>/getUpdates`
3. Найди `"chat": {"id": ...}` — это и есть твой ID

### 4. Запустить

```bash
python main.py
```

### 5. Открыть бота в Telegram

Нажми `/start` → появится главное меню.

---

## Структура проекта

```
spot_scanner_bot/
├── main.py          # Точка входа
├── config.py        # Все настройки и константы
├── exchange.py      # Адаптер биржи (ccxt, read-only)
├── indicators.py    # Расчёт EMA, RSI, Volume SMA
├── strategy.py      # Основная логика: BUY_WATCH / OVERHEATED / FIRE_SALE
├── formatter.py     # Форматирование сообщений для Telegram
├── storage.py       # История сигналов, антиспам (JSON)
├── telegram_bot.py  # Хендлеры, меню, авто-сканирование
├── requirements.txt
├── .env.example
└── data/            # Создаётся автоматически
    ├── signals.json
    └── bot.log
```

---

## Настройки (через .env)

| Параметр | По умолчанию | Описание |
|----------|--------------|----------|
| `TELEGRAM_TOKEN` | — | Токен бота (обязательно) |
| `TELEGRAM_CHAT_ID` | — | ID чата для автосигналов (обязательно) |
| `EXCHANGE_ID` | `bybit` | Биржа: `bybit`, `binance`, `okx` |
| `SCAN_INTERVAL_MINUTES` | `30` | Интервал автосканирования (мин) |
| `SIGNAL_COOLDOWN_HOURS` | `4` | Антиспам — повтор не раньше N часов |

---

## Добавление биржи

В `exchange.py` в словарь `exchange_map`:

```python
"binance": ccxt.binance,
"okx": ccxt.okx,
# hyperliquid: ccxt.hyperliquid  # когда ccxt добавит поддержку
```

Затем в `.env`:
```
EXCHANGE_ID=binance
```

---

## Монеты

Все монеты задаются в `config.py`:

```python
WATCHLIST = ["HYPE/USDT", "FET/USDT", ...]
FAVORITES = ["HYPE/USDT", "FET/USDT", ...]  # подмножество для ❤️ Favorites
```

---

## Антиспам

Один и тот же тип сигнала по одной монете не отправляется чаще раз в `SIGNAL_COOLDOWN_HOURS` (по умолчанию 4 часа).

---

## Анти-шлак фильтр

Сигнал не выдаётся если:
- объём за 24ч < $50M
- спред > 1%
- недостаточно исторических данных

---

## Главное правило

Бот никогда не пишет **ПОКУПАЙ** или **СРОЧНО ВХОДИ**.  
Только: **BUY WATCH · OVERHEATED · FIRE SALE · NO SETUP**.  
**Решение всегда за тобой.**
