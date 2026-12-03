import React from "react";
import { ChevronRight, Sparkles, X } from "lucide-react";

const PRICING_CARDS = [
  {
    bg: "bg-gradient-to-br from-[#EFEAFF] to-[#E2D9FF] border-[#D3C4FF] dark:from-[#1E183C] dark:to-[#15112B] dark:border-[#342B66]",
    accent: "text-[#5B21B6] dark:text-[#C4B5FD]",
    amount: "₹0",
    label: "Account Opening Charges",
  },
  {
    bg: "bg-gradient-to-br from-[#E0F7FA] to-[#CCF0F5] border-[#B2E6EC] dark:from-[#0D2A2E] dark:to-[#0A1F24] dark:border-[#1B4C54]",
    accent: "text-[#0F766E] dark:text-[#5EEAD4]",
    amount: "₹0",
    label: "Brokerage across all segments for first 30 days, up to ₹500",
  },
  {
    bg: "bg-gradient-to-br from-[#E2F8EE] to-[#CBEFE0] border-[#B4E6CE] dark:from-[#0C291E] dark:to-[#091F17] dark:border-[#184E3A]",
    accent: "text-[#047857] dark:text-[#6EE7B7]",
    amount: "₹0",
    label: "Interest on MTF for first 30 days",
  },
  {
    bg: "bg-gradient-to-br from-[#FEF3E2] to-[#FDE4C4] border-[#F9D39F] dark:from-[#2C1E0E] dark:to-[#21160A] dark:border-[#55381A]",
    accent: "text-[#B45309] dark:text-[#FCD34D]",
    amount: "₹0",
    label: "Commission for Mutual Funds & IPO Investments",
  },
];

export function PricingSection({ onOpenPricingDrawer }) {
  return (
    <section id="pricing" className="bg-white py-14 dark:bg-[#0D0B1A] sm:py-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="text-center">
          <div className="inline-flex items-center gap-2 text-[#0F766E] dark:text-[#2DD4BF]">
            <Sparkles className="h-4 w-4 text-[#D97706] dark:text-[#FBBF24]" />
            <span className="text-xs font-bold uppercase tracking-widest">
              Zero Hidden Fees
            </span>
            <Sparkles className="h-4 w-4 text-[#D97706] dark:text-[#FBBF24]" />
          </div>
          <h2 className="mt-2 text-2xl font-extrabold tracking-tight text-[#141126] dark:text-[#F4F3FA] sm:text-3xl">
            TRANSPARENT PRICING. NO HIDDEN CHARGES
          </h2>
        </div>

        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {PRICING_CARDS.map((card) => (
            <div
              key={card.label}
              className={`${card.bg} flex flex-col justify-between rounded-2xl border p-6 shadow-sm transition hover:-translate-y-1 hover:shadow-lg`}
            >
              <p className={`text-4xl font-extrabold ${card.accent}`}>
                {card.amount}
              </p>
              <p className="mt-4 text-sm font-semibold leading-relaxed text-[#141126]/90 dark:text-[#E2DFF2]">
                {card.label}
              </p>
            </div>
          ))}
        </div>

        <div className="mt-8 text-center">
          <p className="text-xs text-[#52506B] dark:text-[#A5A1C2]">
            *Brokerage will not exceed the SEBI prescribed limit
          </p>
          <button
            type="button"
            onClick={onOpenPricingDrawer}
            className="mt-3 inline-flex items-center gap-1 text-xs font-extrabold uppercase tracking-wider text-[#0F766E] transition hover:gap-2 dark:text-[#2DD4BF]"
          >
            VIEW PRICING <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </section>
  );
}

export function PricingDrawer({ isOpen, onClose, onOpenAuth }) {
  if (!isOpen) return null;

  const schedule = [
    {
      segment: "Equity Delivery",
      fee: "₹0",
      detail: "₹0 for first 30 days (up to ₹500), then 0.1% or ₹20/order whichever is lower",
    },
    {
      segment: "Equity Intraday",
      fee: "₹20",
      detail: "Flat ₹20 or 0.03% per executed order (whichever is lower)",
    },
    {
      segment: "Futures & Options",
      fee: "₹20",
      detail: "Flat ₹20 per executed order across NSE/BSE Equity, Currency & Commodity F&O",
    },
    {
      segment: "Mutual Funds & IPOs",
      fee: "₹0",
      detail: "Zero commission direct mutual fund plans & 0% IPO bidding charges",
    },
    {
      segment: "Margin Trading Facility (MTF)",
      fee: "₹0",
      detail: "0% interest for first 30 days, standard 12.99% p.a. thereafter",
    },
  ];

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-[#080712]/70 backdrop-blur-sm">
      <div className="flex h-full w-full max-w-lg flex-col border-l border-[#E4E6F1] bg-white shadow-2xl dark:border-[#2A2548] dark:bg-[#100E20]">
        <div className="flex items-center justify-between border-b border-[#E4E6F1] px-6 py-4 dark:border-[#231F3D]">
          <div>
            <h3 className="text-lg font-extrabold text-[#141126] dark:text-[#F4F3FA]">
              Invexia Brokerage Breakdown
            </h3>
            <p className="text-xs text-[#52506B] dark:text-[#A5A1C2]">
              Complete statutory &amp; segment-wise pricing schedule
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close pricing drawer"
            className="rounded-lg p-1.5 text-[#52506B] hover:bg-[#EEF0F8] hover:text-[#141126] dark:text-[#A5A1C2] dark:hover:bg-[#17142C] dark:hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-6">
          {schedule.map((row) => (
            <div
              key={row.segment}
              className="rounded-xl border border-[#E4E6F1] bg-[#F6F7FB] p-4 dark:border-[#231F3D] dark:bg-[#17142C]"
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-bold text-[#141126] dark:text-[#F4F3FA]">
                  {row.segment}
                </span>
                <span className="rounded-lg bg-[#E6F7F5] px-2.5 py-1 font-mono text-xs font-extrabold text-[#0F766E] dark:bg-[#0D9488]/20 dark:text-[#2DD4BF]">
                  {row.fee}
                </span>
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-[#52506B] dark:text-[#A5A1C2]">
                {row.detail}
              </p>
            </div>
          ))}

          <div className="rounded-xl border border-[#E4E6F1] p-4 text-xs text-[#52506B] dark:border-[#231F3D] dark:text-[#A5A1C2]">
            <p className="font-bold text-[#141126] dark:text-[#F4F3FA]">
              Statutory &amp; Exchange Levies
            </p>
            <ul className="mt-2 list-disc space-y-1 pl-4">
              <li>STT: 0.1% on Delivery Buy/Sell; 0.025% on Intraday Sell</li>
              <li>NSE Transaction Charge: 0.00297% (Equity Cash)</li>
              <li>SEBI Turnover Fee: ₹10 per crore</li>
              <li>Stamp Duty: 0.015% Delivery Buy / 0.003% Intraday Buy</li>
              <li>GST: 18% on Brokerage + Transaction + SEBI Charges</li>
            </ul>
          </div>
        </div>

        <div className="border-t border-[#E4E6F1] p-5 dark:border-[#231F3D]">
          <button
            type="button"
            onClick={() => {
              onClose();
              onOpenAuth("register");
            }}
            className="w-full rounded-xl bg-gradient-to-r from-[#0D9488] to-[#5B46F6] py-3 text-sm font-bold text-white transition hover:brightness-110"
          >
            Open Free Demat Account
          </button>
        </div>
      </div>
    </div>
  );
}
