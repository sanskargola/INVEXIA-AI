import React from "react";

export default function MarketStatusBadge({ marketStatus }) {
  if (!marketStatus) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-[#D8DAE8] bg-[#EEF0F8] px-3 py-1 text-xs font-semibold text-[#52506B] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#A5A1C2]">
        <span className="h-2 w-2 rounded-full bg-[#6E6B89] dark:bg-[#A5A1C2]" />
        CHECKING IST
      </span>
    );
  }

  const status = marketStatus.status;
  if (status === "LIVE") {
    return (
      <span
        title={marketStatus.reason}
        className="inline-flex items-center gap-1.5 rounded-full border border-emerald-300 bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-800 dark:border-emerald-500/40 dark:bg-emerald-500/15 dark:text-emerald-300"
      >
        <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500 dark:bg-emerald-400" />
        NSE LIVE
      </span>
    );
  }

  if (status === "PRE_OPEN") {
    return (
      <span
        title={marketStatus.reason}
        className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-bold text-amber-800 dark:border-amber-500/40 dark:bg-amber-500/15 dark:text-[#FBBF24]"
      >
        <span className="h-2 w-2 animate-pulse rounded-full bg-amber-500 dark:bg-[#FBBF24]" />
        PRE-OPEN
      </span>
    );
  }

  return (
    <span
      title={marketStatus.reason}
      className="inline-flex items-center gap-1.5 rounded-full border border-rose-300 bg-rose-50 px-3 py-1 text-xs font-bold text-rose-800 dark:border-rose-500/35 dark:bg-rose-500/15 dark:text-rose-300"
    >
      <span className="h-2 w-2 rounded-full bg-rose-500 dark:bg-rose-400" />
      MARKET_CLOSED
    </span>
  );
}
