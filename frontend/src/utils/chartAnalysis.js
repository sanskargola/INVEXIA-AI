import { toUtcEpochSeconds } from "./formatters";

/**
 * Shared timeframe configuration supporting both native backend intervals
 * (1m, 5m, 15m, 1h, 1d) and causally resampled intervals (30m from 15m, 1W from 1d).
 */
export const CHART_TIMEFRAMES = [
  { label: "1m", value: "1m", apiInterval: "1m", defaultPeriod: "5d", seconds: 60 },
  { label: "5m", value: "5m", apiInterval: "5m", defaultPeriod: "1mo", seconds: 300 },
  { label: "15m", value: "15m", apiInterval: "15m", defaultPeriod: "1mo", seconds: 900 },
  { label: "30m", value: "30m", apiInterval: "15m", defaultPeriod: "1mo", seconds: 1800 },
  { label: "1H", value: "1h", apiInterval: "1h", defaultPeriod: "3mo", seconds: 3600 },
  { label: "1D", value: "1d", apiInterval: "1d", defaultPeriod: "1y", seconds: 86400 },
  { label: "1W", value: "1w", apiInterval: "1d", defaultPeriod: "2y", seconds: 604800 },
];

export function getTimeframeMeta(value) {
  return (
    CHART_TIMEFRAMES.find((tf) => tf.value === value) ||
    CHART_TIMEFRAMES.find((tf) => tf.value === "1d")
  );
}

/**
 * Bucket timestamp (UTC epoch seconds) into IST calendar week Monday 00:00 or fixed step.
 */
function getBucketStartSeconds(epochSec, targetTf) {
  if (targetTf === "1w") {
    // Shift by +5:30 IST before Monday week calculation, then shift back
    const istOffset = 19800;
    const istDate = new Date((epochSec + istOffset) * 1000);
    const day = istDate.getUTCDay(); // 0 = Sun, 1 = Mon ... 6 = Sat
    const diffToMon = (day + 6) % 7;
    const monUtcMs = Date.UTC(
      istDate.getUTCFullYear(),
      istDate.getUTCMonth(),
      istDate.getUTCDate() - diffToMon,
      0,
      0,
      0
    );
    return Math.floor(monUtcMs / 1000) - istOffset;
  }
  if (targetTf === "1d") {
    const istOffset = 19800;
    const istDate = new Date((epochSec + istOffset) * 1000);
    const dayUtcMs = Date.UTC(
      istDate.getUTCFullYear(),
      istDate.getUTCMonth(),
      istDate.getUTCDate(),
      0,
      0,
      0
    );
    return Math.floor(dayUtcMs / 1000) - istOffset;
  }
  const meta = getTimeframeMeta(targetTf);
  const step = meta?.seconds || 1800;
  return Math.floor(epochSec / step) * step;
}

/**
 * Deterministically and causally resample real OHLCV candles to a target timeframe
 * (e.g. 15m -> 30m or 1d -> 1w), preserving corporate-action adjusted OHLCV semantics.
 */
export function resampleCandles(candles, targetTf) {
  if (!candles || candles.length === 0) return [];
  const sorted = [...candles]
    .map((c) => ({ ...c, _t: toUtcEpochSeconds(c.timestamp) }))
    .filter((c) => c._t > 0)
    .sort((a, b) => a._t - b._t);

  if (!["30m", "1w", "1h", "1d"].includes(targetTf)) {
    return sorted;
  }

  const buckets = new Map();
  for (const c of sorted) {
    const bucketStart = getBucketStartSeconds(c._t, targetTf);
    const o = Number(c.open);
    const h = Number(c.high);
    const l = Number(c.low);
    const cl = Number(c.close);
    const vol = Number(c.volume || 0);
    const existing = buckets.get(bucketStart);
    if (!existing) {
      buckets.set(bucketStart, {
        timestamp: new Date(bucketStart * 1000).toISOString(),
        open: o,
        high: h,
        low: l,
        close: cl,
        adj_close: Number(c.adj_close ?? cl),
        adj_factor: Number(c.adj_factor ?? 1),
        volume: vol,
        _t: bucketStart,
      });
    } else {
      existing.high = Math.max(existing.high, h);
      existing.low = Math.min(existing.low, l);
      existing.close = cl;
      existing.adj_close = Number(c.adj_close ?? cl);
      existing.volume += vol;
    }
  }
  return Array.from(buckets.values()).sort((a, b) => a._t - b._t);
}

/**
 * Strict zero-lookahead Higher-Timeframe synchronization up to replay timestamp T_current:
 * includes only primary bars with timestamp <= T_current and aggregates them into targetHigherTf.
 */
export function buildCausalHigherTimeframeCandles(
  primaryCandlesUpToCursor,
  higherTf,
  fullHigherCandles = []
) {
  if (!primaryCandlesUpToCursor || primaryCandlesUpToCursor.length === 0) {
    return [];
  }
  const latestCursorSec = toUtcEpochSeconds(
    primaryCandlesUpToCursor[primaryCandlesUpToCursor.length - 1].timestamp
  );
  const currentBucketStart = getBucketStartSeconds(latestCursorSec, higherTf);

  // Use completed higher-TF history strictly BEFORE currentBucketStart (so older bars show even if primary window is shorter),
  // and build the active bucket ONLY from primary candles inside currentBucketStart..latestCursorSec.
  const preBuckets = new Map();
  for (const hc of fullHigherCandles || []) {
    const t = toUtcEpochSeconds(hc.timestamp);
    if (t <= 0) continue;
    const b = getBucketStartSeconds(t, higherTf);
    if (b < currentBucketStart) {
      preBuckets.set(b, {
        ...hc,
        open: Number(hc.open),
        high: Number(hc.high),
        low: Number(hc.low),
        close: Number(hc.close),
        volume: Number(hc.volume || 0),
        _t: b,
      });
    }
  }

  const activePrimary = primaryCandlesUpToCursor.filter((c) => {
    const t = toUtcEpochSeconds(c.timestamp);
    return t > 0 && t <= latestCursorSec && getBucketStartSeconds(t, higherTf) >= currentBucketStart;
  });

  const activeResampled = resampleCandles(activePrimary, higherTf);
  for (const bar of activeResampled) {
    preBuckets.set(bar._t, bar);
  }

  return Array.from(preBuckets.values()).sort((a, b) => a._t - b._t);
}

/**
 * Standard causal Heikin-Ashi candle transformation from real OHLCV candles.
 */
export function toHeikinAshi(candles) {
  if (!candles || candles.length === 0) return [];
  const out = [];
  let prevOpen = null;
  let prevClose = null;

  for (const c of candles) {
    const o = Number(c.open);
    const h = Number(c.high);
    const l = Number(c.low);
    const cl = Number(c.close);
    const haClose = (o + h + l + cl) / 4;
    const haOpen = prevOpen === null ? (o + cl) / 2 : (prevOpen + prevClose) / 2;
    const haHigh = Math.max(h, haOpen, haClose);
    const haLow = Math.min(l, haOpen, haClose);
    prevOpen = haOpen;
    prevClose = haClose;
    out.push({
      ...c,
      open: haOpen,
      high: haHigh,
      low: haLow,
      close: haClose,
      rawOpen: o,
      rawHigh: h,
      rawLow: l,
      rawClose: cl,
    });
  }
  return out;
}

/**
 * Causal vectorized technical indicator calculator strictly from observations <= t.
 * Used when viewing client-resampled timeframes (30m, 1W) or synced higher-TF replay panes
 * so indicator overlays & sub-panes never emit look-ahead or missing values.
 */
export function computeCausalIndicators(candles, timeframe = "1d") {
  if (!candles || candles.length === 0) return [];
  const n = candles.length;
  const closes = candles.map((c) => Number(c.close));
  const highs = candles.map((c) => Number(c.high));
  const lows = candles.map((c) => Number(c.low));
  const vols = candles.map((c) => Number(c.volume || 0));

  const rollingMean = (arr, win) =>
    arr.map((_, i) => {
      if (i + 1 < win) return null;
      let sum = 0;
      for (let j = i - win + 1; j <= i; j += 1) sum += arr[j];
      return sum / win;
    });

  const rollingStd = (arr, means, win) =>
    arr.map((_, i) => {
      if (i + 1 < win || means[i] === null) return null;
      const m = means[i];
      let sq = 0;
      for (let j = i - win + 1; j <= i; j += 1) {
        const d = arr[j] - m;
        sq += d * d;
      }
      return Math.sqrt(sq / win);
    });

  const computeEma = (arr, span) => {
    const k = 2 / (span + 1);
    const res = new Array(n).fill(null);
    let ema = null;
    for (let i = 0; i < n; i += 1) {
      const v = arr[i];
      if (v === null || Number.isNaN(v)) continue;
      if (ema === null) {
        ema = v;
      } else {
        ema = v * k + ema * (1 - k);
      }
      if (i + 1 >= span) {
        res[i] = ema;
      }
    }
    return res;
  };

  const sma20 = rollingMean(closes, 20);
  const sma50 = rollingMean(closes, 50);
  const bbStd = rollingStd(closes, sma20, 20);
  const ema12 = computeEma(closes, 12);
  const ema26 = computeEma(closes, 26);

  const macdLine = closes.map((_, i) =>
    ema12[i] !== null && ema26[i] !== null ? ema12[i] - ema26[i] : null
  );
  // Signal line EMA(9) over non-null MACD points
  const macdSignal = new Array(n).fill(null);
  let sigEma = null;
  let validMacdCount = 0;
  const sigK = 2 / (9 + 1);
  for (let i = 0; i < n; i += 1) {
    const m = macdLine[i];
    if (m === null) continue;
    validMacdCount += 1;
    sigEma = sigEma === null ? m : m * sigK + sigEma * (1 - sigK);
    if (validMacdCount >= 9) {
      macdSignal[i] = sigEma;
    }
  }
  const macdHist = closes.map((_, i) =>
    macdLine[i] !== null && macdSignal[i] !== null ? macdLine[i] - macdSignal[i] : null
  );

  // RSI (14) Wilder smoothing
  const rsi14 = new Array(n).fill(null);
  let avgGain = null;
  let avgLoss = null;
  const alpha = 1 / 14;
  for (let i = 1; i < n; i += 1) {
    const chg = closes[i] - closes[i - 1];
    const g = chg > 0 ? chg : 0;
    const l = chg < 0 ? -chg : 0;
    if (avgGain === null) {
      avgGain = g;
      avgLoss = l;
    } else {
      avgGain = alpha * g + (1 - alpha) * avgGain;
      avgLoss = alpha * l + (1 - alpha) * avgLoss;
    }
    if (i >= 14) {
      if (avgLoss === 0) {
        rsi14[i] = avgGain > 0 ? 100 : 50;
      } else {
        const rs = avgGain / avgLoss;
        rsi14[i] = 100 - 100 / (1 + rs);
      }
    }
  }

  // Rolling 20-bar VWAP (or session VWAP for intraday)
  const vwap = new Array(n).fill(null);
  const isIntraday = ["1m", "5m", "15m", "30m", "1h"].includes(timeframe);
  let curDay = "";
  let cumTpV = 0;
  let cumV = 0;
  for (let i = 0; i < n; i += 1) {
    const tp = (highs[i] + lows[i] + closes[i]) / 3;
    const v = vols[i];
    if (isIntraday) {
      const istDay = new Date((toUtcEpochSeconds(candles[i].timestamp) + 19800) * 1000)
        .toISOString()
        .slice(0, 10);
      if (istDay !== curDay) {
        curDay = istDay;
        cumTpV = 0;
        cumV = 0;
      }
      cumTpV += tp * v;
      cumV += v;
      vwap[i] = cumV > 0 ? cumTpV / cumV : null;
    } else {
      const start = Math.max(0, i - 19);
      let sTpV = 0;
      let sV = 0;
      for (let j = start; j <= i; j += 1) {
        const tpj = (highs[j] + lows[j] + closes[j]) / 3;
        sTpV += tpj * vols[j];
        sV += vols[j];
      }
      vwap[i] = sV > 0 ? sTpV / sV : null;
    }
  }

  return candles.map((c, i) => ({
    timestamp: c.timestamp,
    close: closes[i],
    sma_20: sma20[i],
    sma_50: sma50[i],
    ema_12: ema12[i],
    ema_26: ema26[i],
    bb_upper: sma20[i] !== null && bbStd[i] !== null ? sma20[i] + 2 * bbStd[i] : null,
    bb_middle: sma20[i],
    bb_lower: sma20[i] !== null && bbStd[i] !== null ? sma20[i] - 2 * bbStd[i] : null,
    vwap: vwap[i],
    rsi_14: rsi14[i],
    macd: macdLine[i],
    macd_signal: macdSignal[i],
    macd_hist: macdHist[i],
  }));
}

/**
 * Derive causal visual markers (SMA 20/50 crossovers & RSI oversold/overbought bounces)
 * computed strictly from bars <= t for Lightweight Charts setMarkers().
 */
export function deriveCausalChartMarkers(candles, techSeries) {
  if (!candles || candles.length < 2 || !techSeries || techSeries.length < 2) {
    return [];
  }
  const techMap = new Map();
  for (const row of techSeries) {
    const t = toUtcEpochSeconds(row.timestamp);
    if (t > 0) techMap.set(t, row);
  }

  const markers = [];
  let prevRow = null;
  const sortedCandles = [...candles]
    .map((c) => ({ c, t: toUtcEpochSeconds(c.timestamp) }))
    .filter((x) => x.t > 0)
    .sort((a, b) => a.t - b.t);

  for (const { t } of sortedCandles) {
    const row = techMap.get(t);
    if (row && prevRow) {
      const s20 = row.sma_20 !== null && row.sma_20 !== undefined ? Number(row.sma_20) : null;
      const s50 = row.sma_50 !== null && row.sma_50 !== undefined ? Number(row.sma_50) : null;
      const ps20 =
        prevRow.sma_20 !== null && prevRow.sma_20 !== undefined ? Number(prevRow.sma_20) : null;
      const ps50 =
        prevRow.sma_50 !== null && prevRow.sma_50 !== undefined ? Number(prevRow.sma_50) : null;

      if (s20 !== null && s50 !== null && ps20 !== null && ps50 !== null) {
        if (ps20 <= ps50 && s20 > s50) {
          markers.push({
            time: t,
            position: "belowBar",
            color: "#10B981",
            shape: "arrowUp",
            text: "SMA Cross ↑",
          });
        } else if (ps20 >= ps50 && s20 < s50) {
          markers.push({
            time: t,
            position: "aboveBar",
            color: "#FB7185",
            shape: "arrowDown",
            text: "SMA Cross ↓",
          });
        }
      }

      const rsi = row.rsi_14 !== null && row.rsi_14 !== undefined ? Number(row.rsi_14) : null;
      const prsi =
        prevRow.rsi_14 !== null && prevRow.rsi_14 !== undefined ? Number(prevRow.rsi_14) : null;
      if (rsi !== null && prsi !== null) {
        if (prsi <= 30 && rsi > 30) {
          markers.push({
            time: t,
            position: "belowBar",
            color: "#3F5BD9",
            shape: "circle",
            text: "RSI >30",
          });
        } else if (prsi >= 70 && rsi < 70) {
          markers.push({
            time: t,
            position: "aboveBar",
            color: "#F59E0B",
            shape: "circle",
            text: "RSI <70",
          });
        }
      }
    }
    if (row) prevRow = row;
  }
  return markers;
}

export const FIB_LEVELS = [
  { ratio: 0, label: "0%", color: "#94A3B8" },
  { ratio: 0.236, label: "23.6%", color: "#F59E0B" },
  { ratio: 0.382, label: "38.2%", color: "#10B981" },
  { ratio: 0.5, label: "50.0%", color: "#3F5BD9" },
  { ratio: 0.618, label: "61.8%", color: "#0D9488" },
  { ratio: 0.786, label: "78.6%", color: "#8B5CF6" },
  { ratio: 1, label: "100%", color: "#94A3B8" },
];
