import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  CandlestickChart,
  Columns2,
  FastForward,
  Gauge,
  Pause,
  Play,
  RotateCcw,
  Rewind,
  SkipBack,
  SkipForward,
  Square,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import { apiClient, extractApiError } from "../../api/client";
import {
  CHART_TIMEFRAMES,
  buildCausalHigherTimeframeCandles,
  computeCausalIndicators,
  getTimeframeMeta,
  resampleCandles,
} from "../../utils/chartAnalysis";
import { formatINR, formatISTTime, formatNum, toUtcEpochSeconds } from "../../utils/formatters";
import TradingViewChart from "./TradingViewChart";

const REPLAY_SPEEDS = [
  { label: "0.25x", multiplier: 0.25, ms: 1600 },
  { label: "0.5x", multiplier: 0.5, ms: 900 },
  { label: "1x", multiplier: 1, ms: 500 },
  { label: "2x", multiplier: 2, ms: 250 },
  { label: "5x", multiplier: 5, ms: 100 },
  { label: "10x", multiplier: 10, ms: 50 },
];

const REPLAY_CHART_MODES = [
  { id: "candlestick", label: "Candles" },
  { id: "hollow", label: "Hollow" },
  { id: "heikin_ashi", label: "Heikin Ashi" },
  { id: "line", label: "Line" },
];

const INITIAL_QUICK_SYMBOLS = [
  { symbol: "RELIANCE", exchange: "NSE" },
  { symbol: "TCS", exchange: "NSE" },
  { symbol: "INFY", exchange: "NSE" },
  { symbol: "HDFCBANK", exchange: "NSE" },
  { symbol: "ICICIBANK", exchange: "NSE" },
  { symbol: "SBIN", exchange: "NSE" },
  { symbol: "NIFTY50", exchange: "INDEX" },
];

function defaultHigherTimeframe(primaryTf) {
  switch (primaryTf) {
    case "1m":
      return "5m";
    case "5m":
      return "15m";
    case "15m":
    case "30m":
      return "1h";
    case "1h":
      return "1d";
    default:
      return "1w";
  }
}

export default function ChartPlaybackSection({
  symbol: propSymbol = "RELIANCE",
  exchange: propExchange = "NSE",
  theme = "dark",
  allowSymbolSwitch = false,
}) {
  const [symbol, setSymbol] = useState(propSymbol);
  const [exchange, setExchange] = useState(propExchange);
  const [symbolInput, setSymbolInput] = useState(propSymbol);

  useEffect(() => {
    setSymbol(propSymbol);
    setExchange(propExchange);
    setSymbolInput(propSymbol);
  }, [propSymbol, propExchange]);

  // Multi-timeframe & speed configuration
  const [primaryTf, setPrimaryTf] = useState("15m");
  const [higherTf, setHigherTf] = useState("1h");
  const [mtfSyncEnabled, setMtfSyncEnabled] = useState(true);
  const [speedKey, setSpeedKey] = useState("1x");

  // Data state (strictly real historical OHLCV + server/causal indicators)
  const [candles, setCandles] = useState([]);
  const [techSeries, setTechSeries] = useState([]);
  const [higherFullCandles, setHigherFullCandles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Playback cursor & play state
  const [cursorIndex, setCursorIndex] = useState(30);
  const [playing, setPlaying] = useState(false);

  // Replay visual styles & indicators
  const [chartMode, setChartMode] = useState("candlestick");
  const [showRsi, setShowRsi] = useState(true);
  const [showSignals, setShowSignals] = useState(false);
  const [overlays, setOverlays] = useState({
    sma_20: true,
    sma_50: false,
    ema_12: false,
    vwap: true,
    bb: false,
  });

  // Historical Replay Practice Ledger (strictly computed on historical bar closes)
  const [replayPosition, setReplayPosition] = useState({ qty: 0, avgPrice: 0 });
  const [realizedPnl, setRealizedPnl] = useState(0);
  const [replayTrades, setReplayTrades] = useState([]);

  const minCursor = useMemo(() => (candles.length > 0 ? Math.min(20, candles.length) : 0), [candles.length]);

  const loadReplaySeries = useCallback(async () => {
    setLoading(true);
    setError("");
    setPlaying(false);
    setReplayPosition({ qty: 0, avgPrice: 0 });
    setRealizedPnl(0);
    setReplayTrades([]);

    const tfMeta = getTimeframeMeta(primaryTf);
    try {
      const [chartRes, techRes] = await Promise.all([
        apiClient.get(`/api/v1/charts/${encodeURIComponent(symbol)}/ohlcv`, {
          params: {
            interval: tfMeta.apiInterval,
            period: tfMeta.defaultPeriod,
            exchange,
          },
        }),
        apiClient.get(`/api/v1/technical/${encodeURIComponent(symbol)}`, {
          params: {
            interval: tfMeta.apiInterval,
            period: tfMeta.defaultPeriod,
            exchange,
          },
        }),
      ]);

      let loadedCandles = chartRes.data.candles || [];
      let loadedTech = techRes.data?.series || [];

      if (primaryTf !== tfMeta.apiInterval) {
        loadedCandles = resampleCandles(loadedCandles, primaryTf);
        loadedTech = computeCausalIndicators(loadedCandles, primaryTf);
      } else if (loadedTech.length === 0 && loadedCandles.length > 0) {
        loadedTech = computeCausalIndicators(loadedCandles, primaryTf);
      }

      setCandles(loadedCandles);
      setTechSeries(loadedTech);
      setCursorIndex(
        loadedCandles.length > 40
          ? Math.max(25, Math.floor(loadedCandles.length * 0.45))
          : loadedCandles.length
      );
    } catch (err) {
      setError(
        extractApiError(err, `Could not load historical bars for ${symbol} (${primaryTf}).`)
      );
      setCandles([]);
      setTechSeries([]);
    } finally {
      setLoading(false);
    }
  }, [symbol, exchange, primaryTf]);

  useEffect(() => {
    loadReplaySeries();
  }, [loadReplaySeries]);

  // Fetch optional Higher-Timeframe real context bars when MTF Sync is enabled
  useEffect(() => {
    if (!mtfSyncEnabled) {
      setHigherFullCandles([]);
      return;
    }
    const hMeta = getTimeframeMeta(higherTf);
    let active = true;
    apiClient
      .get(`/api/v1/charts/${encodeURIComponent(symbol)}/ohlcv`, {
        params: {
          interval: hMeta.apiInterval,
          period: hMeta.defaultPeriod,
          exchange,
        },
      })
      .then((res) => {
        if (!active) return;
        let raw = res.data?.candles || [];
        if (higherTf !== hMeta.apiInterval) {
          raw = resampleCandles(raw, higherTf);
        }
        setHigherFullCandles(raw);
      })
      .catch(() => {
        if (active) setHigherFullCandles([]);
      });
    return () => {
      active = false;
    };
  }, [symbol, exchange, higherTf, mtfSyncEnabled]);

  // Multi-speed playback interval
  const speedConfig = useMemo(
    () => REPLAY_SPEEDS.find((s) => s.label === speedKey) || REPLAY_SPEEDS[2],
    [speedKey]
  );

  useEffect(() => {
    if (!playing || candles.length === 0) return undefined;
    const timer = window.setInterval(() => {
      setCursorIndex((prev) => {
        if (prev >= candles.length) {
          setPlaying(false);
          return candles.length;
        }
        return prev + 1;
      });
    }, speedConfig.ms);
    return () => window.clearInterval(timer);
  }, [playing, candles.length, speedConfig.ms]);

  const visibleCandles = useMemo(
    () => candles.slice(0, Math.max(0, Math.min(cursorIndex, candles.length))),
    [candles, cursorIndex]
  );

  const visibleTech = useMemo(() => {
    if (visibleCandles.length === 0) return [];
    const cutoff = toUtcEpochSeconds(visibleCandles[visibleCandles.length - 1].timestamp);
    return techSeries.filter((row) => toUtcEpochSeconds(row.timestamp) <= cutoff);
  }, [visibleCandles, techSeries]);

  // Strict zero-lookahead higher-timeframe bars synced up to exact replay timestamp T_current
  const syncedHigherCandles = useMemo(() => {
    if (!mtfSyncEnabled || visibleCandles.length === 0) return [];
    return buildCausalHigherTimeframeCandles(visibleCandles, higherTf, higherFullCandles);
  }, [mtfSyncEnabled, visibleCandles, higherTf, higherFullCandles]);

  const syncedHigherTech = useMemo(() => {
    if (!mtfSyncEnabled || syncedHigherCandles.length === 0) return [];
    return computeCausalIndicators(syncedHigherCandles, higherTf);
  }, [mtfSyncEnabled, syncedHigherCandles, higherTf]);

  const activeBar =
    visibleCandles.length > 0 ? visibleCandles[visibleCandles.length - 1] : null;
  const activeClose = activeBar ? Number(activeBar.close) : 0;

  // Replay practice trade markers & unrealized P&L strictly from visible bars
  const replayMarkers = useMemo(
    () =>
      replayTrades.map((tr) => ({
        time: toUtcEpochSeconds(tr.timestamp),
        position: tr.side === "BUY" ? "belowBar" : "aboveBar",
        color: tr.side === "BUY" ? "#10B981" : "#F43F5E",
        shape: tr.side === "BUY" ? "arrowUp" : "arrowDown",
        text: `${tr.side} ${tr.qty} @ ${formatNum(tr.price, 1)}`,
      })),
    [replayTrades]
  );

  const replayPriceLines = useMemo(() => {
    if (replayPosition.qty === 0 || replayPosition.avgPrice <= 0) return [];
    return [
      {
        price: replayPosition.avgPrice,
        color: replayPosition.qty > 0 ? "#10B981" : "#F43F5E",
        title: `${replayPosition.qty > 0 ? "LONG" : "SHORT"} Avg (${Math.abs(replayPosition.qty)})`,
      },
    ];
  }, [replayPosition]);

  const unrealizedPnl =
    replayPosition.qty !== 0 && activeClose > 0
      ? (activeClose - replayPosition.avgPrice) * replayPosition.qty
      : 0;

  const executeReplayOrder = (side, qty = 10) => {
    if (!activeBar || activeClose <= 0) return;
    const signedDelta = side === "BUY" ? qty : -qty;
    setReplayTrades((prev) => [
      ...prev,
      {
        id: `${Date.now()}_${prev.length}`,
        side,
        qty,
        price: activeClose,
        timestamp: activeBar.timestamp,
      },
    ]);

    setReplayPosition((pos) => {
      if (pos.qty === 0) {
        return { qty: signedDelta, avgPrice: activeClose };
      }
      // Same direction adds to average price
      if (Math.sign(pos.qty) === Math.sign(signedDelta)) {
        const newQty = pos.qty + signedDelta;
        const newAvg =
          (Math.abs(pos.qty) * pos.avgPrice + Math.abs(signedDelta) * activeClose) /
          Math.abs(newQty);
        return { qty: newQty, avgPrice: newAvg };
      }
      // Opposite direction closes or flips
      const closingQty = Math.min(Math.abs(pos.qty), Math.abs(signedDelta));
      const tradePnl =
        pos.qty > 0
          ? (activeClose - pos.avgPrice) * closingQty
          : (pos.avgPrice - activeClose) * closingQty;
      setRealizedPnl((r) => r + tradePnl);

      const newQty = pos.qty + signedDelta;
      if (newQty === 0) return { qty: 0, avgPrice: 0 };
      if (Math.sign(newQty) === Math.sign(pos.qty)) {
        return { qty: newQty, avgPrice: pos.avgPrice };
      }
      return { qty: newQty, avgPrice: activeClose };
    });
  };

  const flattenReplayPosition = () => {
    if (replayPosition.qty === 0) return;
    executeReplayOrder(replayPosition.qty > 0 ? "SELL" : "BUY", Math.abs(replayPosition.qty));
  };

  const handlePrimaryTfChange = (tfVal) => {
    setPlaying(false);
    setPrimaryTf(tfVal);
    setHigherTf(defaultHigherTimeframe(tfVal));
  };

  const handleSymbolSubmit = (e) => {
    e.preventDefault();
    const cleaned = symbolInput.trim().toUpperCase();
    if (!cleaned) return;
    setExchange(cleaned.includes("NIFTY") || cleaned.includes("SENSEX") ? "INDEX" : "NSE");
    setSymbol(cleaned);
  };

  const progressPct =
    candles.length > minCursor
      ? ((cursorIndex - minCursor) / Math.max(1, candles.length - minCursor)) * 100
      : 100;

  return (
    <section
      id="playback-studio"
      aria-label="Chart Playback Studio"
      className="space-y-4 rounded-2xl border border-[#D8DAE8] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]"
    >
      {/* Separate Section Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#E4E6F1] pb-4 dark:border-[#231F3D]">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F0F4FF] px-3 py-1 text-[11px] font-extrabold uppercase tracking-wider text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]">
              <Gauge className="h-3.5 w-3.5" />
              Separate Replay Studio
            </span>
            <h2 className="text-lg font-extrabold text-[#141126] dark:text-white">
              Multi-Timeframe &amp; Multi-Speed Chart Playback ({symbol} · {exchange})
            </h2>
          </div>
          <p className="mt-1 text-xs text-[#52506B] dark:text-[#A5A1C2]">
            Step or play through real corporate-action-adjusted NSE/BSE bars across multiple timeframes and variable speeds with strict zero look-ahead sync.
          </p>
        </div>

        {/* Synchronized MTF Mode Toggle + Playback Clock */}
        <div className="flex flex-wrap items-center gap-2.5">
          {activeBar && (
            <div className="rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] px-3 py-1.5 font-mono text-xs dark:border-[#2A2548] dark:bg-[#141226]">
              <span className="text-[#6E6B89]">Cursor: </span>
              <strong className="text-[#141126] dark:text-white">
                {formatISTTime(activeBar.timestamp)} IST
              </strong>
              <span className="ml-2 text-[#3F5BD9] dark:text-[#9CB0FF]">
                ({cursorIndex}/{candles.length} bars)
              </span>
            </div>
          )}

          <button
            type="button"
            onClick={() => setMtfSyncEnabled((v) => !v)}
            className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
              mtfSyncEnabled
                ? "border-[#3F5BD9] bg-[#F0F4FF] text-[#3F5BD9] dark:border-[#9CB0FF]/40 dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                : "border-[#D8DAE8] bg-[#F6F7FB] text-[#52506B] dark:border-[#2A2548] dark:bg-[#141226] dark:text-[#A5A1C2]"
            }`}
          >
            <Columns2 className="h-3.5 w-3.5" />
            {mtfSyncEnabled ? "Dual MTF Sync: ON" : "Single Chart Mode"}
          </button>
        </div>
      </div>

      {/* Optional Symbol Picker Bar (when opened via /replay standalone page) */}
      {allowSymbolSwitch && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] px-3.5 py-2.5 dark:border-[#231F3D] dark:bg-[#0B0A18]">
          <div className="flex flex-wrap items-center gap-1.5">
            {INITIAL_QUICK_SYMBOLS.map((item) => (
              <button
                key={item.symbol}
                type="button"
                onClick={() => {
                  setSymbol(item.symbol);
                  setExchange(item.exchange);
                  setSymbolInput(item.symbol);
                }}
                className={`rounded-lg px-2.5 py-1 font-mono text-xs font-bold transition ${
                  symbol === item.symbol
                    ? "bg-[#3F5BD9] text-white"
                    : "bg-white text-[#52506B] hover:text-[#141126] dark:bg-[#17142C] dark:text-[#A5A1C2] dark:hover:text-white"
                }`}
              >
                {item.symbol}
              </button>
            ))}
          </div>
          <form onSubmit={handleSymbolSubmit} className="flex items-center gap-1.5">
            <input
              type="text"
              value={symbolInput}
              onChange={(e) => setSymbolInput(e.target.value)}
              placeholder="Enter NSE ticker..."
              className="w-36 rounded-lg border border-[#D8DAE8] bg-white px-2.5 py-1 font-mono text-xs font-semibold uppercase text-[#141126] focus:border-[#3F5BD9] focus:outline-none dark:border-[#2A2548] dark:bg-[#141226] dark:text-white"
            />
            <button
              type="submit"
              className="rounded-lg bg-[#3F5BD9] px-3 py-1 text-xs font-bold text-white"
            >
              Load
            </button>
          </form>
        </div>
      )}

      {/* Multi-Timeframe + Multi-Speed Control Console */}
      <div className="grid gap-3 rounded-2xl border border-[#E4E6F1] bg-[#F8F9FD] p-3.5 dark:border-[#231F3D] dark:bg-[#0B0A18] xl:grid-cols-12">
        {/* Column 1: Primary & Higher Timeframes */}
        <div className="flex flex-wrap items-center gap-3 xl:col-span-5">
          <div>
            <span className="mb-1 block text-[10px] font-bold uppercase tracking-wider text-[#6E6B89]">
              Primary Replay TF
            </span>
            <div className="flex flex-wrap gap-1">
              {CHART_TIMEFRAMES.map((tf) => (
                <button
                  key={tf.value}
                  type="button"
                  onClick={() => handlePrimaryTfChange(tf.value)}
                  className={`rounded-lg px-2.5 py-1 font-mono text-xs font-bold transition ${
                    primaryTf === tf.value
                      ? "bg-[#3F5BD9] text-white shadow-sm"
                      : "bg-white text-[#52506B] hover:bg-[#EEF0F8] dark:bg-[#17142C] dark:text-[#A5A1C2]"
                  }`}
                >
                  {tf.label}
                </button>
              ))}
            </div>
          </div>

          {mtfSyncEnabled && (
            <div className="border-l border-[#E4E6F1] pl-3 dark:border-[#231F3D]">
              <span className="mb-1 block text-[10px] font-bold uppercase tracking-wider text-[#0D9488] dark:text-[#2DD4BF]">
                Synced Higher TF
              </span>
              <div className="flex flex-wrap gap-1">
                {["15m", "1h", "1d", "1w"].map((htf) => {
                  const meta = getTimeframeMeta(htf);
                  return (
                    <button
                      key={htf}
                      type="button"
                      onClick={() => setHigherTf(htf)}
                      className={`rounded-lg px-2 py-1 font-mono text-xs font-bold transition ${
                        higherTf === htf
                          ? "bg-[#0D9488] text-white shadow-sm"
                          : "bg-white text-[#52506B] hover:bg-[#EEF0F8] dark:bg-[#17142C] dark:text-[#A5A1C2]"
                      }`}
                    >
                      {meta.label}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Column 2: Multi-Speed Pills */}
        <div className="flex flex-col justify-center xl:col-span-3">
          <span className="mb-1 block text-[10px] font-bold uppercase tracking-wider text-[#6E6B89]">
            Playback Speed ({speedConfig.ms}ms / bar)
          </span>
          <div className="flex flex-wrap gap-1">
            {REPLAY_SPEEDS.map((sp) => (
              <button
                key={sp.label}
                type="button"
                onClick={() => setSpeedKey(sp.label)}
                className={`rounded-lg px-2.5 py-1 font-mono text-xs font-bold transition ${
                  speedKey === sp.label
                    ? "bg-[#0D9488] text-white shadow-sm"
                    : "bg-white text-[#52506B] hover:bg-[#EEF0F8] dark:bg-[#17142C] dark:text-[#A5A1C2]"
                }`}
              >
                {sp.label}
              </button>
            ))}
          </div>
        </div>

        {/* Column 3: Playback Transport Buttons */}
        <div className="flex flex-col justify-center xl:col-span-4 xl:items-end">
          <span className="mb-1 block text-[10px] font-bold uppercase tracking-wider text-[#6E6B89]">
            Transport Controls
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              title="Reset to start"
              onClick={() => {
                setPlaying(false);
                setCursorIndex(Math.min(30, candles.length));
              }}
              disabled={candles.length === 0}
              className="inline-flex items-center gap-1 rounded-lg border border-[#D8DAE8] bg-white px-2 py-1.5 text-xs font-bold text-[#141126] hover:bg-[#EEF0F8] disabled:opacity-40 dark:border-[#2A2548] dark:bg-[#17142C] dark:text-white"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>

            <button
              type="button"
              title="Step Back 5 bars"
              onClick={() => {
                setPlaying(false);
                setCursorIndex((c) => Math.max(minCursor, c - 5));
              }}
              disabled={cursorIndex <= minCursor}
              className="inline-flex items-center gap-0.5 rounded-lg border border-[#D8DAE8] bg-white px-2 py-1.5 font-mono text-xs font-bold text-[#141126] hover:bg-[#EEF0F8] disabled:opacity-40 dark:border-[#2A2548] dark:bg-[#17142C] dark:text-white"
            >
              <Rewind className="h-3.5 w-3.5" />
              -5
            </button>

            <button
              type="button"
              title="Step Back 1 bar"
              onClick={() => {
                setPlaying(false);
                setCursorIndex((c) => Math.max(minCursor, c - 1));
              }}
              disabled={cursorIndex <= minCursor}
              className="inline-flex items-center rounded-lg border border-[#D8DAE8] bg-white px-2 py-1.5 text-xs font-bold text-[#141126] hover:bg-[#EEF0F8] disabled:opacity-40 dark:border-[#2A2548] dark:bg-[#17142C] dark:text-white"
            >
              <SkipBack className="h-3.5 w-3.5" />
            </button>

            <button
              type="button"
              onClick={() => {
                if (cursorIndex >= candles.length) {
                  setCursorIndex(Math.min(30, candles.length));
                }
                setPlaying((p) => !p);
              }}
              disabled={candles.length < 5}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#3F5BD9] px-4 py-1.5 text-xs font-extrabold text-white shadow-sm transition hover:bg-[#324AB8] disabled:opacity-40"
            >
              {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {playing ? "Pause" : `Play (${speedKey})`}
            </button>

            <button
              type="button"
              title="Step Forward 1 bar"
              onClick={() => {
                setPlaying(false);
                setCursorIndex((c) => Math.min(candles.length, c + 1));
              }}
              disabled={cursorIndex >= candles.length}
              className="inline-flex items-center rounded-lg border border-[#D8DAE8] bg-white px-2 py-1.5 text-xs font-bold text-[#141126] hover:bg-[#EEF0F8] disabled:opacity-40 dark:border-[#2A2548] dark:bg-[#17142C] dark:text-white"
            >
              <SkipForward className="h-3.5 w-3.5" />
            </button>

            <button
              type="button"
              title="Step Forward 5 bars"
              onClick={() => {
                setPlaying(false);
                setCursorIndex((c) => Math.min(candles.length, c + 5));
              }}
              disabled={cursorIndex >= candles.length}
              className="inline-flex items-center gap-0.5 rounded-lg border border-[#D8DAE8] bg-white px-2 py-1.5 font-mono text-xs font-bold text-[#141126] hover:bg-[#EEF0F8] disabled:opacity-40 dark:border-[#2A2548] dark:bg-[#17142C] dark:text-white"
            >
              <FastForward className="h-3.5 w-3.5" />
              +5
            </button>

            <button
              type="button"
              title="Jump to End"
              onClick={() => {
                setPlaying(false);
                setCursorIndex(candles.length);
              }}
              disabled={cursorIndex >= candles.length}
              className="rounded-lg border border-[#D8DAE8] bg-white px-2.5 py-1.5 text-xs font-bold text-[#52506B] hover:text-[#141126] disabled:opacity-40 dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#A5A1C2]"
            >
              End
            </button>
          </div>
        </div>
      </div>

      {/* Interactive Timeline Scrubber + Overlay Style Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] px-3.5 py-2.5 dark:border-[#231F3D] dark:bg-[#0B0A18]">
        <div className="flex min-w-[240px] flex-1 items-center gap-3">
          <span className="font-mono text-[11px] font-bold text-[#52506B] dark:text-[#A5A1C2]">
            Timeline
          </span>
          <input
            type="range"
            min={minCursor}
            max={Math.max(minCursor, candles.length)}
            value={cursorIndex}
            aria-label="Replay bar timeline scrubber"
            onChange={(e) => {
              setPlaying(false);
              setCursorIndex(Number(e.target.value));
            }}
            className="h-2 flex-1 cursor-pointer accent-[#3F5BD9]"
          />
          <span className="w-12 text-right font-mono text-[11px] font-bold text-[#3F5BD9] dark:text-[#9CB0FF]">
            {Math.round(progressPct)}%
          </span>
          <div className="hidden gap-1 sm:flex">
            {[0.25, 0.5, 0.75].map((frac) => (
              <button
                key={frac}
                type="button"
                onClick={() => {
                  setPlaying(false);
                  setCursorIndex(
                    Math.max(minCursor, Math.floor(candles.length * frac))
                  );
                }}
                className="rounded border border-[#D8DAE8] bg-white px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#52506B] hover:text-[#141126] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#A5A1C2]"
              >
                {Math.round(frac * 100)}%
              </button>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {REPLAY_CHART_MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setChartMode(m.id)}
              className={`inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-bold ${
                chartMode === m.id
                  ? "bg-[#1E2232] text-white dark:bg-[#3F5BD9]"
                  : "bg-white text-[#52506B] dark:bg-[#17142C] dark:text-[#A5A1C2]"
              }`}
            >
              <CandlestickChart className="h-3 w-3" />
              {m.label}
            </button>
          ))}

          <div className="mx-1 h-4 w-px bg-[#D8DAE8] dark:bg-[#231F3D]" />

          {[
            { key: "sma_20", label: "SMA 20" },
            { key: "sma_50", label: "SMA 50" },
            { key: "vwap", label: "VWAP" },
            { key: "bb", label: "BB" },
          ].map((ov) => (
            <button
              key={ov.key}
              type="button"
              onClick={() =>
                setOverlays((prev) => ({ ...prev, [ov.key]: !prev[ov.key] }))
              }
              className={`rounded-lg px-2 py-1 text-[11px] font-bold ${
                overlays[ov.key]
                  ? "bg-[#E6F7F5] text-[#0F766E] dark:bg-[#0D9488]/25 dark:text-[#2DD4BF]"
                  : "bg-white text-[#52506B] dark:bg-[#17142C] dark:text-[#A5A1C2]"
              }`}
            >
              {ov.label}
            </button>
          ))}

          <button
            type="button"
            onClick={() => setShowRsi((v) => !v)}
            className={`rounded-lg px-2 py-1 text-[11px] font-bold ${
              showRsi
                ? "bg-violet-100 text-violet-700 dark:bg-violet-500/25 dark:text-violet-300"
                : "bg-white text-[#52506B] dark:bg-[#17142C] dark:text-[#A5A1C2]"
            }`}
          >
            RSI (14)
          </button>

          <button
            type="button"
            onClick={() => setShowSignals((v) => !v)}
            className={`inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-bold ${
              showSignals
                ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/25 dark:text-emerald-300"
                : "bg-white text-[#52506B] dark:bg-[#17142C] dark:text-[#A5A1C2]"
            }`}
          >
            <Activity className="h-3 w-3" />
            Signals
          </button>
        </div>
      </div>

      {/* Replay Chart Stage (Single or Synchronized Dual MTF View) */}
      {error ? (
        <div className="rounded-xl border border-rose-300 bg-rose-50 p-4 text-xs text-rose-800 dark:border-rose-500/40 dark:bg-rose-500/15 dark:text-rose-200">
          {error}
        </div>
      ) : loading ? (
        <div className="flex h-[380px] items-center justify-center rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] text-sm text-[#52506B] dark:border-[#231F3D] dark:bg-[#080712] dark:text-[#A5A1C2]">
          Loading split-adjusted {primaryTf.toUpperCase()} candles for {symbol}...
        </div>
      ) : (
        <div className={`grid gap-4 ${mtfSyncEnabled ? "lg:grid-cols-12" : ""}`}>
          <div className={mtfSyncEnabled ? "lg:col-span-7" : ""}>
            <div className="mb-1.5 flex items-center justify-between text-xs">
              <span className="font-mono font-bold text-[#141126] dark:text-white">
                Primary Replay Pane · {symbol} ({getTimeframeMeta(primaryTf).label})
              </span>
              {activeBar && (
                <span className="font-mono text-[#52506B] dark:text-[#A5A1C2]">
                  Bar Close: <strong className="text-[#3F5BD9] dark:text-[#9CB0FF]">{formatINR(activeClose)}</strong>
                </span>
              )}
            </div>
            <TradingViewChart
              symbol={`${symbol}_REPLAY`}
              interval={primaryTf}
              candles={visibleCandles}
              technicalSeries={visibleTech}
              chartMode={chartMode}
              overlays={overlays}
              theme={theme}
              height={360}
              showVolume={true}
              showHud={true}
              enableDrawingTools={true}
              showRsiPane={showRsi}
              showSignals={showSignals}
              externalMarkers={replayMarkers}
              externalPriceLines={replayPriceLines}
            />
          </div>

          {mtfSyncEnabled && (
            <div className="lg:col-span-5">
              <div className="mb-1.5 flex items-center justify-between text-xs">
                <span className="font-mono font-bold text-[#0F766E] dark:text-[#2DD4BF]">
                  Synced Higher TF Context · {getTimeframeMeta(higherTf).label} (Zero Look-Ahead)
                </span>
                <span className="font-mono text-[11px] text-[#6E6B89]">
                  {syncedHigherCandles.length} bars ≤ T
                </span>
              </div>
              <TradingViewChart
                symbol={`${symbol}_REPLAY_HTF`}
                interval={higherTf}
                candles={syncedHigherCandles}
                technicalSeries={syncedHigherTech}
                chartMode={chartMode}
                overlays={{ sma_20: overlays.sma_20, ema_12: overlays.ema_12 }}
                theme={theme}
                height={360}
                showVolume={true}
                showHud={true}
                enableDrawingTools={false}
                showRsiPane={showRsi}
              />
            </div>
          )}
        </div>
      )}

      {/* Historical Replay Practice Trade Execution Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E4E6F1] bg-[#F8F9FD] px-4 py-3 dark:border-[#231F3D] dark:bg-[#0B0A18]">
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <span className="font-bold text-[#141126] dark:text-white">
            Replay Strategy Practice:
          </span>
          <span className="font-mono text-[#52506B] dark:text-[#A5A1C2]">
            Pos:{" "}
            <strong className="text-[#141126] dark:text-white">
              {replayPosition.qty === 0
                ? "FLAT"
                : `${replayPosition.qty > 0 ? "LONG" : "SHORT"} ${Math.abs(replayPosition.qty)} @ ${formatINR(
                    replayPosition.avgPrice
                  )}`}
            </strong>
          </span>
          <span className="font-mono text-[#52506B] dark:text-[#A5A1C2]">
            Unrealized:{" "}
            <strong className={unrealizedPnl >= 0 ? "text-emerald-600" : "text-rose-600"}>
              {unrealizedPnl >= 0 ? "+" : ""}
              {formatINR(unrealizedPnl)}
            </strong>
          </span>
          <span className="font-mono text-[#52506B] dark:text-[#A5A1C2]">
            Realized:{" "}
            <strong className={realizedPnl >= 0 ? "text-emerald-600" : "text-rose-600"}>
              {realizedPnl >= 0 ? "+" : ""}
              {formatINR(realizedPnl)}
            </strong>
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={!activeBar}
            onClick={() => executeReplayOrder("BUY", 10)}
            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-500 disabled:opacity-40"
          >
            <TrendingUp className="h-3.5 w-3.5" />
            Replay Buy 10
          </button>
          <button
            type="button"
            disabled={!activeBar}
            onClick={() => executeReplayOrder("SELL", 10)}
            className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-rose-500 disabled:opacity-40"
          >
            <TrendingDown className="h-3.5 w-3.5" />
            Replay Sell 10
          </button>
          {replayPosition.qty !== 0 && (
            <button
              type="button"
              onClick={flattenReplayPosition}
              className="inline-flex items-center gap-1 rounded-lg border border-[#D8DAE8] bg-white px-3 py-1.5 text-xs font-bold text-[#141126] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-white"
            >
              <Square className="h-3 w-3" />
              Flatten
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
