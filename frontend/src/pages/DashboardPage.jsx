import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowDownRight,
  ArrowUpRight,
  BarChart3,
  BellRing,
  Bookmark,
  Bot,
  Brain,
  PlayCircle,
  RefreshCw,
  Trash2,
  TrendingUp,
  Wallet,
} from "lucide-react";
import { apiClient, extractApiError } from "../api/client";
import AppShell from "../components/layout/AppShell";
import { useAuth } from "../context/AuthContext";
import { formatINR, formatISTTime, formatNum } from "../utils/formatters";

export default function DashboardPage() {
  const { virtualAccount, planCode } = useAuth();
  const [indices, setIndices] = useState([]);
  const [trending, setTrending] = useState([]);
  const [watchlist, setWatchlist] = useState([]);
  const [marketStatus, setMarketStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setError("");
    try {
      const [idxRes, trendRes, wlRes] = await Promise.allSettled([
        apiClient.get("/api/v1/stocks/indices"),
        apiClient.get("/api/v1/stocks/trending"),
        apiClient.get("/api/v1/users/watchlist"),
      ]);
      if (idxRes.status === "fulfilled") {
        setIndices(idxRes.value.data.indices || []);
        setMarketStatus(idxRes.value.data.market_status);
      }
      if (trendRes.status === "fulfilled") {
        setTrending(trendRes.value.data.stocks || []);
        setMarketStatus((prev) => prev || trendRes.value.data.market_status);
      }
      if (wlRes.status === "fulfilled") {
        setWatchlist(wlRes.value.data || []);
      }
      const failures = [idxRes, trendRes, wlRes].filter((r) => r.status === "rejected");
      if (failures.length > 0) {
        setError(
          extractApiError(
            failures[0].reason,
            "Some market data failed to load. Please refresh or sign in again."
          )
        );
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleAddWatchlist = async (symbol, exchange = "NSE") => {
    try {
      await apiClient.post("/api/v1/users/watchlist", { symbol, exchange });
      const wlRes = await apiClient.get("/api/v1/users/watchlist");
      setWatchlist(wlRes.data || []);
    } catch (err) {
      setError(extractApiError(err, "Could not add to watchlist."));
    }
  };

  const handleRemoveWatchlist = async (instrumentId) => {
    try {
      await apiClient.delete(`/api/v1/users/watchlist/${instrumentId}`);
      setWatchlist((prev) => prev.filter((item) => item.instrument_id !== instrumentId));
    } catch (err) {
      setError(extractApiError(err, "Could not remove from watchlist."));
    }
  };

  return (
    <AppShell marketStatus={marketStatus}>
      <div className="mx-auto max-w-7xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-[#141126] dark:text-[#F4F3FA]">
              Market Overview
            </h1>
            <p className="text-sm text-[#52506B] dark:text-[#A5A1C2]">
              Live NSE/BSE quotes, indices, and your MySQL-backed paper account.
            </p>
          </div>
          <button
            type="button"
            onClick={loadDashboard}
            className="inline-flex items-center gap-2 rounded-xl border border-[#D8DAE8] bg-white px-3.5 py-2 text-xs font-semibold text-[#141126] transition hover:border-[#0D9488] dark:border-[#2A2548] dark:bg-[#100E20] dark:text-[#F4F3FA] dark:hover:border-[#2DD4BF]"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh Live Feed
          </button>
        </div>

        {error && (
          <div className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-800 dark:border-rose-500/40 dark:bg-rose-500/15 dark:text-rose-200">
            {error}
          </div>
        )}

        {/* Summary Grid */}
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-2xl border border-[#B2E6EC] bg-gradient-to-br from-[#E6F7F5] to-white p-5 shadow-sm dark:border-[#1B4C54] dark:from-[#0D2A2E] dark:to-[#100E20]">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-[#0F766E] dark:text-[#2DD4BF]">
                Virtual Balance
              </span>
              <Wallet className="h-4 w-4 text-[#0F766E] dark:text-[#2DD4BF]" />
            </div>
            <p className="mt-2 font-mono text-2xl font-extrabold text-[#141126] dark:text-white">
              {formatINR(virtualAccount?.cash_balance)}
            </p>
            <div className="mt-3 flex items-center justify-between text-xs text-[#52506B] dark:text-[#A5A1C2]">
              <span>Available: {formatINR(virtualAccount?.available_balance)}</span>
              <span className="rounded bg-[#0D9488]/15 px-2 py-0.5 font-bold text-[#0F766E] dark:bg-[#2DD4BF]/15 dark:text-[#2DD4BF]">
                {planCode}
              </span>
            </div>
          </div>

          {indices.map((idx) => {
            const up = Number(idx.change) >= 0;
            return (
              <div
                key={idx.provider_symbol}
                className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-[#52506B] dark:text-[#A5A1C2]">
                    {idx.company_name}
                  </span>
                  <span
                    className={`inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 font-mono text-xs font-bold ${
                      up
                        ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                        : "bg-rose-50 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300"
                    }`}
                  >
                    {up ? (
                      <ArrowUpRight className="h-3.5 w-3.5" />
                    ) : (
                      <ArrowDownRight className="h-3.5 w-3.5" />
                    )}
                    {up ? "+" : ""}
                    {formatNum(idx.pct_change, 2)}%
                  </span>
                </div>
                <p className="mt-2 font-mono text-2xl font-extrabold text-[#141126] dark:text-white">
                  {formatNum(idx.ltp, 2)}
                </p>
                <p className="mt-3 text-xs text-[#6E6B89] dark:text-[#8E8AB0]">
                  Prev Close: {formatNum(idx.prev_close, 2)} ·{" "}
                  {formatISTTime(idx.timestamp)} IST
                </p>
              </div>
            );
          })}
        </div>

        {/* Platform Functions Quick Launcher */}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {[
            {
              to: "/stocks/RELIANCE",
              title: "Live TradingView & Drawing Tools",
              desc: "Candlesticks, Heikin Ashi, Trendlines, Fib, RSI & MACD panes",
              icon: BarChart3,
              accent: "text-[#3F5BD9] bg-[#F0F4FF] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]",
            },
            {
              to: "/replay",
              title: "Multi-TF Chart Playback Studio",
              desc: "Multi-speed (0.25x–10x) & Dual-Timeframe zero look-ahead replay",
              icon: PlayCircle,
              accent: "text-[#0F766E] bg-[#E6F7F5] dark:bg-[#0D9488]/20 dark:text-[#2DD4BF]",
            },
            {
              to: "/paper",
              title: "Paper Broker & VaR Risk",
              desc: "Atomic MySQL INR ledger, limit/SL execution & CSV export",
              icon: Wallet,
              accent: "text-emerald-700 bg-emerald-50 dark:bg-emerald-500/20 dark:text-emerald-300",
            },
            {
              to: "/predictions",
              title: "7-Model ML Forecasts",
              desc: "Walk-forward Linear, RF, SVM, XGBoost, LSTM, GRU & Transformer",
              icon: Brain,
              accent: "text-violet-700 bg-violet-50 dark:bg-violet-500/20 dark:text-violet-300",
            },
            {
              to: "/algo",
              title: "Algo Engine & Backtesting",
              desc: "Unified BaseStrategy backtester, Kill-Switch & 15:15 IST closeout",
              icon: Bot,
              accent: "text-amber-700 bg-amber-50 dark:bg-amber-500/20 dark:text-amber-300",
            },
            {
              to: "/assistant",
              title: "Price Alerts & AI Copilot",
              desc: "Real-time NSE triggers and SEBI-disclaimed market assistant",
              icon: BellRing,
              accent: "text-rose-700 bg-rose-50 dark:bg-rose-500/20 dark:text-rose-300",
            },
          ].map((mod) => {
            const Icon = mod.icon;
            return (
              <Link
                key={mod.to}
                to={mod.to}
                className="flex items-start gap-3.5 rounded-2xl border border-[#E4E6F1] bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-[#3F5BD9] dark:border-[#231F3D] dark:bg-[#100E20] dark:hover:border-[#9CB0FF]"
              >
                <span className={`flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl ${mod.accent}`}>
                  <Icon className="h-5 w-5" />
                </span>
                <div className="min-w-0">
                  <p className="text-sm font-bold text-[#141126] dark:text-white">{mod.title}</p>
                  <p className="mt-0.5 text-xs text-[#52506B] dark:text-[#A5A1C2]">{mod.desc}</p>
                </div>
              </Link>
            );
          })}
        </div>

        {/* Trending & Watchlist */}
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="rounded-2xl border border-[#E4E6F1] bg-white shadow-sm dark:border-[#231F3D] dark:bg-[#100E20] lg:col-span-2">
            <div className="flex items-center justify-between border-b border-[#E4E6F1] px-5 py-4 dark:border-[#231F3D]">
              <div className="flex items-center gap-2">
                <TrendingUp className="h-4 w-4 text-[#0D9488] dark:text-[#2DD4BF]" />
                <h2 className="text-base font-bold text-[#141126] dark:text-[#F4F3FA]">
                  Live NSE Active Leaders
                </h2>
              </div>
              <span className="text-xs text-[#52506B] dark:text-[#A5A1C2]">
                Click any symbol for TradingView Chart &amp; Technicals
              </span>
            </div>

            {loading ? (
              <div className="p-8 text-center text-sm text-[#52506B] dark:text-[#A5A1C2]">
                Fetching live NSE quotes...
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-[#E4E6F1] text-xs uppercase text-[#52506B] dark:border-[#231F3D] dark:text-[#A5A1C2]">
                      <th className="px-5 py-3">Symbol</th>
                      <th className="px-4 py-3 text-right">LTP (INR)</th>
                      <th className="px-4 py-3 text-right">Change</th>
                      <th className="px-4 py-3 text-right">Volume</th>
                      <th className="px-5 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F1F2F8] dark:divide-[#1D1936]">
                    {trending.map((stk) => {
                      const up = Number(stk.change) >= 0;
                      const inWatchlist = watchlist.some(
                        (w) => w.symbol === stk.symbol
                      );
                      return (
                        <tr
                          key={stk.provider_symbol}
                          className="transition hover:bg-[#F6F7FB] dark:hover:bg-[#17142C]"
                        >
                          <td className="px-5 py-3.5">
                            <Link
                              to={`/stocks/${encodeURIComponent(stk.symbol)}`}
                              className="font-mono font-bold text-[#141126] hover:text-[#0F766E] dark:text-[#F4F3FA] dark:hover:text-[#2DD4BF]"
                            >
                              {stk.symbol}
                            </Link>
                            <p className="max-w-[220px] truncate text-xs text-[#52506B] dark:text-[#A5A1C2]">
                              {stk.company_name}
                            </p>
                          </td>
                          <td className="px-4 py-3.5 text-right font-mono font-bold text-[#141126] dark:text-white">
                            {formatINR(stk.ltp)}
                          </td>
                          <td
                            className={`px-4 py-3.5 text-right font-mono text-xs font-bold ${
                              up
                                ? "text-emerald-600 dark:text-emerald-400"
                                : "text-rose-600 dark:text-rose-400"
                            }`}
                          >
                            {up ? "+" : ""}
                            {formatNum(stk.change, 2)} ({up ? "+" : ""}
                            {formatNum(stk.pct_change, 2)}%)
                          </td>
                          <td className="px-4 py-3.5 text-right font-mono text-xs text-[#52506B] dark:text-[#A5A1C2]">
                            {Number(stk.volume || 0).toLocaleString("en-IN")}
                          </td>
                          <td className="px-5 py-3.5 text-right">
                            <div className="inline-flex items-center gap-2">
                              <button
                                type="button"
                                disabled={inWatchlist}
                                onClick={() =>
                                  handleAddWatchlist(stk.symbol, stk.exchange)
                                }
                                title="Add to Watchlist"
                                className="rounded-lg border border-[#D8DAE8] px-2 py-1 text-xs font-semibold text-[#52506B] transition hover:border-[#0D9488] hover:text-[#0F766E] disabled:opacity-40 dark:border-[#2A2548] dark:text-[#A5A1C2] dark:hover:border-[#2DD4BF] dark:hover:text-[#2DD4BF]"
                              >
                                {inWatchlist ? "Saved" : "+ Watch"}
                              </button>
                              <Link
                                to={`/stocks/${encodeURIComponent(stk.symbol)}`}
                                className="rounded-lg bg-[#E6F7F5] px-2.5 py-1 text-xs font-bold text-[#0F766E] transition hover:bg-[#CCF0EC] dark:bg-[#0D9488]/20 dark:text-[#2DD4BF] dark:hover:bg-[#0D9488]/30"
                              >
                                Chart
                              </Link>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Watchlist Panel */}
          <div className="rounded-2xl border border-[#E4E6F1] bg-white shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
            <div className="flex items-center justify-between border-b border-[#E4E6F1] px-5 py-4 dark:border-[#231F3D]">
              <div className="flex items-center gap-2">
                <Bookmark className="h-4 w-4 text-[#D97706] dark:text-[#FBBF24]" />
                <h2 className="text-base font-bold text-[#141126] dark:text-[#F4F3FA]">
                  Watchlist
                </h2>
              </div>
              <span className="text-xs text-[#52506B] dark:text-[#A5A1C2]">
                {watchlist.length} symbols
              </span>
            </div>
            <div className="divide-y divide-[#F1F2F8] dark:divide-[#1D1936]">
              {watchlist.length === 0 ? (
                <div className="p-6 text-center text-sm text-[#52506B] dark:text-[#A5A1C2]">
                  No stocks saved yet. Click{" "}
                  <strong className="text-[#141126] dark:text-white">+ Watch</strong> on any NSE stock.
                </div>
              ) : (
                watchlist.map((item) => {
                  const pct = Number(item.pct_change || 0);
                  const up = pct >= 0;
                  return (
                    <div
                      key={item.id}
                      className="flex items-center justify-between px-5 py-3.5 hover:bg-[#F6F7FB] dark:hover:bg-[#17142C]"
                    >
                      <div>
                        <Link
                          to={`/stocks/${encodeURIComponent(item.symbol)}`}
                          className="font-mono text-sm font-bold text-[#141126] hover:text-[#0F766E] dark:text-white dark:hover:text-[#2DD4BF]"
                        >
                          {item.symbol}
                        </Link>
                        <p className="max-w-[160px] truncate text-xs text-[#52506B] dark:text-[#A5A1C2]">
                          {item.company_name}
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <div className="text-right">
                          <p className="font-mono text-sm font-bold text-[#141126] dark:text-white">
                            {formatINR(item.last_price)}
                          </p>
                          <p
                            className={`font-mono text-xs font-semibold ${
                              up
                                ? "text-emerald-600 dark:text-emerald-400"
                                : "text-rose-600 dark:text-rose-400"
                            }`}
                          >
                            {up ? "+" : ""}
                            {formatNum(pct, 2)}%
                          </p>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleRemoveWatchlist(item.instrument_id)}
                          title="Remove from watchlist"
                          className="rounded p-1 text-[#6E6B89] hover:bg-[#EEF0F8] hover:text-rose-600 dark:text-[#8E8AB0] dark:hover:bg-[#231F3D] dark:hover:text-rose-400"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
