import { BarChart, LineChart } from "echarts/charts";
import { GridComponent, LegendComponent, TooltipComponent } from "echarts/components";
import { init, use } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import { useStore } from "../lib/store";

use([BarChart, LineChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer]);
export type Series = { name: string; color: string; points: [number, number][]; step?: boolean };

/** Série temporal na mesma escala; com `days`, barras por dia. */
export default function Line({ series, height = 260, max, days }: { series: Series[]; height?: number; max?: number; days?: string[] }) {
  const el = useRef<HTMLDivElement>(null);
  const calm = useStore((s) => s.settings?.ui.reduced_motion);
  useEffect(() => {
    const chart = init(el.current!);
    const ro = new ResizeObserver(() => chart.resize());
    ro.observe(el.current!);
    const label = { color: "#93a1b5", fontFamily: "Inter" };
    chart.setOption({
      animation: !calm, animationDuration: 1100, animationEasing: "cubicOut", animationDelay: days ? (i: number) => i * 25 : 0, grid: { left: 36, right: 16, top: series.length > 1 ? 36 : 12, bottom: 28 }, legend: series.length > 1 ? { top: 0, left: 0, textStyle: label, icon: "roundRect", itemHeight: days ? 10 : 3, itemWidth: days ? 10 : 24 } : undefined,
      tooltip: { trigger: "axis", axisPointer: { type: days ? "shadow" : "line", lineStyle: { color: "#34465f" } }, backgroundColor: "#111927", borderColor: "#1c2738", textStyle: { color: "#F1F5F9", fontFamily: "Inter" }, valueFormatter: (v: any) => Number(v).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) },
      xAxis: { type: days ? "category" : "time", data: days, axisTick: { show: false }, axisLabel: { ...label, hideOverlap: true }, axisLine: { lineStyle: { color: "#1c2738" } }, splitLine: { show: false } }, yAxis: { type: "value", min: 0, max, minInterval: 1, axisLabel: label, splitLine: { lineStyle: { color: "#141d2b" } } },
      series: days ? series.map((s) => ({ name: s.name, type: "bar", barMaxWidth: 18, barGap: "15%", data: s.points.map(([, v]) => v), itemStyle: { color: s.color, borderRadius: [4, 4, 0, 0] }, emphasis: { itemStyle: { shadowBlur: 14, shadowColor: s.color } } })) : series.map((s) => ({ name: s.name, type: "line", step: s.step ? "end" : false, data: s.points.map(([t, v]) => [t * 1000, v]), lineStyle: { width: 2, color: s.color }, itemStyle: { color: s.color }, symbolSize: 8, emphasis: { scale: 1.8, lineStyle: { width: 3 } }, showSymbol: s.points.length < 30 })),
    });
    return () => { ro.disconnect(); chart.dispose(); };
  }, [JSON.stringify([series, days]), calm, max]);
  return <div ref={el} style={{ height }} role="img" aria-label={`Gráfico: ${series.map((s) => s.name).join(", ")}`} />;
}
