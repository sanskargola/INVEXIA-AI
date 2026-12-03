import React, { useEffect, useRef, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  BellRing,
  Bot,
  Brain,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  PlayCircle,
  Search,
  Sun,
  Wallet,
  X,
} from "lucide-react";
import { apiClient } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../context/ThemeContext";
import { formatINR } from "../../utils/formatters";
import InvexiaLogo from "../home/InvexiaLogo";
import MarketStatusBadge from "./MarketStatusBadge";

export default function AppShell({ children, marketStatus: externalMarketStatus }) {
  const { user, virtualAccount, planCode, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const [healthStatus, setHealthStatus] = useState(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const searchRef = useRef(null);

  useEffect(() => {
    let active = true;
    const fetchHealth = async () => {
      try {
        const res = await apiClient.get("/api/v1/health");
        if (active) setHealthStatus(res.data.market_status);
      } catch {
        // handled cleanly in UI badge
      }
    };
    fetchHealth();
    const timer = window.setInterval(fetchHealth, 30000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    const onClickOutside = (e) => {
      if (searchRef.current && !searchRef.current.contains(e.target)) {
        setDropdownOpen(false);
      }
    };
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed) {
      setResults([]);
      return;
    }
    const handle = window.setTimeout(async () => {
      setSearching(true);
      try {
        const res = await apiClient.get("/api/v1/stocks/search", {
          params: { q: trimmed, limit: 10 },
        });
        setResults(res.data || []);
        setDropdownOpen(true);
      } catch {
        setResults([]);
      } finally {
        setSearching(false);
      }
    }, 220);
    return () => window.clearTimeout(handle);
  }, [query]);

  const activeMarketStatus = externalMarketStatus || healthStatus;

  const handleSelectSymbol = (sym, exchange = "NSE") => {
    setDropdownOpen(false);
    setQuery("");
    navigate(`/stocks/${encodeURIComponent(sym)}?exchange=${encodeURIComponent(exchange)}`);
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    const cleaned = query.trim().toUpperCase();
    if (!cleaned) return;
    if (results.length > 0) {
      handleSelectSymbol(results[0].symbol, results[0].exchange);
    } else {
      handleSelectSymbol(cleaned, "NSE");
    }
  };

  return (
    <div className="flex min-h-screen bg-[#F6F7FB] text-[#141126] dark:bg-[#080712] dark:text-[#F4F3FA]">
      {/* Sidebar */}
      <aside className="hidden w-60 flex-shrink-0 flex-col border-r border-[#E4E6F1] bg-white dark:border-[#231F3D] dark:bg-[#0B0A18] md:flex">
        <div className="flex h-16 items-center border-b border-[#E4E6F1] px-5 dark:border-[#231F3D]">
          <Link to="/dashboard" aria-label="Invexia Terminal">
            <InvexiaLogo />
          </Link>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          <NavLink
            to="/dashboard"
            end
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                isActive
                  ? "bg-[#E6F7F5] text-[#0F766E] dark:bg-[#17142C] dark:text-[#2DD4BF]"
                  : "text-[#52506B] hover:bg-[#F6F7FB] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#141226] dark:hover:text-white"
              }`
            }
          >
            <LayoutDashboard className="h-4 w-4" />
            Dashboard
          </NavLink>
          <NavLink
            to="/stocks/RELIANCE"
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                isActive
                  ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                  : "text-[#52506B] hover:bg-[#F6F7FB] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#141226] dark:hover:text-white"
              }`
            }
          >
            <BarChart3 className="h-4 w-4" />
            Stock Analysis
          </NavLink>
          <NavLink
            to="/replay"
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                isActive
                  ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                  : "text-[#52506B] hover:bg-[#F6F7FB] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#141226] dark:hover:text-white"
              }`
            }
          >
            <PlayCircle className="h-4 w-4" />
            Chart Replay
          </NavLink>
          <NavLink
            to="/paper"
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                isActive
                  ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                  : "text-[#52506B] hover:bg-[#F6F7FB] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#141226] dark:hover:text-white"
              }`
            }
          >
            <Wallet className="h-4 w-4" />
            Paper Broker & Risk
          </NavLink>
          <NavLink
            to="/predictions"
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                isActive
                  ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                  : "text-[#52506B] hover:bg-[#F6F7FB] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#141226] dark:hover:text-white"
              }`
            }
          >
            <Brain className="h-4 w-4" />
            ML Forecasts
          </NavLink>
          <NavLink
            to="/algo"
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                isActive
                  ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                  : "text-[#52506B] hover:bg-[#F6F7FB] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#141226] dark:hover:text-white"
              }`
            }
          >
            <Bot className="h-4 w-4" />
            Algo & Backtesting
          </NavLink>
          <NavLink
            to="/assistant"
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
                isActive
                  ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/20 dark:text-[#9CB0FF]"
                  : "text-[#52506B] hover:bg-[#F6F7FB] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#141226] dark:hover:text-white"
              }`
            }
          >
            <BellRing className="h-4 w-4" />
            Alerts & Copilot
          </NavLink>
          <Link
            to="/"
            className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold text-[#52506B] transition hover:bg-[#F6F7FB] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#141226] dark:hover:text-white"
          >
            <Activity className="h-4 w-4" />
            Public Home
          </Link>
        </nav>

        <div className="border-t border-[#E4E6F1] p-4 dark:border-[#231F3D]">
          <div className="rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] p-3 dark:border-[#2A2548] dark:bg-[#100E20]">
            <div className="flex items-center justify-between text-xs text-[#52506B] dark:text-[#A5A1C2]">
              <span className="flex items-center gap-1.5 font-medium">
                <Wallet className="h-3.5 w-3.5 text-[#0D9488] dark:text-[#2DD4BF]" />
                Virtual Cash
              </span>
              <span className="rounded bg-[#E6F7F5] px-1.5 py-0.5 text-[10px] font-bold text-[#0F766E] dark:bg-[#17142C] dark:text-[#2DD4BF]">
                {planCode}
              </span>
            </div>
            <p className="mt-1.5 font-mono text-base font-bold text-[#141126] dark:text-[#F4F3FA]">
              {formatINR(virtualAccount?.available_balance)}
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-[#E4E6F1] bg-white/95 px-4 backdrop-blur dark:border-[#231F3D] dark:bg-[#0B0A18]/95 md:px-6">
          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            aria-label="Toggle terminal navigation menu"
            className="inline-flex h-9 w-9 flex-shrink-0 items-center justify-center rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] text-[#141126] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-white md:hidden"
          >
            {mobileMenuOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>

          <div ref={searchRef} className="relative w-full max-w-md">
            <form onSubmit={handleSearchSubmit}>
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6E6B89] dark:text-[#8E8AB0]" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onFocus={() => results.length > 0 && setDropdownOpen(true)}
                placeholder="Search NSE/BSE (e.g. RELIANCE, TCS, INFY)..."
                aria-label="Search stocks"
                className="w-full rounded-xl border border-[#D8DAE8] bg-[#F6F7FB] py-2 pl-9 pr-4 text-sm text-[#141126] placeholder-[#6E6B89] focus:border-[#0D9488] focus:bg-white focus:outline-none dark:border-[#2A2548] dark:bg-[#141226] dark:text-[#F4F3FA] dark:placeholder-[#8E8AB0] dark:focus:border-[#2DD4BF] dark:focus:bg-[#100E20]"
              />
            </form>
            {dropdownOpen && (results.length > 0 || searching) && (
              <div className="absolute left-0 right-0 top-full z-40 mt-1.5 max-h-72 overflow-y-auto rounded-xl border border-[#E4E6F1] bg-white shadow-2xl dark:border-[#2A2548] dark:bg-[#100E20]">
                {searching && (
                  <div className="px-4 py-2.5 text-xs text-[#52506B] dark:text-[#A5A1C2]">
                    Searching live NSE/BSE directory...
                  </div>
                )}
                {results.map((inst) => (
                  <button
                    key={inst.provider_symbol}
                    type="button"
                    onClick={() => handleSelectSymbol(inst.symbol, inst.exchange)}
                    className="flex w-full items-center justify-between border-b border-[#F1F2F8] px-4 py-2.5 text-left transition last:border-b-0 hover:bg-[#F6F7FB] dark:border-[#1E1A36] dark:hover:bg-[#17142C]"
                  >
                    <div>
                      <span className="font-mono text-sm font-bold text-[#0F766E] dark:text-[#2DD4BF]">
                        {inst.symbol}
                      </span>
                      <span className="ml-2 rounded bg-[#EEF0F8] px-1.5 py-0.5 text-[10px] font-semibold text-[#52506B] dark:bg-[#231F3D] dark:text-[#C5C1DF]">
                        {inst.exchange}
                      </span>
                      <p className="truncate text-xs text-[#52506B] dark:text-[#A5A1C2]">
                        {inst.company_name}
                      </p>
                    </div>
                    {inst.last_price && (
                      <span className="font-mono text-xs font-semibold text-[#141126] dark:text-[#F4F3FA]">
                        {formatINR(inst.last_price)}
                      </span>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="flex items-center gap-2.5">
            <MarketStatusBadge marketStatus={activeMarketStatus} />
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[#D8DAE8] bg-[#F6F7FB] text-[#141126] transition hover:border-[#0D9488] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#FBBF24] dark:hover:border-[#2DD4BF]"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <div className="hidden items-center gap-2 border-l border-[#E4E6F1] pl-3 dark:border-[#231F3D] sm:flex">
              <span className="text-xs font-semibold text-[#141126] dark:text-[#E2DFF2]">
                {user?.full_name}
              </span>
              <button
                type="button"
                onClick={logout}
                title="Sign out"
                className="inline-flex items-center gap-1 rounded-lg border border-[#D8DAE8] bg-[#F6F7FB] px-2.5 py-1.5 text-xs font-semibold text-[#141126] transition hover:border-[#0D9488] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#E2DFF2] dark:hover:border-[#2DD4BF]"
              >
                <LogOut className="h-3.5 w-3.5" />
                Exit
              </button>
            </div>
          </div>
        </header>

        {mobileMenuOpen && (
          <nav
            aria-label="Mobile Terminal Navigation"
            className="border-b border-[#E4E6F1] bg-white px-4 py-3 dark:border-[#231F3D] dark:bg-[#0B0A18] md:hidden"
          >
            <div className="grid grid-cols-2 gap-2">
              {[
                { to: "/dashboard", label: "Dashboard" },
                { to: "/stocks/RELIANCE", label: "Live Chart & Tools" },
                { to: "/replay", label: "Chart Replay" },
                { to: "/paper", label: "Paper Broker" },
                { to: "/predictions", label: "ML Forecasts" },
                { to: "/algo", label: "Algo & Backtest" },
                { to: "/assistant", label: "Alerts & Copilot" },
                { to: "/", label: "Public Home" },
              ].map((item) => (
                <Link
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileMenuOpen(false)}
                  className="rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] px-3 py-2 text-xs font-bold text-[#141126] hover:border-[#3F5BD9] hover:text-[#3F5BD9] dark:border-[#231F3D] dark:bg-[#17142C] dark:text-[#F4F3FA]"
                >
                  {item.label}
                </Link>
              ))}
            </div>
          </nav>
        )}

        <main className="flex-1 p-4 md:p-6">{children}</main>
      </div>
    </div>
  );
}
