import {
  Button,
  DrawerBody,
  DrawerHeader,
  DrawerHeaderTitle,
  Link,
  makeStyles,
  OverlayDrawer,
  type PositioningImperativeRef,
  Spinner,
  Tab,
  TabList,
  ToggleButton,
  Tooltip,
  tokens,
  typographyStyles,
} from "@fluentui/react-components";
import { DismissRegular, TextBulletListRegular } from "@fluentui/react-icons";
import { useRef, useState } from "react";
import { CommitLink } from "@/components/commit-link";
import { openRecord } from "@/lib/open-record";
import { useProjectRecords } from "@/lib/project-records";
import { presentationOf, type RecordSummary } from "@/lib/record-summary";
import { formatHash, mergeUrlState } from "@/lib/url-state";
import { useUrlState } from "@/lib/use-url-state";
import { pluginForRecord } from "@/plugins/registry";
import { useRecordStyles } from "@/styles/records";
import { useCommandShortcut } from "./command-shortcut";
import { ResponsiveTable } from "./responsive-table";
import { StatusBadge } from "./status-badge";
import { EmptyState } from "./view-state";

const useStyles = makeStyles({
  drawer: { width: "38.75rem", maxWidth: "100%", top: "40px", height: "calc(100% - 40px)" },
  identifier: {
    ...typographyStyles.caption1,
    fontFamily: tokens.fontFamilyMonospace,
    overflowWrap: "anywhere",
  },
  name: { display: "grid", justifyItems: "start" },
  entry: {
    display: "flex",
    alignItems: "baseline",
    flexWrap: "wrap",
    gap: tokens.spacingHorizontalS,
    paddingBlock: tokens.spacingVerticalS,
    borderBottom: `${tokens.strokeWidthThin} solid ${tokens.colorNeutralStroke2}`,
    overflowWrap: "anywhere",
    fontVariantNumeric: "tabular-nums",
  },
});

export function OperationsDock({
  refreshProjects,
  hasProject,
  listingError,
}: {
  listingError: string | null;
  refreshProjects: () => void;
  hasProject: boolean;
}) {
  const [url] = useUrlState();
  const { records, error, refresh } = useProjectRecords();
  const [open, setOpen] = useState(false);
  const [tab, setTab] = useState("log");
  const { trigger, label } = useCommandShortcut("Operations log", "L");
  const styles = useStyles();
  const recordStyles = useRecordStyles();
  const closeTooltip = useRef<PositioningImperativeRef>(null);

  function close() {
    setOpen(false);
    trigger.current?.focus();
  }

  function generationLink(record: string, id: string) {
    const target = openRecord(record, id);
    const label = <code className={styles.identifier}>{id}</code>;
    return target ? (
      <Link
        appearance="subtle"
        className={recordStyles.link}
        href={formatHash(mergeUrlState(url, target))}
        onClick={close}
      >
        {label}
      </Link>
    ) : (
      label
    );
  }
  const lines = (records ?? [])
    .flatMap(({ record, entries }) => entries.map((entry) => ({ record, entry })))
    .sort((a, b) => (b.entry.timestamp ?? "").localeCompare(a.entry.timestamp ?? ""));
  const problems = (records ?? []).filter(
    (record) => record.problem || ["Failed", "Warning"].includes(presentationOf(record.status)),
  );
  const missingIndexes = problems.filter((record) => record.status === "Index unavailable");
  function problemList(items: RecordSummary[]) {
    return (
      <ul>
        {items.map((record) => {
          const name = pluginForRecord(record.record)?.label ?? record.record;
          const target = openRecord(record.record, record.entry?.snapshot_id) ?? {
            tab: "overview",
          };
          return (
            <li key={record.record} className={styles.entry}>
              <Link
                className={recordStyles.link}
                href={formatHash(mergeUrlState(url, target))}
                onClick={close}
              >
                {name}
              </Link>
              <StatusBadge state={record.status} />
              {!record.problem && record.headline}
            </li>
          );
        })}
      </ul>
    );
  }

  return (
    <>
      <Tooltip content={label} relationship="description">
        <ToggleButton
          checked={open}
          aria-label={label}
          appearance="subtle"
          size="small"
          ref={trigger}
          icon={<TextBulletListRegular />}
          aria-haspopup="dialog"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        />
      </Tooltip>
      <OverlayDrawer
        className={styles.drawer}
        aria-label="Operations log"
        open={open}
        // Fluent positions a focused tooltip before the drawer finishes sliding.
        // Its position manager observes resize and scroll, but not CSS transforms.
        surfaceMotion={{ onMotionFinish: () => closeTooltip.current?.updatePosition() }}
        modalType="non-modal"
        position="end"
        size="medium"
        onOpenChange={(_, data) => {
          if (!data.open) close();
        }}
      >
        <DrawerHeader>
          <DrawerHeaderTitle
            action={
              <Tooltip
                content="Close log (Escape)"
                relationship="description"
                positioning={{ positioningRef: closeTooltip }}
              >
                <Button
                  size="small"
                  appearance="subtle"
                  icon={<DismissRegular />}
                  aria-label="Close log (Escape)"
                  onClick={close}
                />
              </Tooltip>
            }
          >
            Operations log
          </DrawerHeaderTitle>
          <TabList
            size="small"
            aria-label="Operations"
            selectedValue={tab}
            onTabSelect={(_, data) => setTab(String(data.value))}
          >
            <Tab value="log" id="operations-log">
              Log
              {!listingError && !error && records && !missingIndexes.length
                ? ` (${lines.length})`
                : ""}
            </Tab>
            <Tab value="problems" id="operations-problems">
              Problems{records && !listingError && !error ? ` (${problems.length})` : ""}
            </Tab>
          </TabList>
        </DrawerHeader>
        <DrawerBody>
          <div role="tabpanel" aria-labelledby={`operations-${tab}`}>
            {listingError || error ? (
              <Button size="small" onClick={close}>
                Return to project
              </Button>
            ) : records === null ? (
              <Spinner label="Loading operations…" />
            ) : tab === "log" ? (
              <>
                {missingIndexes.length > 0 && problemList(missingIndexes)}
                {lines.length > 0 ? (
                  <ResponsiveTable
                    label="Published operations"
                    layout="log"
                    flexible="Record"
                    rows={lines}
                    rowKey={({ entry }) => entry.path}
                    columns={[
                      {
                        heading: "Published",
                        render: ({ entry }) => (
                          <time dateTime={entry.timestamp ?? undefined}>
                            {entry.timestamp?.slice(0, 16).replace("T", " ") ?? "—"}
                          </time>
                        ),
                      },
                      {
                        heading: "Record",
                        render: ({ record, entry }) => (
                          <div className={styles.name}>
                            {pluginForRecord(record)?.label ?? record}
                            {generationLink(record, entry.snapshot_id)}
                          </div>
                        ),
                      },
                      { heading: "Gen", numeric: true, render: ({ entry }) => entry.generation },
                      {
                        heading: "Commit",
                        render: ({ entry }) => (
                          <CommitLink repository={entry.repository} commit={entry.commit} />
                        ),
                      },
                    ]}
                  />
                ) : !missingIndexes.length ? (
                  <EmptyState
                    title="No operations yet"
                    action="Refresh operations"
                    onAction={hasProject ? refresh : refreshProjects}
                  />
                ) : null}
              </>
            ) : problems.length ? (
              problemList(problems)
            ) : (
              <EmptyState
                title="No matches for Problems."
                action="Clear filter"
                onAction={() => setTab("log")}
              />
            )}
          </div>
        </DrawerBody>
      </OverlayDrawer>
    </>
  );
}
