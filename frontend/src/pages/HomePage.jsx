import React, { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import AuthOnboardingModal from "../components/home/AuthOnboardingModal";
import BuiltForTradersSection from "../components/home/BuiltForTradersSection";
import CalculatorsSection from "../components/home/CalculatorsSection";
import HeroSection from "../components/home/HeroSection";
import HomeNavbar from "../components/home/HomeNavbar";
import InvestmentGridSection from "../components/home/InvestmentGridSection";
import LearnSection from "../components/home/LearnSection";
import LiveFeedDrawer from "../components/home/LiveFeedDrawer";
import {
  PricingDrawer,
  PricingSection,
} from "../components/home/PricingSection";
import StockQuoteDrawer from "../components/home/StockQuoteDrawer";
import TopStocksSection from "../components/home/TopStocksSection";
import TrustAndFooter from "../components/home/TrustAndFooter";

export default function HomePage() {
  const [marketStatus, setMarketStatus] = useState(null);
  const [authModal, setAuthModal] = useState({
    isOpen: false,
    mode: "register",
    phone: "",
  });
  const [pricingDrawerOpen, setPricingDrawerOpen] = useState(false);
  const [selectedStock, setSelectedStock] = useState(null);
  const [liveFeedCategory, setLiveFeedCategory] = useState(null);
  const [traderTab, setTraderTab] = useState("charts");
  const [activeCalc, setActiveCalc] = useState("sip");

  useEffect(() => {
    let active = true;
    apiClient
      .get("/api/v1/health")
      .then((res) => {
        if (active && res.data?.market_status) {
          setMarketStatus(res.data.market_status);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const openAuth = (mode = "register", phone = "") => {
    setAuthModal({ isOpen: true, mode, phone });
  };

  const jumpToTraders = (tab) => {
    setTraderTab(tab);
    document.querySelector("#traders")?.scrollIntoView({ behavior: "smooth" });
  };

  const jumpToCalculator = (calc) => {
    setActiveCalc(calc);
    document.querySelector("#calculators")?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="min-h-screen bg-[#F6F7FB] text-[#141126] dark:bg-[#080712] dark:text-[#F4F3FA]">
      <HomeNavbar
        marketStatus={marketStatus}
        onOpenAuth={(mode) => openAuth(mode)}
        onOpenPricing={() => setPricingDrawerOpen(true)}
        onOpenLiveFeed={(cat) => setLiveFeedCategory(cat)}
        onJumpToTraders={jumpToTraders}
        onJumpToCalculator={jumpToCalculator}
        onSelectStock={(stk) => setSelectedStock(stk)}
      />

      <main>
        <HeroSection
          onStartPhone={(phone) => openAuth("register", phone)}
          onOpenAuth={(mode) => openAuth(mode)}
          onOpenLiveFeed={(cat) => setLiveFeedCategory(cat)}
        />
        <PricingSection
          onOpenPricingDrawer={() => setPricingDrawerOpen(true)}
        />
        <BuiltForTradersSection
          onOpenAuth={(mode) => openAuth(mode)}
          externalTab={traderTab}
        />
        <InvestmentGridSection
          onOpenLiveFeed={(cat) => setLiveFeedCategory(cat)}
        />
        <LearnSection
          onOpenLiveFeed={(cat) => setLiveFeedCategory(cat)}
        />
        <CalculatorsSection externalCalc={activeCalc} />
        <TopStocksSection onSelectStock={(stk) => setSelectedStock(stk)} />
        <TrustAndFooter
          onSelectStock={(stk) => setSelectedStock(stk)}
          onOpenLiveFeed={(cat) => setLiveFeedCategory(cat)}
          onOpenPricing={() => setPricingDrawerOpen(true)}
          onJumpToCalculator={jumpToCalculator}
        />
      </main>

      <AuthOnboardingModal
        isOpen={authModal.isOpen}
        initialMode={authModal.mode}
        initialPhone={authModal.phone}
        onClose={() => setAuthModal((prev) => ({ ...prev, isOpen: false }))}
      />

      <PricingDrawer
        isOpen={pricingDrawerOpen}
        onClose={() => setPricingDrawerOpen(false)}
        onOpenAuth={(mode) => openAuth(mode)}
      />

      <StockQuoteDrawer
        selectedStock={selectedStock}
        onClose={() => setSelectedStock(null)}
      />

      <LiveFeedDrawer
        target={liveFeedCategory}
        onClose={() => setLiveFeedCategory(null)}
        onSelectNseStock={(stk) => setSelectedStock(stk)}
      />
    </div>
  );
}
