import type { ChartTheme } from "@molcrafts/ui-vega";
import { type VegaLiteSpec, VegaLiteView } from "@molcrafts/ui-vega-lite";
import { type JSX, useMemo } from "react";
import { formatMeasure } from "@/lib/payload";
import type { MeasuredPoint } from "@/lib/record-summary";
import { relativeTime, shortCommit } from "@/lib/snapshot-data";
import { chartInk } from "@/styles/brand";

function sparklineSpec(points: MeasuredPoint[], theme: ChartTheme): VegaLiteSpec {
  const values = points.map((p, i) => {
    const value = formatMeasure(p.measure.value, p.measure.unit);
    const tip = [
      value,
      shortCommit(p.entry.commit),
      relativeTime(p.entry.timestamp),
      p.failed ? "failed" : "",
    ]
      .filter(Boolean)
      .join(" · ");
    return {
      i,
      y: p.measure.value,
      tip,
      // Emphasise failures and the current point; every point still draws.
      emphasis: p.failed || i === points.length - 1,
      failed: p.failed,
    };
  });

  // Vega fits the plot to its host. The fixed series and failure colors carry
  // data meaning, while the surface and point outlines follow the active theme.
  return {
    padding: 2,
    autosize: { type: "fit", contains: "padding" },
    background: theme.background,
    data: { values },
    encoding: {
      x: {
        field: "i",
        type: "quantitative",
        axis: null,
        scale: { nice: false, zero: false, padding: 0 },
      },
      y: {
        field: "y",
        type: "quantitative",
        axis: null,
        scale: { zero: false, nice: false },
      },
      tooltip: { field: "tip", type: "nominal" },
    },
    layer: [
      {
        mark: {
          type: "line",
          strokeWidth: 2,
          stroke: chartInk.series,
          interpolate: "linear",
          tooltip: true,
        },
      },
      {
        mark: {
          type: "point",
          filled: true,
          opacity: 1,
          stroke: theme.background,
          strokeWidth: 1,
          tooltip: true,
        },
        encoding: {
          size: {
            condition: { test: "datum.emphasis", value: 56 },
            value: 28,
          },
          color: {
            condition: {
              test: "datum.failed",
              value: chartInk.failure,
            },
            value: chartInk.series,
          },
        },
      },
    ],
    config: {
      view: { stroke: null },
      style: { cell: { stroke: null } },
      axis: { grid: false, ticks: false, domain: false, labels: false, title: null },
    },
  };
}

interface TrendChartProps {
  points: MeasuredPoint[];
}

/** The adapter compiles the history specification with the active Fluent theme. */
export function TrendChart({ points }: TrendChartProps): JSX.Element {
  const spec = useMemo(() => (theme: ChartTheme) => sparklineSpec(points, theme), [points]);

  const summary = points
    .map(({ entry, measure, failed }) => {
      const reading = formatMeasure(measure.value, measure.unit);
      return `${shortCommit(entry.commit)}: ${reading}${failed ? " (failed)" : ""}`;
    })
    .join("; ");
  return (
    <VegaLiteView
      label="Record measurement history"
      labelHidden
      spec={spec}
      height={72}
      aria-description={summary}
    />
  );
}
