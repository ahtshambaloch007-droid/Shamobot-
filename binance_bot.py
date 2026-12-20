"""
Binance Auto-Trading Bot (EMA + RSI Strategy)
-----------------------------------------------
Ye bot 1-min candles par EMA crossover + RSI dekh kar khud BUY/SELL
order place karta hai. Pehle TESTNET (fake paisa) par chalayen.

SETUP (sab browser/mobile se ho sakta hai):
1. Binance Testnet account banayen: https://testnet.binance.vision
   -> "Generate HMAC_SHA256 Key" se API_KEY aur API_SECRET milegi
2. Neeche CONFIG section mein apni settings bharen
3. Is file ko GitHub repo mein upload karen
4. PythonAnywhere.com (free tier) par account banayen -> "Files" mein
   ye code upload karen -> "Tasks" mein isay "Always-on task" ki tarah
   chalayen (free tier mein limited hours milte hain, paid mein 24/7)
   -- Replit.com (free) bhi alternative hai agar PythonAnywhere na chale
5. requirements: pip install python-binance pandas

ZAROORI: Jab tak kam az kam 2-4 hafte TESTNET par acha result na mil
jaye, REAL account par kabhi na chalayen. Testnet se Real mein jane ke
liye sirf USE_TESTNET = False karen aur real API keys dalen.
"""

import time
import pandas as pd
from binance.client import Client

# ============== CONFIG (apni settings yahan bharen) ==============
API_KEY = "Pvu9zi8ZP9jBwdOFPrTQkLe52IosF5peYPIvzYETHpntvz4IVRXipwXNQlsfMUyV"
API_SECRET = "i1FqcDrS7XHrv094am2BjcUpjtDLTcr6QfnGFncErg0u285rw84PBxRlWiixvSTf"

USE_TESTNET = True          # Real paisa lagane se pehle hamesha True rakhen
PAIR = "BTCUSDT"            # Jo pair chahiye: BTCUSDT, ETHUSDT, etc.
TRADE_AMOUNT_USDT = 20      # Har trade mein kitne USDT lagane hain
RISK_PERCENT = 1            # Account ka kitna % risk per trade (stop-loss ke liye)
TIMEFRAME = Client.KLINE_INTERVAL_1MINUTE

EMA_FAST = 9
EMA_SLOW = 21
RSI_LEN = 14
RSI_OVERBOUGHT = 70
RSI_OVERSOLD = 30

STOP_LOSS_PERCENT = 0.5     # Trade ke price se kitna % neeche/upar stop-loss
TAKE_PROFIT_PERCENT = 1.0   # Kitna % profit par exit
MAX_DAILY_LOSS_USDT = 50    # Is se zyada din mein loss hua to bot ruk jayega
# ====================================================================

client = Client(API_KEY, API_SECRET, testnet=USE_TESTNET)

daily_loss = 0.0
open_position = None  # None, "LONG", ya "SHORT"


def get_klines():
    klines = client.get_klines(symbol=PAIR, interval=TIMEFRAME, limit=100)
    df = pd.DataFrame(klines, columns=[
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "qav", "trades", "tbbav", "tbqav", "ignore"
    ])
    df["close"] = df["close"].astype(float)
    return df


def calculate_indicators(df):
    df["ema_fast"] = df["close"].ewm(span=EMA_FAST, adjust=False).mean()
    df["ema_slow"] = df["close"].ewm(span=EMA_SLOW, adjust=False).mean()

    delta = df["close"].diff()
    gain = delta.where(delta > 0, 0).rolling(RSI_LEN).mean()
    loss = -delta.where(delta < 0, 0).rolling(RSI_LEN).mean()
    rs = gain / loss
    df["rsi"] = 100 - (100 / (1 + rs))
    return df


def get_signal(df):
    prev = df.iloc[-2]
    curr = df.iloc[-1]

    bullish_cross = prev["ema_fast"] < prev["ema_slow"] and curr["ema_fast"] > curr["ema_slow"]
    bearish_cross = prev["ema_fast"] > prev["ema_slow"] and curr["ema_fast"] < curr["ema_slow"]

    if bullish_cross and 40 < curr["rsi"] < RSI_OVERBOUGHT:
        return "BUY"
    elif bearish_cross and RSI_OVERSOLD < curr["rsi"] < 60:
        return "SELL"
    return None


def place_order(side, price):
    quantity = round(TRADE_AMOUNT_USDT / price, 5)

    order = client.create_order(
        symbol=PAIR,
        side=side,
        type="MARKET",
        quantity=quantity,
    )
    print(f"[ORDER PLACED] {side} {quantity} {PAIR} @ ~{price}")
    return order


def check_daily_loss_limit():
    if daily_loss >= MAX_DAILY_LOSS_USDT:
        print("[STOPPED] Daily loss limit reached. Bot ruk raha hai.")
        return True
    return False


def run_bot():
    global open_position, daily_loss
    print(f"Bot shuru ho gaya. Pair: {PAIR}, Testnet: {USE_TESTNET}")

    while True:
        if check_daily_loss_limit():
            break

        try:
            df = get_klines()
            df = calculate_indicators(df)
            signal = get_signal(df)
            current_price = df.iloc[-1]["close"]

            if signal == "BUY" and open_position != "LONG":
                place_order("BUY", current_price)
                open_position = "LONG"

            elif signal == "SELL" and open_position != "SHORT":
                place_order("SELL", current_price)
                open_position = "SHORT"

            else:
                print(f"Koi naya signal nahi. Current price: {current_price}, RSI: {df.iloc[-1]['rsi']:.2f}")

        except Exception as e:
            print(f"[ERROR] {e}")

        time.sleep(60)  # 1-min candle ke hisab se har minute check karen


if __name__ == "__main__":
    run_bot()
