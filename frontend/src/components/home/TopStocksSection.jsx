import React, { useEffect, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import { apiClient } from "../../api/client";
import { formatINR, formatNum } from "../../utils/formatters";

const TOP_20_STOCKS = [
  { label: "IRFC share price", symbol: "IRFC" },
  { label: "Suzlon share price", symbol: "SUZLON" },
  { label: "IREDA share price", symbol: "IREDA" },
  { label: "Tata Motors share price", symbol: "TMPV" },
  { label: "Yes Bank share price", symbol: "YESBANK" },
  { label: "HDFC Bank share price", symbol: "HDFCBANK" },
  { label: "NHPC share price", symbol: "NHPC" },
  { label: "RVNL share price", symbol: "RVNL" },
  { label: "SBI share price", symbol: "SBIN" },
  { label: "Tata Power share price", symbol: "TATAPOWER" },
  { label: "Tata Steel share price", symbol: "TATASTEEL" },
  { label: "Adani Power share price", symbol: "ADANIPOWER" },
  { label: "PNB share price", symbol: "PNB" },
  { label: "Eternal Share Price", symbol: "ETERNAL" },
  { label: "BEL share price", symbol: "BEL" },
  { label: "Reliance Share Price", symbol: "RELIANCE" },
  { label: "Infosys share price", symbol: "INFY" },
  { label: "ITC share price", symbol: "ITC" },
  { label: "Jio Finance share price", symbol: "JIOFIN" },
  { label: "LIC share price", symbol: "LICI" },
];

export default function TopStocksSection({ onSelectStock }) {
  const [quotesMap, setQuotesMap] = useState({});

  useEffect(() => {
    let active = true;
    const symbols = TOP_20_STOCKS.map((s) => s.symbol).join(",");
    apiClient
      .get("/api/v1/stocks/batch-quotes", { params: { symbols, exchange: "NSE" } })
      .then((res) => {
        if (!active) return;
        const next = {};
        for (const q of res.data?.quotes || []) {
          next[q.symbol] = q;
        }
        setQuotesMap(next);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  return (
    <section id="top-stocks" className="bg-[#F6F7FB] py-14 dark:bg-[#080712] sm:py-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="text-center">
          <h2 className="text-2xl font-extrabold tracking-tight text-[#141126] dark:text-[#F4F3FA] sm:text-3xl">
            Top 20 Stocks
          </h2>
          <p className="mt-2 text-xs text-[#52506B] dark:text-[#A5A1C2]">
            Live NSE quotes — click any stock to inspect its 52-week high/low, live WebSocket stream, and adjusted price chart
          </p>
        </div>

        <div className="mt-8 grid overflow-hidden rounded-2xl border border-[#E4E6F1] bg-white shadow-sm dark:border-[#231F3D] dark:bg-[#100E20] sm:grid-cols-2 lg:grid-cols-4">
          {TOP_20_STOCKS.map((stk) => {
            const q = quotesMap[stk.symbol];
            const up = q ? Number(q.change) >= 0 : true;
            return (
              <button
                key={stk.label}
                type="button"
                onClick={() => onSelectStock(stk)}
                className="group flex items-center justify-between gap-2 border-b border-r border-[#E4E6F1] px-5 py-4 text-left transition hover:bg-[#E6F7F5]/60 dark:border-[#231F3D] dark:hover:bg-[#17142C]"
              >
                <div className="min-w-0">
                  <span className="block truncate text-sm font-bold text-[#0F766E] group-hover:underline dark:text-[#2DD4BF]">
                    {stk.label}
                  </span>
                  {q && (
                    <div className="mt-1 flex items-center gap-2 font-mono text-xs">
                      <span className="font-bold text-[#141126] dark:text-white">
                        {formatINR(q.ltp)}
                      </span>
                      <span
                        className={`font-semibold ${
                          up
                            ? "text-emerald-600 dark:text-emerald-400"
                            : "text-rose-600 dark:text-rose-400"
                        }`}
                      >
                        {up ? "+" : ""}
                        {formatNum(q.pct_change, 2)}%
                      </span>
                    </div>
                  )}
                </div>
                <ArrowUpRight className="h-4 w-4 flex-shrink-0 text-[#6E6B89] transition group-hover:text-[#0F766E] dark:text-[#8E8AB0] dark:group-hover:text-[#2DD4BF]" />
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
