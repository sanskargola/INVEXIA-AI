import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  Activity,
  BarChart2,
  BookmarkPlus,
  Brain,
  CandlestickChart,
  Gauge,
  LineChart,
  Maximize2,
  Radio,
  RefreshCw,
  RotateCcw,
  TrendingUp,
} from "lucide-react";
import { apiClient, extractApiError } from "../api/client";
import { connectMarketStream } from "../api/ws";
import ChartPlaybackSection from "../components/charts/ChartPlaybackSection";
import TradingViewChart from "../components/charts/TradingViewChart";
import AppShell from "../components/layout/AppShell";
import MarketStatusBadge from "../components/layout/MarketStatusBadge";
import { useTheme } from "../context/ThemeContext";
import {
  CHART_TIMEFRAMES,
  computeCausalIndicators,
  getTimeframeMeta,
  resampleCandles,
} from "../utils/chartAnalysis";
import { formatINR, formatISTTime, formatNum } from "../utils/formatters";

const QUICK_TICKERS = [
  { symbol: "RELIANCE", exchange: "NSE" },
  { symbol: "TCS", exchange: "NSE" },
  { symbol: "INFY", exchange: "NSE" },
  { symbol: "HDFCBANK", exchange: "NSE" },
  { symbol: "ICICIBANK", exchange: "NSE" },
  { symbol: "SBIN", exchange: "NSE" },
  { symbol: "ITC", exchange: "NSE" },
  { symbol: "NIFTY50", exchange: "INDEX" },
  { symbol: "SENSEX", exchange: "INDEX" },
];

const CHART_STYLES = [
  { id: "candlestick", label: "Candles", icon: CandlestickChart },
  { id: "hollow", label: "Hollow", icon: CandlestickChart },
  { id: "heikin_ashi", label: "Heikin Ashi", icon: TrendingUp },
  { id: "bar", label: "Bars", icon: BarChart2 },
  { id: "line", label: "Line", icon: LineChart },
  { id: "area", label: "Area", icon: Activity },
];

const SIGNAL_STYLES = {
  STRONG_BUY:
    "border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-500/40 dark:bg-emerald-500/20 dark:text-emerald-300",
  BUY: "border-emerald-200 bg-emerald-50/70 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-400",
  NEUTRAL:
    "border-[#D8DAE8] bg-[#EEF0F8] text-[#52506B] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#A5A1C2]",
  SELL: "border-rose-200 bg-rose-50/70 text-rose-700 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-400",
  STRONG_SELL:
    "border-rose-300 bg-rose-50 text-rose-800 dark:border-rose-500/40 dark:bg-rose-500/20 dark:text-rose-300",
};

export default function StockAnalysisPage() {
  const { symbol = "RELIANCE" } = useParams();
  const [searchParams] = useSearchParams();
  const exchange = searchParams.get("exchange") || "NSE";
  const navigate = useNavigate();
  const { theme } = useTheme();

  const [interval, setInterval] = useState("1d");
  const [period, setPeriod] = useState("1y");
  const [chartMode, setChartMode] = useState("candlestick");
  const [scaleMode, setScaleMode] = useState("normal");
  const [fitTrigger, setFitTrigger] = useState(0);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [liveSync, setLiveSync] = useState(true);

  const [overlays, setOverlays] = useState({
    sma_20: true,
    sma_50: false,
    ema_12: false,
    ema_26: false,
    vwap: false,
    bb: false,
  });
  const [showVolume, setShowVolume] = useState(true);
  const [showRsiPane, setShowRsiPane] = useState(true);
  const [showMacdPane, setShowMacdPane] = useState(false);
  const [showSignals, setShowSignals] = useState(true);

  const [quote, setQuote] = useState(null);
  const [candles, setCandles] = useState([]);
  const [tech, setTech] = useState(null);
  const [wsState, setWsState] = useState("connecting");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [watchlistMsg, setWatchlistMsg] = useState("");
  const [orderSide, setOrderSide] = useState("BUY");
  const [orderQty, setOrderQty] = useState(1);
  const [orderMsg, setOrderMsg] = useState("");
  const [forecast, setForecast] = useState(null);
  const [fundamentals, setFundamentals] = useState(null);
  const [sentiment, setSentiment] = useState(null);

  const loadData = useCallback(
    async (silent = false) => {
      if (!silent) {
        setLoading(true);
        setError("");
      }
      const tfMeta = getTimeframeMeta(interval);
      const effectivePeriod = period || tfMeta.defaultPeriod;
      try {
        const [quoteRes, chartRes, techRes] = await Promise.all([
          apiClient.get(`/api/v1/stocks/${encodeURIComponent(symbol)}/quote`, {
            params: { exchange },
          }),
          apiClient.get(`/api/v1/charts/${encodeURIComponent(symbol)}/ohlcv`, {
            params: { interval: tfMeta.apiInterval, period: effectivePeriod, exchange },
          }),
          apiClient.get(`/api/v1/technical/${encodeURIComponent(symbol)}`, {
            params: { interval: tfMeta.apiInterval, period: effectivePeriod, exchange },
          }),
        ]);

        let rawCandles = chartRes.data.candles || [];
        let rawTech = techRes.data;

        // Resample deterministically if viewing client-aggregated timeframes (30m from 15m, 1w from 1d)
        if (interval !== tfMeta.apiInterval && rawCandles.length > 0) {
          const resampled = resampleCandles(rawCandles, interval);
          const causalSeries = computeCausalIndicators(resampled, interval);
          rawCandles = resampled;
          rawTech = {
            ...techRes.data,
            series: causalSeries,
          };
        }

        setQuote(quoteRes.data);
        setCandles(rawCandles);
        setTech(rawTech);

        if (!silent) {
          apiClient
            .get(`/api/v1/predictions/${encodeURIComponent(symbol)}`, {
              params: { model: "linear_regression", exchange },
            })
            .then((res) => setForecast(res.data))
            .catch(() => setForecast(null));
          apiClient
            .get(`/api/v1/analytics/${encodeURIComponent(symbol)}/fundamentals`, {
              params: { exchange },
            })
            .then((res) => setFundamentals(res.data))
            .catch(() => setFundamentals(null));
          apiClient
            .get(`/api/v1/analytics/${encodeURIComponent(symbol)}/sentiment`, {
              params: { exchange },
            })
            .then((res) => setSentiment(res.data))
            .catch(() => setSentiment(null));
        }
      } catch (err) {
        if (!silent) {
          setError(extractApiError(err, `Failed to load live NSE data for ${symbol}.`));
        }
      } finally {
        if (!silent) {
          setLoading(false);
        }
      }
    },
    [symbol, exchange, interval, period]
  );

  useEffect(() => {
    loadData(false);
  }, [loadData]);

  // Live WebSocket quote stream updating active live chart candle in real time
  useEffect(() => {
    const disconnect = connectMarketStream(
      symbol,
      exchange,
      (frame) => {
        if ((frame.type === "snapshot" || frame.type === "tick") && frame.quote) {
          setQuote(frame.quote);
        } else if (frame.type === "heartbeat" && frame.market_status) {
          setQuote((prev) =>
            prev ? { ...prev, market_status: frame.market_status } : prev
          );
        }
      },
      (status) => setWsState(status)
    );
    return () => disconnect();
  }, [symbol, exchange]);

  // Periodic candle sync during LIVE / PRE_OPEN sessions when liveSync is enabled
  useEffect(() => {
    if (!liveSync) return undefined;
    const statusVal = quote?.market_status?.status;
    if (statusVal !== "LIVE" && statusVal !== "PRE_OPEN") return undefined;
    const timer = window.setInterval(() => {
      loadData(true);
    }, 20000);
    return () => window.clearInterval(timer);
  }, [liveSync, quote?.market_status?.status, loadData]);

  const handleTimeframeClick = (tf) => {
    setInterval(tf.value);
    setPeriod(tf.defaultPeriod);
  };

  const toggleOverlay = (key) => {
    setOverlays((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const handleQuickOrder = async () => {
    setOrderMsg("");
    try {
      const res = await apiClient.post("/api/v1/paper/orders", {
        symbol: quote?.symbol || symbol.toUpperCase(),
        exchange: quote?.exchange || exchange,
        side: orderSide,
        order_type: "MARKET",
        product_type: "CNC",
        quantity: Number(orderQty),
      });
      setOrderMsg(
        `${res.data.status}: ${res.data.side} ${res.data.quantity} @ ${
          res.data.avg_fill_price ? formatINR(res.data.avg_fill_price) : "open"
        }`
      );
    } catch (err) {
      setOrderMsg(extractApiError(err, "Order failed."));
    }
  };

  const handleSaveWatchlist = async () => {
    setWatchlistMsg("");
    try {
      await apiClient.post("/api/v1/users/watchlist", {
        symbol: quote?.symbol || symbol.toUpperCase(),
        exchange: quote?.exchange || exchange,
      });
      setWatchlistMsg("Added to watchlist");
    } catch {
      setWatchlistMsg("Could not save");
    }
  };

  const scrollToPlaybackStudio = () => {
    document.querySelector("#playback-studio")?.scrollIntoView({ behavior: "smooth" });
  };

  const snap = tech?.snapshot;
  const up = quote ? Number(quote.change) >= 0 : true;

  return (
    <AppShell marketStatus={quote?.market_status}>
      <div className="mx-auto max-w-7xl space-y-6">
        {error && (
          <div className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-800 dark:border-rose-500/40 dark:bg-rose-500/15 dark:text-rose-200">
            {error}
          </div>
        )}

        {/* Quick Live Market Watchbar */}
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[#E4E6F1] bg-white px-4 py-2.5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="mr-1 text-[11px] font-bold uppercase tracking-wider text-[#6E6B89]">
              Quick Chart:
            </span>
            {QUICK_TICKERS.map((item) => {
              const active = symbol.toUpperCase() === item.symbol;
              return (
                <button
                  key={item.symbol}
                  type="button"
                  onClick={() =>
                    navigate(
                      `/stocks/${encodeURIComponent(item.symbol)}?exchange=${encodeURIComponent(
                        item.exchange
                      )}`
                    )
                  }
                  className={`rounded-lg px-2.5 py-1 font-mono text-xs font-bold transition ${
                    active
                      ? "bg-[#3F5BD9] text-white shadow-sm"
                      : "bg-[#F6F7FB] text-[#52506B] hover:bg-[#EEF0F8] hover:text-[#141126] dark:bg-[#17142C] dark:text-[#A5A1C2] dark:hover:text-white"
                  }`}
                >
                  {item.symbol}
                </button>
              );
            })}
          </div>

          <button
            type="button"
            onClick={scrollToPlaybackStudio}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#3F5BD9]/40 bg-[#F0F4FF] px-3 py-1 text-xs font-bold text-[#3F5BD9] transition hover:bg-[#3F5BD9] hover:text-white dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
          >
            <Gauge className="h-3.5 w-3.5" />
            Chart Playback Studio ↓
          </button>
        </div>

        {/* Live Quote Header */}
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="font-mono text-2xl font-extrabold text-[#141126] dark:text-white">
                {quote?.symbol || symbol.toUpperCase()}
              </h1>
              <span className="rounded bg-[#E6F7F5] px-2 py-0.5 text-xs font-bold text-[#0F766E] dark:bg-[#17142C] dark:text-[#2DD4BF]">
                {quote?.exchange || exchange}
              </span>
              <MarketStatusBadge marketStatus={quote?.market_status} />
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                  wsState === "connected"
                    ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                    : "bg-[#EEF0F8] text-[#52506B] dark:bg-[#17142C] dark:text-[#A5A1C2]"
                }`}
              >
                <Radio className="h-3 w-3" />
                WS: {wsState}
              </span>
              <button
                type="button"
                onClick={() => setLiveSync((v) => !v)}
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                  liveSync
                    ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                    : "bg-[#EEF0F8] text-[#6E6B89] dark:bg-[#17142C]"
                }`}
              >
                Live Sync: {liveSync ? "ON" : "OFF"}
              </button>
            </div>
            <p className="mt-1 text-sm text-[#52506B] dark:text-[#A5A1C2]">
              {quote?.company_name || "Loading NSE/BSE instrument..."}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-4">
            {quote && (
              <div className="text-right">
                <p className="font-mono text-3xl font-extrabold text-[#141126] dark:text-white">
                  {formatINR(quote.ltp)}
                </p>
                <p
                  className={`font-mono text-sm font-bold ${
                    up
                      ? "text-emerald-600 dark:text-emerald-400"
                      : "text-rose-600 dark:text-rose-400"
                  }`}
                >
                  {up ? "+" : ""}
                  {formatNum(quote.change, 2)} ({up ? "+" : ""}
                  {formatNum(quote.pct_change, 2)}%) · {formatISTTime(quote.timestamp)} IST
                </p>
              </div>
            )}

            <button
              type="button"
              onClick={() => loadData(false)}
              title="Refresh live quote & OHLCV bars"
              className="inline-flex items-center gap-1 rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 text-xs font-semibold text-[#141126] transition hover:border-[#3F5BD9] hover:text-[#3F5BD9] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#F4F3FA]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </button>

            <button
              type="button"
              onClick={handleSaveWatchlist}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3.5 py-2 text-xs font-semibold text-[#141126] transition hover:border-[#0D9488] hover:text-[#0F766E] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#F4F3FA] dark:hover:border-[#2DD4BF] dark:hover:text-[#2DD4BF]"
            >
              <BookmarkPlus className="h-4 w-4" />
              {watchlistMsg || "Watchlist"}
            </button>
          </div>
        </div>

        {/* SECTION 1: Live TradingView Chart & Analysis Studio */}
        <section aria-label="Live TradingView Chart Studio" className="space-y-3">
          <div className="space-y-2.5 rounded-2xl border border-[#E4E6F1] bg-white p-4 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
            {/* Top Row: Timeframes + Chart Types + Scale & Fullscreen */}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-1.5">
                {CHART_TIMEFRAMES.map((tf) => (
                  <button
                    key={tf.value}
                    type="button"
                    onClick={() => handleTimeframeClick(tf)}
                    className={`rounded-lg px-2.5 py-1.5 font-mono text-xs font-bold transition ${
                      interval === tf.value
                        ? "bg-gradient-to-r from-[#0D9488] to-[#3F5BD9] text-white shadow-sm"
                        : "bg-[#F6F7FB] text-[#52506B] hover:bg-[#EEF0F8] dark:bg-[#17142C] dark:text-[#A5A1C2] dark:hover:bg-[#231F3D]"
                    }`}
                  >
                    {tf.label}
                  </button>
                ))}

                <div className="mx-1.5 h-5 w-px bg-[#E4E6F1] dark:bg-[#231F3D]" />

                {CHART_STYLES.map((style) => {
                  const Icon = style.icon;
                  return (
                    <button
                      key={style.id}
                      type="button"
                      onClick={() => setChartMode(style.id)}
                      className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
                        chartMode === style.id
                          ? "bg-[#1E2232] text-white dark:bg-[#3F5BD9]"
                          : "text-[#52506B] hover:bg-[#F6F7FB] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#17142C] dark:hover:text-white"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {style.label}
                    </button>
                  );
                })}
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                {[
                  { id: "normal", label: "Auto" },
                  { id: "log", label: "Log" },
                  { id: "percent", label: "%" },
                ].map((sc) => (
                  <button
                    key={sc.id}
                    type="button"
                    onClick={() => setScaleMode(sc.id)}
                    className={`rounded-lg px-2 py-1 font-mono text-[11px] font-bold ${
                      scaleMode === sc.id
                        ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/25 dark:text-[#9CB0FF]"
                        : "bg-[#F6F7FB] text-[#52506B] dark:bg-[#17142C] dark:text-[#A5A1C2]"
                    }`}
                  >
                    {sc.label}
                  </button>
                ))}

                <button
                  type="button"
                  onClick={() => setFitTrigger((t) => t + 1)}
                  title="Reset zoom & fit all bars"
                  className="inline-flex items-center gap-1 rounded-lg bg-[#F6F7FB] px-2.5 py-1 text-[11px] font-bold text-[#52506B] hover:text-[#141126] dark:bg-[#17142C] dark:text-[#A5A1C2] dark:hover:text-white"
                >
                  <RotateCcw className="h-3 w-3" />
                  Fit
                </button>

                <button
                  type="button"
                  onClick={() => setIsFullscreen((f) => !f)}
                  className="inline-flex items-center gap-1 rounded-lg border border-[#D8DAE8] bg-white px-2.5 py-1 text-[11px] font-bold text-[#141126] hover:border-[#3F5BD9] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-white"
                >
                  <Maximize2 className="h-3 w-3" />
                  {isFullscreen ? "Exit Full" : "Fullscreen"}
                </button>
              </div>
            </div>

            {/* Second Row: Overlays + Lower Sub-Panes + Signals */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#F1F2F8] pt-2.5 dark:border-[#1E1A36]">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="mr-1 text-[11px] font-bold uppercase tracking-wider text-[#6E6B89]">
                  Overlays:
                </span>
                {[
                  { key: "sma_20", label: "SMA 20" },
                  { key: "sma_50", label: "SMA 50" },
                  { key: "ema_12", label: "EMA 12" },
                  { key: "ema_26", label: "EMA 26" },
                  { key: "vwap", label: "VWAP" },
                  { key: "bb", label: "Bollinger (20,2)" },
                ].map((ov) => (
                  <button
                    key={ov.key}
                    type="button"
                    onClick={() => toggleOverlay(ov.key)}
                    className={`rounded-lg border px-2.5 py-1 text-xs font-semibold transition ${
                      overlays[ov.key]
                        ? "border-[#0D9488] bg-[#E6F7F5] text-[#0F766E] dark:border-[#2DD4BF]/50 dark:bg-[#0D9488]/20 dark:text-[#2DD4BF]"
                        : "border-[#E4E6F1] bg-[#F6F7FB] text-[#52506B] hover:text-[#141126] dark:border-[#231F3D] dark:bg-[#17142C] dark:text-[#A5A1C2] dark:hover:text-white"
                    }`}
                  >
                    {ov.label}
                  </button>
                ))}
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                <span className="mr-1 text-[11px] font-bold uppercase tracking-wider text-[#6E6B89]">
                  Panes &amp; Signals:
                </span>
                <button
                  type="button"
                  onClick={() => setShowVolume((v) => !v)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-bold ${
                    showVolume
                      ? "bg-[#EEF0F8] text-[#141126] dark:bg-[#231F3D] dark:text-white"
                      : "bg-[#F6F7FB] text-[#6E6B89] dark:bg-[#17142C]"
                  }`}
                >
                  Volume
                </button>
                <button
                  type="button"
                  onClick={() => setShowRsiPane((v) => !v)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-bold ${
                    showRsiPane
                      ? "bg-violet-100 text-violet-800 dark:bg-violet-500/25 dark:text-violet-300"
                      : "bg-[#F6F7FB] text-[#6E6B89] dark:bg-[#17142C]"
                  }`}
                >
                  RSI (14) Pane
                </button>
                <button
                  type="button"
                  onClick={() => setShowMacdPane((v) => !v)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-bold ${
                    showMacdPane
                      ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/25 dark:text-[#9CB0FF]"
                      : "bg-[#F6F7FB] text-[#6E6B89] dark:bg-[#17142C]"
                  }`}
                >
                  MACD Pane
                </button>
                <button
                  type="button"
                  onClick={() => setShowSignals((v) => !v)}
                  className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-bold ${
                    showSignals
                      ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-500/25 dark:text-emerald-300"
                      : "bg-[#F6F7FB] text-[#6E6B89] dark:bg-[#17142C]"
                  }`}
                >
                  <Activity className="h-3 w-3" />
                  Signals
                </button>
              </div>
            </div>
          </div>

          {loading ? (
            <div className="flex h-[460px] items-center justify-center rounded-2xl border border-[#E4E6F1] bg-white text-sm text-[#52506B] dark:border-[#231F3D] dark:bg-[#100E20] dark:text-[#A5A1C2]">
              Loading split-adjusted NSE OHLCV candles from MySQL / Live Feed...
            </div>
          ) : (
            <TradingViewChart
              symbol={quote?.symbol || symbol.toUpperCase()}
              interval={interval}
              candles={candles}
              technicalSeries={tech?.series || []}
              chartMode={chartMode}
              overlays={overlays}
              liveQuote={quote}
              theme={theme}
              height={isFullscreen ? 540 : 460}
              showVolume={showVolume}
              showHud={true}
              enableDrawingTools={true}
              showRsiPane={showRsiPane}
              showMacdPane={showMacdPane}
              showSignals={showSignals}
              scaleMode={scaleMode}
              isFullscreen={isFullscreen}
              onToggleFullscreen={() => setIsFullscreen((f) => !f)}
              fitTrigger={fitTrigger}
            />
          )}
        </section>

        {/* Quick Paper Order Ticket & ML Forecast */}
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold">Quick Paper Order Ticket</h2>
              <Link
                to="/paper"
                className="text-xs font-bold text-[#3F5BD9] hover:underline dark:text-[#9CB0FF]"
              >
                Full Broker &amp; Risk ↗
              </Link>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              {["BUY", "SELL"].map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setOrderSide(s)}
                  className={`rounded-lg px-3.5 py-1.5 text-xs font-bold ${
                    orderSide === s
                      ? s === "BUY"
                        ? "bg-emerald-600 text-white"
                        : "bg-rose-600 text-white"
                      : "bg-[#F6F7FB] text-[#52506B] dark:bg-[#17142C]"
                  }`}
                >
                  {s}
                </button>
              ))}
              <input
                type="number"
                min="1"
                value={orderQty}
                onChange={(e) => setOrderQty(e.target.value)}
                className="w-24 rounded-lg border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-1.5 font-mono text-xs dark:border-[#2A2548] dark:bg-[#141226]"
              />
              <button
                type="button"
                onClick={handleQuickOrder}
                className="rounded-lg bg-[#3F5BD9] px-4 py-1.5 text-xs font-bold text-white hover:bg-[#324AB8]"
              >
                Execute Market
              </button>
            </div>
            {orderMsg && (
              <p className="mt-2 font-mono text-xs text-[#3F5BD9] dark:text-[#9CB0FF]">
                {orderMsg}
              </p>
            )}
          </div>

          <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-1.5 text-sm font-bold">
                <Brain className="h-4 w-4 text-[#3F5BD9]" />
                ML Next-Session Outlook
              </h2>
              <Link
                to="/predictions"
                className="text-xs font-bold text-[#3F5BD9] hover:underline dark:text-[#9CB0FF]"
              >
                7-Model Ensemble ↗
              </Link>
            </div>
            {forecast ? (
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 font-mono text-xs">
                <div>
                  <span className="text-[#6E6B89]">Target:</span>{" "}
                  <span className="text-sm font-extrabold">
                    {formatINR(forecast.predicted_close)}
                  </span>
                  <span
                    className={`ml-2 font-bold ${
                      Number(forecast.predicted_return) >= 0
                        ? "text-emerald-600"
                        : "text-rose-600"
                    }`}
                  >
                    ({Number(forecast.predicted_return) >= 0 ? "+" : ""}
                    {formatNum(Number(forecast.predicted_return) * 100, 2)}%)
                  </span>
                </div>
                <span className="rounded-full bg-[#F0F4FF] px-2.5 py-0.5 font-bold text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]">
                  {forecast.signal || forecast.predicted_direction}
                </span>
              </div>
            ) : (
              <p className="mt-3 text-xs text-[#6E6B89]">Computing live forecast...</p>
            )}
          </div>
        </div>

        {/* SECTION 2: Dedicated Separate Multi-Timeframe & Multi-Speed Chart Playback Studio */}
        <ChartPlaybackSection
          symbol={quote?.symbol || symbol.toUpperCase()}
          exchange={quote?.exchange || exchange}
          theme={theme}
          allowSymbolSwitch={false}
        />

        {/* Live Fundamentals & Sentiment */}
        {(fundamentals || sentiment) && (
          <div className="grid gap-4 lg:grid-cols-2">
            {fundamentals && (
              <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
                <h2 className="text-sm font-bold">
                  Live Fundamentals ({fundamentals.sector})
                </h2>
                <div className="mt-3 grid grid-cols-3 gap-3 text-xs">
                  <div>
                    <span className="text-[#6E6B89]">P/E (TTM)</span>
                    <p className="font-mono font-bold">
                      {fundamentals.pe_ratio ? formatNum(fundamentals.pe_ratio, 2) : "—"}
                    </p>
                  </div>
                  <div>
                    <span className="text-[#6E6B89]">EPS</span>
                    <p className="font-mono font-bold">
                      {fundamentals.eps ? formatNum(fundamentals.eps, 2) : "—"}
                    </p>
                  </div>
                  <div>
                    <span className="text-[#6E6B89]">Beta</span>
                    <p className="font-mono font-bold">
                      {fundamentals.beta ? formatNum(fundamentals.beta, 2) : "—"}
                    </p>
                  </div>
                  <div>
                    <span className="text-[#6E6B89]">Profit Margin</span>
                    <p className="font-mono font-bold">
                      {fundamentals.profit_margin
                        ? `${formatNum(fundamentals.profit_margin * 100, 1)}%`
                        : "—"}
                    </p>
                  </div>
                  <div>
                    <span className="text-[#6E6B89]">52W Low</span>
                    <p className="font-mono font-bold">
                      {fundamentals.fifty_two_week_low
                        ? formatINR(fundamentals.fifty_two_week_low)
                        : "—"}
                    </p>
                  </div>
                  <div>
                    <span className="text-[#6E6B89]">52W High</span>
                    <p className="font-mono font-bold">
                      {fundamentals.fifty_two_week_high
                        ? formatINR(fundamentals.fifty_two_week_high)
                        : "—"}
                    </p>
                  </div>
                </div>
              </div>
            )}
            {sentiment && (
              <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-bold">Live News &amp; Momentum Sentiment</h2>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                      sentiment.label === "BULLISH"
                        ? "bg-emerald-50 text-emerald-700"
                        : sentiment.label === "BEARISH"
                        ? "bg-rose-50 text-rose-700"
                        : "bg-[#EEF0F8] text-[#52506B]"
                    }`}
                  >
                    {sentiment.label} ({formatNum(sentiment.score, 2)})
                  </span>
                </div>
                <div className="mt-2.5 space-y-1.5 text-xs text-[#52506B] dark:text-[#A5A1C2]">
                  {(sentiment.headlines || []).slice(0, 3).map((h, i) => (
                    <p key={i} className="truncate">
                      •{" "}
                      <span className="font-semibold text-[#141126] dark:text-white">
                        {h.title}
                      </span>
                    </p>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Vectorized Technical Indicators Summary Grid */}
        <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-[#0D9488] dark:text-[#2DD4BF]" />
              <h2 className="text-base font-bold text-[#141126] dark:text-[#F4F3FA]">
                Vectorized Technical Analysis ({interval.toUpperCase()})
              </h2>
            </div>
            {snap && (
              <span
                className={`rounded-full border px-3 py-1 text-xs font-bold ${
                  SIGNAL_STYLES[snap.summary_signal] || SIGNAL_STYLES.NEUTRAL
                }`}
              >
                {snap.summary_signal.replace("_", " ")}
              </span>
            )}
          </div>

          {snap ? (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <IndicatorCard
                label="RSI (14)"
                value={formatNum(snap.rsi_14, 2)}
                sub={
                  Number(snap.rsi_14) < 30
                    ? "Oversold zone"
                    : Number(snap.rsi_14) > 70
                    ? "Overbought zone"
                    : "Neutral momentum"
                }
              />
              <IndicatorCard
                label="MACD (12, 26, 9)"
                value={formatNum(snap.macd, 2)}
                sub={`Signal: ${formatNum(snap.macd_signal, 2)} · Hist: ${formatNum(
                  snap.macd_hist,
                  2
                )}`}
              />
              <IndicatorCard
                label="Moving Averages"
                value={`SMA20: ${formatNum(snap.sma_20, 2)}`}
                sub={`SMA50: ${formatNum(snap.sma_50, 2)} · EMA12: ${formatNum(
                  snap.ema_12,
                  2
                )}`}
              />
              <IndicatorCard
                label="Bollinger Bands (20, 2)"
                value={`${formatNum(snap.bb_lower, 2)} – ${formatNum(
                  snap.bb_upper,
                  2
                )}`}
                sub={`Middle: ${formatNum(snap.bb_middle, 2)}`}
              />
              <IndicatorCard
                label="ATR (14)"
                value={formatNum(snap.atr_14, 2)}
                sub="Average True Range volatility"
              />
              <IndicatorCard
                label="VWAP"
                value={formatINR(snap.vwap)}
                sub="Volume-Weighted Avg Price"
              />
              <IndicatorCard
                label="Stoch RSI (14, 3, 3)"
                value={`%K: ${formatNum(snap.stoch_rsi_k, 2)}`}
                sub={`%D: ${formatNum(snap.stoch_rsi_d, 2)}`}
              />
              <IndicatorCard
                label="OHLC Session Range"
                value={`${formatNum(quote?.low, 2)} – ${formatNum(quote?.high, 2)}`}
                sub={`Open: ${formatNum(quote?.open, 2)} · Vol: ${Number(
                  quote?.volume || 0
                ).toLocaleString("en-IN")}`}
              />
            </div>
          ) : (
            <p className="text-sm text-[#52506B] dark:text-[#A5A1C2]">
              Technical indicator snapshot unavailable.
            </p>
          )}
        </div>
      </div>
    </AppShell>
  );
}

function IndicatorCard({ label, value, sub }) {
  return (
    <div className="rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] p-3.5 dark:border-[#231F3D] dark:bg-[#080712]">
      <p className="text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">{label}</p>
      <p className="mt-1 font-mono text-base font-extrabold text-[#141126] dark:text-white">
        {value}
      </p>
      <p className="mt-1 text-xs text-[#6E6B89] dark:text-[#8E8AB0]">{sub}</p>
    </div>
  );
}
