/* Parity mirror of scripts/features.py — must stay in sync. */

function closes(candles) { return candles.map(c => c.c); }

function returns(series) {
  const out = [];
  for (let i = 1; i < series.length; i++) out.push((series[i] - series[i - 1]) / series[i - 1]);
  return out;
}

function rsi(series, period = 14) {
  if (series.length < period + 1) return 50.0;
  const diffs = [];
  for (let i = 1; i < series.length; i++) diffs.push(series[i] - series[i - 1]);
  const window = diffs.slice(-period);
  let sumG = 0, sumL = 0;
  for (const d of window) { if (d > 0) sumG += d; else if (d < 0) sumL += -d; }
  const avgG = sumG / period, avgL = sumL / period;
  if (avgL === 0) return avgG > 0 ? 100.0 : 50.0;
  const rs = avgG / avgL;
  return 100.0 - 100.0 / (1.0 + rs);
}

function ema(values, period) {
  if (!values.length) return 0.0;
  const k = 2.0 / (period + 1);
  let e = values[0];
  for (let i = 1; i < values.length; i++) e = values[i] * k + e * (1 - k);
  return e;
}

function stdev(values) {
  if (values.length < 2) return 0.0;
  let mean = 0;
  for (const v of values) mean += v;
  mean /= values.length;
  let ss = 0;
  for (const v of values) ss += (v - mean) ** 2;
  return Math.sqrt(ss / (values.length - 1));
}

function sharpMoveSigma(ret5m) {
  return ret5m.length >= 576 ? stdev(ret5m.slice(-576)) : stdev(ret5m);
}

function sharpMove15m(ret5m) {
  if (ret5m.length < 6) return 0.0;
  const s = sharpMoveSigma(ret5m);
  if (s <= 0) return 0.0;
  let sum = 0;
  for (let i = ret5m.length - 3; i < ret5m.length; i++) sum += ret5m[i];
  return sum / s;
}

function sharpMove30m(ret5m) {
  if (ret5m.length < 6) return 0.0;
  const s = sharpMoveSigma(ret5m);
  if (s <= 0) return 0.0;
  let sum = 0;
  for (let i = ret5m.length - 6; i < ret5m.length; i++) sum += ret5m[i];
  return sum / s;
}

function computeFeatures(candles5m, candles1h) {
  const c5 = closes(candles5m);
  const c1h = closes(candles1h);
  if (c5.length < 30) return {};
  const r5 = returns(c5);
  const r1h = c1h.length >= 2 ? returns(c1h) : [];

  const f = {};
  f.ret_5m = r5.length ? r5[r5.length - 1] : 0.0;
  f.ret_15m = c5.length >= 4 ? (c5[c5.length - 1] - c5[c5.length - 4]) / c5[c5.length - 4] : 0.0;
  f.ret_60m = c5.length >= 13 ? (c5[c5.length - 1] - c5[c5.length - 13]) / c5[c5.length - 13] : 0.0;
  f.ret_240m = c5.length >= 49 ? (c5[c5.length - 1] - c5[c5.length - 49]) / c5[c5.length - 49] : 0.0;
  f.ret_1h = r1h.length ? r1h[r1h.length - 1] : 0.0;

  f.rsi_5m = rsi(c5, 14);
  f.rsi_1h = c1h.length >= 15 ? rsi(c1h, 14) : 50.0;

  if (candles5m.length >= 288) {
    const w = candles5m.slice(-288);
    let pv = 0, v = 0;
    for (const c of w) { pv += c.c * c.v; v += c.v; }
    const vwap = v > 0 ? pv / v : w[w.length - 1].c;
    f.dist_vwap_24h = (w[w.length - 1].c - vwap) / vwap;
  } else f.dist_vwap_24h = 0.0;

  const c5_50 = c5.slice(-50);
  const e9 = c5.length >= 50 ? ema(c5_50, 9) : c5[c5.length - 1];
  const e21 = c5.length >= 50 ? ema(c5_50, 21) : c5[c5.length - 1];
  f.ema9_21_5m = c5[c5.length - 1] > 0 ? (e9 - e21) / c5[c5.length - 1] : 0.0;
  if (c1h.length >= 30) {
    const e9h = ema(c1h.slice(-30), 9);
    const e21h = ema(c1h.slice(-30), 21);
    f.ema9_21_1h = c1h[c1h.length - 1] > 0 ? (e9h - e21h) / c1h[c1h.length - 1] : 0.0;
  } else f.ema9_21_1h = 0.0;

  if (c5.length >= 20) {
    const w = c5.slice(-20);
    let mid = 0;
    for (const v of w) mid += v;
    mid /= 20;
    const sd = stdev(w);
    const upper = mid + 2 * sd;
    const lower = mid - 2 * sd;
    f.bb_pct_b = upper > lower ? (c5[c5.length - 1] - lower) / (upper - lower) : 0.5;
  } else f.bb_pct_b = 0.5;

  if (r5.length >= 288) {
    const sv = stdev(r5.slice(-48));
    const lv = stdev(r5.slice(-288));
    f.vol_ratio = lv > 0 ? sv / lv : 1.0;
  } else f.vol_ratio = 1.0;

  f.sharp_15m_sigma = sharpMove15m(r5);
  f.sharp_30m_sigma = sharpMove30m(r5);

  const last = candles5m[candles5m.length - 1];
  const wickTop = last.h - Math.max(last.o, last.c);
  const wickBot = Math.min(last.o, last.c) - last.l;
  const totalRange = last.h - last.l;
  f.wick_ratio = totalRange > 0 ? (wickTop + wickBot) / totalRange : 0.0;

  let streak = 0, lastDir = null;
  for (let i = candles5m.length - 1; i >= Math.max(0, candles5m.length - 20); i--) {
    const c = candles5m[i];
    const d = c.c > c.o ? 1 : c.c < c.o ? -1 : 0;
    if (lastDir === null) { lastDir = d; streak = d !== 0 ? 1 : 0; }
    else if (d === lastDir) streak++;
    else break;
  }
  f.candle_streak = lastDir === 1 ? streak : lastDir === -1 ? -streak : 0;

  if (candles5m.length >= 21) {
    let avgV = 0;
    for (let i = candles5m.length - 21; i < candles5m.length - 1; i++) avgV += candles5m[i].v;
    avgV /= 20;
    f.volume_spike = avgV > 0 ? last.v / avgV : 1.0;
  } else f.volume_spike = 1.0;

  if (candles5m.length >= 288) {
    const day = candles5m.slice(-288);
    let hi = -Infinity, lo = Infinity;
    for (const c of day) { if (c.h > hi) hi = c.h; if (c.l < lo) lo = c.l; }
    const price = c5[c5.length - 1];
    f.dist_day_high = price > 0 ? (hi - price) / price : 0.0;
    f.dist_day_low = price > 0 ? (price - lo) / price : 0.0;
  } else { f.dist_day_high = 0.0; f.dist_day_low = 0.0; }

  const ts = last.ts;
  const dt = new Date(ts);
  const hour = dt.getUTCHours();
  const dow = (dt.getUTCDay() + 6) % 7; // Mon=0..Sun=6
  f.hour_sin = Math.sin(2 * Math.PI * hour / 24);
  f.hour_cos = Math.cos(2 * Math.PI * hour / 24);
  f.dow = dow;

  return f;
}

if (typeof module !== 'undefined') {
  module.exports = { computeFeatures, rsi, ema, stdev, sharpMove15m, sharpMove30m };
}
