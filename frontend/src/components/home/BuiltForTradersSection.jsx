import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  CandlestickChart,
  CheckCircle2,
  Layers,
  Radio,
  RefreshCw,
  Zap,
} from "lucide-react";
import { apiClient, extractApiError } from "../../api/client";
import { connectMarketStream } from "../../api/ws";
import { useTheme } from "../../context/ThemeContext";
import { computeCausalIndicators } from "../../utils/chartAnalysis";
import { formatINR, formatNum } from "../../utils/formatters";
import TradingViewChart from "../charts/TradingViewChart";

const TRADER_TABS = [
  {
    id: "charts",
    title: "Swifter Charts",
    desc: "Enjoy real-time charting powered by advanced indicators, multi-chart layouts, direct trading from charts, etc.",
    icon: CandlestickChart,
    badge: "Live TradingView Engine",
  },
  {
    id: "orders",
    title: "Fast Order Placement",
    desc: "Execute trades with speed and precision, giving you the edge in dynamic markets.",
    icon: Zap,
    badge: "Instant Margin Preview",
  },
  {
    id: "tradingview",
    title: "Trade with TradingView",
    desc: "Place multiple orders together using Basket Orders on TradingView.",
    icon: Layers,
    badge: "Multi-Order Basket",
  },
];

const SHOWCASE_SYMBOLS = [
  { label: "RELIANCE", exchange: "NSE" },
  { label: "TCS", exchange: "NSE" },
  { label: "INFY", exchange: "NSE" },
  { label: "HDFCBANK", exchange: "NSE" },
  { label: "NIFTY50", exchange: "INDEX" },
];

const TIMEFRAMES = [
  { label: "1D", interval: "15m", period: "5d" },
  { label: "1W", interval: "1h", period: "1mo" },
  { label: "1M", interval: "1d", period: "3mo" },
  { label: "1Y", interval: "1d", period: "1y" },
];

export default function BuiltForTradersSection({
  onOpenAuth,
  externalTab,
}) {
  const { theme } = useTheme();
  const [activeTab, setActiveTab] = useState("charts");
  const [selectedSymbol, setSelectedSymbol] = useState(SHOWCASE_SYMBOLS[0]);
  const [tfKey, setTfKey] = useState("1Y");
  const [chartStyle, setChartStyle] = useState("candlestick");
  const [showSma, setShowSma] = useState(true);
  const [showRsi, setShowRsi] = useState(false);
  const [showTools, setShowTools] = useState(true);
  const [quote, setQuote] = useState(null);
  const [candles, setCandles] = useState([]);
  const [techSeries, setTechSeries] = useState([]);
  const [trendingStocks, setTrendingStocks] = useState([]);
  const [basketSymbols, setBasketSymbols] = useState(["RELIANCE"]);
  const [wsState, setWsState] = useState("connecting");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [qty, setQty] = useState(10);
  const [orderType, setOrderType] = useState("MARKET");
  const [productType, setProductType] = useState("CNC");
  const [orderNotice, setOrderNotice] = useState("");

  useEffect(() => {
    if (externalTab) {
      setActiveTab(externalTab);
    }
  }, [externalTab]);

  const loadReliance = useCallback(async () => {
    setLoading(true);
    setError("");
    const tf = TIMEFRAMES.find((t) => t.label === tfKey) || TIMEFRAMES[3];
    try {
      const [qRes, cRes, tRes] = await Promise.all([
        apiClient.get(`/api/v1/stocks/${encodeURIComponent(selectedSymbol.label)}/quote`, {
          params: { exchange: selectedSymbol.exchange },
        }),
        apiClient.get(`/api/v1/charts/${encodeURIComponent(selectedSymbol.label)}/ohlcv`, {
          params: {
            interval: tf.interval,
            period: tf.period,
            exchange: selectedSymbol.exchange,
          },
        }),
        apiClient.get("/api/v1/stocks/trending"),
      ]);
      const loadedCandles = cRes.data.candles || [];
      setQuote(qRes.data);
      setCandles(loadedCandles);
      setTechSeries(computeCausalIndicators(loadedCandles, tf.interval));
      setTrendingStocks(tRes.data.stocks || []);
    } catch (err) {
      setError(
        extractApiError(
          err,
          `Live ${selectedSymbol.label} - ${selectedSymbol.exchange} data unavailable. Ensure Invexia backend is running.`
        )
      );
    } finally {
      setLoading(false);
    }
  }, [tfKey, selectedSymbol]);

  useEffect(() => {
    loadReliance();
  }, [loadReliance]);

  // Live WebSocket subscription to active showcase symbol
  useEffect(() => {
    const disconnect = connectMarketStream(
      selectedSymbol.label,
      selectedSymbol.exchange,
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
  }, [selectedSymbol]);

  const toggleBasketSymbol = (sym) => {
    setBasketSymbols((prev) =>
      prev.includes(sym) ? prev.filter((s) => s !== sym) : [...prev, sym]
    );
  };

  const handleSimulatedOrder = (side) => {
    if (!quote) return;
    if (activeTab === "tradingview" && basketSymbols.length > 0) {
      const basketQuotes = trendingStocks.filter((s) =>
        basketSymbols.includes(s.symbol)
      );
      const total = basketQuotes.reduce(
        (acc, s) => acc + Number(s.ltp) * Math.max(1, Number(qty || 1)),
        0
      );
      setOrderNotice(
        `Basket ${side} (${basketSymbols.join(", ")}): ${qty} sh each · Est. Value ${formatINR(
          total || Number(quote.ltp) * qty
        )} (₹0 promo brokerage)`
      );
      return;
    }
    const leverage = productType === "MIS" ? 5 : 1;
    const orderVal = Number(quote.ltp) * Math.max(1, Number(qty || 1));
    const margin = orderVal / leverage;
    setOrderNotice(
      `Live ${side} [${orderType}/${productType}]: ${qty} × ${selectedSymbol.label} @ ${formatINR(
        quote.ltp
      )} = ${formatINR(orderVal)} (Est. Margin: ${formatINR(margin)})`
    );
  };

  const isUp = quote ? Number(quote.change) >= 0 : true;

  return (
    <section id="traders" className="bg-[#F6F7FB] py-14 dark:bg-[#080712] sm:py-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid items-center gap-10 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <h2 className="text-2xl font-extrabold tracking-tight text-[#141126] dark:text-[#F4F3FA] sm:text-3xl">
              BUILT FOR TRADERS
            </h2>
            <p className="mt-2 text-sm text-[#52506B] dark:text-[#A5A1C2]">
              Institutional-grade execution speed, live TradingView charting, and seamless order flows.
            </p>

            <div className="mt-7 space-y-3">
              {TRADER_TABS.map((tab) => {
                const Icon = tab.icon;
                const active = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveTab(tab.id)}
                    className={`w-full rounded-r-2xl border-l-4 p-5 text-left transition ${
                      active
                        ? "border-[#0D9488] bg-[#E6F7F5] shadow-sm dark:border-[#2DD4BF] dark:bg-[#17142C]"
                        : "border-transparent bg-white hover:border-[#D8DAE8] hover:bg-[#EEF0F8] dark:bg-[#100E20] dark:hover:border-[#2A2548] dark:hover:bg-[#141226]"
                    }`}
                  >
                    <div className="flex items-center gap-2.5">
                      <Icon
                        className={`h-5 w-5 ${
                          active
                            ? "text-[#0F766E] dark:text-[#2DD4BF]"
                            : "text-[#6E6B89] dark:text-[#8E8AB0]"
                        }`}
                      />
                      <span className="text-base font-bold text-[#141126] dark:text-[#F4F3FA]">
                        {tab.title}
                      </span>
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed text-[#52506B] dark:text-[#A5A1C2]">
                      {tab.desc}
                    </p>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="relative lg:col-span-7">
            <div className="rounded-2xl border border-[#E4E6F1] bg-white p-4 shadow-xl dark:border-[#2A2548] dark:bg-[#100E20] sm:p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-[#E4E6F1] pb-3 dark:border-[#231F3D]">
                <div className="flex flex-wrap items-center gap-2">
                  <div className="flex gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full bg-rose-400" />
                    <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
                    <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
                  </div>
                  <span className="font-mono text-xs font-bold text-[#141126] dark:text-[#F4F3FA]">
                    {selectedSymbol.label} - {selectedSymbol.exchange}
                  </span>
                  {quote?.market_status && (
                    <span className="rounded-full bg-[#EEF0F8] px-2 py-0.5 text-[10px] font-bold text-[#52506B] dark:bg-[#17142C] dark:text-[#A5A1C2]">
                      {quote.market_status.status}
                    </span>
                  )}
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold ${
                      wsState === "connected"
                        ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                        : "bg-slate-100 text-slate-600 dark:bg-[#17142C] dark:text-[#A5A1C2]"
                    }`}
                  >
                    <Radio className="h-2.5 w-2.5" />
                    WS: {wsState}
                  </span>
                </div>

                <div className="flex items-center gap-1">
                  {TIMEFRAMES.map((tf) => (
                    <button
                      key={tf.label}
                      type="button"
                      onClick={() => setTfKey(tf.label)}
                      className={`rounded-md px-2.5 py-1 font-mono text-[11px] font-bold transition ${
                        tfKey === tf.label
                          ? "bg-gradient-to-r from-[#0D9488] to-[#5B46F6] text-white"
                          : "bg-[#F6F7FB] text-[#52506B] hover:bg-[#EEF0F8] dark:bg-[#17142C] dark:text-[#A5A1C2] dark:hover:bg-[#231F3D]"
                      }`}
                    >
                      {tf.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
                {quote ? (
                  <div className="flex items-baseline gap-2.5">
                    <span className="font-mono text-2xl font-extrabold text-[#141126] dark:text-[#F4F3FA]">
                      {formatINR(quote.ltp)}
                    </span>
                    <span
                      className={`font-mono text-xs font-bold ${
                        isUp
                          ? "text-emerald-600 dark:text-emerald-400"
                          : "text-rose-600 dark:text-rose-400"
                      }`}
                    >
                      {isUp ? "+" : ""}
                      {formatNum(quote.change, 2)} ({isUp ? "+" : ""}
                      {formatNum(quote.pct_change, 2)}%)
                    </span>
                  </div>
                ) : (
                  <div className="text-xs text-[#52506B] dark:text-[#A5A1C2]">
                    {loading
                      ? `Loading live ${selectedSymbol.label} - ${selectedSymbol.exchange} feed...`
                      : "Feed paused"}
                  </div>
                )}

                <span className="inline-flex items-center gap-1 rounded-full bg-[#E6F7F5] px-2.5 py-1 text-[11px] font-bold text-[#0F766E] dark:bg-[#0D9488]/20 dark:text-[#2DD4BF]">
                  <Activity className="h-3.5 w-3.5" />
                  {TRADER_TABS.find((t) => t.id === activeTab)?.badge}
                </span>
              </div>

              {/* Showcase Quick Symbol Switch + TradingView Chart Controls */}
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap gap-1">
                  {SHOWCASE_SYMBOLS.map((sym) => (
                    <button
                      key={sym.label}
                      type="button"
                      onClick={() => setSelectedSymbol(sym)}
                      className={`rounded-md px-2 py-1 font-mono text-[11px] font-bold transition ${
                        selectedSymbol.label === sym.label
                          ? "bg-[#3F5BD9] text-white"
                          : "bg-[#F6F7FB] text-[#52506B] hover:text-[#141126] dark:bg-[#17142C] dark:text-[#A5A1C2]"
                      }`}
                    >
                      {sym.label}
                    </button>
                  ))}
                </div>

                <div className="flex flex-wrap items-center gap-1">
                  {[
                    { id: "candlestick", label: "Candles" },
                    { id: "heikin_ashi", label: "Heikin Ashi" },
                    { id: "line", label: "Line" },
                  ].map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setChartStyle(m.id)}
                      className={`rounded-md px-2 py-1 text-[11px] font-semibold ${
                        chartStyle === m.id
                          ? "bg-[#1E2232] text-white dark:bg-[#3F5BD9]"
                          : "bg-[#F6F7FB] text-[#52506B] dark:bg-[#17142C] dark:text-[#A5A1C2]"
                      }`}
                    >
                      {m.label}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => setShowSma((s) => !s)}
                    className={`rounded-md px-2 py-1 text-[11px] font-bold ${
                      showSma
                        ? "bg-[#E6F7F5] text-[#0F766E] dark:bg-[#0D9488]/25 dark:text-[#2DD4BF]"
                        : "bg-[#F6F7FB] text-[#52506B] dark:bg-[#17142C]"
                    }`}
                  >
                    SMA20
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowRsi((r) => !r)}
                    className={`rounded-md px-2 py-1 text-[11px] font-bold ${
                      showRsi
                        ? "bg-violet-100 text-violet-700 dark:bg-violet-500/25 dark:text-violet-300"
                        : "bg-[#F6F7FB] text-[#52506B] dark:bg-[#17142C]"
                    }`}
                  >
                    RSI
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowTools((t) => !t)}
                    className={`rounded-md px-2 py-1 text-[11px] font-bold ${
                      showTools
                        ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/25 dark:text-[#9CB0FF]"
                        : "bg-[#F6F7FB] text-[#52506B] dark:bg-[#17142C]"
                    }`}
                  >
                    Tools
                  </button>
                </div>
              </div>

              {error ? (
                <div className="flex h-[290px] flex-col items-center justify-center rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] p-4 text-center dark:border-[#231F3D] dark:bg-[#080712]">
                  <p className="text-xs text-[#52506B] dark:text-[#A5A1C2]">{error}</p>
                  <button
                    type="button"
                    onClick={loadReliance}
                    className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-[#0D9488] px-3 py-1.5 text-xs font-semibold text-white"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Retry Live Feed
                  </button>
                </div>
              ) : loading ? (
                <div className="flex h-[290px] items-center justify-center rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] text-xs text-[#52506B] dark:border-[#231F3D] dark:bg-[#080712] dark:text-[#A5A1C2]">
                  Fetching live NSE candles for {selectedSymbol.label}...
                </div>
              ) : (
                <TradingViewChart
                  symbol={selectedSymbol.label}
                  interval={TIMEFRAMES.find((t) => t.label === tfKey)?.interval || "1d"}
                  candles={candles}
                  technicalSeries={techSeries}
                  chartMode={activeTab === "charts" ? chartStyle : "area"}
                  overlays={{ sma_20: showSma }}
                  liveQuote={quote}
                  theme={theme}
                  height={285}
                  showVolume={activeTab !== "orders"}
                  showHud={true}
                  enableDrawingTools={showTools}
                  showRsiPane={showRsi}
                />
              )}

              {/* Contextual tab controls */}
              {activeTab === "tradingview" && trendingStocks.length > 0 && (
                <div className="mt-3 flex flex-wrap items-center gap-1.5 rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] p-2.5 dark:border-[#231F3D] dark:bg-[#080712]">
                  <span className="mr-1 text-[11px] font-bold text-[#52506B] dark:text-[#A5A1C2]">
                    Live Basket:
                  </span>
                  {trendingStocks.slice(0, 5).map((stk) => {
                    const selected = basketSymbols.includes(stk.symbol);
                    return (
                      <button
                        key={stk.symbol}
                        type="button"
                        onClick={() => toggleBasketSymbol(stk.symbol)}
                        className={`rounded-md px-2 py-1 font-mono text-[11px] font-bold transition ${
                          selected
                            ? "bg-[#5B46F6] text-white"
                            : "bg-white text-[#52506B] dark:bg-[#17142C] dark:text-[#A5A1C2]"
                        }`}
                      >
                        {stk.symbol} {formatINR(stk.ltp)}
                      </button>
                    );
                  })}
                </div>
              )}

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#F6F7FB] p-3 dark:bg-[#17142C]">
                <div className="flex flex-wrap items-center gap-2">
                  <label className="text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
                    Qty:
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={10000}
                    value={qty}
                    onChange={(e) => setQty(Math.max(1, Number(e.target.value)))}
                    className="w-16 rounded-lg border border-[#D8DAE8] bg-white px-2 py-1 font-mono text-xs font-bold text-[#141126] focus:border-[#0D9488] focus:outline-none dark:border-[#2A2548] dark:bg-[#080712] dark:text-white dark:focus:border-[#2DD4BF]"
                  />
                  {activeTab === "orders" && (
                    <>
                      <select
                        value={orderType}
                        onChange={(e) => setOrderType(e.target.value)}
                        aria-label="Order type"
                        className="rounded-lg border border-[#D8DAE8] bg-white px-2 py-1 text-xs font-bold text-[#141126] dark:border-[#2A2548] dark:bg-[#080712] dark:text-white"
                      >
                        <option value="MARKET">MARKET</option>
                        <option value="LIMIT">LIMIT</option>
                        <option value="SL">SL</option>
                      </select>
                      <select
                        value={productType}
                        onChange={(e) => setProductType(e.target.value)}
                        aria-label="Product type"
                        className="rounded-lg border border-[#D8DAE8] bg-white px-2 py-1 text-xs font-bold text-[#141126] dark:border-[#2A2548] dark:bg-[#080712] dark:text-white"
                      >
                        <option value="CNC">CNC (1x)</option>
                        <option value="MIS">MIS (5x)</option>
                      </select>
                    </>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleSimulatedOrder("BUY")}
                    className="rounded-lg bg-emerald-600 px-4 py-1.5 text-xs font-bold text-white transition hover:bg-emerald-500"
                  >
                    BUY
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSimulatedOrder("SELL")}
                    className="rounded-lg bg-rose-600 px-4 py-1.5 text-xs font-bold text-white transition hover:bg-rose-500"
                  >
                    SELL
                  </button>
                  <Link
                    to={`/stocks/${encodeURIComponent(selectedSymbol.label)}?exchange=${encodeURIComponent(selectedSymbol.exchange)}`}
                    className="rounded-lg border border-[#D8DAE8] bg-white px-3 py-1.5 text-xs font-semibold text-[#141126] transition hover:border-[#0D9488] hover:text-[#0F766E] dark:border-[#2A2548] dark:bg-[#100E20] dark:text-[#F4F3FA] dark:hover:border-[#2DD4BF] dark:hover:text-[#2DD4BF]"
                  >
                    Full Chart &amp; Replay
                  </Link>
                </div>
              </div>

              {orderNotice && (
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-300 bg-emerald-50 px-3.5 py-2 text-xs text-emerald-900 dark:border-emerald-500/40 dark:bg-emerald-500/15 dark:text-emerald-200">
                  <span className="inline-flex items-center gap-1.5 font-semibold">
                    <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                    {orderNotice}
                  </span>
                  <button
                    type="button"
                    onClick={() => onOpenAuth("register")}
                    className="font-bold text-[#0F766E] hover:underline dark:text-[#2DD4BF]"
                  >
                    Open Account to Execute →
                  </button>
                </div>
              )}
            </div>

            <div className="mt-4 hidden rounded-2xl border border-[#2A2548] bg-[#141126] p-3.5 text-white shadow-2xl xl:absolute xl:-bottom-4 xl:-right-4 xl:mt-0 xl:block xl:w-52">
              <div className="flex items-center justify-between text-[10px] text-[#A5A1C2]">
                <span>INVEXIA MOBILE</span>
                <span className="font-bold text-[#2DD4BF]">NSE</span>
              </div>
              <p className="mt-1 font-mono text-xs font-bold">{selectedSymbol.label}</p>
              <p className="font-mono text-base font-extrabold">
                {quote ? formatINR(quote.ltp) : "—"}
              </p>
              <div className="mt-2 grid grid-cols-2 gap-1.5">
                <button
                  type="button"
                  onClick={() => handleSimulatedOrder("BUY")}
                  className="rounded-lg bg-[#2DD4BF] py-1 text-[10px] font-extrabold text-[#062825]"
                >
                  QUICK BUY
                </button>
                <button
                  type="button"
                  onClick={() => handleSimulatedOrder("SELL")}
                  className="rounded-lg bg-rose-500 py-1 text-[10px] font-extrabold text-white"
                >
                  QUICK SELL
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
