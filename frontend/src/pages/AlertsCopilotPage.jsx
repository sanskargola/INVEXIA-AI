import React, { useCallback, useEffect, useState } from "react";
import { BellRing, BotMessageSquare, Send, Sparkles, Trash2 } from "lucide-react";
import { apiClient, extractApiError } from "../api/client";
import AppShell from "../components/layout/AppShell";
import { useAuth } from "../context/AuthContext";
import { formatINR, formatISTTime, formatNum } from "../utils/formatters";

export default function AlertsCopilotPage() {
  const { planCode, refreshProfile } = useAuth();
  const [alerts, setAlerts] = useState([]);
  const [messages, setMessages] = useState([]);

  // Alert creation form
  const [alertSym, setAlertSym] = useState("RELIANCE");
  const [condition, setCondition] = useState("PRICE_ABOVE");
  const [targetValue, setTargetValue] = useState("1400");
  const [note, setNote] = useState("");

  // Copilot form
  const [chatSym, setChatSym] = useState("RELIANCE");
  const [prompt, setPrompt] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadAll = useCallback(async () => {
    try {
      const [aRes, cRes] = await Promise.all([
        apiClient.get("/api/v1/alerts"),
        apiClient.get("/api/v1/copilot/history"),
      ]);
      setAlerts(aRes.data || []);
      setMessages(cRes.data || []);
    } catch {
      // ignore
    }
  }, []);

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
      setNotice("Pro Quant plan activated. AI Market Copilot is now enabled.");
    } catch (err) {
      setError(extractApiError(err, "Plan activation failed."));
    }
  };

  const handleAddAlert = async (e) => {
    e.preventDefault();
    setError("");
    try {
      const res = await apiClient.post("/api/v1/alerts", {
        symbol: alertSym.trim().toUpperCase(),
        exchange: "NSE",
        condition,
        target_value: Number(targetValue),
        note: note.trim() || undefined,
      });
      setAlerts((prev) => [res.data, ...prev]);
      setNote("");
    } catch (err) {
      setError(extractApiError(err, "Failed to create price alert."));
    }
  };

  const handleDeleteAlert = async (id) => {
    try {
      await apiClient.delete(`/api/v1/alerts/${id}`);
      setAlerts((prev) => prev.filter((a) => a.id !== id));
    } catch (err) {
      setError(extractApiError(err, "Failed to delete alert."));
    }
  };

  const handleSendChat = async (e) => {
    e.preventDefault();
    if (!prompt.trim()) return;
    setSending(true);
    setError("");
    const userMsg = prompt.trim();
    try {
      const res = await apiClient.post("/api/v1/copilot/chat", {
        message: userMsg,
        symbol: chatSym.trim().toUpperCase(),
        exchange: "NSE",
      });
      setMessages((prev) => [
        ...prev,
        { id: `local-${Date.now()}`, role: "USER", symbol: chatSym.toUpperCase(), content: userMsg, created_at: new Date().toISOString() },
        res.data,
      ]);
      setPrompt("");
    } catch (err) {
      setError(extractApiError(err, "Copilot request failed."));
    } finally {
      setSending(false);
    }
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-7xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold">Live Price Alerts & AI Market Copilot</h1>
            <p className="text-sm text-[#52506B] dark:text-[#A5A1C2]">
              MySQL-persisted threshold monitors evaluated against real NSE LTP alongside SEBI-compliant educational AI briefings.
            </p>
          </div>
          {planCode === "FREE" && (
            <button
              type="button"
              onClick={handleActivatePro}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#3F5BD9] px-4 py-2 text-xs font-bold text-white"
            >
              <Sparkles className="h-4 w-4" />
              Activate Pro Quant (Unlock AI Copilot)
            </button>
          )}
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

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left: Price Alerts */}
          <div className="space-y-4 rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20] lg:col-span-5">
            <h2 className="flex items-center gap-2 text-sm font-bold">
              <BellRing className="h-4 w-4 text-[#3F5BD9]" />
              Live Price Alerts
            </h2>

            <form onSubmit={handleAddAlert} className="space-y-3 rounded-xl bg-[#F6F7FB] p-4 dark:bg-[#080712]">
              <div className="grid grid-cols-2 gap-2">
                <input
                  value={alertSym}
                  onChange={(e) => setAlertSym(e.target.value)}
                  placeholder="RELIANCE"
                  className="rounded-lg border border-[#D8DAE8] bg-white px-3 py-2 font-mono text-xs dark:border-[#2A2548] dark:bg-[#141226]"
                />
                <select
                  value={condition}
                  onChange={(e) => setCondition(e.target.value)}
                  className="rounded-lg border border-[#D8DAE8] bg-white px-2 py-2 text-xs dark:border-[#2A2548] dark:bg-[#141226]"
                >
                  <option value="PRICE_ABOVE">Price &gt;= (₹)</option>
                  <option value="PRICE_BELOW">Price &lt;= (₹)</option>
                  <option value="PCT_GAIN_ABOVE">Day Gain &gt;= (%)</option>
                  <option value="PCT_DROP_BELOW">Day Drop &gt;= (%)</option>
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  step="0.05"
                  min="0.05"
                  required
                  value={targetValue}
                  onChange={(e) => setTargetValue(e.target.value)}
                  placeholder="Target Value"
                  className="rounded-lg border border-[#D8DAE8] bg-white px-3 py-2 font-mono text-xs dark:border-[#2A2548] dark:bg-[#141226]"
                />
                <input
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Optional note..."
                  className="rounded-lg border border-[#D8DAE8] bg-white px-3 py-2 text-xs dark:border-[#2A2548] dark:bg-[#141226]"
                />
              </div>
              <button type="submit" className="w-full rounded-lg bg-[#3F5BD9] py-2 text-xs font-bold text-white hover:bg-[#324AB8]">
                Create Alert
              </button>
            </form>

            <div className="space-y-2">
              {alerts.map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded-xl border border-[#E4E6F1] p-3 text-xs dark:border-[#231F3D]">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-bold text-[#3F5BD9] dark:text-[#9CB0FF]">{a.symbol}</span>
                      <span className="font-semibold">{a.condition.replace("_", " ")} {formatNum(a.target_value, 2)}</span>
                    </div>
                    <p className="mt-0.5 text-[#6E6B89]">
                      Live LTP: {a.current_ltp ? formatINR(a.current_ltp) : "—"} · {a.triggered ? `Triggered @ ${formatINR(a.triggered_price)}` : "Watching"}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                        a.triggered ? "bg-emerald-100 text-emerald-700" : "bg-[#F0F4FF] text-[#3F5BD9]"
                      }`}
                    >
                      {a.triggered ? "TRIGGERED" : "ACTIVE"}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleDeleteAlert(a.id)}
                      className="text-rose-500 hover:text-rose-700"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
              {alerts.length === 0 && <p className="text-xs text-[#6E6B89]">No price alerts configured yet.</p>}
            </div>
          </div>

          {/* Right: AI Market Copilot */}
          <div className="flex flex-col rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20] lg:col-span-7">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-[#E4E6F1] pb-3 dark:border-[#231F3D]">
              <h2 className="flex items-center gap-2 text-sm font-bold">
                <BotMessageSquare className="h-4 w-4 text-[#3F5BD9]" />
                AI Market Copilot (Live Indicator-Grounded)
              </h2>
              <div className="flex items-center gap-2 text-xs">
                <span className="text-[#6E6B89]">Focus Symbol:</span>
                <input
                  value={chatSym}
                  onChange={(e) => setChatSym(e.target.value)}
                  className="w-28 rounded-lg border border-[#D8DAE8] bg-[#F6F7FB] px-2.5 py-1 font-mono font-bold dark:border-[#2A2548] dark:bg-[#141226]"
                />
              </div>
            </div>

            <div className="mb-4 max-h-96 min-h-[260px] flex-1 space-y-3 overflow-y-auto pr-1">
              {messages.map((m) => (
                <div
                  key={m.id}
                  className={`rounded-xl p-3 text-xs leading-relaxed whitespace-pre-wrap ${
                    m.role === "USER"
                      ? "ml-auto max-w-[85%] bg-[#3F5BD9] text-white"
                      : "mr-auto max-w-[92%] border border-[#E4E6F1] bg-[#F6F7FB] text-[#141126] dark:border-[#231F3D] dark:bg-[#080712] dark:text-[#E2DFF2]"
                  }`}
                >
                  {m.content}
                  <div className="mt-1 text-[10px] opacity-70">{formatISTTime(m.created_at)}</div>
                </div>
              ))}
              {messages.length === 0 && (
                <p className="py-10 text-center text-xs text-[#6E6B89]">
                  Ask about live RSI, MACD, VWAP, ATR, or trend momentum for any NSE symbol (e.g., &ldquo;Summarize RELIANCE trend and key levels&rdquo;).
                </p>
              )}
            </div>

            <form onSubmit={handleSendChat} className="flex gap-2">
              <input
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder={`Ask Copilot about ${chatSym.toUpperCase()} live technicals...`}
                className="flex-1 rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-4 py-2.5 text-sm dark:border-[#2A2548] dark:bg-[#141226]"
              />
              <button
                type="submit"
                disabled={sending}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#3F5BD9] px-4 py-2.5 text-sm font-bold text-white hover:bg-[#324AB8] disabled:opacity-60"
              >
                <Send className="h-4 w-4" />
                {sending ? "Thinking..." : "Ask"}
              </button>
            </form>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
