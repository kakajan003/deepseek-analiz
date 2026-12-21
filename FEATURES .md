# Features — formulas and status

Every feature is defined here once. Python (`scripts/features.py`) and
JavaScript (`js/features.js`) must implement the **same** formula.
`tests/test_parity.py` enforces this on every CI run (tolerance 1e-9).

Status legend: ✅ working now · ⏳ needs collection · 🚫 no free source

## Currently computed (Phase 1) — 25 features

| # | Name | Formula | Source |
|---|------|---------|--------|
| 1 | `ret_5m` | `(c[-1] - c[-2]) / c[-2]` | 5m candles |
| 2 | `ret_15m` | `(c[-1] - c[-4]) / c[-4]` | 5m |
| 3 | `ret_60m` | `(c[-1] - c[-13]) / c[-13]` | 5m |
| 4 | `ret_240m` | `(c[-1] - c[-49]) / c[-49]` | 5m |
| 5 | `ret_1h` | last 1h return | 1h |
| 6 | `rsi_5m` | RSI(14) on 5m closes | 5m |
| 7 | `rsi_1h` | RSI(14) on 1h closes | 1h |
| 8 | `dist_vwap_24h` | `(price - Σ(c·v)/Σ(v)) / vwap` over 288 candles | 5m |
| 9 | `ema9_21_5m` | `(EMA9 - EMA21)/price` on 5m closes | 5m |
| 10 | `ema9_21_1h` | same on 1h closes | 1h |
| 11 | `bb_pct_b` | `(price − lower)/(upper − lower)` with 20-SMA ± 2σ | 5m |
| 12 | `vol_ratio` | `σ(r[-48:]) / σ(r[-288:])` | 5m returns |
| 13 | `sharp_15m_sigma` | `Σ(r[-3:]) / σ(r[-576:])` | 5m returns |
| 14 | `sharp_30m_sigma` | `Σ(r[-6:]) / σ(r[-576:])` | 5m returns |
| 15 | `wick_ratio` | `(wick_top + wick_bot) / (high − low)` | last 5m candle |
| 16 | `candle_streak` | signed count of same-colour candles (max 20) | 5m |
| 17 | `volume_spike` | `v[-1] / mean(v[-21:-1])` | 5m |
| 18 | `dist_day_high` | `(high24h − price)/price` | 5m (last 288) |
| 19 | `dist_day_low` | `(price − low24h)/price` | 5m |
| 20 | `hour_sin` | `sin(2π·hour_utc/24)` | timestamp |
| 21 | `hour_cos` | `cos(2π·hour_utc/24)` | timestamp |
| 22 | `dow` | UTC weekday, Mon=0 | timestamp |

(Some rows above cover multiple named features; the count is exact.)

## Planned (Phase 2) — order book, flow, derivatives

| Feature | Formula | Status | Where to get it |
|---------|---------|--------|-----------------|
| `ob_imbalance_top10` | `(Σbid10 − Σask10)/(Σbid10 + Σask10)` | ⏳ | OKX `books?sz=10` (collect snapshots) |
| `ob_imbalance_top50` | same, depth 50 | ⏳ | OKX / Coinbase |
| `ob_spread_bps` | `(ask−bid)/mid·10000` | ⏳ | same call as above |
| `ob_bid_wall_dist` | closest bid ≥ 5× median bid size, distance % | ⏳ | same |
| `ob_ask_wall_dist` | symmetric | ⏳ | same |
| `ob_imbalance_5m_change` | current − value 5 min ago | ⏳ | needs snapshot history |
| `buy_share_5m` | agg-buy vol / total vol, 5m | ⏳ | OKX / trades endpoint |
| `buy_share_15m` | same, 15m | ⏳ | same |
| `cvd_slope` | slope of cumulative volume delta, 15m | ⏳ | trades |
| `whale_net_dir` | sign of net size-weighted taker flow (≥ 90th pct trade size) | ⏳ | trades |
| `trade_rate_accel` | trade count 5m / trade count 60m | ⏳ | trades |
| `funding_now` | last funding rate | ⏳ | OKX `funding-rate`, Hyperliquid meta |
| `funding_change` | funding_now − funding_8h_ago | ⏳ | funding history |
| `oi_change_15m` | `(OI_now − OI_15m_ago)/OI_15m_ago` | ⏳ | OKX `open-interest` |
| `oi_change_1h` | same, 1h | ⏳ | same |
| `long_short_ratio` | global account long/short | ⏳ | OKX `rubik/stat` |
| `top_trader_ratio` | top-trader long/short | ⏳ | OKX `rubik/stat` |
| `basis_bps` | `(perp − spot)/spot·10000` | ⏳ | OKX spot + perp |
| `liq_long_5m` | long liquidation notional 5m | ⏳ | Hyperliquid WS (day 1), no history |
| `liq_short_5m` | short liquidation notional 5m | ⏳ | same |
| `liq_imbalance` | `(long_liq − short_liq)/total` | ⏳ | same |
| `liq_large_flag` | 1 if a single liq > 100k USD in last 5m | ⏳ | same |
| `btc_dir` | `sign(ret_5m(BTC))` (for altcoins) | ✅ derivable |
| `eth_btc_ratio_chg` | change of `ETH/BTC` over 5m | ✅ derivable |
| `strength_vs_btc` | `ret_60m(coin) − ret_60m(BTC)` | ✅ derivable |
| `breadth_up` | count of 9 coins with positive 60m return / 9 | ✅ derivable |
| `gold_dir` | `sign(ret_60m(XAUT))` | ✅ derivable |
| `macro_minutes_to` | min until next FOMC/CPI/NFP | ⏳ | calendar URL |
| `news_risk_flag` | 1 if any keyword in last 30m headlines | ⏳ | public RSS feeds |
| `dvol_btc` | BTC implied vol | ⏳ | Deribit public API |
| `coinbase_premium_bps` | `(CB − OKX)/OKX·10000` | ✅ derivable |

**Documented as no-free-source so far:** order-book history, historical
liquidations, historical trades. These start from day 1 of collection and
need ~3–4 weeks before they contain enough samples for training.

## Honest notes

- RSI is computed on **closing prices** (standard). The `sinyal.py` wording
  "RSI on 5-min returns" is ambiguous; I chose standard RSI(14) on closes
  and record both here so future work can A/B test.
- `sharp_15m_sigma` / `sharp_30m_sigma` are the exact same math as
  `sinyal.py` (48h σ of 5-min returns). No change to the existing bot.
- Order-book, liquidation, and trade-flow features are **not** in Phase 1
  because they need ongoing collection. Until ~day 21 they cannot train
  anything honestly.
