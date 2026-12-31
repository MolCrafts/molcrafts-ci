import {
  Accordion,
  AccordionHeader,
  AccordionItem,
  AccordionPanel,
  makeStyles,
  tokens,
  typographyStyles,
} from "@fluentui/react-components";
import { ErrorCircleFilled } from "@fluentui/react-icons";
import { Fragment } from "react";
import { asRecord } from "@/lib/json-object";
import { metricLabel } from "@/lib/payload";
import type { ScientificBenchmark } from "@/lib/scientific-benchmark";
import { useRecordStyles } from "@/styles/records";
import { ResponsiveTable, type TableColumn } from "./responsive-table";
import { StatusBadge } from "./status-badge";

const useStyles = makeStyles({
  kv: {
    display: "grid",
    gridTemplateColumns: "max-content minmax(0,1fr)",
    gap: `${tokens.spacingVerticalXS} ${tokens.spacingHorizontalXXL}`,
    maxWidth: "48rem",
    "& dt": { color: tokens.colorNeutralForeground3 },
  },
  evidence: {
    whiteSpace: "pre-wrap",
    overflowWrap: "anywhere",
    fontFamily: tokens.fontFamilyMonospace,
  },
  failure: { color: tokens.colorStatusDangerForeground1, verticalAlign: "middle" },
  note: {
    ...typographyStyles.caption1,
    display: "block",
    whiteSpace: "normal",
    maxWidth: "32ch",
    minWidth: "12ch",
    overflowWrap: "anywhere",
  },
});
type Result = ScientificBenchmark["results"][number];
interface MatrixRow {
  methodSpan: number;
  method: string;
  id: string;
  system: string;
  systemId: string;
  hardware: string;
  reference: string | undefined;
  results: Map<string, Result>;
}

function matrixRows(b: ScientificBenchmark): MatrixRow[] {
  return b.matrix.rows.flatMap((method) => {
    const systems = new Map<string, Map<string, Result>>();
    for (const result of b.results.filter((r) => r.row_id === method.id)) {
      const row = systems.get(result.system_id) ?? new Map<string, Result>();
      row.set(result.participant_id, result);
      systems.set(result.system_id, row);
    }
    const parts = method.notes.split(";").map((s) => s.trim());
    // The producer enumerates result cells in method, system, participant order.
    return Array.from(systems, ([systemId, results], i) => ({
      id: JSON.stringify([method.id, systemId]),
      method: method.label,
      methodSpan: i === 0 ? systems.size : 0,
      system: method.systems[i] ?? systemId,
      systemId,
      results,
      hardware: parts.filter((p) => !p.startsWith("reference=")).join(" · "),
      reference: parts.find((p) => p.startsWith("reference="))?.slice(10),
    }));
  });
}
export function ScientificBenchmarkView({ benchmark: b }: { benchmark: ScientificBenchmark }) {
  const styles = useStyles(),
    records = useRecordStyles(),
    s = b.summary,
    e = b.environment;
  const rows = matrixRows(b),
    columns: TableColumn<MatrixRow>[] = [
      { heading: "Method", rowSpan: (r) => r.methodSpan, render: (r) => r.method },
      {
        heading: "System",
        render: (r) => (
          <>
            {r.system}
            <small className={styles.note}>
              <code className={records.code}>{r.systemId}</code>
            </small>
          </>
        ),
      },
    ];
  for (const group of b.matrix.columns) {
    columns.push(
      {
        group,
        heading: "Status",
        render: (r) => {
          const v = r.results.get(group);
          if (!v) return "—";
          const note =
            typeof v.reason === "string"
              ? v.reason
              : v.status !== "completed"
                ? metricLabel(v.status)
                : null;
          return (
            <>
              <StatusBadge
                state={
                  v.numerical === "pass"
                    ? "Passed"
                    : v.numerical === "fail"
                      ? "Failed"
                      : "Unverified"
                }
              />
              {note && <small className={styles.note}>{note}</small>}
            </>
          );
        },
      },
      {
        group,
        heading: "Time (s)",
        numeric: true,
        render: (r) => {
          const time = asRecord(r.results.get(group)?.timing)?.median_seconds;
          return typeof time === "number" ? time : "—";
        },
      },
    );
    const compared = rows.filter(
      (r) => r.results.has(group) && r.reference && r.reference !== group,
    );
    if (compared.length) {
      const refs = new Set(compared.map((r) => r.reference));
      columns.push({
        group,
        heading: refs.size === 1 ? `vs ${compared[0]?.reference}` : "Speedup",
        numeric: true,
        render: (r) => {
          const speedup = r.results.get(group)?.speedup;
          return typeof speedup === "number"
            ? `${speedup}×${refs.size > 1 ? ` vs ${r.reference}` : ""}`
            : "—";
        },
      });
    }
  }
  columns.push({ heading: "Hardware", rowSpan: (r) => r.methodSpan, render: (r) => r.hardware });
  const gpus = e.gpus as unknown[];
  const hardware = {
    CPU:
      [
        e.cpu_model,
        e.physical_cores != null && `${e.physical_cores} physical cores`,
        e.logical_cpus != null && `${e.logical_cpus} logical`,
      ]
        .filter(Boolean)
        .join(" · ") || "Unknown",
    Threads: `${b.threads} OMP/BLAS`,
    GPU: gpus.length
      ? gpus.map((g) => (typeof g === "string" ? g : JSON.stringify(g))).join(", ")
      : e.gpu_query_available === false
        ? "Not observed"
        : "None detected",
    Memory:
      typeof e.host_memory_bytes === "number"
        ? `${Number((e.host_memory_bytes / 2 ** 30).toPrecision(4))} GiB`
        : "Unknown",
    System: `${e.os} · Python ${e.python}`,
    Sampling: `${b.repeats} warm samples · ${b.warmup} warmup${b.warmup === 1 ? "" : "s"} per sample`,
    Measured: b.started.replace("T", " ").replace(/:00Z$/, " UTC"),
  };
  return (
    <div className={records.section}>
      <dl className={records.facts}>
        {Object.entries({
          Required: s.required,
          "Numerical passed": s.passed,
          "Numerical failed": s.failed,
          Incomplete: s.incomplete,
          "Optional unavailable": s.optional_unavailable,
          "Performance regressions": s.performance_regressions,
          Baseline:
            s.historical_status === "unbaselined" ? "None" : metricLabel(s.historical_status),
        }).map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className={records.value}>
              {value}{" "}
              {label === "Numerical failed" && s.failed > 0 && (
                <ErrorCircleFilled className={styles.failure} />
              )}
            </dd>
          </div>
        ))}
      </dl>
      <section className={records.section}>
        <h2 className={records.heading}>
          Scientific benchmark matrix{" "}
          <span className={records.secondary}>Warm end-to-end seconds</span>
        </h2>
        <ResponsiveTable
          label="Scientific benchmark matrix"
          layout="matrix"
          flexible="System"
          rows={rows}
          rowKey={(r) => r.id}
          columns={columns}
        />
      </section>
      <section className={records.section}>
        <h2 className={records.heading}>
          Hardware <span className={records.secondary}>H1</span>
        </h2>
        <dl className={styles.kv}>
          {Object.entries(hardware).map(([label, value]) => (
            <Fragment key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </Fragment>
          ))}
        </dl>
      </section>
      <Accordion collapsible multiple>
        {Object.entries({
          "Actual environment and protocol": {
            environment: e,
            source: b.source,
            protocol: b.protocol,
            threads: b.threads,
            repeats: b.repeats,
            warmup: b.warmup,
            started: b.started,
          },
          "Roadmap evidence": b.roadmap,
          "Execution results and observations": b.results,
        }).map(([title, data]) => (
          <AccordionItem key={title} value={title}>
            <AccordionHeader>{title}</AccordionHeader>
            <AccordionPanel>
              <pre className={styles.evidence}>{JSON.stringify(data, null, 2)}</pre>
            </AccordionPanel>
          </AccordionItem>
        ))}
      </Accordion>
    </div>
  );
}
