import React, { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowUpRight,
  ChevronDown,
  ChevronRight,
  Menu,
  Moon,
  Search,
  Sun,
  X,
} from "lucide-react";
import { apiClient } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import { formatINR, formatNum } from "../../utils/formatters";
import InvexiaLogo from "./InvexiaLogo";

const TRADE_SIDEBAR_ITEMS = [
  { id: "stocks", label: "Stocks", hasPanel: true, feed: "stocks" },
  { id: "mutual_funds", label: "Mutual Funds", hasPanel: true, feed: "mutual_funds" },
  { id: "indices", label: "Indices", hasPanel: true, feed: "indices" },
  { id: "ipo", label: "IPOs", hasPanel: true, feed: "ipo" },
  { id: "commodity", label: "Commodity", hasPanel: false, feed: "commodities" },
  { id: "fno", label: "F&O", hasPanel: false, feed: "fno" },
  { id: "etf", label: "ETF", hasPanel: false, feed: "etf" },
];

const STOCKS_PANEL_GROUPS = [
  {
    heading: "BY CAP",
    items: [
      { label: "Large Cap", feed: "stocks", subfilter: "large_cap" },
      { label: "Mid Cap", feed: "stocks", subfilter: "mid_cap" },
      { label: "Small Cap", feed: "stocks", subfilter: "small_cap" },
    ],
  },
  {
    heading: "CORPORATE ACTIONS",
    items: [
      { label: "Bonus Stocks", feed: "stocks", subfilter: "bonus" },
      { label: "Splits Stocks", feed: "stocks", subfilter: "splits" },
    ],
  },
  {
    heading: "52 WEEK",
    items: [
      { label: "52 Weeks High NSE", feed: "stocks", subfilter: "52w_high" },
      { label: "52 Weeks Low NSE", feed: "stocks", subfilter: "52w_low" },
    ],
  },
  {
    heading: "MOVERS",
    items: [
      { label: "NSE Top Gainer", feed: "stocks", subfilter: "top_gainer" },
      { label: "NSE Top Loser", feed: "stocks", subfilter: "top_loser" },
    ],
  },
  {
    heading: "BY PRICE",
    items: [
      { label: "Stocks Under ₹5", feed: "stocks", subfilter: "under_5" },
      { label: "Stocks Under ₹10", feed: "stocks", subfilter: "under_10" },
      { label: "Stocks Under ₹50", feed: "stocks", subfilter: "under_50" },
      { label: "Stocks Under ₹100", feed: "stocks", subfilter: "under_100" },
      { label: "Stocks Under ₹1000", feed: "stocks", subfilter: "under_1000" },
    ],
  },
  {
    heading: "BY SECTOR",
    items: [
      { label: "Defence Stocks", feed: "stocks", subfilter: "defence" },
      { label: "Bank Stocks", feed: "stocks", subfilter: "bank" },
      { label: "Sugar Stocks", feed: "stocks", subfilter: "sugar" },
      { label: "Pharma Stocks", feed: "stocks", subfilter: "pharma" },
      { label: "Automobile Stocks", feed: "stocks", subfilter: "automobile" },
    ],
  },
  {
    heading: "BY GROUP",
    items: [
      { label: "Adani Group", feed: "stocks", subfilter: "adani" },
      { label: "Anil Ambani Group", feed: "stocks", subfilter: "anil_ambani" },
      { label: "Bajaj Group", feed: "stocks", subfilter: "bajaj" },
      { label: "Godrej Group", feed: "stocks", subfilter: "godrej" },
      { label: "Tata Group", feed: "stocks", subfilter: "tata" },
    ],
  },
];

const MF_PANEL_COLUMNS = [
  {
    heading: "AMC",
    items: [
      { label: "SBI Mutual Fund", feed: "mutual_funds", subfilter: "sbi" },
      { label: "ICICI Prudential Mutual Fund", feed: "mutual_funds", subfilter: "icici" },
      { label: "Axis Mutual Fund", feed: "mutual_funds", subfilter: "axis" },
      { label: "Nippon India Mutual Fund", feed: "mutual_funds", subfilter: "nippon" },
      { label: "HDFC Mutual Fund", feed: "mutual_funds", subfilter: "hdfc" },
    ],
    footerLink: { label: "View All AMCs", feed: "mutual_funds", subfilter: "all_amcs" },
  },
  {
    heading: "TYPE",
    items: [
      { label: "Large Cap Funds", feed: "mutual_funds", subfilter: "large_cap" },
      { label: "Mid Cap Funds", feed: "mutual_funds", subfilter: "mid_cap" },
      { label: "Small Cap Funds", feed: "mutual_funds", subfilter: "small_cap" },
      { label: "ELSS Funds", feed: "mutual_funds", subfilter: "elss" },
      { label: "Equity Funds", feed: "mutual_funds", subfilter: "equity" },
      { label: "Debt Funds", feed: "mutual_funds", subfilter: "debt" },
    ],
  },
  {
    heading: "EXPLORE",
    items: [
      { label: "NFO", feed: "mutual_funds", subfilter: "nfo" },
      { label: "Mutual Fund Screener", feed: "mutual_funds", subfilter: "screener" },
      { label: "Invest in Mutual Funds", feed: "mutual_funds", subfilter: "invest" },
    ],
  },
];

const INDICES_PANEL_ITEMS = [
  { label: "Gift Nifty", feed: "indices", subfilter: "gift_nifty" },
  { label: "Nifty 50", feed: "indices", subfilter: "nifty_50" },
  { label: "Nifty Bank", feed: "indices", subfilter: "nifty_bank" },
  { label: "Nifty Midcap 100", feed: "indices", subfilter: "nifty_midcap_100" },
  { label: "BSE Sensex", feed: "indices", subfilter: "sensex" },
  { label: "BSE Small Cap", feed: "indices", subfilter: "bse_smallcap" },
  { label: "India Vix", feed: "indices", subfilter: "india_vix" },
  { label: "BSE 100", feed: "indices", subfilter: "bse_100" },
  { label: "BSE 200", feed: "indices", subfilter: "bse_200" },
];

const IPO_PANEL_ITEMS = [
  { label: "Upcoming IPOs", feed: "ipo", subfilter: "upcoming" },
  { label: "IPO Allotment Status", feed: "ipo", subfilter: "allotment" },
];

const SECONDARY_MENUS = [
  {
    key: "Learn",
    columns: [
      {
        title: "Education & Insights",
        items: [
          { label: "Market News", desc: "Live Indian stock market RSS headlines", feed: "news" },
          { label: "Knowledge Center", desc: "Live technical & fundamental guides", href: "#learn" },
          { label: "SmartMoney Courses", desc: "Structured tracks with live indicators", href: "#learn" },
        ],
      },
    ],
  },
  {
    key: "Products",
    columns: [
      {
        title: "Trading Platforms",
        items: [
          { label: "Swifter Charts", desc: "Live RELIANCE TradingView candlesticks", traderTab: "charts" },
          { label: "Fast Order Placement", desc: "Live CNC & MIS margin order ticket", traderTab: "orders" },
          { label: "Trade with TradingView", desc: "Multi-stock live basket execution", traderTab: "tradingview" },
        ],
      },
      {
        title: "Pro Terminal & AI Suite",
        items: [
          { label: "Live Chart & Drawing Tools", desc: "Fibonacci, Trendlines, RSI & MACD", route: "/stocks/RELIANCE" },
          { label: "Multi-TF Chart Replay", desc: "Variable 0.25x–10x bar playback", route: "/replay" },
          { label: "Paper Broker & Risk", desc: "Atomic MySQL ₹1L ledger & VaR", route: "/paper" },
          { label: "7-Model ML Ensemble", desc: "Linear, RF, SVM, XGBoost, LSTM, GRU, Transformer", route: "/predictions" },
          { label: "Algo & Backtester", desc: "Event-driven strategy engine", route: "/algo" },
          { label: "Alerts & AI Copilot", desc: "Real-time NSE alerts & assistant", route: "/assistant" },
        ],
      },
    ],
  },
  {
    key: "News",
    columns: [
      {
        title: "Market Pulse",
        items: [
          { label: "Live Market Headlines", desc: "Latest NSE/BSE & SEBI dispatches", feed: "news" },
          { label: "Nifty & Sensex Movers", desc: "Live Indian index & ETF benchmarks", feed: "indices" },
          { label: "Top 20 Tracked Stocks", desc: "Live quotes & 52-week ranges", href: "#top-stocks" },
        ],
      },
    ],
  },
  {
    key: "Pricing",
    columns: [
      {
        title: "Zero Hidden Charges",
        items: [
          { label: "₹0 Account Opening", desc: "Free Demat & trading onboarding", href: "#pricing" },
          { label: "Brokerage Breakdown", desc: "Full statutory & exchange fee schedule", action: "pricing" },
        ],
      },
    ],
  },
  {
    key: "More",
    columns: [
      {
        title: "Tools & Directory",
        items: [
          { label: "SIP Calculator", desc: "Real-time compounding projections", calc: "sip" },
          { label: "Brokerage & Margin Calc", desc: "Live STT, GST & MTF margin math", calc: "brokerage" },
          { label: "About Invexia", desc: "Institutional platform overview", href: "#about" },
        ],
      },
    ],
  },
];

export default function HomeNavbar({
  marketStatus,
  onOpenAuth,
  onOpenPricing,
  onOpenLiveFeed,
  onJumpToTraders,
  onJumpToCalculator,
  onSelectStock,
}) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const [activeMenu, setActiveMenu] = useState(null);
  const [tradeCategory, setTradeCategory] = useState("stocks");
  const [mobileOpen, setMobileOpen] = useState(false);

  const [query, setQuery] = useState("");
  const [trendingDefaults, setTrendingDefaults] = useState([]);
  const [stockResults, setStockResults] = useState([]);
  const [mfResults, setMfResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);

  const navRef = useRef(null);
  const searchRef = useRef(null);

  useEffect(() => {
    const onOutside = (e) => {
      if (navRef.current && !navRef.current.contains(e.target)) {
        setActiveMenu(null);
      }
      if (searchRef.current && !searchRef.current.contains(e.target)) {
        setSearchOpen(false);
      }
    };
    document.addEventListener("mousedown", onOutside);
    return () => document.removeEventListener("mousedown", onOutside);
  }, []);

  useEffect(() => {
    let active = true;
    apiClient
      .get("/api/v1/stocks/trending")
      .then((res) => {
        if (!active) return;
        const list = (res.data?.stocks || []).map((s) => ({
          symbol: s.symbol,
          exchange: s.exchange,
          company_name: s.company_name,
          last_price: s.ltp,
          pct_change: s.pct_change,
        }));
        setTrendingDefaults(list);
        if (!query.trim()) setStockResults(list);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const q = query.trim();
    if (!q) {
      setStockResults(trendingDefaults);
      setMfResults([]);
      return;
    }
    const timer = window.setTimeout(async () => {
      setSearching(true);
      try {
        const [stkRes, mfRes] = await Promise.allSettled([
          apiClient.get("/api/v1/stocks/search", { params: { q, limit: 6 } }),
          q.length >= 2
            ? apiClient.get("/api/v1/stocks/search-mf", { params: { q, limit: 4 } })
            : Promise.resolve({ data: [] }),
        ]);
        setStockResults(
          stkRes.status === "fulfilled" && Array.isArray(stkRes.value.data)
            ? stkRes.value.data
            : []
        );
        setMfResults(
          mfRes.status === "fulfilled" && Array.isArray(mfRes.value.data)
            ? mfRes.value.data
            : []
        );
      } catch {
        setStockResults([]);
        setMfResults([]);
      } finally {
        setSearching(false);
      }
    }, 220);
    return () => window.clearTimeout(timer);
  }, [query, trendingDefaults]);

  const handleNavAction = (item) => {
    setActiveMenu(null);
    setMobileOpen(false);
    if (item.route) {
      if (user) {
        navigate(item.route);
      } else {
        onOpenAuth("login");
      }
      return;
    }
    if (item.feed) {
      onOpenLiveFeed(
        item.subfilter
          ? { category: item.feed, subfilter: item.subfilter }
          : item.feed
      );
      return;
    }
    if (item.traderTab) {
      onJumpToTraders(item.traderTab);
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

  const handleChooseStock = (sym, companyName) => {
    setSearchOpen(false);
    setQuery("");
    onSelectStock({ symbol: sym, label: companyName || sym });
  };

  const handleChooseMf = (schemeCode) => {
    setSearchOpen(false);
    setQuery("");
    onOpenLiveFeed({ category: "mutual_funds", schemeCode });
  };

  const activeTradeItem =
    TRADE_SIDEBAR_ITEMS.find((it) => it.id === tradeCategory) || TRADE_SIDEBAR_ITEMS[0];
  const hasRightPanel = activeTradeItem.hasPanel;

  const statusText = marketStatus?.status || "CHECKING";
  const statusBadgeClass =
    statusText === "LIVE"
      ? "border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-500/40 dark:bg-emerald-500/15 dark:text-emerald-300"
      : statusText === "PRE_OPEN"
      ? "border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-500/40 dark:bg-amber-500/15 dark:text-amber-300"
      : "border-[#D8DAE8] bg-[#EEF0F8] text-[#52506B] dark:border-[#2C274C] dark:bg-[#17142C] dark:text-[#A5A1C2]";

  const panelWidthClass = !hasRightPanel
    ? "w-[220px]"
    : tradeCategory === "stocks"
    ? "w-[920px] max-w-[94vw]"
    : tradeCategory === "mutual_funds"
    ? "w-[780px] max-w-[94vw]"
    : "w-[460px] max-w-[92vw]";

  return (
    <header
      ref={navRef}
      className="sticky top-0 z-40 border-b border-[#E4E6F1] bg-white/95 backdrop-blur-md dark:border-[#231F3D] dark:bg-[#0B0A18]/95"
    >
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-3">
          <Link to="/" aria-label="Invexia Home">
            <InvexiaLogo />
          </Link>
          <span
            className={`hidden rounded-full border px-2.5 py-0.5 text-[10px] font-bold tracking-wide 2xl:inline-flex ${statusBadgeClass}`}
            title={marketStatus?.reason || "IST Market Session"}
          >
            {statusText}
          </span>
        </div>

        {/* Center Navigation Links */}
        <nav className="hidden items-center gap-1 lg:flex">
          {/* Primary Cascading Menu: Trade & Invest */}
          <div
            className="relative"
            onMouseEnter={() => setActiveMenu("Trade & Invest")}
            onMouseLeave={() => setActiveMenu(null)}
          >
            <button
              type="button"
              onClick={() =>
                setActiveMenu(activeMenu === "Trade & Invest" ? null : "Trade & Invest")
              }
              className={`inline-flex items-center gap-1 rounded-lg border px-3 py-1.5 text-sm font-semibold transition ${
                activeMenu === "Trade & Invest"
                  ? "border-[#3F5BD9] bg-[#F0F4FF] text-[#3F5BD9] dark:border-[#6F87FF] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                  : "border-transparent text-[#1E2232] hover:border-[#3F5BD9]/40 hover:bg-[#F0F4FF]/70 hover:text-[#3F5BD9] dark:text-[#E2DFF2] dark:hover:bg-[#17142C] dark:hover:text-[#9CB0FF]"
              }`}
            >
              Trade & Invest
              <ChevronDown
                className={`h-3.5 w-3.5 transition-transform duration-150 ${
                  activeMenu === "Trade & Invest" ? "rotate-180" : ""
                }`}
              />
            </button>

            {activeMenu === "Trade & Invest" && (
              <div className={`absolute left-0 top-full z-50 pt-2 ${panelWidthClass}`}>
                <div className="flex overflow-hidden rounded-xl border border-[#E4E6F1] bg-white shadow-2xl dark:border-[#2A2548] dark:bg-[#100E20]">
                  {/* Left Sidebar (220px) */}
                  <div
                    className={`w-[220px] flex-shrink-0 bg-white py-2 dark:bg-[#0D0B1A] ${
                      hasRightPanel ? "border-r border-[#E4E6F1] dark:border-[#231F3D]" : ""
                    }`}
                  >
                    {TRADE_SIDEBAR_ITEMS.map((item) => {
                      const active = tradeCategory === item.id;
                      return (
                        <button
                          key={item.id}
                          type="button"
                          onMouseEnter={() => setTradeCategory(item.id)}
                          onClick={() => {
                            if (item.hasPanel) {
                              setTradeCategory(item.id);
                            } else {
                              handleNavAction({ feed: item.feed });
                            }
                          }}
                          className={`flex w-full items-center justify-between px-4 py-2.5 text-left text-sm font-semibold transition ${
                            active
                              ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                              : "text-[#1E2232] hover:bg-[#F5F7FA] hover:text-[#3F5BD9] dark:text-[#E2DFF2] dark:hover:bg-[#17142C] dark:hover:text-[#9CB0FF]"
                          }`}
                        >
                          <span>{item.label}</span>
                          {item.hasPanel && (
                            <ChevronRight
                              className={`h-4 w-4 ${
                                active ? "text-[#3F5BD9] dark:text-[#9CB0FF]" : "text-[#8E92A4]"
                              }`}
                            />
                          )}
                        </button>
                      );
                    })}
                  </div>

                  {/* Right Dynamic Content Panel */}
                  {hasRightPanel && (
                    <div className="flex-1 bg-white p-5 dark:bg-[#100E20]">
                      {tradeCategory === "stocks" && (
                        <div>
                          <div className="grid grid-cols-2 gap-x-6 gap-y-5 lg:grid-cols-4">
                            {STOCKS_PANEL_GROUPS.map((group) => (
                              <div key={group.heading}>
                                <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[#6E7387] dark:text-[#8E8AB0]">
                                  {group.heading}
                                </p>
                                <div className="space-y-1.5">
                                  {group.items.map((link) => (
                                    <button
                                      key={link.label}
                                      type="button"
                                      onClick={() => handleNavAction(link)}
                                      className="block w-full truncate text-left text-xs font-medium text-[#1E2232] transition hover:text-[#3F5BD9] dark:text-[#E2DFF2] dark:hover:text-[#9CB0FF]"
                                    >
                                      {link.label}
                                    </button>
                                  ))}
                                </div>
                              </div>
                            ))}
                          </div>
                          <div className="mt-5 border-t border-[#E4E6F1] pt-3 dark:border-[#231F3D]">
                            <button
                              type="button"
                              onClick={() => handleNavAction({ feed: "stocks" })}
                              className="inline-flex items-center gap-1 text-xs font-bold text-[#3F5BD9] hover:underline dark:text-[#9CB0FF]"
                            >
                              View All Stocks
                              <ArrowUpRight className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      )}

                      {tradeCategory === "mutual_funds" && (
                        <div>
                          <div className="grid grid-cols-1 gap-6 sm:grid-cols-3">
                            {MF_PANEL_COLUMNS.map((col) => (
                              <div key={col.heading}>
                                <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[#6E7387] dark:text-[#8E8AB0]">
                                  {col.heading}
                                </p>
                                <div className="space-y-1.5">
                                  {col.items.map((link) => (
                                    <button
                                      key={link.label}
                                      type="button"
                                      onClick={() => handleNavAction(link)}
                                      className="block w-full text-left text-xs font-medium text-[#1E2232] transition hover:text-[#3F5BD9] dark:text-[#E2DFF2] dark:hover:text-[#9CB0FF]"
                                    >
                                      {link.label}
                                    </button>
                                  ))}
                                  {col.footerLink && (
                                    <button
                                      type="button"
                                      onClick={() => handleNavAction(col.footerLink)}
                                      className="mt-2 inline-flex items-center gap-1 text-xs font-bold text-[#3F5BD9] hover:underline dark:text-[#9CB0FF]"
                                    >
                                      {col.footerLink.label}
                                      <ArrowUpRight className="h-3.5 w-3.5" />
                                    </button>
                                  )}
                                </div>
                              </div>
                            ))}
                          </div>
                          <div className="mt-5 border-t border-[#E4E6F1] pt-3 dark:border-[#231F3D]">
                            <button
                              type="button"
                              onClick={() => handleNavAction({ feed: "mutual_funds" })}
                              className="inline-flex items-center gap-1 text-xs font-bold text-[#3F5BD9] hover:underline dark:text-[#9CB0FF]"
                            >
                              View All Mutual Funds
                              <ArrowUpRight className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      )}

                      {tradeCategory === "indices" && (
                        <div>
                          <p className="mb-2.5 text-[11px] font-bold uppercase tracking-wider text-[#6E7387] dark:text-[#8E8AB0]">
                            POPULAR INDICES
                          </p>
                          <div className="space-y-1.5">
                            {INDICES_PANEL_ITEMS.map((link) => (
                              <button
                                key={link.label}
                                type="button"
                                onClick={() => handleNavAction(link)}
                                className="block w-full text-left text-xs font-medium text-[#1E2232] transition hover:text-[#3F5BD9] dark:text-[#E2DFF2] dark:hover:text-[#9CB0FF]"
                              >
                                {link.label}
                              </button>
                            ))}
                          </div>
                          <div className="mt-4 border-t border-[#E4E6F1] pt-3 dark:border-[#231F3D]">
                            <button
                              type="button"
                              onClick={() => handleNavAction({ feed: "indices" })}
                              className="inline-flex items-center gap-1 text-xs font-bold text-[#3F5BD9] hover:underline dark:text-[#9CB0FF]"
                            >
                              View All Indices
                              <ArrowUpRight className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      )}

                      {tradeCategory === "ipo" && (
                        <div>
                          <p className="mb-2.5 text-[11px] font-bold uppercase tracking-wider text-[#6E7387] dark:text-[#8E8AB0]">
                            BROWSE
                          </p>
                          <div className="space-y-2">
                            {IPO_PANEL_ITEMS.map((link) => (
                              <button
                                key={link.label}
                                type="button"
                                onClick={() => handleNavAction(link)}
                                className="block w-full text-left text-xs font-medium text-[#1E2232] transition hover:text-[#3F5BD9] dark:text-[#E2DFF2] dark:hover:text-[#9CB0FF]"
                              >
                                {link.label}
                              </button>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Remaining Nav Items */}
          {SECONDARY_MENUS.map((menu) => {
            const isOpen = activeMenu === menu.key;
            return (
              <div
                key={menu.key}
                className="relative"
                onMouseEnter={() => setActiveMenu(menu.key)}
                onMouseLeave={() => setActiveMenu(null)}
              >
                <button
                  type="button"
                  onClick={() => setActiveMenu(isOpen ? null : menu.key)}
                  className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-sm font-semibold transition ${
                    isOpen
                      ? "border-[#3F5BD9] bg-[#F0F4FF] text-[#3F5BD9] dark:border-[#6F87FF] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                      : "border-transparent text-[#1E2232] hover:bg-[#F5F7FA] hover:text-[#3F5BD9] dark:text-[#E2DFF2] dark:hover:bg-[#17142C] dark:hover:text-[#9CB0FF]"
                  }`}
                >
                  {menu.key}
                  <ChevronDown
                    className={`h-3.5 w-3.5 transition-transform duration-150 ${
                      isOpen ? "rotate-180" : ""
                    }`}
                  />
                </button>

                {isOpen && (
                  <div className="absolute left-0 top-full z-50 w-[300px] pt-2">
                    <div className="rounded-xl border border-[#E4E6F1] bg-white p-4 shadow-2xl dark:border-[#2A2548] dark:bg-[#100E20]">
                      {menu.columns.map((col) => (
                        <div key={col.title}>
                          <p className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[#3F5BD9] dark:text-[#9CB0FF]">
                            {col.title}
                          </p>
                          <div className="space-y-1">
                            {col.items.map((item) => (
                              <button
                                key={item.label}
                                type="button"
                                onClick={() => handleNavAction(item)}
                                className="block w-full rounded-lg p-2 text-left transition hover:bg-[#F0F4FF] dark:hover:bg-[#17142C]"
                              >
                                <p className="text-sm font-semibold text-[#1E2232] dark:text-[#F4F3FA]">
                                  {item.label}
                                </p>
                                <p className="text-xs text-[#52506B] dark:text-[#A5A1C2]">
                                  {item.desc}
                                </p>
                              </button>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        {/* Live Multi-Asset Search Bar */}
        <div ref={searchRef} className="relative hidden flex-1 max-w-xs md:block">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6E6B89] dark:text-[#8E8AB0]" />
          <input
            type="text"
            value={query}
            onFocus={() => setSearchOpen(true)}
            onChange={(e) => {
              setQuery(e.target.value);
              setSearchOpen(true);
            }}
            placeholder="Search"
            aria-label="Search stocks and mutual funds"
            className="w-full rounded-xl border border-[#D8DAE8] bg-[#F5F7FA] py-2 pl-9 pr-3 text-xs font-medium text-[#1E2232] placeholder-[#6E6B89] focus:border-[#3F5BD9] focus:bg-white focus:outline-none dark:border-[#2A2548] dark:bg-[#141226] dark:text-[#F4F3FA] dark:placeholder-[#8E8AB0] dark:focus:border-[#7C95FF] dark:focus:bg-[#100E20]"
          />

          {searchOpen && (
            <div className="absolute left-0 right-0 top-full z-50 mt-1.5 max-h-96 overflow-y-auto rounded-xl border border-[#E4E6F1] bg-white shadow-2xl dark:border-[#2A2548] dark:bg-[#100E20]">
              <div className="border-b border-[#E4E6F1] px-3 py-2 text-[10px] font-bold uppercase tracking-wider text-[#52506B] dark:border-[#231F3D] dark:text-[#A5A1C2]">
                {searching
                  ? "Searching live NSE/BSE & AMFI..."
                  : query.trim()
                  ? "Live Stocks & Mutual Funds"
                  : "Live Trending NSE Equities"}
              </div>
              {stockResults.length === 0 && mfResults.length === 0 ? (
                <div className="px-3 py-4 text-xs text-[#52506B] dark:text-[#A5A1C2]">
                  {searching
                    ? "Querying live feed..."
                    : "No match found. Try RELIANCE, TCS, SBI, or Parag Parikh."}
                </div>
              ) : (
                <>
                  {stockResults.map((item) => (
                    <button
                      key={`${item.symbol}-${item.exchange || "NSE"}`}
                      type="button"
                      onClick={() =>
                        handleChooseStock(item.symbol, item.company_name)
                      }
                      className="flex w-full items-center justify-between border-b border-[#F1F2F8] px-3.5 py-2.5 text-left transition hover:bg-[#F0F4FF]/70 dark:border-[#1E1A36] dark:hover:bg-[#17142C]"
                    >
                      <div className="min-w-0 pr-2">
                        <div className="flex items-center gap-1.5">
                          <span className="font-mono text-xs font-bold text-[#3F5BD9] dark:text-[#9CB0FF]">
                            {item.symbol}
                          </span>
                          <span className="rounded bg-[#F0F4FF] px-1.5 py-0.5 text-[10px] font-semibold text-[#3F5BD9] dark:bg-[#231F3D] dark:text-[#C5C1DF]">
                            {item.exchange || "NSE"}
                          </span>
                        </div>
                        <p className="truncate text-xs text-[#52506B] dark:text-[#A5A1C2]">
                          {item.company_name}
                        </p>
                      </div>
                      {item.last_price ? (
                        <div className="text-right">
                          <span className="block font-mono text-xs font-bold text-[#1E2232] dark:text-[#F4F3FA]">
                            {formatINR(item.last_price)}
                          </span>
                          {item.pct_change !== undefined && (
                            <span
                              className={`font-mono text-[10px] font-bold ${
                                Number(item.pct_change) >= 0
                                  ? "text-emerald-600 dark:text-emerald-400"
                                  : "text-rose-600 dark:text-rose-400"
                              }`}
                            >
                              {Number(item.pct_change) >= 0 ? "+" : ""}
                              {formatNum(item.pct_change, 2)}%
                            </span>
                          )}
                        </div>
                      ) : (
                        <ArrowUpRight className="h-3.5 w-3.5 flex-shrink-0 text-[#3F5BD9] dark:text-[#9CB0FF]" />
                      )}
                    </button>
                  ))}

                  {mfResults.length > 0 && (
                    <>
                      <div className="border-b border-[#E4E6F1] bg-[#F5F7FA] px-3 py-1.5 text-[10px] font-bold uppercase tracking-wider text-[#3F5BD9] dark:border-[#231F3D] dark:bg-[#17142C] dark:text-[#9CB0FF]">
                        Live AMFI Mutual Funds
                      </div>
                      {mfResults.map((mf) => (
                        <button
                          key={mf.scheme_code}
                          type="button"
                          onClick={() => handleChooseMf(mf.scheme_code)}
                          className="flex w-full items-center justify-between border-b border-[#F1F2F8] px-3.5 py-2.5 text-left transition last:border-b-0 hover:bg-[#F0F4FF]/70 dark:border-[#1E1A36] dark:hover:bg-[#17142C]"
                        >
                          <div className="min-w-0 pr-2">
                            <span className="inline-block rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-bold text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300">
                              MF · {mf.scheme_code}
                            </span>
                            <p className="mt-0.5 truncate text-xs font-medium text-[#1E2232] dark:text-[#F4F3FA]">
                              {mf.scheme_name}
                            </p>
                          </div>
                          <ArrowUpRight className="h-3.5 w-3.5 flex-shrink-0 text-[#3F5BD9] dark:text-[#9CB0FF]" />
                        </button>
                      ))}
                    </>
                  )}
                </>
              )}
            </div>
          )}
        </div>

        {/* Right Controls */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[#D8DAE8] bg-[#F5F7FA] text-[#1E2232] transition hover:border-[#3F5BD9] hover:text-[#3F5BD9] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#FBBF24] dark:hover:border-[#7C95FF]"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          <div className="hidden items-center gap-2 sm:flex">
            {user ? (
              <>
                <button
                  type="button"
                  onClick={() => navigate("/dashboard")}
                  className="rounded-xl bg-[#3F5BD9] px-4 py-2 text-xs font-bold text-white shadow-sm transition hover:bg-[#324AB8]"
                >
                  Open Terminal
                </button>
                <button
                  type="button"
                  onClick={logout}
                  className="rounded-xl border border-[#D8DAE8] px-3 py-2 text-xs font-semibold text-[#1E2232] transition hover:bg-[#F5F7FA] dark:border-[#2A2548] dark:text-[#E2DFF2] dark:hover:bg-[#17142C]"
                >
                  Logout
                </button>
              </>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => onOpenAuth("login")}
                  className="rounded-xl border border-[#3F5BD9] px-4 py-2 text-xs font-bold text-[#3F5BD9] transition hover:bg-[#F0F4FF] dark:border-[#7C95FF] dark:text-[#9CB0FF] dark:hover:bg-[#17142C]"
                >
                  Login
                </button>
                <button
                  type="button"
                  onClick={() => onOpenAuth("register")}
                  className="rounded-xl bg-[#3F5BD9] px-4 py-2 text-xs font-bold text-white shadow-sm transition hover:bg-[#324AB8]"
                >
                  Open Demat Account
                </button>
              </>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-label="Toggle navigation menu"
            className="rounded-xl border border-[#D8DAE8] p-2 text-[#1E2232] dark:border-[#2A2548] dark:text-[#F4F3FA] lg:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="border-t border-[#E4E6F1] bg-white px-4 py-4 dark:border-[#231F3D] dark:bg-[#100E20] lg:hidden">
          <div className="mb-4 flex gap-2">
            {user ? (
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  navigate("/dashboard");
                }}
                className="w-full rounded-xl bg-[#3F5BD9] py-2.5 text-sm font-bold text-white"
              >
                Open Trading Terminal
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    onOpenAuth("login");
                  }}
                  className="flex-1 rounded-xl border border-[#3F5BD9] py-2 text-sm font-bold text-[#3F5BD9] dark:border-[#7C95FF] dark:text-[#9CB0FF]"
                >
                  Login
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    onOpenAuth("register");
                  }}
                  className="flex-1 rounded-xl bg-[#3F5BD9] py-2 text-sm font-bold text-white"
                >
                  Open Demat Account
                </button>
              </>
            )}
          </div>
          <div className="grid grid-cols-2 gap-2">
            {TRADE_SIDEBAR_ITEMS.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => handleNavAction({ feed: item.feed })}
                className="rounded-xl bg-[#F0F4FF] px-3 py-2 text-left text-xs font-semibold text-[#3F5BD9] dark:bg-[#17142C] dark:text-[#9CB0FF]"
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>
      )}
    </header>
  );
}
