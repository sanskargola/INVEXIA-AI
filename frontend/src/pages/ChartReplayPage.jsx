import React from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, PlayCircle } from "lucide-react";
import ChartPlaybackSection from "../components/charts/ChartPlaybackSection";
import AppShell from "../components/layout/AppShell";
import { useTheme } from "../context/ThemeContext";

export default function ChartReplayPage() {
  const { theme } = useTheme();

  return (
    <AppShell>
      <div className="mx-auto max-w-7xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E4E6F1] bg-white px-5 py-4 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20]">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]">
              <PlayCircle className="h-5 w-5" />
            </span>
            <div>
              <h1 className="text-xl font-extrabold text-[#141126] dark:text-white">
                TradingView Bar Replay Studio
              </h1>
              <p className="text-xs text-[#52506B] dark:text-[#A5A1C2]">
                Dedicated multi-timeframe, multi-speed historical playback across NSE equities and indices.
              </p>
            </div>
          </div>

          <Link
            to="/stocks/RELIANCE"
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] px-3.5 py-2 text-xs font-bold text-[#141126] transition hover:border-[#3F5BD9] hover:text-[#3F5BD9] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Live Terminal Chart
          </Link>
        </div>

        <ChartPlaybackSection
          symbol="RELIANCE"
          exchange="NSE"
          theme={theme}
          allowSymbolSwitch={true}
        />
      </div>
    </AppShell>
  );
}
