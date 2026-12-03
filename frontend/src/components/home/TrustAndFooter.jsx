import React, { useState } from "react";
import { Award, ChevronRight } from "lucide-react";
import InvexiaLogo from "./InvexiaLogo";

const LEGACY_STATS = [
  { metric: "30+", label: "Years of Trust" },
  { metric: "4 Cr+", label: "Registered Users" },
  { metric: "10,000+", label: "Authorised Persons" },
  { metric: "10 Cr+", label: "App Downloads" },
];

const FOOTER_COLUMNS = [
  {
    title: "COMPANY OVERVIEW",
    links: [
      { label: "About Us", href: "#about" },
      { label: "Pricing Transparency", action: "pricing" },
      { label: "Live NSE Market", feed: "stocks" },
      { label: "Market News", feed: "news" },
      { label: "Investor Terminal", href: "#traders" },
    ],
  },
  {
    title: "INVESTMENT OPTIONS",
    links: [
      { label: "Stocks (NSE/BSE)", feed: "stocks" },
      { label: "Mutual Funds", feed: "mutual_funds" },
      { label: "Upcoming IPOs", feed: "ipo" },
      { label: "Futures & Options", feed: "fno" },
      { label: "Commodities", feed: "commodities" },
      { label: "US Stocks", feed: "us_stocks" },
    ],
  },
  {
    title: "CALCULATORS",
    links: [
      { label: "SIP Calculator", calc: "sip" },
      { label: "Brokerage Calculator", calc: "brokerage" },
      { label: "Margin Calculator", calc: "margin" },
    ],
  },
  {
    title: "KNOWLEDGE CENTER",
    links: [
      { label: "Live Market Headlines", feed: "news" },
      { label: "Technical Indicators", href: "#learn" },
      { label: "Top 20 NSE Equities", href: "#top-stocks" },
      { label: "TradingView Showcase", href: "#traders" },
    ],
  },
];

const DIRECTORY_ROWS = [
  {
    label: "INDICES",
    items: [
      { label: "NIFTY 50", stock: { symbol: "NIFTY50", label: "NIFTY 50 Index" }, feed: "indices" },
      { label: "BSE SENSEX", feed: "indices" },
      { label: "NIFTY BANK", feed: "indices" },
      { label: "NIFTY IT", feed: "indices" },
      { label: "INDIA VIX", feed: "indices" },
    ],
  },
  {
    label: "FUTURES",
    items: [
      { label: "Nifty Futures", feed: "fno" },
      { label: "Bank Nifty Futures", feed: "fno" },
      { label: "Reliance F&O", stock: { symbol: "RELIANCE", label: "Reliance Industries" } },
      { label: "TCS F&O", stock: { symbol: "TCS", label: "Tata Consultancy Services" } },
      { label: "HDFC Bank F&O", stock: { symbol: "HDFCBANK", label: "HDFC Bank" } },
    ],
  },
  {
    label: "OPTIONS",
    items: [
      { label: "Nifty Option Underlying", feed: "fno" },
      { label: "Bank Nifty Underlying", feed: "fno" },
      { label: "SBIN Underlying", stock: { symbol: "SBIN", label: "State Bank of India" } },
      { label: "Infosys Underlying", stock: { symbol: "INFY", label: "Infosys" } },
    ],
  },
  {
    label: "GOLD RATES",
    items: [
      { label: "Gold ETF (INR)", feed: "commodities" },
      { label: "COMEX Gold Futures", feed: "commodities" },
    ],
  },
  {
    label: "SILVER RATES",
    items: [
      { label: "Silver ETF (INR)", feed: "commodities" },
      { label: "COMEX Silver Futures", feed: "commodities" },
    ],
  },
  {
    label: "METAL RATES",
    items: [
      { label: "Copper Futures", feed: "metals" },
      { label: "Platinum Futures", feed: "metals" },
      { label: "Tata Steel (NSE)", stock: { symbol: "TATASTEEL", label: "Tata Steel" } },
    ],
  },
  {
    label: "MUTUAL FUND AMCS",
    items: [
      { label: "PPFAS Mutual Fund", feed: "mutual_funds" },
      { label: "SBI Mutual Fund", feed: "mutual_funds" },
      { label: "HDFC Mutual Fund", feed: "mutual_funds" },
      { label: "ICICI Prudential AMC", feed: "mutual_funds" },
      { label: "Nippon India MF", feed: "mutual_funds" },
    ],
  },
  {
    label: "MUTUAL FUNDS CATEGORIES",
    items: [
      { label: "Flexi Cap Funds", feed: "mutual_funds" },
      { label: "Large Cap Funds", feed: "mutual_funds" },
      { label: "Mid Cap Funds", feed: "mutual_funds" },
      { label: "ELSS Tax Saver", feed: "mutual_funds" },
      { label: "Index Funds", feed: "mutual_funds" },
      { label: "Liquid Funds", feed: "mutual_funds" },
    ],
  },
];

export default function TrustAndFooter({
  onSelectStock,
  onOpenLiveFeed,
  onOpenPricing,
  onJumpToCalculator,
}) {
  const [readMore, setReadMore] = useState(false);

  const handleLinkAction = (item) => {
    if (item.stock) {
      onSelectStock(item.stock);
      return;
    }
    if (item.feed) {
      onOpenLiveFeed(item.feed);
      return;
    }
    if (item.calc) {
      onJumpToCalculator(item.calc);
      return;
    }
    if (item.action === "pricing") {
      onOpenPricing();
      return;
    }
    if (item.href?.startsWith("#")) {
      document.querySelector(item.href)?.scrollIntoView({ behavior: "smooth" });
    }
  };

  return (
    <>
      <section id="about" className="bg-white py-14 dark:bg-[#0D0B1A] sm:py-16">
        <div className="mx-auto max-w-4xl px-4 text-center sm:px-6">
          <h2 className="text-2xl font-extrabold tracking-tight text-[#141126] dark:text-[#F4F3FA] sm:text-3xl">
            Invexia: The Intelligent Choice
          </h2>
          <p className="mt-2 text-base font-medium text-[#52506B] dark:text-[#A5A1C2]">
            Upgrade to Intelligent Investing
          </p>

          {readMore && (
            <p className="mx-auto mt-4 max-w-2xl text-sm leading-relaxed text-[#52506B] dark:text-[#A5A1C2]">
              Invexia combines institutional-grade NSE/BSE market data infrastructure, transparent flat-fee pricing, vectorized technical diagnostics, and precision risk controls to help retail investors and active traders make disciplined, data-driven decisions.
            </p>
          )}

          <button
            type="button"
            onClick={() => setReadMore((prev) => !prev)}
            className="mt-4 inline-flex items-center gap-1 text-xs font-extrabold uppercase tracking-wider text-[#0F766E] hover:underline dark:text-[#2DD4BF]"
          >
            {readMore ? "SHOW LESS" : "READ MORE"} <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </section>

      <section className="relative overflow-hidden bg-gradient-to-br from-[#0F0C24] via-[#17142C] to-[#0B2226] py-14 text-white sm:py-16">
        <div
          className="pointer-events-none absolute inset-0 opacity-15"
          style={{
            backgroundImage:
              "radial-gradient(circle at 20% 50%, #2DD4BF 1px, transparent 1px), radial-gradient(circle at 80% 50%, #FBBF24 1px, transparent 1px)",
            backgroundSize: "32px 32px",
          }}
        />
        <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <h2 className="text-center text-xl font-extrabold tracking-widest text-[#FBBF24] sm:text-2xl">
            LEGACY OF COMMITTED EXCELLENCE
          </h2>

          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {LEGACY_STATS.map((item) => (
              <div
                key={item.label}
                className="flex flex-col items-center rounded-2xl border border-[#FBBF24]/25 bg-white/5 p-6 text-center backdrop-blur-sm"
              >
                <div className="flex h-11 w-11 items-center justify-center rounded-full bg-[#FBBF24]/15 text-[#FBBF24]">
                  <Award className="h-5 w-5" />
                </div>
                <p className="mt-3 text-3xl font-extrabold text-[#FBBF24]">
                  {item.metric}
                </p>
                <p className="mt-1 text-xs font-semibold uppercase tracking-wider text-[#E2DFF2]">
                  {item.label}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <footer className="border-t border-[#231F3D] bg-[#080712] pt-14 pb-10 text-[#A5A1C2]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid gap-10 border-b border-[#231F3D] pb-10 lg:grid-cols-12">
            <div className="lg:col-span-4">
              <InvexiaLogo variant="white" />
              <p className="mt-4 text-xs font-bold uppercase tracking-wider text-white">
                ABOUT US
              </p>
              <p className="mt-2 text-xs leading-relaxed text-[#A5A1C2]">
                Invexia is a technology-led retail stockbroking and wealth management platform offering equities, F&amp;O, IPOs, direct mutual funds, commodities, and institutional charting backed by live NSE/BSE feeds and deterministic accounting.
              </p>
            </div>

            <div className="grid gap-6 sm:grid-cols-2 md:grid-cols-4 lg:col-span-8">
              {FOOTER_COLUMNS.map((col) => (
                <div key={col.title}>
                  <h3 className="text-xs font-extrabold uppercase tracking-wider text-white">
                    {col.title}
                  </h3>
                  <ul className="mt-3 space-y-2 text-xs text-[#A5A1C2]">
                    {col.links.map((lnk) => (
                      <li key={lnk.label}>
                        <button
                          type="button"
                          onClick={() => handleLinkAction(lnk)}
                          className="text-left transition hover:text-[#2DD4BF]"
                        >
                          {lnk.label}
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>

          <div className="divide-y divide-[#1D1936] py-6">
            {DIRECTORY_ROWS.map((row) => (
              <div
                key={row.label}
                className="flex flex-col gap-2 py-3 sm:flex-row sm:items-baseline sm:gap-4"
              >
                <span className="w-52 flex-shrink-0 text-[11px] font-bold uppercase tracking-wider text-[#F4F3FA]">
                  {row.label}:
                </span>
                <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-[#A5A1C2]">
                  {row.items.map((item, idx) => (
                    <span key={item.label} className="inline-flex items-center gap-3">
                      <button
                        type="button"
                        onClick={() => handleLinkAction(item)}
                        className="transition hover:text-[#2DD4BF]"
                      >
                        {item.label}
                      </button>
                      {idx < row.items.length - 1 && (
                        <span className="text-[#3A3463]">|</span>
                      )}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>

          <div className="mt-6 rounded-2xl border border-[#231F3D] bg-[#100E20] p-5 text-[11px] leading-relaxed text-[#A5A1C2]">
            <p className="font-bold text-white">
              Regulatory &amp; Risk Disclaimer:
            </p>
            <p className="mt-1">
              Investments in securities markets are subject to market risks; read all related documents carefully before investing. Brokerage will not exceed the SEBI prescribed limit. Mutual Fund investments are subject to market risks. Paper trading and simulated analytics on Invexia are strictly for educational and strategy evaluation purposes and do not constitute investment advice or guaranteed returns.
            </p>
            <p className="mt-2 text-[#6E6B89]">
              © {new Date().getFullYear()} Invexia Securities &amp; Wealth Platform. All rights reserved.
            </p>
          </div>
        </div>
      </footer>
    </>
  );
}
