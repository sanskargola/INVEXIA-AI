import React, { useState } from "react";
import { Link } from "react-router-dom";
import { BookOpen, ChevronRight, GraduationCap, Newspaper, X } from "lucide-react";
import { apiClient } from "../../api/client";
import { formatINR, formatNum } from "../../utils/formatters";

const LEARN_CARDS = [
  {
    key: "NEWS",
    title: "NEWS",
    desc: "Stay informed with live Indian market headlines, trends, and SEBI announcements.",
    icon: Newspaper,
    liveFeed: "news",
  },
  {
    key: "KNOWLEDGE CENTER",
    title: "KNOWLEDGE CENTER",
    desc: "Unlock our comprehensive hub of educational resources backed by live technical metrics.",
    icon: BookOpen,
    symbol: "RELIANCE",
    guide: [
      "RSI (14) < 30 signals potential oversold zones; > 70 indicates overbought momentum.",
      "MACD Histogram crossovers track short-term EMA(12) momentum relative to EMA(26).",
      "SMA(20) vs SMA(50) helps distinguish institutional trend direction from intraday noise.",
    ],
  },
  {
    key: "SMARTMONEY",
    title: "SMARTMONEY",
    desc: "Learn smarter ways to grow wealth with live volatility & risk management metrics.",
    icon: GraduationCap,
    symbol: "TCS",
    guide: [
      "ATR (14) measures average daily price range to size stop-losses objectively.",
      "VWAP anchors institutional fair-value execution across intraday trading sessions.",
      "Combine Bollinger Bands with strict daily loss caps for disciplined position sizing.",
    ],
  },
];

export default function LearnSection({ onOpenLiveFeed }) {
  const [activeTopic, setActiveTopic] = useState(null);
  const [liveTech, setLiveTech] = useState(null);
  const [techLoading, setTechLoading] = useState(false);

  const handleCardClick = async (card) => {
    if (card.liveFeed) {
      onOpenLiveFeed(card.liveFeed);
      return;
    }
    setActiveTopic(card);
    setLiveTech(null);
    setTechLoading(true);
    try {
      const res = await apiClient.get(`/api/v1/technical/${card.symbol}`, {
        params: { interval: "1d", period: "1y" },
      });
      setLiveTech(res.data?.snapshot || null);
    } catch {
      setLiveTech(null);
    } finally {
      setTechLoading(false);
    }
  };

  return (
    <section id="learn" className="bg-[#F6F7FB] py-14 dark:bg-[#080712] sm:py-20">
      <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 sm:px-6 lg:grid-cols-12 lg:px-8">
        <div className="lg:col-span-6">
          <h2 className="text-2xl font-extrabold tracking-tight text-[#141126] dark:text-[#F4F3FA] sm:text-3xl">
            LEARN TO EARN WITH INVEXIA
          </h2>
          <p className="mt-2 text-sm text-[#52506B] dark:text-[#A5A1C2]">
            Explore live market headlines and learn technical diagnostics directly on live NSE indicators.
          </p>

          <div className="mt-7 space-y-3.5">
            {LEARN_CARDS.map((card) => {
              const Icon = card.icon;
              return (
                <button
                  key={card.key}
                  type="button"
                  onClick={() => handleCardClick(card)}
                  className="group flex w-full items-center justify-between gap-4 rounded-2xl border border-[#E4E6F1] bg-white p-5 text-left transition hover:border-[#0D9488]/60 hover:shadow-md dark:border-[#231F3D] dark:bg-[#100E20] dark:hover:border-[#2DD4BF]/50"
                >
                  <div className="flex items-start gap-4">
                    <div className="mt-0.5 flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-xl bg-[#E6F7F5] text-[#0F766E] dark:bg-[#0D9488]/20 dark:text-[#2DD4BF]">
                      <Icon className="h-5 w-5" />
                    </div>
                    <div>
                      <h3 className="text-sm font-extrabold tracking-wide text-[#141126] dark:text-[#F4F3FA]">
                        {card.title}
                      </h3>
                      <p className="mt-1 text-xs leading-relaxed text-[#52506B] dark:text-[#A5A1C2]">
                        {card.desc}
                      </p>
                    </div>
                  </div>
                  <ChevronRight className="h-5 w-5 flex-shrink-0 text-[#6E6B89] transition group-hover:translate-x-1 group-hover:text-[#0F766E] dark:text-[#8E8AB0] dark:group-hover:text-[#2DD4BF]" />
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex justify-center lg:col-span-6">
          <svg
            width="420"
            height="310"
            viewBox="0 0 420 310"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            className="w-full max-w-md"
            aria-hidden="true"
          >
            <rect x="20" y="25" width="380" height="255" rx="24" fill="#141126" stroke="#2A2548" strokeWidth="2" />
            <rect x="20" y="25" width="380" height="36" rx="12" fill="#1D1936" />
            <circle cx="44" cy="43" r="5" fill="#FB7185" />
            <circle cx="62" cy="43" r="5" fill="#FBBF24" />
            <circle cx="80" cy="43" r="5" fill="#2DD4BF" />

            <rect x="46" y="84" width="170" height="165" rx="14" fill="#0B0A18" />
            <rect x="64" y="176" width="22" height="52" rx="4" fill="#3B3466" />
            <rect x="98" y="154" width="22" height="74" rx="4" fill="#5B46F6" />
            <rect x="132" y="132" width="22" height="96" rx="4" fill="#0D9488" />
            <rect x="166" y="106" width="22" height="122" rx="4" fill="#2DD4BF" />
            <path d="M68 158L109 134L143 142L178 96" stroke="#FBBF24" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />

            <rect x="234" y="84" width="140" height="78" rx="14" fill="#1D183B" />
            <circle cx="268" cy="123" r="18" fill="#5B46F6" />
            <text x="262" y="129" fill="#FFFFFF" fontSize="18" fontWeight="bold">₹</text>
            <rect x="298" y="110" width="58" height="8" rx="4" fill="#A594FF" fillOpacity="0.65" />
            <rect x="298" y="126" width="42" height="8" rx="4" fill="#A594FF" fillOpacity="0.35" />

            <rect x="234" y="176" width="140" height="73" rx="14" fill="#0C2926" />
            <circle cx="268" cy="212" r="16" fill="#14B8A6" />
            <path d="M261 212L266 217L276 207" stroke="#062825" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
            <rect x="296" y="201" width="58" height="8" rx="4" fill="#5EEAD4" fillOpacity="0.65" />
            <rect x="296" y="216" width="44" height="8" rx="4" fill="#5EEAD4" fillOpacity="0.35" />
          </svg>
        </div>
      </div>

      {activeTopic && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#080712]/75 p-4 backdrop-blur-sm">
          <div className="relative w-full max-w-md rounded-2xl border border-[#E4E6F1] bg-white p-6 shadow-2xl dark:border-[#2A2548] dark:bg-[#100E20]">
            <button
              type="button"
              onClick={() => setActiveTopic(null)}
              aria-label="Close topic modal"
              className="absolute right-4 top-4 rounded-lg p-1.5 text-[#52506B] hover:bg-[#EEF0F8] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#17142C] dark:hover:text-white"
            >
              <X className="h-5 w-5" />
            </button>
            <h3 className="text-lg font-extrabold text-[#141126] dark:text-[#F4F3FA]">
              {activeTopic.title}
            </h3>
            <p className="mt-1 text-xs text-[#52506B] dark:text-[#A5A1C2]">
              {activeTopic.desc}
            </p>

            {/* Live Indicator Example */}
            <div className="mt-4 rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] p-3.5 dark:border-[#2A2548] dark:bg-[#17142C]">
              <p className="text-[11px] font-bold uppercase tracking-wider text-[#0F766E] dark:text-[#2DD4BF]">
                Live Market Case Study: {activeTopic.symbol} (NSE Daily)
              </p>
              {techLoading ? (
                <p className="mt-2 text-xs text-[#52506B] dark:text-[#A5A1C2]">
                  Computing live technicals...
                </p>
              ) : liveTech ? (
                <div className="mt-2 grid grid-cols-2 gap-2 font-mono text-xs">
                  <div>Close: <strong>{formatINR(liveTech.latest_close)}</strong></div>
                  <div>RSI(14): <strong>{formatNum(liveTech.rsi_14, 2)}</strong></div>
                  <div>SMA(20): <strong>{formatINR(liveTech.sma_20)}</strong></div>
                  <div>ATR(14): <strong>{formatNum(liveTech.atr_14, 2)}</strong></div>
                </div>
              ) : (
                <p className="mt-2 text-xs text-[#52506B] dark:text-[#A5A1C2]">
                  Live indicator readings unavailable right now.
                </p>
              )}
            </div>

            <ul className="mt-4 space-y-2 text-xs font-medium text-[#141126] dark:text-[#E2DFF2]">
              {activeTopic.guide.map((g) => (
                <li key={g} className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 flex-shrink-0 rounded-full bg-[#0D9488] dark:bg-[#2DD4BF]" />
                  <span>{g}</span>
                </li>
              ))}
            </ul>

            <Link
              to={`/stocks/${activeTopic.symbol}`}
              onClick={() => setActiveTopic(null)}
              className="mt-5 block w-full rounded-xl bg-gradient-to-r from-[#0D9488] to-[#5B46F6] py-2.5 text-center text-xs font-bold text-white hover:brightness-110"
            >
              Inspect {activeTopic.symbol} Live Chart
            </Link>
          </div>
        </div>
      )}
    </section>
  );
}
