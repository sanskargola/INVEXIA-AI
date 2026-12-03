import React, { useEffect, useMemo, useState } from "react";
import { Calculator, ChevronRight } from "lucide-react";
import { formatINR } from "../../utils/formatters";

export default function CalculatorsSection({ externalCalc }) {
  const [activeCalc, setActiveCalc] = useState("sip");
  const [expanded, setExpanded] = useState(true);

  useEffect(() => {
    if (externalCalc) {
      setActiveCalc(externalCalc);
      setExpanded(true);
    }
  }, [externalCalc]);

  const [sipMonthly, setSipMonthly] = useState(10000);
  const [sipRate, setSipRate] = useState(12);
  const [sipYears, setSipYears] = useState(10);

  const [segment, setSegment] = useState("INTRADAY");
  const [buyPrice, setBuyPrice] = useState(1350);
  const [sellPrice, setSellPrice] = useState(1385);
  const [tradeQty, setTradeQty] = useState(100);

  const [marginPrice, setMarginPrice] = useState(1350);
  const [marginQty, setMarginQty] = useState(100);
  const [productMode, setProductMode] = useState("MTF");

  const sipResult = useMemo(() => {
    const months = sipYears * 12;
    const i = sipRate / 12 / 100;
    const invested = sipMonthly * months;
    const total =
      i > 0
        ? sipMonthly * (((Math.pow(1 + i, months) - 1) / i) * (1 + i))
        : invested;
    return {
      invested,
      total: Math.round(total),
      returns: Math.round(total - invested),
    };
  }, [sipMonthly, sipRate, sipYears]);

  const brokerageResult = useMemo(() => {
    const buyVal = buyPrice * tradeQty;
    const sellVal = sellPrice * tradeQty;
    const turnover = buyVal + sellVal;

    let brokerage = 0;
    let stt = 0;
    let exchangeTxn = turnover * 0.0000297;
    let stampDuty = 0;

    if (segment === "DELIVERY") {
      brokerage = 0;
      stt = turnover * 0.001;
      stampDuty = buyVal * 0.00015;
    } else if (segment === "INTRADAY") {
      const b1 = Math.min(20, buyVal * 0.0003);
      const b2 = Math.min(20, sellVal * 0.0003);
      brokerage = b1 + b2;
      stt = sellVal * 0.00025;
      stampDuty = buyVal * 0.00003;
    } else {
      brokerage = 40;
      stt = sellVal * 0.0002;
      exchangeTxn = turnover * 0.0000173;
      stampDuty = buyVal * 0.00002;
    }

    const sebi = turnover * 0.000001;
    const gst = (brokerage + exchangeTxn + sebi) * 0.18;
    const totalCharges = brokerage + stt + exchangeTxn + sebi + stampDuty + gst;
    const grossPnl = sellVal - buyVal;
    const netPnl = grossPnl - totalCharges;
    const breakeven = tradeQty > 0 ? totalCharges / tradeQty : 0;

    return {
      turnover,
      brokerage,
      taxes: stt + exchangeTxn + sebi + stampDuty + gst,
      totalCharges,
      grossPnl,
      netPnl,
      breakeven,
    };
  }, [segment, buyPrice, sellPrice, tradeQty]);

  const marginResult = useMemo(() => {
    const totalOrder = marginPrice * marginQty;
    const leverage = productMode === "MIS" ? 5 : productMode === "MTF" ? 4 : 1;
    const marginReq = totalOrder / leverage;
    const funded = totalOrder - marginReq;
    return { totalOrder, leverage, marginReq, funded };
  }, [marginPrice, marginQty, productMode]);

  const openCalculator = (type) => {
    setActiveCalc(type);
    setExpanded(true);
  };

  const sipReturnShare =
    sipResult.total > 0
      ? Math.min(100, Math.round((sipResult.returns / sipResult.total) * 100))
      : 0;

  return (
    <section id="calculators" className="bg-white py-14 dark:bg-[#0D0B1A] sm:py-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="overflow-hidden rounded-3xl border border-[#E4E6F1] bg-[#F6F7FB] p-6 shadow-sm dark:border-[#231F3D] dark:bg-[#100E20] sm:p-10">
          <div className="grid items-center gap-8 lg:grid-cols-12">
            <div className="lg:col-span-8">
              <h2 className="text-2xl font-extrabold tracking-tight text-[#141126] dark:text-[#F4F3FA] sm:text-3xl">
                Calculate Brokerage &amp; Margin easily
              </h2>
              <p className="mt-2 text-sm text-[#52506B] dark:text-[#A5A1C2]">
                Plan mutual fund SIPs, inspect statutory brokerage taxes, and estimate intraday or MTF margin in real time.
              </p>

              <div className="mt-6 flex flex-wrap items-center gap-3">
                {[
                  { id: "sip", label: "SIP Calculator" },
                  { id: "brokerage", label: "Brokerage Calculator" },
                  { id: "margin", label: "Margin Calculator" },
                ].map((pill) => (
                  <button
                    key={pill.id}
                    type="button"
                    onClick={() => openCalculator(pill.id)}
                    className={`inline-flex items-center gap-1 rounded-full border px-4 py-2 text-xs font-bold transition ${
                      activeCalc === pill.id && expanded
                        ? "border-transparent bg-gradient-to-r from-[#0D9488] to-[#5B46F6] text-white shadow-sm"
                        : "border-[#D8DAE8] bg-white text-[#141126] hover:border-[#0D9488] hover:text-[#0F766E] dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#E2DFF2] dark:hover:border-[#2DD4BF] dark:hover:text-[#2DD4BF]"
                    }`}
                  >
                    {pill.label}
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                ))}
                <button
                  type="button"
                  onClick={() => setExpanded((prev) => !prev)}
                  className="inline-flex items-center gap-1 px-2 py-2 text-xs font-extrabold uppercase tracking-wider text-[#0F766E] hover:underline dark:text-[#2DD4BF]"
                >
                  EXPLORE CALCULATORS <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>

            <div className="hidden justify-end lg:col-span-4 lg:flex">
              <div className="flex h-32 w-44 items-center justify-center rounded-2xl border border-[#E4E6F1] bg-white shadow-md dark:border-[#2A2548] dark:bg-[#17142C]">
                <div className="text-center">
                  <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-[#0D9488] to-[#5B46F6] text-white shadow-md">
                    <Calculator className="h-6 w-6" />
                  </div>
                  <p className="mt-2 font-mono text-xs font-bold text-[#141126] dark:text-[#F4F3FA]">
                    ₹ • % • 5x
                  </p>
                </div>
              </div>
            </div>
          </div>

          {expanded && (
            <div className="mt-8 rounded-2xl border border-[#E4E6F1] bg-white p-6 shadow-sm dark:border-[#231F3D] dark:bg-[#080712]">
              {activeCalc === "sip" && (
                <div className="grid gap-8 md:grid-cols-12">
                  <div className="space-y-5 md:col-span-7">
                    <SliderField
                      label="Monthly Investment"
                      valueDisplay={formatINR(sipMonthly)}
                      min={500}
                      max={100000}
                      step={500}
                      value={sipMonthly}
                      onChange={setSipMonthly}
                    />
                    <SliderField
                      label="Expected Return Rate (p.a.)"
                      valueDisplay={`${sipRate}%`}
                      min={6}
                      max={24}
                      step={0.5}
                      value={sipRate}
                      onChange={setSipRate}
                    />
                    <SliderField
                      label="Time Period"
                      valueDisplay={`${sipYears} Years`}
                      min={1}
                      max={30}
                      step={1}
                      value={sipYears}
                      onChange={setSipYears}
                    />
                  </div>

                  <div className="flex flex-col justify-between rounded-2xl bg-[#F6F7FB] p-5 dark:bg-[#100E20] md:col-span-5">
                    <div className="space-y-3">
                      <StatRow label="Invested Amount" value={formatINR(sipResult.invested)} />
                      <StatRow
                        label="Est. Wealth Gain"
                        value={formatINR(sipResult.returns)}
                        valueClass="text-emerald-600 dark:text-emerald-400"
                      />
                      <div className="border-t border-[#E4E6F1] pt-3 dark:border-[#231F3D]">
                        <p className="text-xs font-medium text-[#52506B] dark:text-[#A5A1C2]">
                          Total Future Value
                        </p>
                        <p className="mt-1 font-mono text-2xl font-extrabold text-[#0F766E] dark:text-[#2DD4BF]">
                          {formatINR(sipResult.total)}
                        </p>
                      </div>
                    </div>

                    <div className="mt-4">
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#D8DAE8] dark:bg-[#231F3D]">
                        <div
                          className="h-full bg-gradient-to-r from-[#5B46F6] to-[#0D9488] transition-all"
                          style={{ width: `${100 - sipReturnShare}%` }}
                        />
                      </div>
                      <div className="mt-1.5 flex justify-between text-[11px] font-semibold text-[#52506B] dark:text-[#A5A1C2]">
                        <span>Principal ({100 - sipReturnShare}%)</span>
                        <span>Returns ({sipReturnShare}%)</span>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {activeCalc === "brokerage" && (
                <div className="grid gap-8 md:grid-cols-12">
                  <div className="space-y-4 md:col-span-7">
                    <div className="flex flex-wrap gap-2">
                      {[
                        { id: "DELIVERY", label: "Equity Delivery" },
                        { id: "INTRADAY", label: "Equity Intraday" },
                        { id: "FUTURES", label: "Equity Futures" },
                      ].map((seg) => (
                        <button
                          key={seg.id}
                          type="button"
                          onClick={() => setSegment(seg.id)}
                          className={`rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                            segment === seg.id
                              ? "bg-[#0D9488] text-white"
                              : "bg-[#F6F7FB] text-[#52506B] hover:bg-[#EEF0F8] dark:bg-[#17142C] dark:text-[#A5A1C2]"
                          }`}
                        >
                          {seg.label}
                        </button>
                      ))}
                    </div>

                    <div className="grid gap-3 sm:grid-cols-3">
                      <NumberField label="Buy Price (₹)" value={buyPrice} onChange={setBuyPrice} />
                      <NumberField label="Sell Price (₹)" value={sellPrice} onChange={setSellPrice} />
                      <NumberField label="Quantity" value={tradeQty} onChange={setTradeQty} />
                    </div>
                  </div>

                  <div className="space-y-2.5 rounded-2xl bg-[#F6F7FB] p-5 dark:bg-[#100E20] md:col-span-5">
                    <StatRow label="Turnover" value={formatINR(brokerageResult.turnover)} />
                    <StatRow label="Invexia Brokerage" value={formatINR(brokerageResult.brokerage)} />
                    <StatRow label="STT, Exchange & GST" value={formatINR(brokerageResult.taxes)} />
                    <StatRow label="Points to Breakeven" value={`₹${brokerageResult.breakeven.toFixed(2)}`} />
                    <div className="border-t border-[#E4E6F1] pt-2.5 dark:border-[#231F3D]">
                      <StatRow
                        label="Net P&L"
                        value={formatINR(brokerageResult.netPnl)}
                        valueClass={
                          brokerageResult.netPnl >= 0
                            ? "text-emerald-600 dark:text-emerald-400 text-lg"
                            : "text-rose-600 dark:text-rose-400 text-lg"
                        }
                      />
                    </div>
                  </div>
                </div>
              )}

              {activeCalc === "margin" && (
                <div className="grid gap-8 md:grid-cols-12">
                  <div className="space-y-4 md:col-span-7">
                    <div className="flex flex-wrap gap-2">
                      {[
                        { id: "CNC", label: "Delivery (1x)" },
                        { id: "MTF", label: "MTF Pay Later (4x)" },
                        { id: "MIS", label: "Intraday MIS (5x)" },
                      ].map((m) => (
                        <button
                          key={m.id}
                          type="button"
                          onClick={() => setProductMode(m.id)}
                          className={`rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                            productMode === m.id
                              ? "bg-[#5B46F6] text-white"
                              : "bg-[#F6F7FB] text-[#52506B] hover:bg-[#EEF0F8] dark:bg-[#17142C] dark:text-[#A5A1C2]"
                          }`}
                        >
                          {m.label}
                        </button>
                      ))}
                    </div>

                    <div className="grid gap-3 sm:grid-cols-2">
                      <NumberField label="Stock Price (₹)" value={marginPrice} onChange={setMarginPrice} />
                      <NumberField label="Shares Quantity" value={marginQty} onChange={setMarginQty} />
                    </div>
                  </div>

                  <div className="space-y-2.5 rounded-2xl bg-[#F6F7FB] p-5 dark:bg-[#100E20] md:col-span-5">
                    <StatRow label="Total Position Value" value={formatINR(marginResult.totalOrder)} />
                    <StatRow label="Leverage Applied" value={`${marginResult.leverage}x`} />
                    <StatRow label="Invexia Margin Funding" value={formatINR(marginResult.funded)} />
                    <div className="border-t border-[#E4E6F1] pt-2.5 dark:border-[#231F3D]">
                      <StatRow
                        label="Your Cash Required"
                        value={formatINR(marginResult.marginReq)}
                        valueClass="text-[#0F766E] dark:text-[#2DD4BF] text-lg"
                      />
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

function SliderField({ label, valueDisplay, min, max, step, value, onChange }) {
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between">
        <span className="text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">{label}</span>
        <span className="rounded-lg bg-[#E6F7F5] px-2.5 py-1 font-mono text-xs font-bold text-[#0F766E] dark:bg-[#17142C] dark:text-[#2DD4BF]">
          {valueDisplay}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="h-2 w-full cursor-pointer appearance-none rounded-lg bg-[#D8DAE8] accent-[#0D9488] dark:bg-[#231F3D] dark:accent-[#2DD4BF]"
      />
    </div>
  );
}

function NumberField({ label, value, onChange }) {
  return (
    <div>
      <label className="mb-1 block text-xs font-semibold text-[#52506B] dark:text-[#A5A1C2]">
        {label}
      </label>
      <input
        type="number"
        min={1}
        value={value}
        onChange={(e) => onChange(Math.max(1, Number(e.target.value)))}
        className="w-full rounded-xl border border-[#D8DAE8] bg-white px-3 py-2 font-mono text-sm font-bold text-[#141126] focus:border-[#0D9488] focus:outline-none dark:border-[#2A2548] dark:bg-[#100E20] dark:text-white dark:focus:border-[#2DD4BF]"
      />
    </div>
  );
}

function StatRow({ label, value, valueClass = "text-[#141126] dark:text-[#F4F3FA]" }) {
  return (
    <div className="flex items-center justify-between text-xs">
      <span className="font-medium text-[#52506B] dark:text-[#A5A1C2]">{label}</span>
      <span className={`font-mono font-bold ${valueClass}`}>{value}</span>
    </div>
  );
}
