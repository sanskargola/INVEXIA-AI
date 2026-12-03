import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowDownRight,
  ArrowUpRight,
  ExternalLink,
  RefreshCw,
  X,
} from "lucide-react";
import { apiClient, extractApiError } from "../../api/client";
import { useTheme } from "../../context/ThemeContext";
import { formatNum } from "../../utils/formatters";
import TradingViewChart from "../charts/TradingViewChart";

const FEED_TABS = [
  { id: "stocks", label: "NSE Stocks" },
  { id: "indices", label: "Indices" },
  { id: "fno", label: "F&O" },
  { id: "etf", label: "ETFs" },
  { id: "ipo", label: "Live IPOs" },
  { id: "mutual_funds", label: "Mutual Funds" },
  { id: "commodities", label: "Commodities" },
  { id: "metals", label: "Metals" },
  { id: "us_stocks", label: "US Stocks" },
  { id: "news", label: "News" },
];

function formatCurrencyValue(val, currency = "INR") {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  if (currency === "PTS") return formatNum(val, 2);
  if (currency === "USD") {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(Number(val));
  }
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Number(val));
}

export default function LiveFeedDrawer({ target, onClose, onSelectNseStock }) {
  const { theme } = useTheme();
  const normalizedTarget =
    typeof target === "string" ? { category: target } : target;
  const targetCat = normalizedTarget?.category || null;
  const targetSub = normalizedTarget?.subfilter || null;
  const targetScheme = normalizedTarget?.schemeCode || null;

  const [activeCat, setActiveCat] = useState(targetCat || "stocks");
  const [activeSub, setActiveSub] = useState(targetSub);
  const [feed, setFeed] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Selected inline chart inside the drawer
  const [chartTarget, setChartTarget] = useState(null);
  const [chartCandles, setChartCandles] = useState([]);
  const [chartLoading, setChartLoading] = useState(false);

  const handleInspectChart = useCallback(async (item, catOverride) => {
    const catToUse = catOverride || activeCat;
    setChartLoading(true);
    setChartTarget(item);
    try {
      if (catToUse === "mutual_funds") {
        const res = await apiClient.get(
          `/api/v1/stocks/mf-history/${encodeURIComponent(item.scheme_code)}`
        );
        setChartCandles(res.data.candles || []);
        if (res.data?.scheme_name) {
          setChartTarget((prev) => ({
            ...(prev || item),
            scheme_name: res.data.scheme_name,
            amc: res.data.fund_house || item.amc,
          }));
        }
      } else {
        const res = await apiClient.get("/api/v1/stocks/live-chart", {
          params: { symbol: item.symbol, interval: "1d", period: "6mo" },
        });
        setChartCandles(res.data.candles || []);
      }
    } catch {
      setChartCandles([]);
    } finally {
      setChartLoading(false);
    }
  }, [activeCat]);

  useEffect(() => {
    if (targetCat) {
      setActiveCat(targetCat);
      setActiveSub(targetSub);
      setChartTarget(null);
      setChartCandles([]);
      if (targetScheme) {
        handleInspectChart(
          {
            scheme_code: targetScheme,
            scheme_name: `AMFI Scheme ${targetScheme}`,
            amc: "AMFI Live NAV History",
          },
          "mutual_funds"
        );
      }
    }
  }, [targetCat, targetSub, targetScheme, handleInspectChart]);

  const loadFeed = useCallback(async (cat, sub) => {
    if (!cat) return;
    setLoading(true);
    setError("");
    try {
      const res = await apiClient.get(
        `/api/v1/stocks/live-feed/${encodeURIComponent(cat)}`,
        { params: sub ? { subfilter: sub } : undefined }
      );
      setFeed(res.data);
    } catch (err) {
      setError(
        extractApiError(err, `Unable to fetch live feed for ${cat}.`)
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (targetCat) {
      loadFeed(activeCat, activeSub);
    }
  }, [targetCat, activeCat, activeSub, loadFeed]);

  if (!targetCat) return null;

  const items = feed?.items || [];

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-[#080712]/75 backdrop-blur-sm">
      <div className="flex h-full w-full max-w-2xl flex-col border-l border-[#E4E6F1] bg-white shadow-2xl dark:border-[#2A2548] dark:bg-[#100E20]">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-[#E4E6F1] px-6 py-4 dark:border-[#231F3D]">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-lg font-extrabold text-[#141126] dark:text-[#F4F3FA]">
                {feed?.title || "Live Market Feed Explorer"}
              </h3>
              {feed?.market_status && (
                <span className="rounded-full bg-[#F0F4FF] px-2.5 py-0.5 text-[10px] font-bold text-[#3F5BD9] dark:bg-[#17142C] dark:text-[#9CB0FF]">
                  {feed.market_status}
                </span>
              )}
              {activeSub && (
                <button
                  type="button"
                  onClick={() => setActiveSub(null)}
                  className="rounded-full border border-[#3F5BD9]/40 bg-[#F0F4FF] px-2.5 py-0.5 text-[10px] font-bold text-[#3F5BD9] hover:bg-[#E1E8FF] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                >
                  Clear Filter ×
                </button>
              )}
            </div>
            <p className="mt-0.5 text-xs text-[#52506B] dark:text-[#A5A1C2]">
              Real-time external data streams (NSE India, AMFI, Yahoo Finance, RSS)
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => loadFeed(activeCat, activeSub)}
              aria-label="Refresh live feed"
              className="rounded-lg border border-[#D8DAE8] p-1.5 text-[#52506B] hover:border-[#3F5BD9] hover:text-[#3F5BD9] dark:border-[#2A2548] dark:text-[#A5A1C2] dark:hover:border-[#9CB0FF] dark:hover:text-[#9CB0FF]"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close live feed drawer"
              className="rounded-lg p-1.5 text-[#52506B] hover:bg-[#EEF0F8] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#17142C] dark:hover:text-white"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Category Switcher Tabs */}
        <div className="flex gap-1.5 overflow-x-auto border-b border-[#E4E6F1] px-6 py-2.5 dark:border-[#231F3D]">
          {FEED_TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => {
                setActiveCat(t.id);
                setActiveSub(null);
                setChartTarget(null);
                setChartCandles([]);
              }}
              className={`whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                activeCat === t.id
                  ? "bg-[#3F5BD9] text-white"
                  : "bg-[#F5F7FA] text-[#52506B] hover:bg-[#F0F4FF] hover:text-[#3F5BD9] dark:bg-[#17142C] dark:text-[#A5A1C2] dark:hover:bg-[#231F3D]"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {/* Body */}
        <div className="flex-1 space-y-4 overflow-y-auto p-6">
          {/* Inline Chart Preview when an instrument/MF is clicked */}
          {chartTarget && (
            <div className="rounded-2xl border border-[#E4E6F1] bg-[#F6F7FB] p-4 dark:border-[#2A2548] dark:bg-[#080712]">
              <div className="mb-2 flex items-center justify-between gap-2">
                <div>
                  <p className="font-mono text-sm font-extrabold text-[#141126] dark:text-white">
                    {chartTarget.display || chartTarget.scheme_name}
                  </p>
                  <p className="text-[11px] text-[#52506B] dark:text-[#A5A1C2]">
                    {chartTarget.name || chartTarget.amc} · Live Historical Series
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {chartTarget.nse_symbol && (
                    <Link
                      to={`/stocks/${encodeURIComponent(chartTarget.nse_symbol)}`}
                      onClick={onClose}
                      className="inline-flex items-center gap-1 rounded-lg bg-[#0D9488] px-2.5 py-1 text-[11px] font-bold text-white"
                    >
                      Terminal
                      <ExternalLink className="h-3 w-3" />
                    </Link>
                  )}
                  <button
                    type="button"
                    onClick={() => setChartTarget(null)}
                    className="rounded px-2 py-1 text-xs font-semibold text-[#52506B] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:text-white"
                  >
                    Hide Chart
                  </button>
                </div>
              </div>
              {chartLoading ? (
                <div className="flex h-[200px] items-center justify-center text-xs text-[#52506B] dark:text-[#A5A1C2]">
                  Loading live historical series...
                </div>
              ) : (
                <TradingViewChart
                  candles={chartCandles}
                  chartMode="area"
                  theme={theme}
                  height={200}
                  showVolume={false}
                />
              )}
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-rose-300 bg-rose-50 p-4 text-xs text-rose-800 dark:border-rose-500/40 dark:bg-rose-500/15 dark:text-rose-200">
              {error}
            </div>
          )}

          {loading ? (
            <div className="py-12 text-center text-sm text-[#52506B] dark:text-[#A5A1C2]">
              Fetching live external market data...
            </div>
          ) : items.length === 0 ? (
            <div className="rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] p-6 text-center text-xs text-[#52506B] dark:border-[#231F3D] dark:bg-[#17142C] dark:text-[#A5A1C2]">
              No live entries returned from upstream exchange at this moment. Click Refresh to retry.
            </div>
          ) : activeCat === "ipo" ? (
            <div className="space-y-3">
              {items.map((ipo, idx) => (
                <div
                  key={`${ipo.symbol}-${idx}`}
                  className="rounded-2xl border border-[#E4E6F1] bg-[#F6F7FB] p-4 dark:border-[#231F3D] dark:bg-[#17142C]"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <span className="font-mono text-xs font-bold text-[#0F766E] dark:text-[#2DD4BF]">
                        {ipo.symbol || "IPO"}
                      </span>
                      <h4 className="text-sm font-extrabold text-[#141126] dark:text-white">
                        {ipo.company_name}
                      </h4>
                    </div>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                        ipo.status === "Active"
                          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-500/20 dark:text-emerald-300"
                          : "bg-indigo-100 text-indigo-800 dark:bg-[#5B46F6]/25 dark:text-[#A594FF]"
                      }`}
                    >
                      {ipo.status}
                    </span>
                  </div>
                  <div className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
                    <div>
                      <span className="text-[11px] text-[#52506B] dark:text-[#A5A1C2]">Price Band</span>
                      <p className="font-mono font-bold text-[#141126] dark:text-white">{ipo.issue_price}</p>
                    </div>
                    <div>
                      <span className="text-[11px] text-[#52506B] dark:text-[#A5A1C2]">Issue Window</span>
                      <p className="font-mono font-semibold text-[#141126] dark:text-white">
                        {ipo.start_date} – {ipo.end_date}
                      </p>
                    </div>
                    <div>
                      <span className="text-[11px] text-[#52506B] dark:text-[#A5A1C2]">Subscription</span>
                      <p className="font-mono font-bold text-[#D97706] dark:text-[#FBBF24]">
                        {ipo.subscription_times || "Opens Soon"}
                      </p>
                    </div>
                  </div>
                  {ipo.allotment_note && (
                    <p className="mt-2.5 rounded-lg bg-[#F0F4FF] px-3 py-1.5 text-[11px] font-medium text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]">
                      {ipo.allotment_note}
                    </p>
                  )}
                </div>
              ))}
            </div>
          ) : activeCat === "mutual_funds" ? (
            <div className="space-y-2.5">
              {items.map((mf) => {
                const up = Number(mf.change) >= 0;
                return (
                  <button
                    key={mf.scheme_code}
                    type="button"
                    onClick={() => handleInspectChart(mf)}
                    className="flex w-full items-center justify-between gap-4 rounded-2xl border border-[#E4E6F1] bg-[#F6F7FB] p-4 text-left transition hover:border-[#0D9488] dark:border-[#231F3D] dark:bg-[#17142C] dark:hover:border-[#2DD4BF]"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-[#E6F7F5] px-2 py-0.5 text-[10px] font-bold text-[#0F766E] dark:bg-[#0D9488]/20 dark:text-[#2DD4BF]">
                          {mf.category}
                        </span>
                        <span className="text-[11px] text-[#52506B] dark:text-[#A5A1C2]">
                          {mf.nav_date}
                        </span>
                      </div>
                      <p className="mt-1 truncate text-sm font-bold text-[#141126] dark:text-white">
                        {mf.scheme_name}
                      </p>
                      <p className="text-xs text-[#52506B] dark:text-[#A5A1C2]">
                        {mf.amc} · Click for 1Y AMFI NAV Chart
                      </p>
                    </div>
                    <div className="flex-shrink-0 text-right">
                      <p className="font-mono text-sm font-extrabold text-[#141126] dark:text-white">
                        ₹{formatNum(mf.nav, 2)}
                      </p>
                      <p
                        className={`font-mono text-xs font-bold ${
                          up ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600 dark:text-rose-400"
                        }`}
                      >
                        {up ? "+" : ""}
                        {formatNum(mf.pct_change, 2)}% (1D)
                      </p>
                      {mf.return_1y_pct && (
                        <p className="font-mono text-[11px] font-semibold text-[#5B46F6] dark:text-[#A594FF]">
                          1Y: {Number(mf.return_1y_pct) >= 0 ? "+" : ""}
                          {formatNum(mf.return_1y_pct, 2)}%
                        </p>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          ) : activeCat === "news" ? (
            <div className="space-y-3">
              {items.map((article, idx) => (
                <a
                  key={`${article.link}-${idx}`}
                  href={article.link}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="block rounded-2xl border border-[#E4E6F1] bg-[#F6F7FB] p-4 transition hover:border-[#0D9488] dark:border-[#231F3D] dark:bg-[#17142C] dark:hover:border-[#2DD4BF]"
                >
                  <div className="flex items-center justify-between gap-2 text-[11px] font-bold text-[#0F766E] dark:text-[#2DD4BF]">
                    <span>{article.source}</span>
                    <ExternalLink className="h-3.5 w-3.5" />
                  </div>
                  <h4 className="mt-1.5 text-sm font-bold leading-snug text-[#141126] dark:text-white">
                    {article.title}
                  </h4>
                  <p className="mt-1.5 text-[11px] text-[#52506B] dark:text-[#A5A1C2]">
                    {article.published_at}
                  </p>
                </a>
              ))}
            </div>
          ) : (
            <div className="space-y-2.5">
              {items.map((item) => {
                const up = Number(item.change) >= 0;
                return (
                  <div
                    key={item.symbol}
                    className="flex items-center justify-between gap-3 rounded-2xl border border-[#E4E6F1] bg-[#F6F7FB] p-4 dark:border-[#231F3D] dark:bg-[#17142C]"
                  >
                    <button
                      type="button"
                      onClick={() => handleInspectChart(item)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-sm font-extrabold text-[#141126] hover:text-[#0F766E] dark:text-white dark:hover:text-[#2DD4BF]">
                          {item.display}
                        </span>
                        <span className="rounded bg-white px-1.5 py-0.5 text-[10px] font-bold text-[#52506B] dark:bg-[#231F3D] dark:text-[#A5A1C2]">
                          {item.currency}
                        </span>
                      </div>
                      <p className="truncate text-xs text-[#52506B] dark:text-[#A5A1C2]">
                        {item.name} · Click for live 6M chart
                      </p>
                    </button>

                    <div className="flex items-center gap-3">
                      <div className="text-right">
                        <p className="font-mono text-sm font-extrabold text-[#141126] dark:text-white">
                          {formatCurrencyValue(item.ltp, item.currency)}
                        </p>
                        <p
                          className={`inline-flex items-center gap-0.5 font-mono text-xs font-bold ${
                            up
                              ? "text-emerald-600 dark:text-emerald-400"
                              : "text-rose-600 dark:text-rose-400"
                          }`}
                        >
                          {up ? (
                            <ArrowUpRight className="h-3 w-3" />
                          ) : (
                            <ArrowDownRight className="h-3 w-3" />
                          )}
                          {up ? "+" : ""}
                          {formatNum(item.pct_change, 2)}%
                        </p>
                      </div>
                      {item.nse_symbol && item.currency === "INR" && (
                        <button
                          type="button"
                          onClick={() => {
                            onClose();
                            onSelectNseStock?.({
                              symbol: item.nse_symbol,
                              label: item.name,
                            });
                          }}
                          className="rounded-lg bg-[#E6F7F5] px-2.5 py-1.5 text-[11px] font-bold text-[#0F766E] hover:bg-[#CCF0EC] dark:bg-[#0D9488]/20 dark:text-[#2DD4BF]"
                        >
                          Quote
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

