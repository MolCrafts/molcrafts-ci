import { makeStyles, mergeClasses, tokens, typographyStyles } from "@fluentui/react-components";
import { ArrowDownRegular, ArrowUpRegular } from "@fluentui/react-icons";
import { TrendChart } from "@/components/trend-chart";
import { formatMeasure } from "@/lib/payload";
import { deltaOf, hasMeasure, type RecordSummary } from "@/lib/record-summary";
import { RecordLink } from "./record-button";
import { StatusBadge } from "./status-badge";

const useStyles = makeStyles({
  trends: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 17rem), 1fr))",
    gap: tokens.spacingHorizontalL,
  },
  trend: {
    minWidth: 0,
    paddingBlock: tokens.spacingVerticalM,
    paddingInline: tokens.spacingHorizontalL,
    borderRadius: tokens.borderRadiusLarge,
    border: `${tokens.strokeWidthThin} solid ${tokens.colorNeutralStroke2}`,
  },
  reading: {
    display: "flex",
    flexWrap: "wrap",
    alignItems: "baseline",
    gap: tokens.spacingHorizontalS,
    paddingBottom: tokens.spacingVerticalS,
    fontVariantNumeric: "tabular-nums",
  },
  measurements: {
    display: "flex",
    alignItems: "baseline",
    justifyContent: "flex-end",
    flexWrap: "wrap",
    columnGap: tokens.spacingHorizontalS,
    marginInlineStart: "auto",
  },
  value: typographyStyles.subtitle1,
  delta: { ...typographyStyles.caption1, display: "inline-flex", alignItems: "center" },
  improvement: { color: tokens.colorStatusSuccessForeground1 },
  regression: { color: tokens.colorStatusWarningForeground1 },
});

export function RecordTrends({ records }: { records: RecordSummary[] }) {
  const styles = useStyles();
  return (
    <ul className={styles.trends}>
      {records.map((record) => {
        const points = record.history.filter(hasMeasure);
        const current = record.problem ? null : points.at(-1)?.measure;
        const change = deltaOf(points);
        return (
          <li key={record.record} className={styles.trend}>
            <div className={styles.reading}>
              <RecordLink record={record.record} />
              {current && (
                <div className={styles.measurements}>
                  <span className={styles.value}>{formatMeasure(current.value, current.unit)}</span>
                  {change && (
                    <span
                      role="img"
                      className={mergeClasses(
                        styles.delta,
                        change.better ? styles.improvement : styles.regression,
                      )}
                      aria-label={`${change.text} (${change.better ? "improved" : "regressed"})`}
                    >
                      {change.text.startsWith("+") ? <ArrowUpRegular /> : <ArrowDownRegular />}
                      {change.text.slice(1)}
                    </span>
                  )}
                </div>
              )}
            </div>
            {record.problem ? (
              <StatusBadge state={record.status} />
            ) : (
              current && <TrendChart points={points} />
            )}
          </li>
        );
      })}
    </ul>
  );
}
