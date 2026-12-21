"""Data pipeline: collect / backfill / health.
No third-party dependencies — urllib only, so Actions runners work out of the box.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "config.json").read_text())
SOURCES = json.loads((ROOT / "sources.json").read_text())
DATA = ROOT / "data"


def _http(url, method="GET", body=None, timeout=15):
    req = urllib.request.Request(url, method=method)
    req.add_header("User-Agent", "kakacan-signal/1.0")
    if body is not None:
        req.data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def okx_candles(symbol, tf="5m", limit=100, after=None):
    if after:
        url = (f"https://www.okx.com/api/v5/market/history-candles?"
               f"instId={symbol}&bar={tf}&limit={limit}&after={after}")
    else:
        url = (f"https://www.okx.com/api/v5/market/candles?"
               f"instId={symbol}&bar={tf}&limit={limit}")
    r = _http(url)
    if r.get("code") != "0":
        raise RuntimeError(r.get("msg", "okx error"))
    return sorted(
        ({"ts": int(c[0]), "o": float(c[1]), "h": float(c[2]),
          "l": float(c[3]), "c": float(c[4]), "v": float(c[5])}
         for c in r["data"]),
        key=lambda x: x["ts"],
    )


def kraken_candles(symbol, tf="5m", limit=720):
    interval = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240}[tf]
    url = f"https://api.kraken.com/0/public/OHLC?pair={symbol}&interval={interval}"
    r = _http(url)
    if r.get("error"):
        raise RuntimeError(str(r["error"]))
    result = r["result"]
    key = next(k for k in result if k != "last")
    rows = result[key][-limit:]
    return [
        {"ts": int(row[0]) * 1000, "o": float(row[1]), "h": float(row[2]),
         "l": float(row[3]), "c": float(row[4]), "v": float(row[6])}
        for row in rows
    ]


def coinbase_candles(symbol, tf="5m", limit=300):
    gran = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400}[tf]
    url = f"https://api.exchange.coinbase.com/products/{symbol}/candles?granularity={gran}"
    r = _http(url)
    # Coinbase row: [time, LOW, HIGH, OPEN, CLOSE, volume]
    return sorted(
        ({"ts": int(row[0]) * 1000, "o": float(row[3]), "h": float(row[2]),
          "l": float(row[1]), "c": float(row[4]), "v": float(row[5])}
         for row in r[:limit]),
        key=lambda x: x["ts"],
    )


def hyperliquid_candles(symbol, tf="5m", start_time=None, end_time=None):
    now_ms = int(time.time() * 1000)
    end_time = end_time or now_ms
    start_time = start_time or end_time - 3 * 24 * 3600 * 1000
    body = {"type": "candleSnapshot",
            "req": {"coin": symbol, "interval": tf,
                    "startTime": start_time, "endTime": end_time}}
    r = _http("https://api.hyperliquid.xyz/info", method="POST", body=body)
    return sorted(
        ({"ts": int(row["t"]), "o": float(row["o"]), "h": float(row["h"]),
          "l": float(row["l"]), "c": float(row["c"]), "v": float(row["v"])}
         for row in r),
        key=lambda x: x["ts"],
    )


def bitfinex_candles(symbol, tf="5m", limit=100):
    url = (f"https://api-pub.bitfinex.com/v2/candles/"
           f"trade:{tf}:{symbol}/hist?limit={limit}")
    r = _http(url)
    # Bitfinex row: [MTS, OPEN, HIGH, LOW, CLOSE, VOLUME]
    return sorted(
        ({"ts": int(row[0]), "o": float(row[1]), "h": float(row[2]),
          "l": float(row[3]), "c": float(row[4]), "v": float(row[5])}
         for row in r),
        key=lambda x: x["ts"],
    )


FETCHERS = {
    "okx": okx_candles,
    "kraken": kraken_candles,
    "coinbase": coinbase_candles,
    "hyperliquid": hyperliquid_candles,
    "bitfinex": bitfinex_candles,
}


def _record_health(coin, kind, source, ok, err=None):
    p = DATA / "_health" / f"{coin}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    h = {}
    if p.exists():
        try:
            h = json.loads(p.read_text())
        except Exception:
            h = {}
    key = f"{kind}:{source}"
    prev = h.get(key, {})
    now_iso = datetime.now(timezone.utc).isoformat()
    h[key] = {
        "ok": ok,
        "last_ok": now_iso if ok else prev.get("last_ok"),
        "last_attempt": now_iso,
        "last_error": None if ok else str(err)[:200],
        "success_streak": (prev.get("success_streak", 0) + 1) if ok else 0,
    }
    p.write_text(json.dumps(h, indent=2))


def save_candles(coin, candles, tf):
    if not candles:
        return 0
    by_day = {}
    for c in candles:
        day = datetime.fromtimestamp(c["ts"] / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        by_day.setdefault(day, []).append(c)
    saved = 0
    for day, rows in by_day.items():
        path = DATA / coin / f"candles_{tf}" / f"{day}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        existing = set()
        if path.exists():
            for line in path.read_text().splitlines():
                try:
                    existing.add(json.loads(line)["ts"])
                except Exception:
                    pass
        with path.open("a") as f:
            for r in rows:
                if r["ts"] not in existing:
                    f.write(json.dumps(r, separators=(",", ":")) + "\n")
                    saved += 1
    return saved


def collect_coin(coin, tf):
    for src in SOURCES["coins"][coin]["candles"]:
        try:
            candles = FETCHERS[src["source"]](src["symbol"], tf=tf)
            saved = save_candles(coin, candles, tf)
            _record_health(coin, "candles", src["source"], True)
            print(f"  {coin} {tf} via {src['source']}: {len(candles)} fetched, {saved} new")
            return True
        except Exception as e:
            _record_health(coin, "candles", src["source"], False, e)
            print(f"  {coin} {tf} via {src['source']}: FAIL {e}")
    return False


def cmd_collect():
    for coin in CONFIG["coins"]:
        print(f"collect {coin}")
        for tf in CONFIG["timeframes"]:
            collect_coin(coin, tf)
        time.sleep(0.3)


def cmd_health():
    out = {}
    for coin in CONFIG["coins"]:
        out[coin] = {}
        for src in SOURCES["coins"][coin]["candles"]:
            try:
                candles = FETCHERS[src["source"]](src["symbol"], tf="5m")
                out[coin][src["source"]] = {"ok": True, "count": len(candles)}
            except Exception as e:
                out[coin][src["source"]] = {"ok": False, "error": str(e)[:200]}
            time.sleep(0.3)
    print(json.dumps(out, indent=2))


def cmd_backfill():
    days = int(os.environ.get("BACKFILL_DAYS", "30"))
    for coin in CONFIG["coins"]:
        print(f"backfill {coin}")
        for src in SOURCES["coins"][coin]["candles"]:
            if src["source"] != "okx":
                continue
            symbol = src["symbol"]
            oldest_ts = int((time.time() - days * 86400) * 1000)
            after = None
            total = 0
            for page in range(400):  # ~400*100 = 40,000 candles max
                try:
                    candles = okx_candles(symbol, tf="5m", limit=100, after=after)
                except Exception as e:
                    print(f"  {coin} {symbol}: stop ({e})")
                    break
                if not candles:
                    break
                min_ts = min(c["ts"] for c in candles)
                if min_ts < oldest_ts:
                    candles = [c for c in candles if c["ts"] >= oldest_ts]
                    total += save_candles(coin, candles, "5m")
                    break
                total += save_candles(coin, candles, "5m")
                after = str(min_ts)
                time.sleep(0.4)
            print(f"  {coin}: {total} new 5m candles")
            break  # only first OKX source per coin


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "collect"
    if cmd == "collect":
        cmd_collect()
    elif cmd == "health":
        cmd_health()
    elif cmd == "backfill":
        cmd_backfill()
    else:
        print(f"unknown command: {cmd}")
        sys.exit(1)
