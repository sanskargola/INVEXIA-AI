import React, { useCallback, useEffect, useState } from "react";
import { AlertOctagon, Bot, Play, ShieldCheck, Sparkles, Square } from "lucide-react";
import { apiClient, extractApiError } from "../api/client";
import TradingViewChart from "../components/charts/TradingViewChart";
import AppShell from "../components/layout/AppShell";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { formatINR, formatISTTime, formatNum } from "../utils/formatters";

export default function AlgoTradingPage() {
  const { planCode, refreshProfile } = useAuth();
  const { theme } = useTheme();
  const [strategies, setStrategies] = useState([]);
  const [backtests, setBacktests] = useState([]);
  const [deployments, setDeployments] = useState([]);
  const [activeBacktest, setActiveBacktest] = useState(null);

  const [strategyCode, setStrategyCode] = useState("RSI_MEAN_REVERSION");
  const [symbol, setSymbol] = useState("RELIANCE");
  const [timeframe, setTimeframe] = useState("1d");
  const [period, setPeriod] = useState("1y");
  const [initialCapital, setInitialCapital] = useState("100000");
  const [deployMode, setDeployMode] = useState("INTRADAY");
  const [maxQty, setMaxQty] = useState(15);
  const [maxLoss, setMaxLoss] = useState("2500");

  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadAll = useCallback(async () => {
    try {
      const [sRes, bRes, dRes] = await Promise.all([
        apiClient.get("/api/v1/algo/strategies"),
        apiClient.get("/api/v1/algo/backtests"),
        apiClient.get("/api/v1/algo/deployments"),
      ]);
      setStrategies(sRes.data || []);
      const bList = bRes.data || [];
      setBacktests(bList);
      if (bList.length && !activeBacktest) setActiveBacktest(bList[0]);
      setDeployments(dRes.data || []);
    } catch (err) {
      setError(extractApiError(err, "Failed to load strategies & algo runs."));
    }
  }, [activeBacktest]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleActivatePro = async () => {
    setError("");
    try {
      await apiClient.post("/api/v1/users/subscription/activate", {
        plan_code: "PREMIUM_MONTHLY",
      });
      await refreshProfile();
      setNotice("Pro Quant unlocked for all intraday/scalping algos and backtests.");
    } catch (err) {
      setError(extractApiError(err, "Upgrade failed."));
    }
  };

  const handleRunBacktest = async (e) => {
    e.preventDefault();
    setRunning(true);
    setError("");
    setNotice("");
    try {
      const res = await apiClient.post("/api/v1/algo/backtest", {
        strategy_code: strategyCode,
        symbol: symbol.trim().toUpperCase(),
        exchange: "NSE",
        timeframe,
        period,
        initial_capital: Number(initialCapital),
      });
      setActiveBacktest(res.data);
      setBacktests((prev) => [res.data, ...prev]);
      setNotice(`Backtest #${res.data.id} finished across real OHLCV bars (zero look-ahead).`);
    } catch (err) {
      setError(extractApiError(err, "Backtest execution failed."));
    } finally {
      setRunning(false);
    }
  };

  const handleDeployAlgo = async () => {
    setError("");
    setNotice("");
    try {
      const res = await apiClient.post("/api/v1/algo/deployments", {
        strategy_code: strategyCode,
        symbol: symbol.trim().toUpperCase(),
        exchange: "NSE",
        mode: deployMode,
        timeframe: "5m",
        max_position_qty: Number(maxQty),
        max_daily_loss_inr: Number(maxLoss),
      });
      setDeployments((prev) => [res.data, ...prev]);
      setNotice(`Deployed ${res.data.strategy_code} on ${res.data.symbol} (${res.data.mode}) with 15:15 IST square-off.`);
    } catch (err) {
      setError(extractApiError(err, "Deployment failed."));
    }
  };

  const handleKillAll = async () => {
    setError("");
    try {
      const res = await apiClient.post("/api/v1/algo/deployments/kill-all");
      setNotice(`Emergency Kill Switch triggered: ${res.data.killed_count} deployment(s) halted.`);
      await loadAll();
    } catch (err) {
      setError(extractApiError(err, "Kill-all failed."));
    }
  };

  const equityCandles = (activeBacktest?.equity_curve || []).map((pt) => ({
    timestamp: pt.timestamp,
    open: pt.equity,
    high: pt.equity,
    low: pt.equity,
    close: pt.equity,
    volume: 0,
  }));

  return (
    <AppShell>
      <div className="mx-auto max-w-7xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold">
              Unified Strategy Backtester & Live Algo Engine
            </h1>
            <p className="text-sm text-[#52506B] dark:text-[#A5A1C2]">
              Same BaseStrategy logic for event-driven bar t+1 open backtests and live worker execution with 15:15 IST auto square-off.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {planCode === "FREE" && (
              <button
                type="button"
                onClick={handleActivatePro}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#3F5BD9] px-3.5 py-2 text-xs font-bold text-white"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Unlock Pro Strategies
              </button>
            )}
            <button
              type="button"
              onClick={handleKillAll}
              className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-rose-700"
            >
              <AlertOctagon className="h-4 w-4" />
              Emergency Kill All Algos
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-800 dark:border-rose-500/40 dark:bg-rose-500/15 dark:text-rose-200">
            {error}
          </div>
        )}
        {notice && (
          <div className="rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 dark:border-emerald-500/40 dark:bg-emerald-500/15 dark:text-emerald-200">
            {notice}
          </div>
        )}

        {/* Runner & Deployment Controls */}
        <div className="grid gap-6 lg:grid-cols-12">
          <form
            onSubmit={handleRunBacktest}
            className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20] lg:col-span-5"
          >
            <h2 className="flex items-center gap-2 text-sm font-bold">
              <Bot className="h-4 w-4 text-[#3F5BD9]" />
              Configure Strategy (Backtest & Live Algo)
            </h2>
            <label className="mt-4 block text-xs font-semibold">
              Strategy
              <select
                value={strategyCode}
                onChange={(e) => setStrategyCode(e.target.value)}
                className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 text-sm dark:border-[#2A2548] dark:bg-[#141226]"
              >
                {strategies.map((s) => (
                  <option key={s.code} value={s.code}>
                    {s.name} ({s.required_tier})
                  </option>
                ))}
              </select>
            </label>

            <div className="mt-3 grid grid-cols-3 gap-2">
              <label className="block text-xs font-semibold">
                Symbol
                <input
                  value={symbol}
                  onChange={(e) => setSymbol(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 font-mono text-sm dark:border-[#2A2548] dark:bg-[#141226]"
                />
              </label>
              <label className="block text-xs font-semibold">
                Timeframe
                <select
                  value={timeframe}
                  onChange={(e) => setTimeframe(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-2 py-2 text-sm dark:border-[#2A2548] dark:bg-[#141226]"
                >
                  <option value="1d">1D</option>
                  <option value="1h">1H</option>
                  <option value="15m">15m</option>
                </select>
              </label>
              <label className="block text-xs font-semibold">
                History
                <select
                  value={period}
                  onChange={(e) => setPeriod(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-2 py-2 text-sm dark:border-[#2A2548] dark:bg-[#141226]"
                >
                  <option value="6mo">6M</option>
                  <option value="1y">1Y</option>
                  <option value="2y">2Y</option>
                  <option value="3mo">3M</option>
                </select>
              </label>
            </div>

            <div className="mt-3 grid grid-cols-2 gap-2">
              <label className="block text-xs font-semibold">
                Backtest Capital (₹)
                <input
                  type="number"
                  min="1000"
                  value={initialCapital}
                  onChange={(e) => setInitialCapital(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 font-mono text-sm dark:border-[#2A2548] dark:bg-[#141226]"
                />
              </label>
              <label className="block text-xs font-semibold">
                Algo Mode
                <select
                  value={deployMode}
                  onChange={(e) => setDeployMode(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-2 py-2 text-sm dark:border-[#2A2548] dark:bg-[#141226]"
                >
                  <option value="INTRADAY">INTRADAY (15:15 Exit)</option>
                  <option value="SCALPING">SCALPING</option>
                </select>
              </label>
            </div>

            <div className="mt-3 grid grid-cols-2 gap-2">
              <label className="block text-xs font-semibold">
                Max Pos Qty
                <input
                  type="number"
                  min="1"
                  value={maxQty}
                  onChange={(e) => setMaxQty(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 font-mono text-sm dark:border-[#2A2548] dark:bg-[#141226]"
                />
              </label>
              <label className="block text-xs font-semibold">
                Max Daily Loss (₹)
                <input
                  type="number"
                  min="100"
                  value={maxLoss}
                  onChange={(e) => setMaxLoss(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 font-mono text-sm dark:border-[#2A2548] dark:bg-[#141226]"
                />
              </label>
            </div>

            <div className="mt-4 flex gap-2">
              <button
                type="submit"
                disabled={running}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#3F5BD9] py-2.5 text-sm font-bold text-white hover:bg-[#324AB8] disabled:opacity-60"
              >
                <Play className="h-4 w-4" />
                {running ? "Simulating..." : "Run Live Backtest"}
              </button>
              <button
                type="button"
                onClick={handleDeployAlgo}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#3F5BD9] px-4 py-2.5 text-sm font-bold text-[#3F5BD9] hover:bg-[#F0F4FF] dark:text-[#9CB0FF]"
              >
                <ShieldCheck className="h-4 w-4" />
                Deploy Live
              </button>
            </div>
          </form>

          {/* Backtest Results Panel */}
          <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20] lg:col-span-7">
            <h2 className="mb-3 text-sm font-bold">
              {activeBacktest
                ? `Backtest Output: ${activeBacktest.strategy_name} (${activeBacktest.symbol} · ${activeBacktest.start_date} to ${activeBacktest.end_date})`
                : "Event-Driven Backtest Results"}
            </h2>
            {activeBacktest ? (
              <div className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
                  <MiniMetric label="Net P&L" value={formatINR(activeBacktest.total_pnl)} up={Number(activeBacktest.total_pnl) >= 0} />
                  <MiniMetric label="Final Equity" value={formatINR(activeBacktest.final_capital)} />
                  <MiniMetric label="Win Rate" value={`${formatNum(activeBacktest.win_rate, 1)}%`} />
                  <MiniMetric label="Sharpe" value={formatNum(activeBacktest.sharpe_ratio, 2)} />
                  <MiniMetric label="Max DD" value={`${formatNum(activeBacktest.max_drawdown_pct, 2)}%`} />
                  <MiniMetric label="Trades" value={String(activeBacktest.total_trades)} />
                </div>
                {equityCandles.length > 0 && (
                  <TradingViewChart
                    candles={equityCandles}
                    chartMode="area"
                    theme={theme}
                    height={250}
                    showVolume={false}
                  />
                )}
              </div>
            ) : (
              <p className="py-12 text-center text-xs text-[#6E6B89]">
                Select a strategy and symbol, then click &ldquo;Run Live Backtest&rdquo; to execute on adjusted historical NSE candles.
              </p>
            )}
          </div>
        </div>

        {/* Live Algo Deployments + Trade Log */}
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
            <h2 className="mb-3 text-sm font-bold">Active & Recent Algo Deployments</h2>
            <div className="space-y-2.5">
              {deployments.map((d) => (
                <div key={d.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] p-3 text-xs dark:border-[#231F3D] dark:bg-[#080712]">
                  <div>
                    <span className="font-mono font-bold text-[#3F5BD9] dark:text-[#9CB0FF]">{d.symbol}</span>
                    <span className="ml-2 font-bold">{d.strategy_code}</span>
                    <span className="ml-2 rounded bg-white px-1.5 py-0.5 font-semibold dark:bg-[#17142C]">{d.status}</span>
                    <p className="mt-0.5 text-[#6E6B89]">
                      Max Qty: {d.max_position_qty} · Loss Cap: {formatINR(d.max_daily_loss_inr)} · {d.mode}
                    </p>
                  </div>
                  <div className="flex gap-1.5">
                    {d.status === "ACTIVE" ? (
                      <button
                        type="button"
                        onClick={() => apiClient.post(`/api/v1/algo/deployments/${d.id}/pause`).then(loadAll)}
                        className="rounded-lg border border-[#D8DAE8] px-2.5 py-1 font-bold"
                      >
                        Pause
                      </button>
                    ) : d.status === "PAUSED" ? (
                      <button
                        type="button"
                        onClick={() => apiClient.post(`/api/v1/algo/deployments/${d.id}/resume`).then(loadAll)}
                        className="rounded-lg bg-emerald-600 px-2.5 py-1 font-bold text-white"
                      >
                        Resume
                      </button>
                    ) : null}
                    {d.status !== "KILLED" && (
                      <button
                        type="button"
                        onClick={() => apiClient.post(`/api/v1/algo/deployments/${d.id}/kill`).then(loadAll)}
                        className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-2.5 py-1 font-bold text-white"
                      >
                        <Square className="h-3 w-3" />
                        Kill
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {deployments.length === 0 && <p className="text-xs text-[#6E6B89]">No live algo bots deployed yet.</p>}
            </div>
          </div>

          <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
            <h2 className="mb-3 text-sm font-bold">Backtest Trade Audit Log</h2>
            <div className="max-h-72 space-y-2 overflow-y-auto">
              {(activeBacktest?.trades_log || []).map((t, i) => (
                <div key={i} className="flex items-center justify-between border-b border-[#F1F2F8] py-2 text-xs last:border-0 dark:border-[#1E1A36]">
                  <div>
                    <span className="font-bold">{t.side} {t.quantity}</span>
                    <span className="ml-2 text-[#6E6B89]">{t.entry_at} → {t.exit_at}</span>
                    <p className="text-[11px] text-[#6E6B89]">{t.reason}</p>
                  </div>
                  <div className="text-right font-mono">
                    <div>{formatNum(t.entry_price, 2)} → {formatNum(t.exit_price, 2)}</div>
                    <div className={t.pnl_inr >= 0 ? "font-bold text-emerald-600" : "font-bold text-rose-600"}>
                      {formatINR(t.pnl_inr)}
                    </div>
                  </div>
                </div>
              ))}
              {(!activeBacktest?.trades_log || activeBacktest.trades_log.length === 0) && (
                <p className="text-xs text-[#6E6B89]">No completed round-trip trades in the selected backtest window.</p>
              )}
            </div>
            {backtests.length > 1 && (
              <div className="mt-4 border-t border-[#E4E6F1] pt-3 dark:border-[#231F3D]">
                <p className="mb-1.5 text-[11px] font-bold uppercase text-[#6E6B89]">Saved MySQL Runs</p>
                <div className="flex flex-wrap gap-1.5">
                  {backtests.slice(0, 6).map((b) => (
                    <button
                      key={b.id}
                      type="button"
                      onClick={() => setActiveBacktest(b)}
                      className={`rounded-lg px-2.5 py-1 text-[11px] font-bold ${
                        activeBacktest?.id === b.id ? "bg-[#3F5BD9] text-white" : "bg-[#F6F7FB] dark:bg-[#17142C]"
                      }`}
                    >
                      #{b.id} {b.symbol} ({formatNum(b.win_rate, 0)}%) · {formatISTTime(b.created_at)}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}

function MiniMetric({ label, value, up }) {
  const color = up === undefined ? "" : up ? "text-emerald-600" : "text-rose-600";
  return (
    <div className="rounded-xl bg-[#F6F7FB] p-2.5 dark:bg-[#080712]">
      <p className="text-[10px] font-bold uppercase text-[#6E6B89]">{label}</p>
      <p className={`mt-1 font-mono text-sm font-extrabold ${color}`}>{value}</p>
    </div>
  );
}
