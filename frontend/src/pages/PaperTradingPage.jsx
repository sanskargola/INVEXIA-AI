import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowDownRight,
  ArrowUpRight,
  Download,
  RefreshCw,
  ShieldAlert,
  Wallet,
  XCircle,
} from "lucide-react";
import { apiClient, extractApiError } from "../api/client";
import AppShell from "../components/layout/AppShell";
import { useAuth } from "../context/AuthContext";
import { formatINR, formatISTTime, formatNum } from "../utils/formatters";

export default function PaperTradingPage() {
  const { refreshProfile } = useAuth();
  const [summary, setSummary] = useState(null);
  const [orders, setOrders] = useState([]);
  const [trades, setTrades] = useState([]);
  const [ledger, setLedger] = useState([]);
  const [risk, setRisk] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Order form
  const [symbol, setSymbol] = useState("RELIANCE");
  const [exchange, setExchange] = useState("NSE");
  const [side, setSide] = useState("BUY");
  const [orderType, setOrderType] = useState("MARKET");
  const [productType, setProductType] = useState("CNC");
  const [quantity, setQuantity] = useState(1);
  const [limitPrice, setLimitPrice] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Cash transfer form
  const [transferAmt, setTransferAmt] = useState("25000");

  const load = useCallback(async () => {
    setError("");
    try {
      const [sumRes, ordRes, trdRes, ledRes, rskRes] = await Promise.all([
        apiClient.get("/api/v1/paper/summary"),
        apiClient.get("/api/v1/paper/orders"),
        apiClient.get("/api/v1/paper/trades"),
        apiClient.get("/api/v1/paper/ledger"),
        apiClient.get("/api/v1/paper/risk"),
      ]);
      setSummary(sumRes.data);
      setOrders(ordRes.data || []);
      setTrades(trdRes.data || []);
      setLedger(ledRes.data || []);
      setRisk(rskRes.data || null);
      await refreshProfile();
    } catch (err) {
      setError(extractApiError(err, "Could not load live paper account."));
    }
  }, [refreshProfile]);

  useEffect(() => {
    load();
  }, [load]);

  const placeOrder = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      const payload = {
        symbol: symbol.trim().toUpperCase(),
        exchange,
        side,
        order_type: orderType,
        product_type: productType,
        quantity: Number(quantity),
      };
      if (orderType === "LIMIT") {
        payload.limit_price = Number(limitPrice);
      }
      const res = await apiClient.post("/api/v1/paper/orders", payload);
      setNotice(
        res.data.status === "REJECTED"
          ? `Rejected: ${res.data.rejection_reason}`
          : `${res.data.status}: ${res.data.side} ${res.data.quantity} ${res.data.symbol} @ ${
              res.data.avg_fill_price ? formatINR(res.data.avg_fill_price) : formatINR(res.data.limit_price)
            }`
      );
      await load();
    } catch (err) {
      setError(extractApiError(err, "Order rejected."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancelOrder = async (orderId) => {
    setError("");
    try {
      await apiClient.post(`/api/v1/paper/orders/${orderId}/cancel`);
      setNotice(`Cancelled open order #${orderId} and released reserve.`);
      await load();
    } catch (err) {
      setError(extractApiError(err, "Could not cancel order."));
    }
  };

  const handleClosePosition = async (positionId) => {
    setError("");
    try {
      const res = await apiClient.post(`/api/v1/paper/positions/${positionId}/close`);
      setNotice(`Squared off ${res.data.symbol} @ ${formatINR(res.data.avg_fill_price)}.`);
      await load();
    } catch (err) {
      setError(extractApiError(err, "Could not close position."));
    }
  };

  const handleTransfer = async (kind) => {
    setError("");
    try {
      await apiClient.post(`/api/v1/paper/${kind}`, {
        amount: Number(transferAmt),
      });
      setNotice(`${kind === "deposit" ? "Deposited" : "Withdrew"} ₹${formatNum(transferAmt, 2)} in MySQL virtual ledger.`);
      await load();
    } catch (err) {
      setError(extractApiError(err, `Cash ${kind} failed.`));
    }
  };

  const handleDownloadCsv = async () => {
    try {
      const res = await apiClient.get("/api/v1/paper/report", { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = "invexia_paper_trades.csv";
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(extractApiError(err, "CSV export failed."));
    }
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-7xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold text-[#141126] dark:text-[#F4F3FA]">
              Atomic Paper Broker & Portfolio Risk
            </h1>
            <p className="text-sm text-[#52506B] dark:text-[#A5A1C2]">
              Live NSE/BSE execution with MySQL 8 row-level locking (SELECT FOR UPDATE), statutory fee math, and parametric VaR.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleDownloadCsv}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#D8DAE8] bg-white px-3.5 py-2 text-xs font-semibold hover:border-[#3F5BD9] dark:border-[#2A2548] dark:bg-[#100E20]"
            >
              <Download className="h-3.5 w-3.5" />
              Export Trades CSV
            </button>
            <button
              type="button"
              onClick={load}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#3F5BD9] px-3.5 py-2 text-xs font-bold text-white hover:bg-[#324AB8]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh Marks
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

        {/* Top KPI Cards */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <Metric label="Net Equity" value={formatINR(summary?.equity)} icon={<Wallet className="h-4 w-4 text-[#3F5BD9]" />} />
          <Metric label="Available Cash" value={formatINR(summary?.available_balance)} />
          <Metric label="Reserved Margin" value={formatINR(summary?.reserved_balance)} />
          <Metric
            label="Unrealized P&L"
            value={formatINR(summary?.unrealized_pnl)}
            tone={Number(summary?.unrealized_pnl || 0) >= 0 ? "up" : "down"}
          />
          <Metric
            label="Realized P&L"
            value={formatINR(summary?.realized_pnl)}
            tone={Number(summary?.realized_pnl || 0) >= 0 ? "up" : "down"}
          />
        </div>

        <div className="grid gap-6 lg:grid-cols-[370px,1fr]">
          {/* Left Column: Order Ticket & Virtual Cash Controls */}
          <div className="space-y-6">
            <form
              onSubmit={placeOrder}
              className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]"
            >
              <h2 className="text-sm font-bold text-[#141126] dark:text-white">
                Order Ticket (Live NSE/BSE)
              </h2>

              <div className="mt-3 grid grid-cols-3 gap-2">
                <label className="col-span-2 block text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
                  Symbol
                  <input
                    value={symbol}
                    onChange={(e) => setSymbol(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 font-mono text-sm dark:border-[#2A2548] dark:bg-[#141226]"
                  />
                </label>
                <label className="block text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
                  Exch
                  <select
                    value={exchange}
                    onChange={(e) => setExchange(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-2 py-2 text-sm dark:border-[#2A2548] dark:bg-[#141226]"
                  >
                    <option value="NSE">NSE</option>
                    <option value="BSE">BSE</option>
                  </select>
                </label>
              </div>

              <div className="mt-3 grid grid-cols-2 gap-2">
                {["BUY", "SELL"].map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => setSide(s)}
                    className={`rounded-xl px-3 py-2 text-sm font-bold transition ${
                      side === s
                        ? s === "BUY"
                          ? "bg-emerald-600 text-white"
                          : "bg-rose-600 text-white"
                        : "bg-[#F6F7FB] text-[#52506B] dark:bg-[#17142C] dark:text-[#A5A1C2]"
                    }`}
                  >
                    {s}
                  </button>
                ))}
              </div>

              <div className="mt-3 grid grid-cols-2 gap-2">
                <div>
                  <span className="block text-[11px] font-semibold text-[#52506B] dark:text-[#A5A1C2]">
                    Order Type
                  </span>
                  <div className="mt-1 grid grid-cols-2 gap-1">
                    {["MARKET", "LIMIT"].map((t) => (
                      <button
                        key={t}
                        type="button"
                        onClick={() => setOrderType(t)}
                        className={`rounded-lg py-1.5 text-xs font-bold ${
                          orderType === t
                            ? "bg-[#3F5BD9] text-white"
                            : "bg-[#F6F7FB] text-[#52506B] dark:bg-[#17142C]"
                        }`}
                      >
                        {t}
                      </button>
                    ))}
                  </div>
                </div>
                <div>
                  <span className="block text-[11px] font-semibold text-[#52506B] dark:text-[#A5A1C2]">
                    Product
                  </span>
                  <div className="mt-1 grid grid-cols-2 gap-1">
                    {["CNC", "MIS"].map((p) => (
                      <button
                        key={p}
                        type="button"
                        onClick={() => setProductType(p)}
                        className={`rounded-lg py-1.5 text-xs font-bold ${
                          productType === p
                            ? "bg-[#3F5BD9] text-white"
                            : "bg-[#F6F7FB] text-[#52506B] dark:bg-[#17142C]"
                        }`}
                      >
                        {p}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <div className="mt-3 grid grid-cols-2 gap-2">
                <label className="block text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
                  Quantity
                  <input
                    type="number"
                    min="1"
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 font-mono text-sm dark:border-[#2A2548] dark:bg-[#141226]"
                  />
                </label>
                {orderType === "LIMIT" && (
                  <label className="block text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
                    Limit Price (₹)
                    <input
                      type="number"
                      step="0.05"
                      min="0.05"
                      required
                      value={limitPrice}
                      onChange={(e) => setLimitPrice(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 font-mono text-sm dark:border-[#2A2548] dark:bg-[#141226]"
                    />
                  </label>
                )}
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="mt-4 w-full rounded-xl bg-[#3F5BD9] py-2.5 text-sm font-bold text-white hover:bg-[#324AB8] disabled:opacity-60"
              >
                {submitting ? "Executing..." : `Submit ${side} (${orderType} · ${productType})`}
              </button>
            </form>

            {/* Virtual Fund Transfer */}
            <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
              <h3 className="text-sm font-bold">Virtual Cash Wallet</h3>
              <p className="mt-0.5 text-xs text-[#52506B] dark:text-[#A5A1C2]">
                Every deposit/withdrawal appends an immutable MySQL ledger entry.
              </p>
              <input
                type="number"
                min="100"
                step="100"
                value={transferAmt}
                onChange={(e) => setTransferAmt(e.target.value)}
                className="mt-3 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 font-mono text-sm dark:border-[#2A2548] dark:bg-[#141226]"
              />
              <div className="mt-3 grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => handleTransfer("deposit")}
                  className="rounded-xl bg-emerald-600 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                >
                  + Deposit INR
                </button>
                <button
                  type="button"
                  onClick={() => handleTransfer("withdraw")}
                  className="rounded-xl border border-[#D8DAE8] py-2 text-xs font-bold hover:border-rose-400 hover:text-rose-600 dark:border-[#2A2548]"
                >
                  - Withdraw INR
                </button>
              </div>
            </div>
          </div>

          {/* Right Column: Positions, Open Orders & Risk */}
          <div className="space-y-6">
            <Panel title="Open Positions (Live Marked)">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-[#6E6B89]">
                    <tr>
                      <th className="pb-2">Symbol</th>
                      <th>Prod</th>
                      <th>Qty</th>
                      <th>Avg</th>
                      <th>LTP</th>
                      <th>Unrealized P&L</th>
                      <th className="text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(summary?.positions || []).map((p) => {
                      const up = Number(p.unrealized_pnl) >= 0;
                      return (
                        <tr key={p.id} className="border-t border-[#F1F2F8] dark:border-[#1E1A36]">
                          <td className="py-2.5">
                            <Link className="font-mono font-bold text-[#3F5BD9] dark:text-[#9CB0FF]" to={`/stocks/${p.symbol}`}>
                              {p.symbol}
                            </Link>
                          </td>
                          <td className="text-xs">{p.product_type}</td>
                          <td>{p.quantity}</td>
                          <td className="font-mono">{formatNum(p.avg_entry_price, 2)}</td>
                          <td className="font-mono">{formatNum(p.last_price, 2)}</td>
                          <td className={`font-mono font-bold ${up ? "text-emerald-600" : "text-rose-600"}`}>
                            {up ? <ArrowUpRight className="inline h-3 w-3" /> : <ArrowDownRight className="inline h-3 w-3" />}
                            {formatINR(p.unrealized_pnl)}
                          </td>
                          <td className="text-right">
                            <button
                              type="button"
                              onClick={() => handleClosePosition(p.id)}
                              className="rounded-lg bg-rose-50 px-2.5 py-1 text-xs font-bold text-rose-700 hover:bg-rose-100 dark:bg-rose-500/15 dark:text-rose-300"
                            >
                              Close
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                    {(!summary?.positions || summary.positions.length === 0) && (
                      <tr>
                        <td colSpan={7} className="py-6 text-center text-xs text-[#6E6B89]">
                          No open positions. Submit a live MARKET or LIMIT order.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </Panel>

            {summary?.open_orders?.length > 0 && (
              <Panel title="Open Limit Orders">
                <div className="space-y-2">
                  {summary.open_orders.map((o) => (
                    <div
                      key={o.id}
                      className="flex items-center justify-between rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] px-4 py-2.5 dark:border-[#231F3D] dark:bg-[#080712]"
                    >
                      <div className="text-xs">
                        <span className="font-mono font-bold text-[#3F5BD9] dark:text-[#9CB0FF]">
                          {o.symbol}
                        </span>
                        <span className="ml-2 font-semibold">
                          {o.side} {o.quantity} · LIMIT @ {formatINR(o.limit_price)}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleCancelOrder(o.id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-rose-50 px-2.5 py-1 text-xs font-bold text-rose-700 dark:bg-rose-500/15 dark:text-rose-300"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Cancel
                      </button>
                    </div>
                  ))}
                </div>
              </Panel>
            )}

            {risk && (
              <Panel title="Parametric Risk & Exposure Engine">
                <div className="grid gap-3 sm:grid-cols-4">
                  <div className="rounded-xl bg-[#F6F7FB] p-3 dark:bg-[#080712]">
                    <p className="text-[11px] font-semibold text-[#52506B] dark:text-[#A5A1C2]">1D VaR (95%)</p>
                    <p className="mt-1 font-mono text-sm font-extrabold text-amber-600 dark:text-amber-400">
                      {formatINR(risk.var_95_1d_inr)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-[#F6F7FB] p-3 dark:bg-[#080712]">
                    <p className="text-[11px] font-semibold text-[#52506B] dark:text-[#A5A1C2]">1D VaR (99%)</p>
                    <p className="mt-1 font-mono text-sm font-extrabold text-rose-600 dark:text-rose-400">
                      {formatINR(risk.var_99_1d_inr)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-[#F6F7FB] p-3 dark:bg-[#080712]">
                    <p className="text-[11px] font-semibold text-[#52506B] dark:text-[#A5A1C2]">Gross Exposure</p>
                    <p className="mt-1 font-mono text-sm font-extrabold">{formatINR(risk.exposure_inr)}</p>
                  </div>
                  <div className="rounded-xl bg-[#F6F7FB] p-3 dark:bg-[#080712]">
                    <p className="text-[11px] font-semibold text-[#52506B] dark:text-[#A5A1C2]">Cash Drawdown</p>
                    <p className="mt-1 font-mono text-sm font-extrabold">{formatNum(risk.max_drawdown_pct, 2)}%</p>
                  </div>
                </div>
                {risk.position_concentration?.length > 0 && (
                  <div className="mt-3 space-y-1.5">
                    {risk.position_concentration.map((c) => (
                      <div key={c.symbol} className="flex items-center justify-between text-xs">
                        <span className="font-mono font-bold">{c.symbol}</span>
                        <span>Weight: {formatNum(c.weight_pct, 1)}% · Vol: {formatNum(c.annualized_vol_pct, 1)}%</span>
                        <span
                          className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-bold ${
                            c.risk_level === "CRITICAL"
                              ? "bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300"
                              : c.risk_level === "WARNING"
                              ? "bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300"
                              : "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300"
                          }`}
                        >
                          <ShieldAlert className="h-3 w-3" />
                          {c.risk_level}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </Panel>
            )}
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Panel title="Recent Executed Trades & Charges">
            {(trades || []).slice(0, 12).map((t) => (
              <div key={t.id} className="flex items-center justify-between border-b border-[#F1F2F8] py-2 text-xs last:border-0 dark:border-[#1E1A36]">
                <div>
                  <span className="font-mono font-bold text-[#3F5BD9] dark:text-[#9CB0FF]">{t.symbol}</span>
                  <span className="ml-2 font-semibold">{t.side} {t.quantity}</span>
                  <span className="ml-2 text-[#6E6B89]">Fees ₹{formatNum(t.fees_amount, 2)}</span>
                </div>
                <div className="text-right font-mono">
                  <div>{formatINR(t.execution_price)}</div>
                  {t.realized_pnl !== null && (
                    <div className={Number(t.realized_pnl) >= 0 ? "text-emerald-600" : "text-rose-600"}>
                      PnL: {formatINR(t.realized_pnl)}
                    </div>
                  )}
                </div>
              </div>
            ))}
            {trades.length === 0 && <p className="text-xs text-[#6E6B89]">No executed trades yet.</p>}
          </Panel>

          <Panel title="Immutable MySQL Virtual Ledger">
            {(ledger || []).slice(0, 12).map((row) => (
              <div key={row.id} className="flex items-center justify-between border-b border-[#F1F2F8] py-2 text-xs last:border-0 dark:border-[#1E1A36]">
                <div>
                  <div className="font-bold">{row.entry_type}</div>
                  <div className="text-[#6E6B89]">{row.description}</div>
                </div>
                <div className="text-right font-mono">
                  <div>Cash: {formatINR(row.cash_balance_after)}</div>
                  <div className="text-[11px] text-[#6E6B89]">{formatISTTime(row.created_at)}</div>
                </div>
              </div>
            ))}
          </Panel>
        </div>

        {orders.length > 0 && (
          <Panel title="Order Blotter">
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {orders.slice(0, 9).map((o) => (
                <div key={o.id} className="rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] p-3 text-xs dark:border-[#231F3D] dark:bg-[#080712]">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold">{o.symbol} · {o.side} {o.quantity}</span>
                    <span className="font-bold text-[#3F5BD9] dark:text-[#9CB0FF]">{o.status}</span>
                  </div>
                  <p className="mt-1 text-[#6E6B89]">
                    {o.order_type} ({o.product_type}) · {o.avg_fill_price ? formatINR(o.avg_fill_price) : o.limit_price ? formatINR(o.limit_price) : "—"}
                  </p>
                </div>
              ))}
            </div>
          </Panel>
        )}
      </div>
    </AppShell>
  );
}

function Metric({ label, value, icon, tone }) {
  const color =
    tone === "up" ? "text-emerald-600" : tone === "down" ? "text-rose-600" : "text-[#141126] dark:text-white";
  return (
    <div className="rounded-2xl border border-[#E4E6F1] bg-white p-4 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
      <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider text-[#52506B] dark:text-[#A5A1C2]">
        {label}
        {icon}
      </div>
      <p className={`mt-2 font-mono text-xl font-extrabold ${color}`}>{value || "—"}</p>
    </div>
  );
}

function Panel({ title, children }) {
  return (
    <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
      <h2 className="mb-3 text-sm font-bold">{title}</h2>
      {children}
    </div>
  );
}
