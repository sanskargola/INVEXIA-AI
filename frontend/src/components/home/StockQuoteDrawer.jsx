import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowDownRight,
  ArrowUpRight,
  ExternalLink,
  Radio,
  RefreshCw,
  X,
} from "lucide-react";
import { apiClient, extractApiError } from "../../api/client";
import { connectMarketStream } from "../../api/ws";
import { useTheme } from "../../context/ThemeContext";
import { formatINR, formatISTTime, formatNum } from "../../utils/formatters";
import TradingViewChart from "../charts/TradingViewChart";

export default function StockQuoteDrawer({ selectedStock, onClose }) {
  const { theme } = useTheme();
  const [quote, setQuote] = useState(null);
  const [candles, setCandles] = useState([]);
  const [wsState, setWsState] = useState("connecting");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const symbol = selectedStock?.symbol;

  const loadStock = useCallback(async () => {
    if (!symbol) return;
    setLoading(true);
    setError("");
    try {
      const [qRes, cRes] = await Promise.all([
        apiClient.get(`/api/v1/stocks/${encodeURIComponent(symbol)}/quote`, {
          params: { exchange: "NSE" },
        }),
        apiClient.get(`/api/v1/charts/${encodeURIComponent(symbol)}/ohlcv`, {
          params: { interval: "1d", period: "1y", exchange: "NSE" },
        }),
      ]);
      setQuote(qRes.data);
      setCandles(cRes.data.candles || []);
    } catch (err) {
      setError(
        extractApiError(
          err,
          `Could not load live NSE quote for ${symbol}. Ensure Invexia backend is running.`
        )
      );
    } finally {
      setLoading(false);
    }
  }, [symbol]);

  useEffect(() => {
    loadStock();
  }, [loadStock]);

  useEffect(() => {
    if (!symbol) return;
    const disconnect = connectMarketStream(
      symbol,
      "NSE",
      (frame) => {
        if ((frame.type === "snapshot" || frame.type === "tick") && frame.quote) {
          setQuote(frame.quote);
        }
      },
      (status) => setWsState(status)
    );
    return () => disconnect();
  }, [symbol]);

  const week52 = useMemo(() => {
    if (!candles || candles.length === 0) return { high: null, low: null };
    let high = -Infinity;
    let low = Infinity;
    for (const c of candles) {
      const h = Number(c.high);
      const l = Number(c.low);
      if (!Number.isNaN(h) && h > high) high = h;
      if (!Number.isNaN(l) && l < low) low = l;
    }
    return {
      high: high === -Infinity ? null : high,
      low: low === Infinity ? null : low,
    };
  }, [candles]);

  if (!selectedStock) return null;

  const isUp = quote ? Number(quote.change) >= 0 : true;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-[#080712]/70 backdrop-blur-sm">
      <div className="flex h-full w-full max-w-lg flex-col border-l border-[#E4E6F1] bg-white shadow-2xl dark:border-[#2A2548] dark:bg-[#100E20]">
        <div className="flex items-start justify-between border-b border-[#E4E6F1] px-6 py-4 dark:border-[#231F3D]">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-lg font-extrabold text-[#141126] dark:text-[#F4F3FA]">
                {quote?.symbol || symbol}
              </span>
              <span className="rounded bg-[#E6F7F5] px-2 py-0.5 text-[10px] font-bold text-[#0F766E] dark:bg-[#0D9488]/20 dark:text-[#2DD4BF]">
                {quote?.exchange || "NSE"}
              </span>
              {quote?.market_status && (
                <span className="rounded-full bg-[#EEF0F8] px-2.5 py-0.5 text-[10px] font-bold text-[#52506B] dark:bg-[#17142C] dark:text-[#A5A1C2]">
                  {quote.market_status.status}
                </span>
              )}
              <span className="inline-flex items-center gap-1 rounded-full bg-[#EEF0F8] px-2 py-0.5 text-[10px] font-bold text-[#0F766E] dark:bg-[#17142C] dark:text-[#2DD4BF]">
                <Radio className="h-2.5 w-2.5" />
                {wsState}
              </span>
            </div>
            <p className="mt-0.5 text-xs text-[#52506B] dark:text-[#A5A1C2]">
              {quote?.company_name || selectedStock.label}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close stock quote drawer"
            className="rounded-lg p-1.5 text-[#52506B] hover:bg-[#EEF0F8] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#17142C] dark:hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-6">
          {error ? (
            <div className="rounded-xl border border-rose-300 bg-rose-50 p-4 text-xs text-rose-800 dark:border-rose-500/40 dark:bg-rose-500/15 dark:text-rose-200">
              <p>{error}</p>
              <button
                type="button"
                onClick={loadStock}
                className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-[#0D9488] px-3 py-1.5 text-xs font-semibold text-white"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Retry Live Quote
              </button>
            </div>
          ) : loading ? (
            <div className="py-12 text-center text-sm text-[#52506B] dark:text-[#A5A1C2]">
              Fetching live NSE quote &amp; 52-week history for {symbol}...
            </div>
          ) : (
            <>
              {quote && (
                <div className="rounded-2xl border border-[#E4E6F1] bg-[#F6F7FB] p-4 dark:border-[#231F3D] dark:bg-[#17142C]">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="font-mono text-3xl font-extrabold text-[#141126] dark:text-[#F4F3FA]">
                      {formatINR(quote.ltp)}
                    </span>
                    <span
                      className={`inline-flex items-center gap-0.5 rounded-lg px-2 py-1 font-mono text-xs font-bold ${
                        isUp
                          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-500/20 dark:text-emerald-300"
                          : "bg-rose-100 text-rose-800 dark:bg-rose-500/20 dark:text-rose-300"
                      }`}
                    >
                      {isUp ? (
                        <ArrowUpRight className="h-3.5 w-3.5" />
                      ) : (
                        <ArrowDownRight className="h-3.5 w-3.5" />
                      )}
                      {isUp ? "+" : ""}
                      {formatNum(quote.change, 2)} ({isUp ? "+" : ""}
                      {formatNum(quote.pct_change, 2)}%)
                    </span>
                  </div>
                  <p className="mt-1.5 text-[11px] text-[#52506B] dark:text-[#A5A1C2]">
                    Last Exchange Tick: {formatISTTime(quote.timestamp)} IST · Source: {quote.source}
                  </p>
                </div>
              )}

              <div>
                <p className="mb-2 text-xs font-bold uppercase tracking-wider text-[#52506B] dark:text-[#A5A1C2]">
                  1-Year Split-Adjusted Price Trend (NSE)
                </p>
                <TradingViewChart
                  candles={candles}
                  chartMode="area"
                  liveQuote={quote}
                  theme={theme}
                  height={210}
                  showVolume={false}
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <MetricBox label="52-Week High" value={formatINR(week52.high)} />
                <MetricBox label="52-Week Low" value={formatINR(week52.low)} />
                <MetricBox label="Day Open" value={formatINR(quote?.open)} />
                <MetricBox label="Prev Close" value={formatINR(quote?.prev_close)} />
                <MetricBox label="Day High" value={formatINR(quote?.high)} />
                <MetricBox label="Day Low" value={formatINR(quote?.low)} />
              </div>
            </>
          )}
        </div>

        <div className="border-t border-[#E4E6F1] p-5 dark:border-[#231F3D]">
          <Link
            to={`/stocks/${encodeURIComponent(quote?.symbol || symbol)}`}
            onClick={onClose}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#0D9488] to-[#5B46F6] py-3 text-sm font-bold text-white transition hover:brightness-110"
          >
            Open Full Terminal Chart
            <ExternalLink className="h-4 w-4" />
          </Link>
        </div>
      </div>
    </div>
  );
}

function MetricBox({ label, value }) {
  return (
    <div className="rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] px-3.5 py-2.5 dark:border-[#231F3D] dark:bg-[#17142C]">
      <p className="text-[11px] font-medium text-[#52506B] dark:text-[#A5A1C2]">{label}</p>
      <p className="mt-0.5 font-mono text-sm font-bold text-[#141126] dark:text-[#F4F3FA]">{value}</p>
    </div>
  );
}
