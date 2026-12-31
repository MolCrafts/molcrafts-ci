# UI Guidelines — molcrafts-ci

Product-local UI record, maintained by `/mol:ui`. The shared MolCrafts
constitution is **not** restated here; it lives in the `mol` plugin at
`skills/ui/references/visual-language.md`. This file records only what
*this product* decided.

Human prose may be added anywhere outside the managed markers below and
will never be rewritten.

<!-- mol:ui:begin -->

## Surface

| | |
|---|---|
| Frontend root | `site/` |
| Archetype | `workbench` |
| Default theme | System, Light or Dark via Theme in the application bar (`molci.colorMode`) |
| Token layer | Fluent UI React v9 semantic tokens and Griffel styles under one `FluentProvider` |
| Last ladder stage applied | `info` on 2026-09-20, after re-applying `skeleton` the same day. Stages 3–7 still hold |

## Accent

```ts
80: "#0d7377",   // MolCrafts teal, step 80 in the BrandVariants ramp in site/src/styles/brand.ts
```

## Typography

The Fluent type ramp uses the local system font stack, with tabular figures
for quantities and monospace for code and file paths. The site is published
to GitHub Pages and should not need a third party to be reachable to
render its own type.

## Token layer

`site/src/styles/brand.ts` supplies the teal ramp to `createLightTheme`
and `createDarkTheme`. The provider applies the selected theme to the
dashboard, drawer and chart chrome. Feature styles read Fluent tokens
directly through `makeStyles`.

No density layer. `density-site.css` was dropped: it retunes body copy to
15px and controls to 40px for a visitor who arrives once, and this is an
instrument an operator holds open. Controls use Fluent sizes and text
uses the Fluent type ramp.

One red. The product does not define a red of its own. A failed record
uses the Fluent danger badge with its verdict in text. Revisit upstream
if a destructive button ever ships.

One elevation. Only overlays may use a shadow.

Spacing comes from Fluent horizontal and vertical spacing tokens.

The shell's grid tracks and responsive breakpoint are local to `App.tsx`.
Stage `skeleton` owns them.

## Layout shell

`site/src/App.tsx` is the only shell; every surface
renders into it and no route lays itself out.

```
header band                                             Operations log button
navigator 10–15rem │ tabbed work surface
                                           Operations log opens an end drawer
```

At 48rem and below, the navigator moves above the work surface.
The drawer starts closed — logs and problems are what you go looking for,
not what greets you.

**There is no inspector column.** Provenance that changes a reader's next
move lives on the record tab header. The shell is navigator + work + drawer.

Every tab renders into the same main panel with shared padding. Switching
tabs must not shift the content, and a tab that lays
itself out is how a tab strip starts to feel jumpy.

There is no status bar. Once the counts came off it (they changed no
decision) the only thing left was the product name. The header now identifies
MolCrafts CI with a Pulse mark, accessible name and tooltip. The workbench
archetype's layout has no status bar either. The grid sizes the regions
automatically. A surface step separates the navigator from the work area,
and the header has a Fluent stroke.

One cross-region channel in `lib/`:

- `ProjectRecordsProvider` — one read of the selected project's indexes and
  snapshot bodies. Overview, record tabs and operations consume it, so they
  cannot disagree and do not re-fetch.

Selection of project / tab / generation is **URL state**
(`useUrlState`), not a parallel React context. A record action opens its
tab; choosing a log entry also writes the snapshot into the address.

## Information design (workbench)

Applied 2026-09-20; inspector retired 2026-09-28. Hierarchy is
**Project → record → snapshot**, standing in for Project → Experiment → Run.

Field homes:

| Fact | Home |
|---|---|
| Project name | Navigator + breadcrumb |
| Record names | The tab strip (the navigator does not repeat them) |
| Per-record verdict, reading, commit, run | Overview `RecordTable` |
| How a reading moved | Overview `RecordTrends` (value + delta + sparkline) |
| This generation's payload | That record's own tab (`PayloadView`) |
| Commit, run, profile, producer of this generation | Record tab header |
| Coverage / tests totals | One group of labelled measurements in `PayloadView` |
| producer_version, schema_version, path, ref | Nowhere on this site — open the Actions run |
| Publish events, failing records | Operations drawer (`Log` / `Problems`) |
| Global counts | Nowhere — they changed no decision |

Test records publish pass/fail counts. Scientific benchmark campaigns publish numerical verdicts and performance comparisons. Coverage percentages and standalone timings carry “No verdict”. The coverage bands describe the reading.

## Information contract — where each fact lives

| Surface | Question it answers | Carries |
|---|---|---|
| Project overview, top | What is the state, what do I open next | `ProjectFacts` (records, snapshots, last published, profile), publication counts with status icons, `RecordTable` with each record's reading, commit and run |
| Project overview, bottom | How did it get here | `RecordTrends` — value, delta, sparkline per record; a warning in place of a chart when its record body is unavailable |
| Record tab | What does *this* generation say | `HistorySelect` (newest 10 plus an older linked generation) + commit + run + profile + producer, then `PayloadView` |

Two consequences worth stating, because both reverse an earlier decision:

- **The generation table is gone.** History is the overview's job now, read as
  a series; the record tab reaches the recent past through a select. The
  earlier rule ("the table *is* the picker") assumed history and detail shared
  a surface. They no longer do.
- **Commit and run are per record, never project-level.** A project-level
  strip carrying them was deleted in `4fc5fbb` for being a lie — records are
  published by separate CI runs at different commits — and the strip
  reintroduced here carries only what genuinely aggregates.

Detail this site does not render — per-line coverage, logs, the job graph —
is reached through `RunLink`, which resolves `repository` + `workflow_run` to
the GitHub Actions run.

## Product components

Feature code (`plugins/`) composes product views and imports common
controls directly from Fluent. Layout at the call site uses Griffel.

| Component | Wraps | Owns |
|---|---|---|
| `Workbench` | Grid, `Nav`, `TabList` | The frame and the one layout every tab renders into |
| `OperationsDock` | `OverlayDrawer`, `TabList`, `Button` | Publish log and problems, in one temporary region |
| `RecordTrends` | `TrendChart` | History: value + delta + sparkline per record |
| `PayloadView` | the below | What one snapshot says, dispatched on payload shape |
| `CoverageFileTable` | `table` | Per-file coverage, worst first (files with gaps only) |
| `PayloadView` metrics | `<dl>`, `ProgressBar` for coverage | Labelled scalar fields and measured totals for coverage or tests |
| `ProjectFacts` | `<dl>` + `Badge` | Project facts and publication counts |
| `TrendChart` | `VegaLiteView` | One series sparkline; tooltip is a VL tip field |
| Project navigator | `Nav` + `NavItem` | Flat project list, selection only |
| `OverviewPanel` | the above | Project situation and next step |
| `RecordTable` | `table` | Inventory of records with reading, status, commit, run |

### One tab for every record

There is no panel per kind. `makeRecordTab` builds all six (Tests,
Coverage, Benchmark, Regression, MolRec, Conformance) and they answer the
same questions in the same order: which generation am I on
(`HistorySelect`), where did it come from (header), what does it say
(`PayloadView`). Provenance that changes the next move is on that header;
detail beyond it is in the Actions run.

`PayloadView` keys on **payload shape, not kind name**, because the kind
name is only a hint: `molrs` publishes `benchmark` from criterion and
`molpy` publishes it from pytest-benchmark. Readers live in `lib/payload.ts`
and `lib/scientific-benchmark.ts` — `record-summary.ts`
reads through them too, so a row's headline and its tab's view can never
disagree. A kind earns its own `Component` only when its reading genuinely
differs; today none does.

## Base primitives installed

Feature code imports buttons, tabs, tables, badges, labelled fields,
drawers, tooltips and loading indicators from `@fluentui/react-components`.
Tables serve the record and file inventories. Sections group related
content without card chrome. `code` was
vendored for the ingest hint and removed again with it — a primitive stays
only while something needs it. Product layout and styles live at the call site.

## Charts

The overview's primary content is history: one panel per record —
label, current value, signed change, and a line over its published
generations. Small multiples, not one plot: passes, percentages,
nanoseconds and absolute error share no axis, and a dual-axis chart would
invent a relationship the data does not have.

Rules this product follows, from the `dataviz` skill:

- **Data colours stay fixed across themes.** The line and ordinary points
  use MolCrafts teal step 90; failed points use the fixed Fluent dark danger foreground.
  The surface and point outlines follow the active Fluent theme.
- **One series, so no legend** — the panel's label names it. Status colour
  appears only on generations that actually failed; the line never carries
  state.
- **A single data point is a reading.** The recorded design calls for the value
  and “no trend yet”. The current panel draws one mark; this choice is open.
- **A series is one profile.** A record can publish the same commit under
  several profiles (`molrs/benchmark` ships linux-x86_64 and
  macos-aarch64), and laying those along a time axis draws a trend out of
  two machines rather than two moments. A series uses the selected profile
  when available, otherwise the newest generation’s profile.
- Thin marks, hairline baseline, no gridlines, no dashed rules. Every
  generation is a point; failures and the current point are emphasised.
  Tooltip is a Vega-Lite tip field rendered by `VegaLiteView`.
  Percentages always keep one decimal place (`formatPercent`).

`HISTORY_DEPTH` is 12: one request per generation per record, so a project
with a long history pays for it.

## Containers, states, motion

**Subtraction after the first look.** Reviewing it running removed more
than the static scans ever did. The navigator's expand-to-records (the tab
strip is already that control), the status bar's counts and then the bar,
an "Untracked records" section listing kinds a project does not publish,
the generation table (history is the overview's job; the record tab uses
a select), and eventually the inspector itself — which restated provenance
the record tab header already needed to carry for a shareable view.

The pattern under all of them: **two controls for one action, or two
homes for one fact.** Neither scan catches it; only using the thing does.

**The record name is the target.** A Fluent link in the first cell
opens the record for pointer and keyboard users. Commit and run links
keep their own targets. The operations drawer labels each record and links its generation identifier.

**Selection is URL state.** Opening a record tab or selecting a log entry
writes `{ tab, snapshot }` into the address. There is no parallel
selection context and no side panel that opens as a side effect of a click.

**Containers.** Project facts and measurements are bands with no surface
of their own. The de-
templating test is the one applied — a box is kept only when it maps to
something the reader could open, drag or delete on its own, and a band of
facts is not that. Each outlined history tile
opens its record from its record link. The overview's record section
carries no count either: the project facts above it already state how
many records there are.

**States.** One pattern, checked per component rather than per page.
A labelled Fluent spinner states what is loading. A disabled control
states its reason. The generation field shows the published options.

**Motion.** Fluent controls supply their own transitions and reduced-motion
behaviour. No bounce, spin, gradient, shimmer or staggered
reveal exists in the product layer.

## Permitted variance claimed

Only rows from `visual-language.md` § 8 may appear here.

| Axis | This product | Rationale |
|---|---|---|
| Accent hue | teal 191 | Engineering palette shared with the CI brand; verdicts use Fluent status colours |
| Default theme | System preference with a saved user choice | Tables, indexes and logs are read for long stretches |
| Layout topology | navigator + tabbed work surface + operations drawer | Snapshot records are tabs of one project, not routes; no inspector column |
| Panel behavior | responsive grid and temporary drawer | The reader opens the log on demand and returns to the trigger on close |

## Ownership boundary — what `sync-ui` overwrites

`sync-ui` is retired. The dashboard owns the React source under
`site/src/`, including its brand ramp and layout. The upstream boundary
is the packaged chart integrations and conformance command:

```
site/vendor/ui/molcrafts-ui-0.2.0-alpha.0.tgz
site/vendor/ui/molcrafts-ui-vega-*.tgz
site/vendor/ui/molcrafts-ui-vega-lite-*.tgz
site/vendor/ui/molcrafts-ui-conformance-*.tgz
site/vendor/ui/provenance.json
```

Fix a package defect in `molcrafts-ui`, then update the final
archives, provenance and lockfile together. `npm run verify:ui` checks
the installed code against those archives.

This was learned the hard way. The ScrollArea overflow was first patched
in `components/ui/scroll-area.tsx`, typechecked clean, and was gone by the end
of the same build.

## Known debt

Everything below is blocked on something this session could not reach, or is
a toolchain decision rather than a fix.

| Item | Stage | Severity |
|---|---|---|
| Hover and transition appearance still need visual review. Browser tests cover keyboard focus, chart marks, data colours and theme changes | — | 🟡 |
| No screenshot baselines on the shell or the product components | — | 🟡 |

Cleared on 2026-09-20: bundled fonts, the four unused tokens, the dark-theme
toggle, `ruff format` drift, the stale `site/public/data` (fixed at the
source — development serves the data directory directly), and the missing test
runner. The destructive-red contrast was closed as an upstream property, not
a product defect; see the token layer above.

## Tests

`site/tests/lib/` and `site/tests/plugins/` run with **`@rstest/core`** — the unit
test toolchain is Rspack-family only, so not vitest. TypeScript resolves the application’s `@/` imports from `tsconfig.json`.

Unit tests cover the payload readers, the record summaries,
URL state, `openRecord`, and the record → tab resolution. Playwright
exercises the rendered dashboard in both themes, and the conformance
command checks the static clauses. The cases worth
keeping are the ones real data caught — a series must stay inside one
profile, a producer that publishes no number must not be charted, and
coverage must not be scored as pass or fail.

<!-- mol:ui:end -->
