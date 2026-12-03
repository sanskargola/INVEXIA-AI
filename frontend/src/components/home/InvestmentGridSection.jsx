import React from "react";
import {
  ArrowRight,
  BarChart2,
  Coins,
  Globe2,
  Layers,
  PieChart,
  Rocket,
} from "lucide-react";

const INVESTMENTS = [
  {
    key: "STOCKS",
    feed: "stocks",
    title: "STOCKS",
    desc: "Own a part of renowned companies and enjoy capital appreciation.",
    cta: "View Live NSE Stocks",
    icon: BarChart2,
    iconBg: "bg-teal-50 text-[#0F766E] dark:bg-[#0D9488]/20 dark:text-[#2DD4BF]",
  },
  {
    key: "IPO",
    feed: "ipo",
    title: "IPO",
    desc: "Secure part ownership in new ventures and seize high growth potential.",
    cta: "View Live NSE IPOs",
    icon: Rocket,
    iconBg: "bg-violet-50 text-[#5B21B6] dark:bg-[#5B46F6]/20 dark:text-[#A594FF]",
  },
  {
    key: "F&O",
    feed: "fno",
    title: "F&O",
    desc: "Navigate market volatility, manage risk and amplify returns with F&O trading.",
    cta: "View Live F&O Spot & VIX",
    icon: Layers,
    iconBg: "bg-amber-50 text-[#B45309] dark:bg-[#D97706]/20 dark:text-[#FBBF24]",
  },
  {
    key: "MUTUAL FUNDS",
    feed: "mutual_funds",
    title: "MUTUAL FUNDS",
    desc: "Invest in professionally managed portfolios for steady growth.",
    cta: "View Live AMFI NAVs",
    icon: PieChart,
    iconBg: "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300",
  },
  {
    key: "COMMODITIES",
    feed: "commodities",
    title: "COMMODITIES",
    desc: "Trade in metals, gold, oil, and more to hedge risk and enhance your portfolio.",
    cta: "View Live Gold, Oil & Metals",
    icon: Coins,
    iconBg: "bg-orange-50 text-orange-700 dark:bg-orange-500/20 dark:text-orange-300",
  },
  {
    key: "US STOCKS",
    feed: "us_stocks",
    title: "US STOCKS",
    desc: "Seize global opportunities by investing in the world's largest economy.",
    cta: "View Live NASDAQ & NYSE",
    icon: Globe2,
    iconBg: "bg-cyan-50 text-cyan-700 dark:bg-cyan-500/20 dark:text-cyan-300",
  },
];

export default function InvestmentGridSection({ onOpenLiveFeed }) {
  return (
    <section id="investments" className="bg-white py-14 dark:bg-[#0D0B1A] sm:py-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mx-auto max-w-2xl text-center">
          <h2 className="text-2xl font-extrabold tracking-tight text-[#141126] dark:text-[#F4F3FA] sm:text-3xl">
            PICK YOUR PREFERRED INVESTMENT
          </h2>
          <p className="mt-2.5 text-sm text-[#52506B] dark:text-[#A5A1C2]">
            Click any asset class to inspect live external market feeds, charts, NAVs, and active NSE issues
          </p>
        </div>

        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {INVESTMENTS.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => onOpenLiveFeed(item.feed)}
                className="group flex flex-col justify-between rounded-2xl border border-[#E4E6F1] bg-[#F9FAFD] p-6 text-left transition duration-200 hover:-translate-y-1 hover:border-[#0D9488]/60 hover:bg-white hover:shadow-xl dark:border-[#231F3D] dark:bg-[#100E20] dark:hover:border-[#2DD4BF]/50 dark:hover:bg-[#151229]"
              >
                <div>
                  <div
                    className={`inline-flex h-12 w-12 items-center justify-center rounded-xl ${item.iconBg}`}
                  >
                    <Icon className="h-6 w-6" />
                  </div>
                  <h3 className="mt-5 text-base font-extrabold tracking-wide text-[#141126] dark:text-[#F4F3FA]">
                    {item.title}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-[#52506B] dark:text-[#A5A1C2]">
                    {item.desc}
                  </p>
                </div>
                <span className="mt-5 inline-flex items-center gap-1 text-xs font-bold text-[#0F766E] transition group-hover:gap-2 dark:text-[#2DD4BF]">
                  {item.cta} <ArrowRight className="h-3.5 w-3.5" />
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
