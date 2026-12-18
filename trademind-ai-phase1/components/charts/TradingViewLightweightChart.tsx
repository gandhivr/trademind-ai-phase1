'use client';

import React, { useEffect, useRef, useState } from "react";
import {
  createChart,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  IChartApi,
  ISeriesApi,
  ColorType,
  LineStyle,
} from "lightweight-charts";
import { CandleData } from "@/types/stock";
import { cn } from "@/lib/utils";
import { Maximize2, RefreshCw, Eye, EyeOff } from "lucide-react";

/** Daily bars use "YYYY-MM-DD"; intraday bars are epoch seconds already shifted to IST. */
function formatChartTime(t: string | number | object | undefined): string {
  if (typeof t === "number") {
    return new Date(t * 1000).toISOString().slice(0, 16).replace("T", " ") + " IST";
  }
  if (typeof t === "string") return t;
  if (t && typeof t === "object" && "year" in t) {
    const b = t as { year: number; month: number; day: number };
    return `${b.year}-${String(b.month).padStart(2, "0")}-${String(b.day).padStart(2, "0")}`;
  }
  return "";
}

interface TargetLevels {
  entryZone?: [number, number];
  stopLoss?: number;
  target1?: number;
  target2?: number;
  target3?: number;
}

interface TradingViewChartProps {
  candles: CandleData[];
  levels?: TargetLevels;
  height?: number;
  showVolume?: boolean;
  showLevels?: boolean;
  onTimeframeChange?: (tf: string) => void;
  selectedTimeframe?: string;
  className?: string;
}

export function TradingViewLightweightChart({
  candles,
  levels,
  height = 420,
  showVolume = true,
  showLevels = true,
  onTimeframeChange,
  selectedTimeframe = "1D",
  className,
}: TradingViewChartProps) {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const [showOverlays, setShowOverlays] = useState(showLevels);
  // Shorter chart on phones so it fits the screen and the page can still scroll.
  const [chartHeight, setChartHeight] = useState(height);
  useEffect(() => {
    const apply = () => setChartHeight(window.innerWidth < 640 ? Math.min(height, 320) : height);
    apply();
    window.addEventListener("resize", apply);
    return () => window.removeEventListener("resize", apply);
  }, [height]);
  const [legendData, setLegendData] = useState<{
    time?: string;
    open?: number;
    high?: number;
    low?: number;
    close?: number;
    volume?: number;
  } | null>(null);

  useEffect(() => {
    if (!chartContainerRef.current || candles.length === 0) return;

    // Clear previous chart instance
    if (chartRef.current) {
      chartRef.current.remove();
      chartRef.current = null;
    }

    const container = chartContainerRef.current;

    // Create Chart
    const chart = createChart(container, {
      width: container.clientWidth || 600,
      height: chartHeight,
      handleScroll: { vertTouchDrag: false },
      layout: {
        background: { type: ColorType.Solid, color: "#080E1B" },
        textColor: "#7E8FA6",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: "#162033" },
        horzLines: { color: "#162033" },
      },
      crosshair: {
        vertLine: {
          color: "#3B82F6",
          width: 1,
          style: LineStyle.Dashed,
          labelBackgroundColor: "#1E293B",
        },
        horzLine: {
          color: "#3B82F6",
          width: 1,
          style: LineStyle.Dashed,
          labelBackgroundColor: "#1E293B",
        },
      },
      rightPriceScale: {
        borderColor: "#1E293B",
        scaleMargins: {
          top: 0.1,
          bottom: showVolume ? 0.25 : 0.1,
        },
      },
      timeScale: {
        borderColor: "#1E293B",
        timeVisible: true,
        secondsVisible: false,
      },
    });

    chartRef.current = chart;

    // Add Candlestick Series
    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: "#10B981",
      downColor: "#EF4444",
      borderVisible: false,
      wickUpColor: "#10B981",
      wickDownColor: "#EF4444",
    });
    candleSeriesRef.current = candleSeries;

    // Format candle data for lightweight-charts
    // time can be "YYYY-MM-DD" or timestamp
    const formattedCandles = candles.map((c) => ({
      time: c.time,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }));

    try {
      candleSeries.setData(formattedCandles as any);
    } catch (err) {
      console.warn("Lightweight-charts data format fallback:", err);
    }

    // Add Volume Series if enabled
    if (showVolume) {
      const volumeSeries = chart.addSeries(HistogramSeries, {
        color: "#2563EB",
        priceFormat: {
          type: "volume",
        },
        priceScaleId: "", // overlay
      });

      volumeSeries.priceScale().applyOptions({
        scaleMargins: {
          top: 0.78,
          bottom: 0,
        },
      });

      const volumeData = candles.map((c) => ({
        time: c.time,
        value: c.volume,
        color: c.close >= c.open ? "rgba(16, 185, 129, 0.35)" : "rgba(239, 68, 68, 0.35)",
      }));

      try {
        volumeSeries.setData(volumeData as any);
      } catch (err) {
        console.warn("Volume series data fallback:", err);
      }
    }

    // Add Target and Stop-Loss price lines if provided
    if (levels && showOverlays) {
      if (levels.stopLoss) {
        candleSeries.createPriceLine({
          price: levels.stopLoss,
          color: "#EF4444",
          lineWidth: 2,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: "STOP LOSS",
        });
      }

      if (levels.entryZone) {
        candleSeries.createPriceLine({
          price: levels.entryZone[0],
          color: "#3B82F6",
          lineWidth: 1,
          lineStyle: LineStyle.Dotted,
          axisLabelVisible: true,
          title: "ENTRY ZONE",
        });
      }

      if (levels.target1) {
        candleSeries.createPriceLine({
          price: levels.target1,
          color: "#10B981",
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: "TARGET 1",
        });
      }

      if (levels.target2) {
        candleSeries.createPriceLine({
          price: levels.target2,
          color: "#10B981",
          lineWidth: 2,
          lineStyle: LineStyle.Solid,
          axisLabelVisible: true,
          title: "TARGET 2",
        });
      }

      if (levels.target3) {
        candleSeries.createPriceLine({
          price: levels.target3,
          color: "#34D399",
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: "TARGET 3",
        });
      }
    }

    // Crosshair move listener for interactive legend
    chart.subscribeCrosshairMove((param) => {
      if (!param.time || !param.seriesData) {
        const last = candles[candles.length - 1];
        if (last) {
          setLegendData({
            time: formatChartTime(last.time),
            open: last.open,
            high: last.high,
            low: last.low,
            close: last.close,
            volume: last.volume,
          });
        }
        return;
      }

      const candlePoint = param.seriesData.get(candleSeries) as any;
      if (candlePoint) {
        setLegendData({
          time: formatChartTime(param.time),
          open: candlePoint.open,
          high: candlePoint.high,
          low: candlePoint.low,
          close: candlePoint.close,
        });
      }
    });

    // Default legend to latest candle
    if (candles.length > 0) {
      const last = candles[candles.length - 1];
      setLegendData({
        time: formatChartTime(last.time),
        open: last.open,
        high: last.high,
        low: last.low,
        close: last.close,
        volume: last.volume,
      });
    }

    chart.timeScale().fitContent();

    // Resize observer
    const handleResize = () => {
      if (chartRef.current && container) {
        chartRef.current.applyOptions({ width: container.clientWidth });
      }
    };

    const resizeObserver = new ResizeObserver(handleResize);
    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
      if (chartRef.current) {
        chartRef.current.remove();
        chartRef.current = null;
      }
    };
  }, [candles, levels, chartHeight, showVolume, showOverlays]);

  const timeframes = ["5m", "15m", "1h", "1D", "1W", "1M"];

  const lastCandle = candles[candles.length - 1];
  const isUp = legendData ? (legendData.close ?? 0) >= (legendData.open ?? 0) : true;

  return (
    <div className={cn("relative w-full rounded-xl bg-[#080E1B] border border-slate-800/80 overflow-hidden", className)}>
      {/* Chart Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-3 sm:px-3.5 py-2.5 border-b border-slate-800/70 bg-[#0A101E]/60 text-xs">
        <div className="flex items-center gap-1 overflow-x-auto max-w-full">
          <span className="hidden sm:inline text-[11px] font-mono text-slate-400 mr-2 uppercase tracking-wider">
            Timeframe:
          </span>
          {timeframes.map((tf) => (
            <button
              key={tf}
              onClick={() => onTimeframeChange && onTimeframeChange(tf)}
              className={cn(
                "px-2.5 py-1 sm:px-2 sm:py-0.5 rounded font-mono text-xs transition-colors shrink-0",
                selectedTimeframe === tf
                  ? "bg-blue-600/30 text-blue-300 font-bold border border-blue-500/40"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
              )}
            >
              {tf}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          {levels && (
            <button
              onClick={() => setShowOverlays(!showOverlays)}
              className={cn(
                "flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium border transition-colors",
                showOverlays
                  ? "bg-blue-500/10 text-blue-400 border-blue-500/30"
                  : "text-slate-400 border-slate-800 hover:bg-slate-800"
              )}
            >
              {showOverlays ? <Eye size={12} /> : <EyeOff size={12} />}
              <span>AI Levels</span>
            </button>
          )}

          <button
            onClick={() => chartRef.current?.timeScale().fitContent()}
            className="p-1 text-slate-400 hover:text-slate-200 hover:bg-slate-800 rounded transition-colors"
            title="Reset Chart View"
          >
            <RefreshCw size={13} />
          </button>
        </div>
      </div>

      {/* Floating Institutional OHLCV Bar */}
      {legendData && (
        <div className="px-3.5 py-1.5 bg-[#090F1D]/80 border-b border-slate-800/40 flex items-center gap-4 text-[11px] font-mono flex-wrap">
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">T:</span>
            <span className="text-slate-200 font-semibold">{legendData.time}</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">O:</span>
            <span className="text-slate-200">₹{legendData.open?.toFixed(2)}</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">H:</span>
            <span className="text-emerald-400">₹{legendData.high?.toFixed(2)}</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">L:</span>
            <span className="text-rose-400">₹{legendData.low?.toFixed(2)}</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">C:</span>
            <span className={cn("font-bold", isUp ? "text-emerald-400" : "text-rose-400")}>
              ₹{legendData.close?.toFixed(2)}
            </span>
          </div>
          {levels && showOverlays && (
            <div className="hidden sm:flex items-center gap-3 ml-auto text-[10px]">
              <span className="text-blue-400">Entry: ₹{levels.entryZone?.[0]}</span>
              <span className="text-rose-400 font-bold">SL: ₹{levels.stopLoss}</span>
              <span className="text-emerald-400 font-bold">T1: ₹{levels.target1}</span>
              <span className="text-emerald-300 font-bold">T2: ₹{levels.target2}</span>
            </div>
          )}
        </div>
      )}

      {/* Canvas container */}
      <div className="relative w-full" style={{ height: chartHeight }}>
        <div ref={chartContainerRef} style={{ height: chartHeight }} className="w-full" />
        {candles.length === 0 && (
          <div className="absolute inset-0 flex items-center justify-center px-6 text-center text-xs text-slate-400 font-mono">
            No price history available for this timeframe yet. If the server was asleep, wait a few seconds and try again.
          </div>
        )}
      </div>
    </div>
  );
}
