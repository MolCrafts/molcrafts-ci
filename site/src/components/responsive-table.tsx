import {
  makeStyles,
  mergeClasses,
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
  tokens,
  typographyStyles,
} from "@fluentui/react-components";
import type { ReactNode } from "react";

const compact = "@container (max-width: 34rem)";
const useStyles = makeStyles({
  region: { containerType: "inline-size", minWidth: 0, overflowX: "auto", position: "relative" },
  projectTable: {
    marginInline: `calc(-1 * ${tokens.spacingHorizontalS})`,
    "@media (max-width:48rem)": { marginInline: 0 },
  },
  table: {
    tableLayout: "auto",
    fontVariantNumeric: "tabular-nums",
    [compact]: {
      display: "block",
      "& > thead": {
        position: "absolute",
        width: "1px",
        height: "1px",
        clipPath: "inset(50%)",
        overflow: "hidden",
      },
      "& > tbody": { display: "block" },
      "& > tbody > tr": {
        display: "grid",
        alignItems: "start",
        columnGap: tokens.spacingHorizontalM,
        rowGap: tokens.spacingVerticalS,
        paddingBlock: tokens.spacingVerticalM,
      },
      "& td": { display: "block", height: "auto", minWidth: 0, padding: 0 },
    },
  },
  records: {
    [compact]: {
      "& > tbody > tr": { gridTemplateColumns: "repeat(6, minmax(0, 1fr))" },
      "& td": { gridColumn: "span 2" },
      "& td:nth-child(-n+2)": {
        gridColumn: "span 3",
        display: "grid",
        gridTemplateRows: "auto 1fr",
        alignSelf: "stretch",
        alignItems: "center",
        justifyItems: "start",
      },
      "& td:nth-child(3)": { gridColumn: "1 / -1" },
    },
  },
  log: { [compact]: { "& > tbody > tr": { gridTemplateColumns: "repeat(2,minmax(0,1fr))" } } },
  matrix: {
    minWidth: "60rem",
    "& td": { verticalAlign: "top", paddingBlock: tokens.spacingVerticalS },
    [compact]: { minWidth: 0, "& > tbody > tr": { gridTemplateColumns: "minmax(0, 1fr)" } },
  },
  coverage: {
    [compact]: {
      "& td:first-child": { gridColumn: "1/-1" },
      "& > tbody > tr": { gridTemplateColumns: "auto minmax(0,1fr) auto" },
    },
  },
  fit: { "@container (min-width:34.001rem)": { width: "1%", whiteSpace: "nowrap" } },
  flexible: { width: "auto" },

  identifier: { fontFamily: tokens.fontFamilyMonospace },
  number: {
    textAlign: "end",
    fontFamily: tokens.fontFamilyBase,
    fontVariantNumeric: "tabular-nums",
  },
  columnTitle: { ...typographyStyles.caption1, color: tokens.colorNeutralForeground3 },
  numericTitle: { justifyContent: "flex-end" },

  cell: { overflowWrap: "anywhere" },
  label: {
    display: "none",
    [compact]: {
      display: "block",
      ...typographyStyles.caption1,
      color: tokens.colorNeutralForeground2,
    },
  },
});

export interface TableColumn<Row> {
  heading: string;
  group?: string;
  hiddenTitle?: boolean;
  numeric?: boolean;
  rowSpan?: (row: Row) => number;
  render: (row: Row) => ReactNode;
}
export function ResponsiveTable<Row>({
  label,
  rows,
  columns,
  rowKey,
  layout,
  flexible,
}: {
  label: string;
  rows: Row[];
  flexible: string;
  columns: TableColumn<Row>[];
  rowKey: (row: Row) => string;
  layout: "records" | "matrix" | "coverage" | "log";
}) {
  const styles = useStyles();
  const matrix = layout === "matrix";
  const width = (heading: string) => (heading === flexible ? styles.flexible : styles.fit);
  const grouped = columns.some((c) => c.group);
  function header(c: TableColumn<Row>, rowSpan = 1) {
    return (
      <TableHeaderCell
        key={JSON.stringify([c.group, c.heading])}
        scope="col"
        aria-label={c.hiddenTitle ? c.heading : undefined}
        rowSpan={rowSpan}
        className={width(c.heading)}
        button={{ className: mergeClasses(styles.columnTitle, c.numeric && styles.numericTitle) }}
      >
        {!c.hiddenTitle && c.heading}
      </TableHeaderCell>
    );
  }
  return (
    <section
      className={mergeClasses(styles.region, layout !== "log" && styles.projectTable)}
      aria-label={matrix ? "Scrollable benchmark results" : undefined}
    >
      <Table
        aria-label={label}
        tabIndex={matrix ? 0 : undefined}
        className={mergeClasses(styles.table, styles[layout])}
      >
        <TableHeader>
          <TableRow>
            {columns.map((c, i) => {
              if (!c.group) return header(c, grouped ? 2 : 1);
              if (columns[i - 1]?.group === c.group) return null;
              return (
                <TableHeaderCell
                  key={c.group}
                  scope="colgroup"
                  colSpan={columns.filter((col) => col.group === c.group).length}
                  button={{ className: styles.identifier }}
                >
                  {c.group}
                </TableHeaderCell>
              );
            })}
          </TableRow>
          {grouped && <TableRow>{columns.filter((c) => c.group).map((c) => header(c))}</TableRow>}
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={rowKey(row)}>
              {columns.map(({ heading, group, render, numeric, rowSpan }) => {
                const span = rowSpan?.(row);
                if (span === 0) return null;
                return (
                  <TableCell
                    rowSpan={span}
                    key={JSON.stringify([group, heading])}
                    className={mergeClasses(styles.cell, width(heading), numeric && styles.number)}
                  >
                    <span aria-hidden="true" className={styles.label}>
                      {group ? `${group} · ${heading}` : heading}
                    </span>
                    {render(row)}
                  </TableCell>
                );
              })}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </section>
  );
}
