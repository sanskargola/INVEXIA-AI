import React, { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Smartphone } from "lucide-react";

const SLIDES = [
  {
    id: "mf",
    badge: "MUTUAL FUNDS",
    title: "Mutual Funds — Built for long-term investing",
    desc: "Explore live AMFI Direct Mutual Fund NAVs, 1-year growth, and zero-commission SIPs.",
    cta: "Explore Live Mutual Funds",
    feed: "mutual_funds",
    gradient: "from-[#121029] via-[#1C2A5E] to-[#0D746D]",
  },
  {
    id: "ipo",
    badge: "ZERO COMMISSION",
    title: "Zero-Commission IPOs — Seamless 1-Tap UPI Bidding",
    desc: "Track live active & forthcoming NSE IPO issues, price bands, and real-time subscription multiples.",
    cta: "View Live NSE IPOs",
    feed: "ipo",
    gradient: "from-[#181233] via-[#41288E] to-[#0F766E]",
  },
  {
    id: "terminal",
    badge: "LIVE NSE/BSE",
    title: "Pro Trading Terminal — Swifter Charts & Instant Orders",
    desc: "Institutional TradingView charts, multi-indicator technicals, and live market streams.",
    cta: "Explore Terminal",
    target: "#traders",
    gradient: "from-[#0B1E24] via-[#0F4D5C] to-[#4C3AE3]",
  },
];

export default function HeroSection({ onStartPhone, onOpenAuth, onOpenLiveFeed }) {
  const [countryCode, setCountryCode] = useState("+91");
  const [phone, setPhone] = useState("");
  const [phoneError, setPhoneError] = useState("");
  const [slideIdx, setSlideIdx] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused) return;
    const timer = window.setInterval(() => {
      setSlideIdx((prev) => (prev + 1) % SLIDES.length);
    }, 5000);
    return () => window.clearInterval(timer);
  }, [paused]);

  const handleSubmitPhone = (e) => {
    e.preventDefault();
    if (!/^[6-9]\d{9}$/.test(phone)) {
      setPhoneError("Please enter a valid 10-digit mobile number.");
      return;
    }
    setPhoneError("");
    onStartPhone(phone);
  };

  const slide = SLIDES[slideIdx];

  return (
    <section className="relative overflow-hidden bg-[#F6F7FB] py-8 dark:bg-[#080712] sm:py-12">
      {/* Subtle signature ambient glow */}
      <div className="pointer-events-none absolute -left-32 top-0 h-72 w-72 rounded-full bg-[#14B8A6]/10 blur-3xl dark:bg-[#14B8A6]/15" />
      <div className="pointer-events-none absolute -right-32 bottom-0 h-72 w-72 rounded-full bg-[#5B46F6]/10 blur-3xl dark:bg-[#5B46F6]/20" />

      <div className="relative mx-auto grid max-w-7xl items-stretch gap-6 px-4 sm:px-6 lg:grid-cols-12 lg:px-8">
        {/* Left Onboarding Card */}
        <div className="flex flex-col justify-between rounded-2xl border border-[#E4E6F1] bg-white p-6 shadow-xl shadow-[#141126]/5 dark:border-[#231F3D] dark:bg-[#100E20] dark:shadow-black/40 sm:p-8 lg:col-span-5">
          <div>
            <h1 className="text-2xl font-extrabold leading-tight tracking-tight text-[#141126] dark:text-[#F4F3FA] sm:text-3xl">
              Your One-Stop Investment Platform
            </h1>
            <p className="mt-2 text-sm text-[#52506B] dark:text-[#A5A1C2]">
              A trusted partner built for modern wealth creation
            </p>

            {/* Phone Input + CTA */}
            <form onSubmit={handleSubmitPhone} className="mt-6">
              <div className="flex flex-col gap-2.5 sm:flex-row">
                <div className="flex flex-1 overflow-hidden rounded-xl border border-[#D8DAE8] bg-white focus-within:border-[#0D9488] focus-within:ring-2 focus-within:ring-[#0D9488]/20 dark:border-[#2A2548] dark:bg-[#080712] dark:focus-within:border-[#2DD4BF]">
                  <select
                    aria-label="Country code"
                    value={countryCode}
                    onChange={(e) => setCountryCode(e.target.value)}
                    className="border-r border-[#D8DAE8] bg-[#F6F7FB] px-2.5 text-xs font-bold text-[#141126] focus:outline-none dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#F4F3FA]"
                  >
                    <option value="+91">+91</option>
                    <option value="+1">+1</option>
                    <option value="+44">+44</option>
                  </select>
                  <input
                    type="tel"
                    maxLength={10}
                    value={phone}
                    onChange={(e) => {
                      setPhone(e.target.value.replace(/\D/g, ""));
                      if (phoneError) setPhoneError("");
                    }}
                    placeholder="Enter your mobile number"
                    aria-label="10-digit mobile number"
                    className="w-full bg-transparent px-3 py-2.5 text-sm text-[#141126] placeholder-[#6E6B89] focus:outline-none dark:text-[#F4F3FA] dark:placeholder-[#8E8AB0]"
                  />
                </div>
                <button
                  type="submit"
                  className="rounded-xl bg-gradient-to-r from-[#0D9488] to-[#5B46F6] px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-[#0D9488]/20 transition hover:brightness-110"
                >
                  Get Started
                </button>
              </div>
              {phoneError && (
                <p className="mt-1.5 text-xs font-medium text-rose-600 dark:text-rose-400">
                  {phoneError}
                </p>
              )}
            </form>

            {/* Key Metrics Row */}
            <div className="mt-6 grid grid-cols-3 divide-x divide-[#D8DAE8] rounded-xl bg-[#EEF0F8] py-3.5 text-center dark:divide-[#2A2548] dark:bg-[#17142C]">
              <div className="px-2">
                <p className="text-lg font-extrabold text-[#0F766E] dark:text-[#2DD4BF]">₹0</p>
                <p className="text-[11px] font-medium text-[#52506B] dark:text-[#A5A1C2]">
                  Account Opening Charges
                </p>
              </div>
              <div className="px-2">
                <p className="text-lg font-extrabold text-[#5B46F6] dark:text-[#A594FF]">4 Cr+</p>
                <p className="text-[11px] font-medium text-[#52506B] dark:text-[#A5A1C2]">Users</p>
              </div>
              <div className="px-2">
                <p className="text-lg font-extrabold text-[#B45309] dark:text-[#FBBF24]">₹0</p>
                <p className="text-[11px] font-medium text-[#52506B] dark:text-[#A5A1C2]">
                  AMC for 1st Year
                </p>
              </div>
            </div>

            {/* QR Code Block */}
            <div className="mt-6 flex items-center gap-4 rounded-xl border border-dashed border-[#D8DAE8] bg-[#F6F7FB] p-3.5 dark:border-[#2A2548] dark:bg-[#141226]">
              <button
                type="button"
                onClick={() => onOpenAuth("login")}
                title="Click to login or register"
                className="flex-shrink-0 rounded-lg border border-[#E4E6F1] bg-white p-1.5 shadow-sm transition hover:border-[#0D9488]"
              >
                <svg
                  width="54"
                  height="54"
                  viewBox="0 0 54 54"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                  aria-label="Mobile login QR code"
                >
                  <rect width="54" height="54" rx="4" fill="white" />
                  <rect x="4" y="4" width="14" height="14" rx="2" stroke="#141126" strokeWidth="3" />
                  <rect x="9" y="9" width="4" height="4" fill="#0D9488" />
                  <rect x="36" y="4" width="14" height="14" rx="2" stroke="#141126" strokeWidth="3" />
                  <rect x="41" y="9" width="4" height="4" fill="#5B46F6" />
                  <rect x="4" y="36" width="14" height="14" rx="2" stroke="#141126" strokeWidth="3" />
                  <rect x="9" y="41" width="4" height="4" fill="#0D9488" />
                  <rect x="23" y="6" width="4" height="4" fill="#141126" />
                  <rect x="23" y="14" width="4" height="8" fill="#141126" />
                  <rect x="6" y="24" width="8" height="4" fill="#141126" />
                  <rect x="22" y="24" width="10" height="6" rx="1" fill="#5B46F6" />
                  <rect x="36" y="24" width="6" height="4" fill="#141126" />
                  <rect x="46" y="24" width="4" height="10" fill="#141126" />
                  <rect x="24" y="34" width="6" height="6" fill="#141126" />
                  <rect x="34" y="36" width="8" height="4" fill="#141126" />
                  <rect x="24" y="44" width="10" height="6" fill="#141126" />
                  <rect x="40" y="44" width="10" height="6" fill="#0D9488" />
                </svg>
              </button>
              <div>
                <div className="flex items-center gap-1.5 text-xs font-bold text-[#141126] dark:text-[#F4F3FA]">
                  <Smartphone className="h-3.5 w-3.5 text-[#0D9488] dark:text-[#2DD4BF]" />
                  Scan the QR Code to Login/Register from your mobile
                </div>
                <p className="mt-1 text-[11px] text-[#52506B] dark:text-[#A5A1C2]">
                  Instant paperless onboarding on iOS &amp; Android.
                </p>
              </div>
            </div>
          </div>

          <p className="mt-5 text-[11px] text-[#6E6B89] dark:text-[#8E8AB0]">
            *Flat ₹0 brokerage for any orders placed in the first 30 days
          </p>
        </div>

        {/* Right Interactive Carousel Banner */}
        <div
          onMouseEnter={() => setPaused(true)}
          onMouseLeave={() => setPaused(false)}
          className={`relative flex min-h-[380px] flex-col justify-between overflow-hidden rounded-2xl border border-white/10 bg-gradient-to-br ${slide.gradient} p-7 text-white shadow-xl sm:p-10 lg:col-span-7`}
        >
          <div className="pointer-events-none absolute -right-12 -top-12 h-64 w-64 rounded-full bg-[#2DD4BF]/20 blur-2xl" />
          <div className="pointer-events-none absolute -bottom-16 left-1/3 h-56 w-56 rounded-full bg-[#7C6AF6]/25 blur-2xl" />

          <div className="relative z-10 grid items-center gap-8 md:grid-cols-12">
            <div className="md:col-span-7">
              <span className="inline-block rounded-full border border-[#2DD4BF]/35 bg-[#2DD4BF]/15 px-3 py-1 text-[11px] font-bold tracking-wider text-[#99F6E4]">
                {slide.badge}
              </span>
              <h2 className="mt-4 text-2xl font-extrabold leading-snug sm:text-3xl">
                {slide.title}
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-slate-200">
                {slide.desc}
              </p>
              <button
                type="button"
                onClick={() => {
                  if (slide.feed) {
                    onOpenLiveFeed?.(slide.feed);
                  } else if (slide.target) {
                    const target = document.querySelector(slide.target);
                    if (target) target.scrollIntoView({ behavior: "smooth" });
                  }
                }}
                className="mt-6 rounded-xl bg-[#2DD4BF] px-6 py-3 text-sm font-extrabold text-[#062825] shadow-lg transition hover:bg-[#5EEAD4]"
              >
                {slide.cta}
              </button>
            </div>

            <div className="flex justify-center md:col-span-5">
              <svg
                width="220"
                height="190"
                viewBox="0 0 220 190"
                fill="none"
                xmlns="http://www.w3.org/2000/svg"
                aria-hidden="true"
              >
                <rect x="16" y="24" width="188" height="142" rx="18" fill="white" fillOpacity="0.08" stroke="white" strokeOpacity="0.22" />
                <rect x="42" y="106" width="24" height="40" rx="6" fill="#7C6AF6" />
                <rect x="78" y="84" width="24" height="62" rx="6" fill="#A594FF" />
                <rect x="114" y="64" width="24" height="82" rx="6" fill="#2DD4BF" />
                <rect x="150" y="44" width="24" height="102" rx="6" fill="#FBBF24" />
                <path d="M38 90L78 66L118 72L166 34" stroke="#F4F3FA" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
                <circle cx="166" cy="34" r="6" fill="#FBBF24" />
              </svg>
            </div>
          </div>

          <div className="relative z-10 mt-6 flex items-center justify-between">
            <div className="flex items-center gap-2">
              {SLIDES.map((s, idx) => (
                <button
                  key={s.id}
                  type="button"
                  aria-label={`Go to slide ${idx + 1}`}
                  onClick={() => setSlideIdx(idx)}
                  className={`h-2 rounded-full transition-all ${
                    idx === slideIdx ? "w-7 bg-[#2DD4BF]" : "w-2 bg-white/35 hover:bg-white/65"
                  }`}
                />
              ))}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                aria-label="Previous slide"
                onClick={() =>
                  setSlideIdx((prev) => (prev - 1 + SLIDES.length) % SLIDES.length)
                }
                className="flex h-9 w-9 items-center justify-center rounded-full border border-white/25 bg-white/10 text-white transition hover:bg-white/25"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <button
                type="button"
                aria-label="Next slide"
                onClick={() => setSlideIdx((prev) => (prev + 1) % SLIDES.length)}
                className="flex h-9 w-9 items-center justify-center rounded-full border border-white/25 bg-white/10 text-white transition hover:bg-white/25"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
