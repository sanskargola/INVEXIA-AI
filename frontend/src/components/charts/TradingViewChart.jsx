import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ColorType,
  CrosshairMode,
  LineStyle,
  PriceScaleMode,
  createChart,
} from "lightweight-charts";
import {
  ArrowUpRight,
  Crosshair,
  Eye,
  EyeOff,
  GitCommitHorizontal,
  Magnet,
  Maximize2,
  Minimize2,
  Minus,
  MoveDiagonal,
  Ruler,
  SeparatorVertical,
  Square,
  Trash2,
  TrendingDown,
  TrendingUp,
  Type,
  Undo2,
} from "lucide-react";
import { FIB_LEVELS, deriveCausalChartMarkers, toHeikinAshi } from "../../utils/chartAnalysis";
import { formatINR, formatISTTime, formatNum, toUtcEpochSeconds } from "../../utils/formatters";

const DRAWING_TOOLS = [
  { id: "cursor", label: "Crosshair / Pan", icon: Crosshair, clicks: 0 },
  { id: "trendline", label: "Trendline", icon: MoveDiagonal, clicks: 2 },
  { id: "ray", label: "Extended Ray", icon: ArrowUpRight, clicks: 2 },
  { id: "hline", label: "Horizontal Line (S/R)", icon: Minus, clicks: 1 },
  { id: "vline", label: "Vertical Time Line", icon: SeparatorVertical, clicks: 1 },
  { id: "fib", label: "Fib Retracement", icon: GitCommitHorizontal, clicks: 2 },
  { id: "rect", label: "Demand / Supply Zone", icon: Square, clicks: 2 },
  { id: "measure", label: "Price Range Measure", icon: Ruler, clicks: 2 },
  { id: "long_pos", label: "Long Risk/Reward", icon: TrendingUp, clicks: 1 },
  { id: "short_pos", label: "Short Risk/Reward", icon: TrendingDown, clicks: 1 },
  { id: "text", label: "Text Note", icon: Type, clicks: 1 },
];

const OVERLAY_SPECS = [
  { key: "sma_20", color: "#0D9488", darkColor: "#2DD4BF", title: "SMA 20", width: 1.7 },
  { key: "sma_50", color: "#D97706", darkColor: "#FBBF24", title: "SMA 50", width: 1.7 },
  { key: "ema_12", color: "#5B46F6", darkColor: "#A594FF", title: "EMA 12", width: 1.5 },
  { key: "ema_26", color: "#DB2777", darkColor: "#F472B6", title: "EMA 26", width: 1.5 },
  { key: "vwap", color: "#EA580C", darkColor: "#FB923C", title: "VWAP", width: 1.6 },
];

function computeBarStep(sortedCandles) {
  if (!sortedCandles || sortedCandles.length < 2) return 86400;
  const diffs = [];
  for (let i = 1; i < Math.min(sortedCandles.length, 40); i += 1) {
    const d = sortedCandles[i].time - sortedCandles[i - 1].time;
    if (d > 0) diffs.push(d);
  }
  if (diffs.length === 0) return 86400;
  diffs.sort((a, b) => a - b);
  return diffs[Math.floor(diffs.length / 2)] || 86400;
}

function logicalFromTime(targetTime, sortedCandles, barStep) {
  if (!sortedCandles || sortedCandles.length === 0) return 0;
  const first = sortedCandles[0].time;
  const last = sortedCandles[sortedCandles.length - 1].time;
  if (targetTime <= first) {
    return (targetTime - first) / barStep;
  }
  if (targetTime >= last) {
    return sortedCandles.length - 1 + (targetTime - last) / barStep;
  }
  let lo = 0;
  let hi = sortedCandles.length - 1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    const t = sortedCandles[mid].time;
    if (t === targetTime) return mid;
    if (t < targetTime) lo = mid + 1;
    else hi = mid - 1;
  }
  const idx = Math.max(0, hi);
  const nextIdx = Math.min(sortedCandles.length - 1, idx + 1);
  const t0 = sortedCandles[idx].time;
  const t1 = sortedCandles[nextIdx].time;
  if (t1 === t0) return idx;
  return idx + (targetTime - t0) / (t1 - t0);
}

function timeFromLogical(logical, sortedCandles, barStep) {
  if (!sortedCandles || sortedCandles.length === 0) return 0;
  const rounded = Math.round(logical);
  if (rounded < 0) {
    return sortedCandles[0].time + rounded * barStep;
  }
  if (rounded >= sortedCandles.length) {
    return sortedCandles[sortedCandles.length - 1].time + (rounded - (sortedCandles.length - 1)) * barStep;
  }
  return sortedCandles[rounded].time;
}

export default function TradingViewChart({
  symbol = "",
  interval = "1d",
  candles = [],
  technicalSeries = [],
  chartMode = "candlestick",
  overlays = {},
  liveQuote = null,
  theme = "dark",
  height = 440,
  showVolume = true,
  showHud = true,
  enableDrawingTools = false,
  showRsiPane = false,
  showMacdPane = false,
  showSignals = false,
  scaleMode = "normal",
  externalMarkers = [],
  externalPriceLines = [],
  isFullscreen = false,
  onToggleFullscreen = null,
  fitTrigger = 0,
}) {
  const mainContainerRef = useRef(null);
  const rsiContainerRef = useRef(null);
  const macdContainerRef = useRef(null);

  const mainChartRef = useRef(null);
  const mainSeriesRef = useRef(null);
  const volumeSeriesRef = useRef(null);
  const overlaySeriesRef = useRef({});
  const bbRefs = useRef({ upper: null, lower: null });
  const rsiChartRef = useRef(null);
  const rsiSeriesRef = useRef(null);
  const macdChartRef = useRef(null);
  const macdSeriesRef = useRef({ hist: null, macd: null, signal: null });
  const extPriceLineRefs = useRef([]);

  const sortedCandlesRef = useRef([]);
  const techByTimeRef = useRef(new Map());
  const barStepRef = useRef(86400);
  const syncingRef = useRef(false);
  const lastFitKeyRef = useRef("");
  const prevLenRef = useRef(0);

  const isLight = theme === "light";

  // Drawing tools state
  const storageKey = symbol ? `invexia_drawings_${symbol}_${interval}` : null;
  const [activeTool, setActiveTool] = useState("cursor");
  const [drawings, setDrawings] = useState([]);
  const [pendingPoint, setPendingPoint] = useState(null);
  const [hoverPoint, setHoverPoint] = useState(null);
  const [drawingsVisible, setDrawingsVisible] = useState(true);
  const [magnetEnabled, setMagnetEnabled] = useState(true);
  const [textDraft, setTextDraft] = useState(null); // { point, x, y, text }
  const [, setOverlayTick] = useState(0);
  const [hudData, setHudData] = useState(null);
  const [canvasSize, setCanvasSize] = useState({ width: 0, height });

  // Load persisted user drawings per symbol + interval cleanly
  useEffect(() => {
    if (!storageKey) {
      setDrawings([]);
      return;
    }
    try {
      const raw = window.localStorage.getItem(storageKey);
      setDrawings(raw ? JSON.parse(raw) : []);
    } catch {
      setDrawings([]);
    }
    setPendingPoint(null);
    setTextDraft(null);
  }, [storageKey]);

  useEffect(() => {
    if (!storageKey) return;
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(drawings));
    } catch {
      // Ignore quota errors
    }
  }, [storageKey, drawings]);

  // Escape key returns to cursor and cancels pending draw
  useEffect(() => {
    if (!enableDrawingTools) return undefined;
    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        setPendingPoint(null);
        setTextDraft(null);
        setActiveTool("cursor");
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [enableDrawingTools]);

  // Transform raw candles chronologically + Heikin Ashi if selected
  const preparedCandles = useMemo(() => {
    const seen = new Map();
    for (const c of candles || []) {
      const t = toUtcEpochSeconds(c.timestamp);
      if (t > 0) seen.set(t, c);
    }
    const baseSorted = Array.from(seen.entries())
      .sort((a, b) => a[0] - b[0])
      .map(([time, c]) => ({
        time,
        open: Number(c.open),
        high: Number(c.high),
        low: Number(c.low),
        close: Number(c.close),
        volume: Number(c.volume || 0),
        timestamp: c.timestamp,
      }));
    if (chartMode === "heikin_ashi") {
      return toHeikinAshi(baseSorted).map((c, idx) => ({
        ...baseSorted[idx],
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }));
    }
    return baseSorted;
  }, [candles, chartMode]);

  const techByTime = useMemo(() => {
    const map = new Map();
    for (const row of technicalSeries || []) {
      const t = toUtcEpochSeconds(row.timestamp);
      if (t > 0) map.set(t, row);
    }
    techByTimeRef.current = map;
    return map;
  }, [technicalSeries]);

  const triggerOverlayRedraw = useCallback(() => {
    window.requestAnimationFrame(() => setOverlayTick((v) => (v + 1) % 1000000));
  }, []);

  // Initialize main chart + optional synchronized RSI & MACD sub-charts
  useEffect(() => {
    const mainEl = mainContainerRef.current;
    if (!mainEl) return undefined;

    const bgColor = isLight ? "#FFFFFF" : "#100E20";
    const textColor = isLight ? "#52506B" : "#A5A1C2";
    const gridColor = isLight ? "#F1F3FA" : "#1D1933";
    const borderColor = isLight ? "#E4E6F1" : "#231F3D";
    const showSubPanes = showRsiPane || showMacdPane;

    const commonChartOptions = (showTimeAxis) => ({
      layout: {
        background: { type: ColorType.Solid, color: bgColor },
        textColor,
      },
      grid: {
        vertLines: { color: gridColor },
        horzLines: { color: gridColor },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: {
          color: isLight ? "rgba(63, 91, 217, 0.35)" : "rgba(45, 212, 191, 0.35)",
          width: 1,
          style: LineStyle.Dashed,
        },
        horzLine: {
          color: isLight ? "rgba(63, 91, 217, 0.35)" : "rgba(45, 212, 191, 0.35)",
          width: 1,
          style: LineStyle.Dashed,
        },
      },
      rightPriceScale: {
        borderColor,
        minimumWidth: 68,
      },
      timeScale: {
        borderColor,
        visible: showTimeAxis,
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 8,
      },
      localization: {
        timeFormatter: (time) => {
          const d = new Date(time * 1000);
          return new Intl.DateTimeFormat("en-IN", {
            timeZone: "Asia/Kolkata",
            day: "2-digit",
            month: "short",
            year: "2-digit",
            hour: "2-digit",
            minute: "2-digit",
            hour12: false,
          }).format(d);
        },
      },
    });

    const mainChart = createChart(mainEl, {
      ...commonChartOptions(!showSubPanes),
      width: mainEl.clientWidth,
      height,
      rightPriceScale: {
        borderColor,
        minimumWidth: 68,
        mode:
          scaleMode === "log"
            ? PriceScaleMode.Logarithmic
            : scaleMode === "percent"
            ? PriceScaleMode.Percentage
            : PriceScaleMode.Normal,
      },
    });
    mainChartRef.current = mainChart;

    let mainSeries;
    if (chartMode === "area") {
      mainSeries = mainChart.addAreaSeries({
        lineColor: isLight ? "#3F5BD9" : "#2DD4BF",
        topColor: isLight ? "rgba(63, 91, 217, 0.22)" : "rgba(45, 212, 191, 0.26)",
        bottomColor: isLight ? "rgba(63, 91, 217, 0.01)" : "rgba(45, 212, 191, 0.01)",
        lineWidth: 2,
      });
    } else if (chartMode === "line") {
      mainSeries = mainChart.addLineSeries({
        color: isLight ? "#3F5BD9" : "#2DD4BF",
        lineWidth: 2,
      });
    } else if (chartMode === "bar") {
      mainSeries = mainChart.addBarSeries({
        upColor: "#10B981",
        downColor: "#FB7185",
        thinBars: false,
      });
    } else if (chartMode === "hollow") {
      mainSeries = mainChart.addCandlestickSeries({
        upColor: "rgba(0, 0, 0, 0)",
        downColor: "#FB7185",
        borderUpColor: "#10B981",
        borderDownColor: "#FB7185",
        wickUpColor: "#10B981",
        wickDownColor: "#FB7185",
      });
    } else {
      // Candlestick or Heikin Ashi
      mainSeries = mainChart.addCandlestickSeries({
        upColor: "#10B981",
        downColor: "#FB7185",
        borderUpColor: "#10B981",
        borderDownColor: "#FB7185",
        wickUpColor: "#10B981",
        wickDownColor: "#FB7185",
      });
    }
    mainSeriesRef.current = mainSeries;

    let volSeries = null;
    if (showVolume) {
      volSeries = mainChart.addHistogramSeries({
        priceFormat: { type: "volume" },
        priceScaleId: "",
      });
      volSeries.priceScale().applyOptions({
        scaleMargins: { top: 0.84, bottom: 0 },
      });
    }
    volumeSeriesRef.current = volSeries;

    // Pre-create overlay series slots so data swaps never flicker or destroy chart
    const overlaySlots = {};
    for (const spec of OVERLAY_SPECS) {
      overlaySlots[spec.key] = mainChart.addLineSeries({
        color: isLight ? spec.color : spec.darkColor,
        lineWidth: spec.width,
        title: spec.title,
        priceLineVisible: false,
        lastValueVisible: true,
        visible: false,
      });
    }
    overlaySeriesRef.current = overlaySlots;
    bbRefs.current = {
      upper: mainChart.addLineSeries({
        color: "#7C6AF6",
        lineWidth: 1.2,
        lineStyle: LineStyle.Dashed,
        title: "BB+",
        priceLineVisible: false,
        visible: false,
      }),
      lower: mainChart.addLineSeries({
        color: "#7C6AF6",
        lineWidth: 1.2,
        lineStyle: LineStyle.Dashed,
        title: "BB-",
        priceLineVisible: false,
        visible: false,
      }),
    };

    // Optional RSI Sub-pane
    let rsiChart = null;
    let rsiSeries = null;
    if (showRsiPane && rsiContainerRef.current) {
      rsiChart = createChart(rsiContainerRef.current, {
        ...commonChartOptions(!showMacdPane),
        width: rsiContainerRef.current.clientWidth || mainEl.clientWidth,
        height: 112,
      });
      rsiSeries = rsiChart.addLineSeries({
        color: isLight ? "#7C3AED" : "#A78BFA",
        lineWidth: 1.8,
        title: "RSI(14)",
        priceLineVisible: false,
      });
      rsiSeries.createPriceLine({
        price: 70,
        color: "rgba(251, 113, 133, 0.65)",
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: "OB 70",
      });
      rsiSeries.createPriceLine({
        price: 30,
        color: "rgba(16, 185, 129, 0.65)",
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: "OS 30",
      });
      rsiChartRef.current = rsiChart;
      rsiSeriesRef.current = rsiSeries;
    } else {
      rsiChartRef.current = null;
      rsiSeriesRef.current = null;
    }

    // Optional MACD Sub-pane
    let macdChart = null;
    if (showMacdPane && macdContainerRef.current) {
      macdChart = createChart(macdContainerRef.current, {
        ...commonChartOptions(true),
        width: macdContainerRef.current.clientWidth || mainEl.clientWidth,
        height: 120,
      });
      const histSeries = macdChart.addHistogramSeries({
        priceLineVisible: false,
        lastValueVisible: false,
      });
      const macdLine = macdChart.addLineSeries({
        color: "#3F5BD9",
        lineWidth: 1.6,
        title: "MACD",
        priceLineVisible: false,
      });
      const sigLine = macdChart.addLineSeries({
        color: "#F59E0B",
        lineWidth: 1.5,
        title: "Sig",
        priceLineVisible: false,
      });
      macdChartRef.current = macdChart;
      macdSeriesRef.current = { hist: histSeries, macd: macdLine, signal: sigLine };
    } else {
      macdChartRef.current = null;
      macdSeriesRef.current = { hist: null, macd: null, signal: null };
    }

    // TimeScale range sync + drawing overlay trigger
    const syncLogicalRange = (sourceChart, range) => {
      if (syncingRef.current || !range) return;
      syncingRef.current = true;
      try {
        [mainChart, rsiChart, macdChart].forEach((c) => {
          if (c && c !== sourceChart) {
            c.timeScale().setVisibleLogicalRange(range);
          }
        });
      } catch {
        // Ignore transient sync frames
      } finally {
        syncingRef.current = false;
      }
      triggerOverlayRedraw();
    };

    mainChart.timeScale().subscribeVisibleLogicalRangeChange((r) => syncLogicalRange(mainChart, r));
    rsiChart?.timeScale().subscribeVisibleLogicalRangeChange((r) => syncLogicalRange(rsiChart, r));
    macdChart?.timeScale().subscribeVisibleLogicalRangeChange((r) => syncLogicalRange(macdChart, r));

    // Crosshair HUD + sub-pane crosshair sync
    mainChart.subscribeCrosshairMove((param) => {
      if (!param || !param.time) {
        setHudData(null);
        rsiChart?.clearCrosshairPosition();
        macdChart?.clearCrosshairPosition();
        return;
      }
      const candle = sortedCandlesRef.current.find((c) => c.time === param.time);
      const tRow = techByTimeRef.current.get(param.time);
      if (candle) {
        setHudData({
          ...candle,
          sma_20: tRow?.sma_20,
          sma_50: tRow?.sma_50,
          ema_12: tRow?.ema_12,
          vwap: tRow?.vwap,
          rsi_14: tRow?.rsi_14,
          macd: tRow?.macd,
          macd_signal: tRow?.macd_signal,
        });
      }
      if (rsiChart && rsiSeries && tRow?.rsi_14 !== null && tRow?.rsi_14 !== undefined) {
        try {
          rsiChart.setCrosshairPosition(Number(tRow.rsi_14), param.time, rsiSeries);
        } catch {
          // ignore
        }
      }
      if (macdChart && macdSeriesRef.current.macd && tRow?.macd !== null && tRow?.macd !== undefined) {
        try {
          macdChart.setCrosshairPosition(Number(tRow.macd), param.time, macdSeriesRef.current.macd);
        } catch {
          // ignore
        }
      }
    });

    const ro = new ResizeObserver((entries) => {
      if (!entries.length) return;
      const { width } = entries[0].contentRect;
      if (width > 0) {
        mainChart.applyOptions({ width });
        rsiChart?.applyOptions({ width });
        macdChart?.applyOptions({ width });
        setCanvasSize({ width, height });
        triggerOverlayRedraw();
      }
    });
    ro.observe(mainEl);
    setCanvasSize({ width: mainEl.clientWidth, height });

    return () => {
      ro.disconnect();
      mainChart.remove();
      rsiChart?.remove();
      macdChart?.remove();
      mainChartRef.current = null;
      mainSeriesRef.current = null;
      volumeSeriesRef.current = null;
      rsiChartRef.current = null;
      rsiSeriesRef.current = null;
      macdChartRef.current = null;
      macdSeriesRef.current = { hist: null, macd: null, signal: null };
      extPriceLineRefs.current = [];
      lastFitKeyRef.current = "";
    };
  }, [chartMode, isLight, height, showVolume, showRsiPane, showMacdPane, scaleMode, triggerOverlayRedraw]);

  // Populate data into existing series (zero chart destruction on replay bar advances!)
  useEffect(() => {
    const mainChart = mainChartRef.current;
    const mainSeries = mainSeriesRef.current;
    if (!mainChart || !mainSeries) return;

    sortedCandlesRef.current = preparedCandles;
    barStepRef.current = computeBarStep(preparedCandles);

    if (chartMode === "line" || chartMode === "area") {
      mainSeries.setData(
        preparedCandles.map((c) => ({
          time: c.time,
          value: c.close,
        }))
      );
    } else {
      mainSeries.setData(
        preparedCandles.map((c) => ({
          time: c.time,
          open: c.open,
          high: c.high,
          low: c.low,
          close: c.close,
        }))
      );
    }

    if (volumeSeriesRef.current) {
      volumeSeriesRef.current.setData(
        preparedCandles.map((c) => ({
          time: c.time,
          value: c.volume,
          color:
            c.close >= c.open
              ? isLight
                ? "rgba(16, 185, 129, 0.25)"
                : "rgba(16, 185, 129, 0.32)"
              : isLight
              ? "rgba(251, 113, 133, 0.25)"
              : "rgba(251, 113, 133, 0.32)",
        }))
      );
    }

    // Update overlay series visibility & points
    const validTimeSet = new Set(preparedCandles.map((c) => c.time));
    const filteredTech = (technicalSeries || []).filter((r) => {
      const t = toUtcEpochSeconds(r.timestamp);
      return t > 0 && (validTimeSet.size === 0 || validTimeSet.has(t));
    });

    for (const spec of OVERLAY_SPECS) {
      const s = overlaySeriesRef.current[spec.key];
      if (!s) continue;
      const enabled = Boolean(overlays[spec.key]);
      if (!enabled || filteredTech.length === 0) {
        s.applyOptions({ visible: false });
        s.setData([]);
      } else {
        const pts = [];
        const seen = new Set();
        for (const row of filteredTech) {
          const val = row[spec.key];
          if (val === null || val === undefined) continue;
          const t = toUtcEpochSeconds(row.timestamp);
          if (t > 0 && !seen.has(t)) {
            seen.add(t);
            pts.push({ time: t, value: Number(val) });
          }
        }
        pts.sort((a, b) => a.time - b.time);
        s.applyOptions({ visible: pts.length > 0 });
        s.setData(pts);
      }
    }

    // Bollinger Bands
    if (bbRefs.current.upper && bbRefs.current.lower) {
      if (!overlays.bb || filteredTech.length === 0) {
        bbRefs.current.upper.applyOptions({ visible: false });
        bbRefs.current.lower.applyOptions({ visible: false });
        bbRefs.current.upper.setData([]);
        bbRefs.current.lower.setData([]);
      } else {
        const upPts = [];
        const lowPts = [];
        const seen = new Set();
        for (const row of filteredTech) {
          const t = toUtcEpochSeconds(row.timestamp);
          if (t <= 0 || seen.has(t)) continue;
          seen.add(t);
          if (row.bb_upper !== null && row.bb_upper !== undefined) {
            upPts.push({ time: t, value: Number(row.bb_upper) });
          }
          if (row.bb_lower !== null && row.bb_lower !== undefined) {
            lowPts.push({ time: t, value: Number(row.bb_lower) });
          }
        }
        upPts.sort((a, b) => a.time - b.time);
        lowPts.sort((a, b) => a.time - b.time);
        bbRefs.current.upper.applyOptions({ visible: upPts.length > 0 });
        bbRefs.current.lower.applyOptions({ visible: lowPts.length > 0 });
        bbRefs.current.upper.setData(upPts);
        bbRefs.current.lower.setData(lowPts);
      }
    }

    // Update RSI Sub-pane
    if (rsiSeriesRef.current) {
      const rsiPts = [];
      const seen = new Set();
      for (const row of filteredTech) {
        if (row.rsi_14 === null || row.rsi_14 === undefined) continue;
        const t = toUtcEpochSeconds(row.timestamp);
        if (t > 0 && !seen.has(t)) {
          seen.add(t);
          rsiPts.push({ time: t, value: Number(row.rsi_14) });
        }
      }
      rsiPts.sort((a, b) => a.time - b.time);
      rsiSeriesRef.current.setData(rsiPts);
    }

    // Update MACD Sub-pane
    if (macdSeriesRef.current.macd) {
      const macdPts = [];
      const sigPts = [];
      const histPts = [];
      const seen = new Set();
      for (const row of filteredTech) {
        const t = toUtcEpochSeconds(row.timestamp);
        if (t <= 0 || seen.has(t)) continue;
        seen.add(t);
        if (row.macd !== null && row.macd !== undefined) {
          macdPts.push({ time: t, value: Number(row.macd) });
        }
        if (row.macd_signal !== null && row.macd_signal !== undefined) {
          sigPts.push({ time: t, value: Number(row.macd_signal) });
        }
        if (row.macd_hist !== null && row.macd_hist !== undefined) {
          const val = Number(row.macd_hist);
          histPts.push({
            time: t,
            value: val,
            color: val >= 0 ? "rgba(16, 185, 129, 0.72)" : "rgba(251, 113, 133, 0.72)",
          });
        }
      }
      macdPts.sort((a, b) => a.time - b.time);
      sigPts.sort((a, b) => a.time - b.time);
      histPts.sort((a, b) => a.time - b.time);
      macdSeriesRef.current.macd.setData(macdPts);
      macdSeriesRef.current.signal.setData(sigPts);
      macdSeriesRef.current.hist.setData(histPts);
    }

    // Signals & External Replay Execution Markers
    const autoMarkers = showSignals ? deriveCausalChartMarkers(preparedCandles, filteredTech) : [];
    const combinedMarkers = [...autoMarkers, ...(externalMarkers || [])].sort(
      (a, b) => a.time - b.time
    );
    mainSeries.setMarkers(combinedMarkers);

    // Sync External Price Lines (e.g., active Replay Entry price or Stop/Target)
    for (const pl of extPriceLineRefs.current) {
      try {
        mainSeries.removePriceLine(pl);
      } catch {
        // already removed
      }
    }
    extPriceLineRefs.current = [];
    for (const spec of externalPriceLines || []) {
      if (spec.price === null || spec.price === undefined) continue;
      const created = mainSeries.createPriceLine({
        price: Number(spec.price),
        color: spec.color || "#3F5BD9",
        lineWidth: spec.lineWidth || 1.5,
        lineStyle: spec.lineStyle ?? LineStyle.Dashed,
        axisLabelVisible: true,
        title: spec.title || "",
      });
      extPriceLineRefs.current.push(created);
    }

    const fitKey = `${symbol}|${interval}|${preparedCandles[0]?.time || 0}|${fitTrigger}`;
    const isInitialOrSwitched = lastFitKeyRef.current !== fitKey;
    const isPlaybackJump = Math.abs(preparedCandles.length - prevLenRef.current) > 2;
    if (isInitialOrSwitched || (isPlaybackJump && prevLenRef.current > 0)) {
      mainChart.timeScale().fitContent();
      rsiChartRef.current?.timeScale().fitContent();
      macdChartRef.current?.timeScale().fitContent();
      lastFitKeyRef.current = fitKey;
    } else if (preparedCandles.length === prevLenRef.current + 1) {
      mainChart.timeScale().scrollToRealTime();
    }
    prevLenRef.current = preparedCandles.length;
    triggerOverlayRedraw();
  }, [
    preparedCandles,
    technicalSeries,
    overlays,
    chartMode,
    isLight,
    showSignals,
    externalMarkers,
    externalPriceLines,
    symbol,
    interval,
    fitTrigger,
    triggerOverlayRedraw,
  ]);

  // Real-time WebSocket candle tick update (same bar or new bucket during LIVE)
  useEffect(() => {
    if (!liveQuote || !mainSeriesRef.current || preparedCandles.length === 0) return;
    const tickTime = toUtcEpochSeconds(liveQuote.timestamp);
    const lastCandle = preparedCandles[preparedCandles.length - 1];
    if (!lastCandle || tickTime < lastCandle.time) return;

    const ltp = Number(liveQuote.ltp);
    if (Number.isNaN(ltp) || ltp <= 0) return;
    if (chartMode === "heikin_ashi") return; // Keep HA strictly synced with full bars

    const step = barStepRef.current || 86400;
    const targetTime =
      tickTime >= lastCandle.time + step
        ? Math.floor(tickTime / step) * step
        : lastCandle.time;
    const isNewBar = targetTime > lastCandle.time;

    try {
      if (chartMode === "line" || chartMode === "area") {
        mainSeriesRef.current.update({ time: targetTime, value: ltp });
      } else {
        mainSeriesRef.current.update({
          time: targetTime,
          open: isNewBar ? lastCandle.close : lastCandle.open,
          high: isNewBar ? Math.max(lastCandle.close, ltp) : Math.max(lastCandle.high, ltp),
          low: isNewBar ? Math.min(lastCandle.close, ltp) : Math.min(lastCandle.low, ltp),
          close: ltp,
        });
      }
    } catch {
      // Ignore out-of-order updates on timeframe switch
    }
  }, [liveQuote, preparedCandles, chartMode]);

  // Coordinate helpers for SVG Analysis Drawing Overlay
  const clientPointToAnchor = useCallback(
    (clientX, clientY) => {
      const container = mainContainerRef.current;
      const chart = mainChartRef.current;
      const series = mainSeriesRef.current;
      const sorted = sortedCandlesRef.current;
      if (!container || !chart || !series || sorted.length === 0) return null;

      const rect = container.getBoundingClientRect();
      const x = clientX - rect.left;
      const y = clientY - rect.top;
      let price = series.coordinateToPrice(y);
      const logical = chart.timeScale().coordinateToLogical(x);
      if (price === null || logical === null) return null;

      const time = timeFromLogical(logical, sorted, barStepRef.current);

      if (magnetEnabled) {
        const nearestIdx = Math.max(0, Math.min(sorted.length - 1, Math.round(logical)));
        const nearestBar = sorted[nearestIdx];
        if (nearestBar) {
          const candidates = [nearestBar.open, nearestBar.high, nearestBar.low, nearestBar.close];
          let bestDist = Infinity;
          let bestPrice = price;
          for (const cp of candidates) {
            const cy = series.priceToCoordinate(cp);
            if (cy !== null && Math.abs(cy - y) < bestDist) {
              bestDist = Math.abs(cy - y);
              bestPrice = cp;
            }
          }
          if (bestDist <= 28) {
            price = bestPrice;
          }
        }
      }

      return { time, price: Number(price), x, y };
    },
    [magnetEnabled]
  );

  const anchorToPixel = useCallback((anchor) => {
    const chart = mainChartRef.current;
    const series = mainSeriesRef.current;
    const sorted = sortedCandlesRef.current;
    if (!chart || !series || !anchor || sorted.length === 0) return null;

    let x = chart.timeScale().timeToCoordinate(anchor.time);
    if (x === null) {
      const logical = logicalFromTime(anchor.time, sorted, barStepRef.current);
      x = chart.timeScale().logicalToCoordinate(logical);
    }
    const y = series.priceToCoordinate(anchor.price);
    if (x === null || y === null) return null;
    return { x: Number(x), y: Number(y) };
  }, []);

  const handleCanvasClick = (e) => {
    if (!enableDrawingTools || activeTool === "cursor") return;
    const pt = clientPointToAnchor(e.clientX, e.clientY);
    if (!pt) return;

    if (activeTool === "text") {
      setTextDraft({ point: pt, x: pt.x, y: pt.y, text: "" });
      return;
    }

    const spec = DRAWING_TOOLS.find((t) => t.id === activeTool);
    if (!spec) return;

    if (spec.clicks === 1) {
      let newDrawing = {
        id: `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        type: activeTool,
        p1: pt,
      };
      if (activeTool === "long_pos") {
        const entry = pt.price;
        const stop = Number((entry * 0.985).toFixed(2));
        const target = Number((entry * 1.03).toFixed(2));
        newDrawing = { ...newDrawing, entry, stop, target };
      } else if (activeTool === "short_pos") {
        const entry = pt.price;
        const stop = Number((entry * 1.015).toFixed(2));
        const target = Number((entry * 0.97).toFixed(2));
        newDrawing = { ...newDrawing, entry, stop, target };
      }
      setDrawings((prev) => [...prev, newDrawing]);
      setDrawingsVisible(true);
      return;
    }

    if (!pendingPoint) {
      setPendingPoint(pt);
    } else {
      const newDrawing = {
        id: `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        type: activeTool,
        p1: pendingPoint,
        p2: pt,
      };
      setDrawings((prev) => [...prev, newDrawing]);
      setPendingPoint(null);
      setHoverPoint(null);
      setDrawingsVisible(true);
    }
  };

  const handleCanvasMouseMove = (e) => {
    if (!enableDrawingTools || activeTool === "cursor" || !pendingPoint) return;
    const pt = clientPointToAnchor(e.clientX, e.clientY);
    if (pt) setHoverPoint(pt);
  };

  const confirmTextNote = (e) => {
    e.preventDefault();
    if (!textDraft || !textDraft.text.trim()) {
      setTextDraft(null);
      return;
    }
    setDrawings((prev) => [
      ...prev,
      {
        id: `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        type: "text",
        p1: textDraft.point,
        text: textDraft.text.trim(),
      },
    ]);
    setTextDraft(null);
    setDrawingsVisible(true);
  };

  const deleteDrawing = (id) => {
    setDrawings((prev) => prev.filter((d) => d.id !== id));
  };

  const latestBar = preparedCandles.length > 0 ? preparedCandles[preparedCandles.length - 1] : null;
  const latestTech = latestBar ? techByTime.get(latestBar.time) : null;
  const activeHud = hudData || (latestBar ? { ...latestBar, ...latestTech } : null);
  const hudUp = activeHud ? activeHud.close >= activeHud.open : true;

  const activeToolMeta = DRAWING_TOOLS.find((t) => t.id === activeTool);

  const renderDrawingSvg = (d, isPreview = false) => {
    const p1 = anchorToPixel(d.p1);
    const p2 = d.p2 ? anchorToPixel(d.p2) : null;
    if (!p1) return null;

    const plotW = Math.max(0, canvasSize.width - 68);
    const plotH = height;

    if (d.type === "hline") {
      return (
        <g key={d.id} className={isPreview ? "opacity-75" : ""}>
          <line
            x1={0}
            y1={p1.y}
            x2={plotW}
            y2={p1.y}
            stroke="#3F5BD9"
            strokeWidth={1.6}
            strokeDasharray="5 4"
          />
          <rect x={plotW - 96} y={p1.y - 10} width={92} height={18} rx={4} fill="#3F5BD9" />
          <text
            x={plotW - 50}
            y={p1.y + 3}
            textAnchor="middle"
            fill="#FFFFFF"
            fontSize="10"
            fontWeight="700"
            fontFamily="monospace"
          >
            S/R {formatNum(d.p1.price, 2)}
          </text>
          {!isPreview && (
            <circle
              cx={p1.x}
              cy={p1.y}
              r={6}
              fill="#3F5BD9"
              stroke="#FFFFFF"
              strokeWidth={1.5}
              className="pointer-events-auto cursor-pointer"
              onClick={() => deleteDrawing(d.id)}
            >
              <title>Click to delete horizontal line ({formatNum(d.p1.price, 2)})</title>
            </circle>
          )}
        </g>
      );
    }

    if (d.type === "vline") {
      return (
        <g key={d.id}>
          <line
            x1={p1.x}
            y1={0}
            x2={p1.x}
            y2={plotH - 26}
            stroke="#8B5CF6"
            strokeWidth={1.5}
            strokeDasharray="4 4"
          />
          <circle
            cx={p1.x}
            cy={24}
            r={6}
            fill="#8B5CF6"
            stroke="#FFFFFF"
            strokeWidth={1.5}
            className="pointer-events-auto cursor-pointer"
            onClick={() => deleteDrawing(d.id)}
          >
            <title>Click to remove vertical line</title>
          </circle>
        </g>
      );
    }

    if (d.type === "long_pos" || d.type === "short_pos") {
      const targetY = mainSeriesRef.current?.priceToCoordinate(d.target);
      const stopY = mainSeriesRef.current?.priceToCoordinate(d.stop);
      if (targetY === null || stopY === null || targetY === undefined || stopY === undefined) {
        return null;
      }
      const leftX = p1.x;
      const boxW = Math.min(180, Math.max(95, plotW - leftX - 8));
      const winTop = Math.min(p1.y, targetY);
      const winH = Math.max(6, Math.abs(targetY - p1.y));
      const lossTop = Math.min(p1.y, stopY);
      const lossH = Math.max(6, Math.abs(stopY - p1.y));
      return (
        <g key={d.id}>
          <rect
            x={leftX}
            y={winTop}
            width={boxW}
            height={winH}
            fill="rgba(16, 185, 129, 0.20)"
            stroke="#10B981"
            strokeWidth={1}
          />
          <rect
            x={leftX}
            y={lossTop}
            width={boxW}
            height={lossH}
            fill="rgba(244, 63, 94, 0.20)"
            stroke="#F43F5E"
            strokeWidth={1}
          />
          <line x1={leftX} y1={p1.y} x2={leftX + boxW} y2={p1.y} stroke="#3F5BD9" strokeWidth={1.5} />
          <text
            x={leftX + 6}
            y={winTop + 12}
            fill={isLight ? "#065F46" : "#6EE7B7"}
            fontSize="10"
            fontWeight="700"
            fontFamily="monospace"
          >
            {d.type === "long_pos" ? "LONG" : "SHORT"} 2:1 · TP {formatNum(d.target, 1)}
          </text>
          <text
            x={leftX + 6}
            y={lossTop + lossH - 4}
            fill={isLight ? "#9F1239" : "#FDA4AF"}
            fontSize="10"
            fontWeight="700"
            fontFamily="monospace"
          >
            SL {formatNum(d.stop, 1)}
          </text>
          <circle
            cx={leftX}
            cy={p1.y}
            r={6}
            fill="#3F5BD9"
            stroke="#FFFFFF"
            strokeWidth={1.5}
            className="pointer-events-auto cursor-pointer"
            onClick={() => deleteDrawing(d.id)}
          >
            <title>Click to remove Position Box</title>
          </circle>
        </g>
      );
    }

    if (d.type === "text") {
      return (
        <g key={d.id}>
          <rect
            x={p1.x}
            y={p1.y - 16}
            width={Math.max(70, (d.text?.length || 4) * 7 + 18)}
            height={22}
            rx={6}
            fill="#3F5BD9"
            className="pointer-events-auto cursor-pointer"
            onClick={() => deleteDrawing(d.id)}
          />
          <text
            x={p1.x + 8}
            y={p1.y - 1}
            fill="#FFFFFF"
            fontSize="11"
            fontWeight="700"
            className="pointer-events-none"
          >
            {d.text}
          </text>
        </g>
      );
    }

    if (!p2) return null;

    if (d.type === "trendline" || d.type === "ray") {
      let x2 = p2.x;
      let y2 = p2.y;
      if (d.type === "ray") {
        const dx = p2.x - p1.x;
        const dy = p2.y - p1.y;
        const len = Math.hypot(dx, dy);
        if (len > 2) {
          const factor = 1800 / len;
          x2 = p1.x + dx * factor;
          y2 = p1.y + dy * factor;
        }
      }
      const pct = d.p1.price > 0 ? ((d.p2.price - d.p1.price) / d.p1.price) * 100 : 0;
      const midX = (p1.x + p2.x) / 2;
      const midY = (p1.y + p2.y) / 2;
      return (
        <g key={d.id} className={isPreview ? "opacity-75" : ""}>
          <line
            x1={p1.x}
            y1={p1.y}
            x2={x2}
            y2={y2}
            stroke="#3F5BD9"
            strokeWidth={2}
            strokeDasharray={isPreview ? "5 4" : undefined}
          />
          <rect x={midX - 28} y={midY - 19} width={56} height={16} rx={4} fill="#1E2232" opacity={0.88} />
          <text
            x={midX}
            y={midY - 8}
            textAnchor="middle"
            fill="#FFFFFF"
            fontSize="10"
            fontWeight="700"
            fontFamily="monospace"
          >
            {pct >= 0 ? "+" : ""}
            {pct.toFixed(1)}%
          </text>
          {!isPreview && (
            <>
              <circle
                cx={p1.x}
                cy={p1.y}
                r={5}
                fill="#FFFFFF"
                stroke="#3F5BD9"
                strokeWidth={2}
                className="pointer-events-auto cursor-pointer"
                onClick={() => deleteDrawing(d.id)}
              >
                <title>Click anchor to delete drawing</title>
              </circle>
              <circle
                cx={p2.x}
                cy={p2.y}
                r={5}
                fill="#FFFFFF"
                stroke="#3F5BD9"
                strokeWidth={2}
                className="pointer-events-auto cursor-pointer"
                onClick={() => deleteDrawing(d.id)}
              >
                <title>Click anchor to delete drawing</title>
              </circle>
            </>
          )}
        </g>
      );
    }

    if (d.type === "rect") {
      const rx = Math.min(p1.x, p2.x);
      const ry = Math.min(p1.y, p2.y);
      const rw = Math.max(4, Math.abs(p2.x - p1.x));
      const rh = Math.max(4, Math.abs(p2.y - p1.y));
      return (
        <g key={d.id} className={isPreview ? "opacity-75" : ""}>
          <rect
            x={rx}
            y={ry}
            width={rw}
            height={rh}
            fill="rgba(13, 148, 136, 0.16)"
            stroke="#0D9488"
            strokeWidth={1.6}
          />
          {!isPreview && (
            <circle
              cx={rx + rw}
              cy={ry}
              r={6}
              fill="#0D9488"
              stroke="#FFFFFF"
              strokeWidth={1.5}
              className="pointer-events-auto cursor-pointer"
              onClick={() => deleteDrawing(d.id)}
            >
              <title>Click corner to delete zone</title>
            </circle>
          )}
        </g>
      );
    }

    if (d.type === "measure") {
      const rx = Math.min(p1.x, p2.x);
      const ry = Math.min(p1.y, p2.y);
      const rw = Math.max(4, Math.abs(p2.x - p1.x));
      const rh = Math.max(4, Math.abs(p2.y - p1.y));
      const diff = d.p2.price - d.p1.price;
      const pct = d.p1.price > 0 ? (diff / d.p1.price) * 100 : 0;
      const bars = Math.max(
        1,
        Math.round(
          Math.abs(
            logicalFromTime(d.p2.time, sortedCandlesRef.current, barStepRef.current) -
              logicalFromTime(d.p1.time, sortedCandlesRef.current, barStepRef.current)
          )
        )
      );
      const positive = diff >= 0;
      return (
        <g key={d.id}>
          <rect
            x={rx}
            y={ry}
            width={rw}
            height={rh}
            fill={positive ? "rgba(16, 185, 129, 0.18)" : "rgba(244, 63, 94, 0.18)"}
            stroke={positive ? "#10B981" : "#F43F5E"}
            strokeWidth={1.5}
            strokeDasharray="4 3"
          />
          <rect
            x={rx + rw / 2 - 74}
            y={Math.max(4, ry - 26)}
            width={148}
            height={22}
            rx={5}
            fill={positive ? "#059669" : "#E11D48"}
          />
          <text
            x={rx + rw / 2}
            y={Math.max(19, ry - 11)}
            textAnchor="middle"
            fill="#FFFFFF"
            fontSize="10"
            fontWeight="700"
            fontFamily="monospace"
          >
            {positive ? "+" : ""}
            {formatNum(diff, 2)} ({pct >= 0 ? "+" : ""}
            {pct.toFixed(2)}%) · {bars}b
          </text>
          {!isPreview && (
            <circle
              cx={p1.x}
              cy={p1.y}
              r={6}
              fill={positive ? "#059669" : "#E11D48"}
              stroke="#FFFFFF"
              strokeWidth={1.5}
              className="pointer-events-auto cursor-pointer"
              onClick={() => deleteDrawing(d.id)}
            >
              <title>Click to remove ruler</title>
            </circle>
          )}
        </g>
      );
    }

    if (d.type === "fib") {
      const startX = Math.min(p1.x, p2.x);
      const endX = Math.max(p2.x, startX + 180);
      const highP = d.p1.price;
      const lowP = d.p2.price;
      return (
        <g key={d.id} className={isPreview ? "opacity-80" : ""}>
          <line
            x1={p1.x}
            y1={p1.y}
            x2={p2.x}
            y2={p2.y}
            stroke="#94A3B8"
            strokeWidth={1.2}
            strokeDasharray="3 3"
          />
          {FIB_LEVELS.map((lvl) => {
            const levelPrice = highP - (highP - lowP) * lvl.ratio;
            const ly = mainSeriesRef.current?.priceToCoordinate(levelPrice);
            if (ly === null || ly === undefined) return null;
            return (
              <g key={lvl.label}>
                <line
                  x1={startX}
                  y1={ly}
                  x2={Math.min(plotW - 2, endX)}
                  y2={ly}
                  stroke={lvl.color}
                  strokeWidth={lvl.ratio === 0.618 || lvl.ratio === 0.5 ? 1.8 : 1.1}
                />
                <text
                  x={startX + 4}
                  y={ly - 3}
                  fill={lvl.color}
                  fontSize="10"
                  fontWeight="700"
                  fontFamily="monospace"
                >
                  {lvl.label} ({formatNum(levelPrice, 2)})
                </text>
              </g>
            );
          })}
          {!isPreview && (
            <circle
              cx={p1.x}
              cy={p1.y}
              r={6}
              fill="#3F5BD9"
              stroke="#FFFFFF"
              strokeWidth={1.5}
              className="pointer-events-auto cursor-pointer"
              onClick={() => deleteDrawing(d.id)}
            >
              <title>Click anchor to delete Fibonacci Retracement</title>
            </circle>
          )}
        </g>
      );
    }

    return null;
  };

  return (
    <div
      className={`${
        isFullscreen
          ? "fixed inset-4 z-50 flex flex-col justify-between overflow-auto rounded-2xl border-2 border-[#3F5BD9] p-3 shadow-2xl"
          : "relative rounded-2xl border shadow-sm"
      } ${
        isLight
          ? "border-[#E4E6F1] bg-white"
          : "border-[#231F3D] bg-[#100E20]"
      }`}
    >
      <div className="flex items-stretch">
        {/* TradingView Left Analysis Drawing Toolbar */}
        {enableDrawingTools && (
          <aside
            aria-label="TradingView Analysis Drawing Tools"
            style={{
              maxHeight: `${
                height + (showRsiPane ? 112 : 0) + (showMacdPane ? 120 : 0)
              }px`,
            }}
            className={`flex w-10 flex-shrink-0 flex-col items-center gap-0.5 overflow-y-auto border-r py-1.5 ${
              isLight
                ? "border-[#E4E6F1] bg-[#F8F9FD]"
                : "border-[#231F3D] bg-[#0B0A18]"
            }`}
          >
            {DRAWING_TOOLS.map((tool) => {
              const Icon = tool.icon;
              const isSelected = activeTool === tool.id;
              return (
                <button
                  key={tool.id}
                  type="button"
                  title={tool.label}
                  aria-label={tool.label}
                  onClick={() => {
                    setPendingPoint(null);
                    setTextDraft(null);
                    setActiveTool(tool.id);
                  }}
                  className={`flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-md transition ${
                    isSelected
                      ? "bg-[#3F5BD9] text-white shadow-sm"
                      : isLight
                      ? "text-[#52506B] hover:bg-[#E4E6F1] hover:text-[#141126]"
                      : "text-[#A5A1C2] hover:bg-[#1E1A36] hover:text-white"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                </button>
              );
            })}

            <div className={`my-1 h-px w-6 flex-shrink-0 ${isLight ? "bg-[#E4E6F1]" : "bg-[#231F3D]"}`} />

            <button
              type="button"
              title={`Magnet Snap OHLC (${magnetEnabled ? "ON" : "OFF"})`}
              aria-label="Toggle Magnet Snap"
              onClick={() => setMagnetEnabled((m) => !m)}
              className={`flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-md transition ${
                magnetEnabled
                  ? "bg-[#F0F4FF] text-[#3F5BD9] dark:bg-[#3F5BD9]/25 dark:text-[#9CB0FF]"
                  : "text-[#6E6B89] hover:text-[#141126] dark:hover:text-white"
              }`}
            >
              <Magnet className="h-3.5 w-3.5" />
            </button>

            <button
              type="button"
              title={drawingsVisible ? "Hide Drawings" : "Show Drawings"}
              aria-label="Toggle Drawings Visibility"
              onClick={() => setDrawingsVisible((v) => !v)}
              className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-md text-[#52506B] hover:bg-[#E4E6F1] dark:text-[#A5A1C2] dark:hover:bg-[#1E1A36]"
            >
              {drawingsVisible ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
            </button>

            <button
              type="button"
              title="Undo Last Drawing"
              aria-label="Undo Last Drawing"
              disabled={drawings.length === 0}
              onClick={() => setDrawings((prev) => prev.slice(0, -1))}
              className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-md text-[#52506B] hover:bg-[#E4E6F1] disabled:opacity-35 dark:text-[#A5A1C2] dark:hover:bg-[#1E1A36]"
            >
              <Undo2 className="h-3.5 w-3.5" />
            </button>

            <button
              type="button"
              title="Clear All Drawings"
              aria-label="Clear All Drawings"
              disabled={drawings.length === 0}
              onClick={() => {
                setDrawings([]);
                setPendingPoint(null);
              }}
              className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-md text-rose-500 hover:bg-rose-50 disabled:opacity-35 dark:hover:bg-rose-500/15"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>

            {onToggleFullscreen && (
              <button
                type="button"
                title={isFullscreen ? "Exit Fullscreen" : "Fullscreen Chart"}
                aria-label="Toggle Fullscreen Chart"
                onClick={onToggleFullscreen}
                className="mt-auto flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-md text-[#52506B] hover:bg-[#E4E6F1] dark:text-[#A5A1C2] dark:hover:bg-[#1E1A36]"
              >
                {isFullscreen ? (
                  <Minimize2 className="h-3.5 w-3.5" />
                ) : (
                  <Maximize2 className="h-3.5 w-3.5" />
                )}
              </button>
            )}
          </aside>
        )}

        {/* Stacked Multi-Pane TradingView Charts Area */}
        <div className="min-w-0 flex-1 overflow-hidden">
          <div className="relative w-full" style={{ minHeight: `${height}px` }}>
            {/* Main Price + Volume Canvas */}
            <div ref={mainContainerRef} className="w-full" style={{ minHeight: `${height}px` }} />

            {/* Top-Left TradingView OHLCV + Indicator Live HUD */}
            {showHud && activeHud && (
              <div
                className={`pointer-events-none absolute left-3 top-2 z-20 flex max-w-[calc(100%-86px)] flex-wrap items-center gap-x-3 gap-y-1 rounded-lg px-2.5 py-1 font-mono text-[11px] backdrop-blur-sm ${
                  isLight
                    ? "bg-white/85 text-[#141126] shadow-sm"
                    : "bg-[#0B0A18]/80 text-[#E2DFF2]"
                }`}
              >
                {symbol && (
                  <span className="font-extrabold text-[#3F5BD9] dark:text-[#9CB0FF]">
                    {symbol} · {interval.toUpperCase()}
                    {chartMode === "heikin_ashi" ? " (HA)" : ""}
                  </span>
                )}
                <span className="text-[#6E6B89]">
                  O <strong className={hudUp ? "text-emerald-600" : "text-rose-500"}>{formatNum(activeHud.open, 2)}</strong>
                </span>
                <span className="text-[#6E6B89]">
                  H <strong className={hudUp ? "text-emerald-600" : "text-rose-500"}>{formatNum(activeHud.high, 2)}</strong>
                </span>
                <span className="text-[#6E6B89]">
                  L <strong className={hudUp ? "text-emerald-600" : "text-rose-500"}>{formatNum(activeHud.low, 2)}</strong>
                </span>
                <span className="text-[#6E6B89]">
                  C <strong className={hudUp ? "text-emerald-600" : "text-rose-500"}>{formatNum(activeHud.close, 2)}</strong>
                </span>
                {activeHud.volume > 0 && (
                  <span className="text-[#6E6B89]">
                    Vol <strong className="text-[#141126] dark:text-white">{Number(activeHud.volume).toLocaleString("en-IN")}</strong>
                  </span>
                )}
                {overlays.sma_20 && activeHud.sma_20 != null && (
                  <span className="text-[#0D9488] dark:text-[#2DD4BF]">
                    SMA20 {formatNum(activeHud.sma_20, 2)}
                  </span>
                )}
                {overlays.sma_50 && activeHud.sma_50 != null && (
                  <span className="text-amber-500">SMA50 {formatNum(activeHud.sma_50, 2)}</span>
                )}
                {showRsiPane && activeHud.rsi_14 != null && (
                  <span className="text-violet-500">RSI {formatNum(activeHud.rsi_14, 1)}</span>
                )}
                {activeHud.timestamp && (
                  <span className="hidden text-[#8E8AB0] sm:inline">
                    {formatISTTime(activeHud.timestamp)} IST
                  </span>
                )}
              </div>
            )}

            {/* Armed Drawing Tool Status Prompt */}
            {enableDrawingTools && activeTool !== "cursor" && (
              <div className="pointer-events-none absolute bottom-8 left-3 z-20 rounded-lg bg-[#3F5BD9]/95 px-2.5 py-1 text-[11px] font-bold text-white shadow-md">
                {pendingPoint
                  ? `${activeToolMeta?.label}: click second anchor point · Esc to cancel`
                  : `${activeToolMeta?.label} armed (${
                      activeToolMeta?.clicks === 1 ? "single click on chart" : "click 2 points on chart"
                    })${magnetEnabled ? " · Magnet OHLC Snap ON" : ""} · Esc for Cursor`}
              </div>
            )}

            {/* Interactive SVG Vector Drawing Layer */}
            {enableDrawingTools && (
              <svg
                width={canvasSize.width}
                height={height}
                onClick={handleCanvasClick}
                onMouseMove={handleCanvasMouseMove}
                className={`absolute inset-0 z-10 overflow-visible ${
                  activeTool !== "cursor"
                    ? "pointer-events-auto cursor-crosshair"
                    : "pointer-events-none"
                }`}
              >
                {drawingsVisible && drawings.map((d) => renderDrawingSvg(d, false))}
                {pendingPoint &&
                  hoverPoint &&
                  renderDrawingSvg(
                    {
                      id: "preview",
                      type: activeTool,
                      p1: pendingPoint,
                      p2: hoverPoint,
                    },
                    true
                  )}
              </svg>
            )}

            {/* Inline Text Note Input Popover (Replaces browser prompt) */}
            {textDraft && (
              <form
                onSubmit={confirmTextNote}
                style={{
                  left: Math.min(Math.max(8, textDraft.x), Math.max(8, canvasSize.width - 240)),
                  top: Math.max(8, textDraft.y - 16),
                }}
                className="absolute z-30 flex items-center gap-1.5 rounded-xl border border-[#3F5BD9] bg-white p-1.5 shadow-xl dark:bg-[#141226]"
              >
                <input
                  type="text"
                  autoFocus
                  value={textDraft.text}
                  onChange={(e) => setTextDraft((prev) => ({ ...prev, text: e.target.value }))}
                  placeholder="Chart note (e.g. Breakout)"
                  className="w-40 rounded-lg border border-[#D8DAE8] bg-[#F6F7FB] px-2 py-1 text-xs text-[#141126] focus:outline-none dark:border-[#2A2548] dark:bg-[#080712] dark:text-white"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-[#3F5BD9] px-2.5 py-1 text-[11px] font-bold text-white"
                >
                  Pin
                </button>
              </form>
            )}
          </div>

          {/* Synchronized RSI (14) Lower Sub-Pane */}
          {showRsiPane && (
            <div
              className={`relative border-t ${
                isLight ? "border-[#E4E6F1]" : "border-[#231F3D]"
              }`}
            >
              <span className="pointer-events-none absolute left-3 top-1.5 z-10 font-mono text-[10px] font-bold text-violet-600 dark:text-violet-400">
                RSI (14) · Wilders · OB 70 / OS 30
              </span>
              <div ref={rsiContainerRef} className="w-full" style={{ minHeight: "112px" }} />
            </div>
          )}

          {/* Synchronized MACD (12, 26, 9) Lower Sub-Pane */}
          {showMacdPane && (
            <div
              className={`relative border-t ${
                isLight ? "border-[#E4E6F1]" : "border-[#231F3D]"
              }`}
            >
              <span className="pointer-events-none absolute left-3 top-1.5 z-10 font-mono text-[10px] font-bold text-[#3F5BD9] dark:text-[#9CB0FF]">
                MACD (12, 26, 9) · Signal · Histogram
              </span>
              <div ref={macdContainerRef} className="w-full" style={{ minHeight: "120px" }} />
            </div>
          )}

          {/* Active Drawings Chip Strip */}
          {enableDrawingTools && drawings.length > 0 && (
            <div
              className={`flex flex-wrap items-center gap-1.5 border-t px-3 py-1.5 text-[11px] ${
                isLight
                  ? "border-[#E4E6F1] bg-[#F8F9FD] text-[#52506B]"
                  : "border-[#231F3D] bg-[#0B0A18] text-[#A5A1C2]"
              }`}
            >
              <span className="font-bold">Analysis Objects ({drawings.length}):</span>
              {drawings.map((d) => (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => deleteDrawing(d.id)}
                  title="Click to remove drawing"
                  className="inline-flex items-center gap-1 rounded-md border border-[#D8DAE8] bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-[#141126] transition hover:border-rose-400 hover:text-rose-600 dark:border-[#2A2548] dark:bg-[#17142C] dark:text-[#E2DFF2] dark:hover:text-rose-400"
                >
                  <span>
                    {d.type.toUpperCase()}
                    {d.text ? ` "${d.text}"` : ` @ ${formatNum(d.p1?.price, 1)}`}
                  </span>
                  <span className="text-rose-500">×</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
