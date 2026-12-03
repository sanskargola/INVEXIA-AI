import React, { useCallback, useEffect, useState } from "react";
import { Brain, Layers, RefreshCw, Sparkles } from "lucide-react";
import { apiClient, extractApiError } from "../api/client";
import AppShell from "../components/layout/AppShell";
import { useAuth } from "../context/AuthContext";
import { formatINR, formatNum } from "../utils/formatters";

export default function PredictionsPage() {
  const { planCode, refreshProfile } = useAuth();
  const [symbol, setSymbol] = useState("RELIANCE");
  const [models, setModels] = useState([]);
  const [model, setModel] = useState("linear_regression");
  const [result, setResult] = useState(null);
  const [ensemble, setEnsemble] = useState(null);
  const [evaluations, setEvaluations] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);

  const loadModels = useCallback(async () => {
    try {
      const res = await apiClient.get("/api/v1/predictions/models");
      setModels(res.data.models || []);
    } catch {
      // ignore
    }
  }, []);

  const loadEvaluations = useCallback(async (sym) => {
    try {
      const res = await apiClient.get(
        `/api/v1/predictions/${encodeURIComponent(sym.trim().toUpperCase())}/evaluations`
      );
      setEvaluations(res.data || []);
    } catch {
      setEvaluations([]);
    }
  }, []);

  useEffect(() => {
    loadModels();
    loadEvaluations(symbol);
  }, [loadModels]);

  const handleActivatePro = async () => {
    setError("");
    setNotice("");
    try {
      await apiClient.post("/api/v1/users/subscription/activate", {
        plan_code: "PREMIUM_MONTHLY",
      });
      await refreshProfile();
      await loadModels();
      setNotice("Activated Pro Quant plan in MySQL. All 7 ML models & Weighted Ensemble unlocked.");
    } catch (err) {
      setError(extractApiError(err, "Plan activation failed."));
    }
  };

  const runSingle = async () => {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const clean = symbol.trim().toUpperCase();
      const res = await apiClient.get(
        `/api/v1/predictions/${encodeURIComponent(clean)}`,
        { params: { model, exchange: "NSE" } }
      );
      setResult(res.data);
      await loadEvaluations(clean);
    } catch (err) {
      setResult(null);
      setError(extractApiError(err, "Live forecast failed."));
    } finally {
      setLoading(false);
    }
  };

  const trainSingle = async () => {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const clean = symbol.trim().toUpperCase();
      await apiClient.post(
        `/api/v1/predictions/${encodeURIComponent(clean)}/train`,
        null,
        { params: { model, exchange: "NSE" } }
      );
      await runSingle();
    } catch (err) {
      setError(extractApiError(err, "Training on live history failed."));
      setLoading(false);
    }
  };

  const runEnsemble = async () => {
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const clean = symbol.trim().toUpperCase();
      const res = await apiClient.get(
        `/api/v1/predictions/${encodeURIComponent(clean)}/ensemble`,
        { params: { exchange: "NSE", include_deep: true } }
      );
      setEnsemble(res.data);
      await loadEvaluations(clean);
    } catch (err) {
      setEnsemble(null);
      setError(extractApiError(err, "Ensemble forecast failed."));
    } finally {
      setLoading(false);
    }
  };

  const up = result && Number(result.predicted_return) >= 0;

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold">
              7-Model ML & Weighted Ensemble Forecaster
            </h1>
            <p className="text-sm text-[#52506B] dark:text-[#A5A1C2]">
              Chronological walk-forward splits with causal corporate-action adjusted NSE features persisted to MySQL.
            </p>
          </div>
          {planCode === "FREE" && (
            <button
              type="button"
              onClick={handleActivatePro}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#3F5BD9] px-4 py-2 text-xs font-bold text-white hover:bg-[#324AB8]"
            >
              <Sparkles className="h-4 w-4" />
              Activate Pro Quant (Unlock All 7 Models)
            </button>
          )}
        </div>

        <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
          <div className="grid gap-3 md:grid-cols-4">
            <label className="text-xs font-semibold">
              NSE Symbol
              <input
                value={symbol}
                onChange={(e) => setSymbol(e.target.value)}
                className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 font-mono text-sm dark:border-[#2A2548] dark:bg-[#141226]"
              />
            </label>
            <label className="text-xs font-semibold">
              Model Architecture
              <select
                value={model}
                onChange={(e) => setModel(e.target.value)}
                className="mt-1 w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3 py-2 text-sm dark:border-[#2A2548] dark:bg-[#141226]"
              >
                {(models.length ? models : [{ key: "linear_regression", name: "Linear Regression", available: true }]).map(
                  (m) => (
                    <option key={m.key} value={m.key} disabled={!m.available}>
                      {m.name} {m.requires_premium ? (m.available ? "(Pro)" : "(Pro Locked)") : "(Free)"}
                    </option>
                  )
                )}
              </select>
            </label>
            <div className="flex items-end gap-2 md:col-span-2">
              <button
                type="button"
                onClick={runSingle}
                disabled={loading}
                className="inline-flex flex-1 items-center justify-center gap-2 rounded-xl bg-[#3F5BD9] py-2.5 text-sm font-bold text-white hover:bg-[#324AB8] disabled:opacity-60"
              >
                <Brain className="h-4 w-4" />
                {loading ? "Running..." : "Predict Single"}
              </button>
              <button
                type="button"
                onClick={trainSingle}
                disabled={loading}
                title="Force chronological retrain on live 2Y NSE OHLCV"
                className="inline-flex items-center gap-1 rounded-xl border border-[#D8DAE8] px-3.5 py-2.5 text-xs font-bold hover:border-[#3F5BD9] dark:border-[#2A2548]"
              >
                <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
                Retrain
              </button>
              <button
                type="button"
                onClick={runEnsemble}
                disabled={loading}
                className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#0D9488] to-[#5B46F6] px-4 py-2.5 text-sm font-bold text-white disabled:opacity-60"
              >
                <Layers className="h-4 w-4" />
                Weighted Ensemble
              </button>
            </div>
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

        {result && (
          <div className="rounded-2xl border border-[#E4E6F1] bg-white p-6 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-mono text-xl font-extrabold">{result.symbol}</p>
                <p className="text-sm text-[#52506B] dark:text-[#A5A1C2]">
                  {result.company_name} · {result.model_name} · {result.prediction_horizon || "Next Trading Day"}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <span className="rounded-full bg-[#F0F4FF] px-3 py-1 text-xs font-bold text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]">
                  Signal: {result.signal || result.predicted_direction}
                </span>
                <span
                  className={`rounded-full px-3 py-1 text-xs font-bold ${
                    up
                      ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                      : "bg-rose-50 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300"
                  }`}
                >
                  {result.predicted_direction}
                </span>
              </div>
            </div>
            <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Stat label="Live Close" value={formatINR(result.current_close)} />
              <Stat label="Predicted Close" value={formatINR(result.predicted_close)} />
              <Stat
                label="Expected Return"
                value={`${up ? "+" : ""}${formatNum(Number(result.predicted_return) * 100, 3)}%`}
              />
              <Stat
                label="95% Residual CI"
                value={`${formatNum(result.ci_lower_price, 2)} – ${formatNum(result.ci_upper_price, 2)}`}
              />
            </div>
          </div>
        )}

        {ensemble && (
          <div className="rounded-2xl border border-[#3F5BD9]/40 bg-white p-6 shadow-sm dark:border-[#3F5BD9]/50 dark:bg-[#100E20]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-lg font-extrabold text-[#3F5BD9] dark:text-[#9CB0FF]">
                  Weighted Ensemble Forecast — {ensemble.symbol}
                </h2>
                <p className="text-xs text-[#52506B] dark:text-[#A5A1C2]">
                  Best Model: {ensemble.best_model} · Reliability Confidence: {ensemble.confidence_score}%
                </p>
              </div>
              <span className="rounded-full bg-[#3F5BD9] px-3 py-1 text-xs font-bold text-white">
                {ensemble.signal}
              </span>
            </div>
            <div className="mt-4 grid gap-4 sm:grid-cols-4">
              <Stat label="Live Close" value={formatINR(ensemble.current_close)} />
              <Stat label="Ensemble Target" value={formatINR(ensemble.predicted_close)} />
              <Stat label="Expected Move" value={`${ensemble.expected_pct_change >= 0 ? "+" : ""}${formatNum(ensemble.expected_pct_change, 3)}%`} />
              <Stat label="95% Confidence Band" value={`${formatNum(ensemble.ci_lower_price, 2)} – ${formatNum(ensemble.ci_upper_price, 2)}`} />
            </div>

            <div className="mt-5 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="uppercase text-[#6E6B89]">
                  <tr>
                    <th className="pb-2">Model</th>
                    <th>Weight</th>
                    <th>Pred Target</th>
                    <th>Exp Return %</th>
                    <th>RMSE</th>
                    <th>Dir Acc</th>
                  </tr>
                </thead>
                <tbody>
                  {(ensemble.models || []).map((m) => (
                    <tr key={m.model_key} className="border-t border-[#F1F2F8] dark:border-[#1E1A36]">
                      <td className="py-2 font-bold">{m.model_name}</td>
                      <td className="font-mono text-[#3F5BD9] dark:text-[#9CB0FF]">{formatNum(m.weight * 100, 1)}%</td>
                      <td className="font-mono">{formatINR(m.predicted_close)}</td>
                      <td className={`font-mono ${m.predicted_return >= 0 ? "text-emerald-600" : "text-rose-600"}`}>
                        {formatNum(m.predicted_return * 100, 3)}%
                      </td>
                      <td className="font-mono">{formatNum(m.rmse, 5)}</td>
                      <td className="font-mono">{formatNum(m.directional_accuracy, 1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {evaluations.length > 0 && (
          <div className="rounded-2xl border border-[#E4E6F1] bg-white p-5 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
            <h2 className="mb-3 text-sm font-bold">Persisted MySQL Out-of-Sample Evaluations ({symbol.toUpperCase()})</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="uppercase text-[#6E6B89]">
                  <tr>
                    <th className="pb-2">Model Family</th>
                    <th>Version</th>
                    <th>Samples</th>
                    <th>MAE</th>
                    <th>RMSE</th>
                    <th>MAPE %</th>
                    <th>Dir Acc %</th>
                  </tr>
                </thead>
                <tbody>
                  {evaluations.map((ev) => (
                    <tr key={ev.version} className="border-t border-[#F1F2F8] dark:border-[#1E1A36]">
                      <td className="py-2 font-bold">{ev.model_type}</td>
                      <td className="font-mono">{ev.version}</td>
                      <td>{ev.sample_count}</td>
                      <td className="font-mono">{formatNum(ev.mae, 5)}</td>
                      <td className="font-mono">{formatNum(ev.rmse, 5)}</td>
                      <td className="font-mono">{formatNum(ev.mape, 2)}%</td>
                      <td className="font-mono text-emerald-600">{formatNum(ev.directional_accuracy, 1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}

function Stat({ label, value }) {
  return (
    <div className="rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] p-4 dark:border-[#231F3D] dark:bg-[#080712]">
      <p className="text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">{label}</p>
      <p className="mt-1 font-mono text-lg font-extrabold">{value}</p>
    </div>
  );
}
