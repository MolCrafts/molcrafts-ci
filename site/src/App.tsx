import {
  Breadcrumb,
  BreadcrumbDivider,
  BreadcrumbItem,
  Button,
  createCSSRuleFromTheme,
  FluentProvider,
  makeStyles,
  mergeClasses,
  NavDrawer,
  NavDrawerBody,
  NavDrawerHeader,
  NavItem,
  Spinner,
  Tab,
  TabList,
  Tooltip,
  teamsHighContrastTheme,
  tokens,
  typographyStyles,
} from "@fluentui/react-components";
import { ArrowClockwiseRegular, Pulse20Regular } from "@fluentui/react-icons";
import { ErrorBar } from "@molcrafts/ui/react-error";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { OperationsDock } from "@/components/operations-dock";
import { ProfileSelect } from "@/components/profile-select";
import { ThemeCommand } from "@/components/theme-command";
import { EmptyState } from "@/components/view-state";
import { loadIndexListing, projectsFromListing } from "@/lib/index-data";
import { ProjectRecordsProvider, useProjectRecords } from "@/lib/project-records";
import { useThemePreference } from "@/lib/theme-preference";
import type { UrlState } from "@/lib/url-state";
import { type UrlPatch, useUrlState } from "@/lib/use-url-state";
import { pluginsFor } from "@/plugins/registry";
import type { ProjectContext } from "@/plugins/types";
import { dashboardThemes } from "@/styles/brand";

const useStyles = makeStyles({
  light: { colorScheme: "light" },
  dark: { colorScheme: "dark" },
  page: {
    minHeight: "100vh",
    display: "flex",
    flexDirection: "column",
  },
  header: {
    height: "40px",
    boxSizing: "border-box",
    paddingInline: tokens.spacingHorizontalS,
    backgroundColor: tokens.colorNeutralBackground3,
    display: "flex",
    alignItems: "center",
    gap: tokens.spacingHorizontalXS,
    borderBottom: `${tokens.strokeWidthThin} solid ${tokens.colorNeutralStroke2}`,
  },
  mark: {
    display: "flex",
    alignItems: "center",
    color: tokens.colorBrandForeground1,
    paddingInlineStart: tokens.spacingHorizontalXS,
    paddingInlineEnd: tokens.spacingHorizontalS,
  },
  path: {
    marginInlineStart: tokens.spacingHorizontalS,
    "@media (max-width: 62rem)": { display: "none" },
  },
  navTitle: {
    ...typographyStyles.caption1Strong,
    color: tokens.colorNeutralForeground2,
    paddingBlock: tokens.spacingVerticalXS,
  },
  frame: {
    maxWidth: "76.5rem",
    boxSizing: "border-box",
    paddingInline: tokens.spacingHorizontalXXL,
    minWidth: 0,
  },

  actions: {
    marginInlineStart: "auto",
    display: "flex",
    alignItems: "center",
    gap: tokens.spacingHorizontalXS,
  },
  layout: {
    flexGrow: 1,
    display: "grid",
    gridTemplateColumns: "13.5rem minmax(0, 1fr)",
    "@media (max-width: 48rem)": { alignContent: "start", gridTemplateColumns: "minmax(0, 1fr)" },
  },
  navBody: { padding: tokens.spacingHorizontalS, gap: tokens.spacingVerticalXXS },
  projects: {
    height: "auto",
    maxHeight: "none",
    width: "100%",
    borderRight: `${tokens.strokeWidthThin} solid ${tokens.colorNeutralStroke2}`,
    boxSizing: "border-box",
    "@media (max-width:48rem)": { maxWidth: "100%" },
  },
  main: { minWidth: 0, padding: 0 },
  commandRow: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: tokens.spacingHorizontalS,
  },
  tabRow: {
    borderBottom: `${tokens.strokeWidthThin} solid ${tokens.colorNeutralStroke2}`,
  },
  tabs: {
    flexWrap: "wrap",
    paddingTop: tokens.spacingVerticalXS,
    marginInline: `calc(-1 * ${tokens.spacingHorizontalS})`,
  },
  indexError: { maxWidth: "48rem" },
  panel: { paddingBlock: tokens.spacingVerticalXL },
});

function RefreshCommand({ name, onRefresh }: { name: string; onRefresh: () => void }) {
  return (
    <Tooltip content={name} relationship="label">
      <Button
        size="small"
        appearance="subtle"
        icon={<ArrowClockwiseRegular />}
        onClick={onRefresh}
      />
    </Tooltip>
  );
}

export function App() {
  const [projects, setProjects] = useState<ProjectContext[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [url, setUrl] = useUrlState();

  const pending = useRef<AbortController | null>(null);
  const refreshProjects = useCallback(() => {
    pending.current?.abort();
    const request = new AbortController();
    pending.current = request;
    setProjects(null);
    setLoadError(null);
    loadIndexListing(request.signal)
      .then((listing) => {
        if (request.signal.aborted) return;
        const next = projectsFromListing(listing);
        setProjects(next);
        // A shared link names its project; only a bare visit picks the first.
        setUrl((current) =>
          current.project && next.some((p) => p.id === current.project)
            ? {}
            : { project: next[0]?.id ?? null },
        );
      })
      .catch((err: unknown) => {
        if (!request.signal.aborted) {
          setLoadError(err instanceof Error ? err.message : String(err));
          setProjects([]);
        }
      });
  }, [setUrl]);
  useEffect(() => {
    refreshProjects();
    return () => pending.current?.abort();
  }, [refreshProjects]);

  const selected = useMemo(
    () => projects?.find((p) => p.id === url.project) ?? null,
    [projects, url.project],
  );

  return (
    <ProjectRecordsProvider project={selected} profile={url.profile}>
      <Workbench
        refreshProjects={refreshProjects}
        projects={projects}
        loadError={loadError}
        selected={selected}
        url={url}
        setUrl={setUrl}
      />
    </ProjectRecordsProvider>
  );
}

/**
 * Everything inside the project-records provider.
 *
 * URL state owns project/tab/snapshot. Provenance for the open generation
 * lives on the record tab header — there is no side inspector.
 */
function Workbench({
  refreshProjects,
  projects,
  loadError,
  selected,
  url,
  setUrl,
}: {
  refreshProjects: () => void;
  projects: ProjectContext[] | null;
  loadError: string | null;
  selected: ProjectContext | null;
  url: UrlState;
  setUrl: (patch: UrlPatch) => void;
}) {
  const { profiles, error, refresh } = useProjectRecords();
  const { mode, choice, setChoice, highContrast } = useThemePreference();
  const theme = highContrast ? teamsHighContrastTheme : dashboardThemes[mode];
  useLayoutEffect(() => {
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(createCSSRuleFromTheme("body", theme));
    document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
    return () => {
      document.adoptedStyleSheets = document.adoptedStyleSheets.filter((item) => item !== sheet);
    };
  }, [theme]);

  const tabs = pluginsFor(selected ?? { id: "", records: [] });
  // A tab named in the address that this project does not have falls back to
  // the first, so a stale link never lands on an empty surface.
  const active = tabs.find((plugin) => plugin.id === url.tab) ?? tabs[0];
  const refreshRecord = error ? undefined : active?.record;
  const styles = useStyles();
  return (
    <FluentProvider theme={theme} className={styles[mode]}>
      <div className={styles.page}>
        <header className={styles.header}>
          <h1>
            <Tooltip content="MolCrafts CI" relationship="description">
              <span role="img" aria-label="MolCrafts CI" className={styles.mark}>
                <Pulse20Regular aria-hidden="true" />
              </span>
            </Tooltip>
          </h1>
          {selected && (
            <Breadcrumb className={styles.path} aria-label="Current location">
              <BreadcrumbItem>{selected.id}</BreadcrumbItem>
              {active && (
                <>
                  <BreadcrumbDivider />
                  <BreadcrumbItem>{active.label}</BreadcrumbItem>
                </>
              )}
            </Breadcrumb>
          )}
          <div className={styles.actions}>
            <ProfileSelect
              profiles={profiles}
              value={profiles.includes(url.profile ?? "") ? url.profile : null}
              onChange={(profile) => setUrl({ profile, snapshot: null })}
            />
            <OperationsDock
              listingError={loadError}
              refreshProjects={refreshProjects}
              hasProject={!!selected}
            />
            <ThemeCommand choice={choice} onChange={setChoice} />
          </div>
        </header>
        <div className={styles.layout}>
          <NavDrawer
            type="inline"
            density="small"
            open
            role="navigation"
            aria-label="Projects"
            className={styles.projects}
            selectedValue={selected?.id ?? ""}
            onNavItemSelect={(_, data) => setUrl({ project: data.value, tab: null })}
          >
            <NavDrawerHeader>
              <div className={styles.commandRow}>
                <h2 className={styles.navTitle}>Projects</h2>
                <RefreshCommand name="Refresh projects" onRefresh={refreshProjects} />
              </div>
            </NavDrawerHeader>
            <NavDrawerBody className={styles.navBody}>
              {projects?.map((project) => (
                <NavItem key={project.id} value={project.id}>
                  {project.id}
                </NavItem>
              ))}
            </NavDrawerBody>
          </NavDrawer>
          <main aria-label="CI records" className={styles.main}>
            <div className={styles.frame}>
              {selected && active && (
                <div className={mergeClasses(styles.commandRow, styles.tabRow)}>
                  <TabList
                    size="small"
                    aria-label="Record views"
                    className={styles.tabs}
                    selectedValue={active?.id}
                    onTabSelect={(_, data) => setUrl({ tab: String(data.value) })}
                  >
                    {tabs.map((plugin) => (
                      <Tab
                        key={plugin.id}
                        id={`tab-${plugin.id}`}
                        aria-controls={plugin.id === active?.id ? "record-panel" : undefined}
                        value={plugin.id}
                      >
                        {plugin.label}
                      </Tab>
                    ))}
                  </TabList>
                  <RefreshCommand
                    name={refreshRecord ? `Refresh ${refreshRecord} record` : "Refresh records"}
                    onRefresh={() => refresh(refreshRecord)}
                  />
                </div>
              )}
              <div className={styles.panel}>
                {loadError ? (
                  <div className={styles.indexError}>
                    <ErrorBar sentence="Could not load the project index." detail={loadError} />
                  </div>
                ) : projects === null ? (
                  <Spinner label="Loading projects…" />
                ) : selected && active ? (
                  <div id="record-panel" role="tabpanel" aria-labelledby={`tab-${active.id}`}>
                    {error ? (
                      <ErrorBar sentence="Could not load the project records." detail={error} />
                    ) : (
                      <active.Component key={`${selected.id}/${active.id}`} />
                    )}
                  </div>
                ) : (
                  <EmptyState title="No projects yet" />
                )}
              </div>
            </div>
          </main>
        </div>
      </div>
    </FluentProvider>
  );
}
