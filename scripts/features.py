"""Feature computation. Formulas are in FEATURES.md.
js/features.js must produce identical numbers within 1e-9.
"""
import math
import statistics
from datetime import datetime, timezone


def closes(candles):
    return [c["c"] for c in candles]


def returns(series):
    return [(series[i] - series[i - 1]) / series[i - 1] for i in range(1, len(series))]


def rsi(series, period=14):
    if len(series) < period + 1:
        return 50.0
    diffs = [series[i] - series[i - 1] for i in range(1, len(series))]
    window = diffs[-period:]
    avg_gain = sum(d for d in window if d > 0) / period
    avg_loss = sum(-d for d in window if d < 0) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def ema(values, period):
    if not values:
        return 0.0
    k = 2.0 / (period + 1)
    e = values[0]
    for v in values[1:]:
        e = v * k + e * (1 - k)
    return e


def stdev(values):
    if len(values) < 2:
        return 0.0
    return statistics.stdev(values)


def sharp_move_sigma(ret_5m):
    return stdev(ret_5m[-576:]) if len(ret_5m) >= 576 else stdev(ret_5m)


def sharp_move_15m(ret_5m):
    if len(ret_5m) < 6:
        return 0.0
    s = sharp_move_sigma(ret_5m)
    if s <= 0:
        return 0.0
    return sum(ret_5m[-3:]) / s


def sharp_move_30m(ret_5m):
    if len(ret_5m) < 6:
        return 0.0
    s = sharp_move_sigma(ret_5m)
    if s <= 0:
        return 0.0
    return sum(ret_5m[-6:]) / s


def compute_features(candles_5m, candles_1h):
    c5 = closes(candles_5m)
    c1h = closes(candles_1h)
    if len(c5) < 30:
        return {}
    r5 = returns(c5)
    r1h = returns(c1h) if len(c1h) >= 2 else []

    f = {}
    # Returns
    f["ret_5m"] = r5[-1] if r5 else 0.0
    f["ret_15m"] = (c5[-1] - c5[-4]) / c5[-4] if len(c5) >= 4 else 0.0
    f["ret_60m"] = (c5[-1] - c5[-13]) / c5[-13] if len(c5) >= 13 else 0.0
    f["ret_240m"] = (c5[-1] - c5[-49]) / c5[-49] if len(c5) >= 49 else 0.0
    f["ret_1h"] = r1h[-1] if r1h else 0.0

    # RSI
    f["rsi_5m"] = rsi(c5, 14)
    f["rsi_1h"] = rsi(c1h, 14) if len(c1h) >= 15 else 50.0

    # 24h VWAP distance
    if len(candles_5m) >= 288:
        w = candles_5m[-288:]
        pv = sum(c["c"] * c["v"] for c in w)
        v = sum(c["v"] for c in w)
        vwap = pv / v if v > 0 else w[-1]["c"]
        f["dist_vwap_24h"] = (w[-1]["c"] - vwap) / vwap
    else:
        f["dist_vwap_24h"] = 0.0

    # EMA cross state
    e9 = ema(c5[-50:], 9) if len(c5) >= 50 else c5[-1]
    e21 = ema(c5[-50:], 21) if len(c5) >= 50 else c5[-1]
    f["ema9_21_5m"] = (e9 - e21) / c5[-1] if c5[-1] > 0 else 0.0
    if len(c1h) >= 30:
        e9h = ema(c1h[-30:], 9)
        e21h = ema(c1h[-30:], 21)
        f["ema9_21_1h"] = (e9h - e21h) / c1h[-1] if c1h[-1] > 0 else 0.0
    else:
        f["ema9_21_1h"] = 0.0

    # Bollinger %B (20-period, 2σ)
    if len(c5) >= 20:
        w = c5[-20:]
        mid = sum(w) / 20
        sd = stdev(w)
        upper = mid + 2 * sd
        lower = mid - 2 * sd
        f["bb_pct_b"] = (c5[-1] - lower) / (upper - lower) if upper > lower else 0.5
    else:
        f["bb_pct_b"] = 0.5

    # Realized vol ratio (4h / 24h)
    if len(r5) >= 288:
        short_vol = stdev(r5[-48:])
        long_vol = stdev(r5[-288:])
        f["vol_ratio"] = short_vol / long_vol if long_vol > 0 else 1.0
    else:
        f["vol_ratio"] = 1.0

    # Sharp move
    f["sharp_15m_sigma"] = sharp_move_15m(r5)
    f["sharp_30m_sigma"] = sharp_move_30m(r5)

    # Candle structure
    last = candles_5m[-1]
    wick_top = last["h"] - max(last["o"], last["c"])
    wick_bot = min(last["o"], last["c"]) - last["l"]
    total_range = last["h"] - last["l"]
    f["wick_ratio"] = (wick_top + wick_bot) / total_range if total_range > 0 else 0.0

    # Consecutive same-color candles (last 20 max)
    streak = 0
    last_dir = None
    for c in reversed(candles_5m[-20:]):
        d = 1 if c["c"] > c["o"] else -1 if c["c"] < c["o"] else 0
        if last_dir is None:
            last_dir = d
            streak = 1 if d != 0 else 0
        elif d == last_dir:
            streak += 1
        else:
            break
    f["candle_streak"] = streak * (1 if last_dir == 1 else -1 if last_dir == -1 else 0)

    # Volume spike
    if len(candles_5m) >= 21:
        avg_v = sum(c["v"] for c in candles_5m[-21:-1]) / 20
        f["volume_spike"] = last["v"] / avg_v if avg_v > 0 else 1.0
    else:
        f["volume_spike"] = 1.0

    # Distance to intraday high/low
    if len(candles_5m) >= 288:
        day = candles_5m[-288:]
        hi = max(c["h"] for c in day)
        lo = min(c["l"] for c in day)
        price = c5[-1]
        f["dist_day_high"] = (hi - price) / price if price > 0 else 0.0
        f["dist_day_low"] = (price - lo) / price if price > 0 else 0.0
    else:
        f["dist_day_high"] = 0.0
        f["dist_day_low"] = 0.0

    # Time features (UTC)
    dt = datetime.fromtimestamp(last["ts"] / 1000, tz=timezone.utc)
    hour = dt.hour
    dow = dt.weekday()  # Mon=0..Sun=6
    f["hour_sin"] = math.sin(2 * math.pi * hour / 24)
    f["hour_cos"] = math.cos(2 * math.pi * hour / 24)
    f["dow"] = float(dow)

    return f
