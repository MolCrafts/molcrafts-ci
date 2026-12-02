import assert from "node:assert/strict";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { campaignData } from "../fixtures/campaign-data";
import { entry } from "../fixtures/index-entry";
import { accessibilityViolations } from "./axe";
import { contrast } from "./contrast";
import { inspectError } from "./error-bar";

function ratio(a: string | undefined, b: string | undefined) {
  const channels = (s: string | undefined) => {
    const values = s?.match(/[\d.]+/g)?.map(Number);
    assert(values && values.length >= 3, `Invalid color ${s}`);
    return values;
  };
  return contrast(channels(a), channels(b));
}
const text = [
  "colorBrandForeground1",
  "colorBrandForeground2",
  "colorBrandForeground2Hover",
  "colorBrandForeground2Pressed",
  "colorBrandForegroundLink",
  "colorBrandForegroundLinkHover",
  "colorBrandForegroundLinkPressed",
  "colorBrandForegroundLinkSelected",
];
const indicators = ["colorCompoundBrandStroke", "colorStrokeFocus2"];
const surfaces = ["colorNeutralBackground1", "colorNeutralBackground2", "colorNeutralBackground3"];
const fills = ["colorBrandBackground", "colorBrandBackgroundHover", "colorBrandBackgroundPressed"];

for (const mode of ["light", "dark"] as const) {
  async function prepare(page: Page) {
    await page.setViewportSize(
      mode === "light" ? { width: 1440, height: 900 } : { width: 2560, height: 1291 },
    );
    await page.emulateMedia({ colorScheme: mode });
  }
  test(`Frames 01/07 C5.3 C5.8 C8.7 C2.3 C2.7 C4.4 brand, app bar and shared frame in ${mode}`, async ({
    page,
  }) => {
    await prepare(page);
    await page.goto("/#/molrs/overview");
    const bar = page.getByRole("banner");
    const ops = bar.getByRole("button", { name: /^Operations log/ }),
      theme = bar.getByRole("button", { name: /^Theme/ });
    const profile = bar.getByRole("combobox", { name: "Build profile" });
    await expect(profile).toBeVisible();
    const modifier = await page.evaluate(() =>
      /Mac|iPhone|iPad/.test(navigator.platform) ? "Option" : "Alt",
    );
    await expect(ops).toHaveAccessibleName(`Operations log (${modifier}+Shift+L)`);
    await expect(theme).toHaveAccessibleName(`Theme (${modifier}+Shift+T)`);
    const [pf, ob, tb] = await Promise.all([
      profile.boundingBox(),
      ops.boundingBox(),
      theme.boundingBox(),
    ]);
    assert(pf && ob && tb);
    expect(pf.x + pf.width).toBeLessThanOrEqual(ob.x);
    expect(ob.x + ob.width).toBeLessThanOrEqual(tb.x);
    for (const button of [ops, theme]) {
      const name = await button.getAttribute("aria-label");
      assert(name);
      await button.hover();
      await expect(page.getByRole("tooltip", { name })).toBeVisible();
      expect(await button.innerText()).toBe("");
      const box = await button.boundingBox();
      assert(box);
      expect(Math.min(box.width, box.height)).toBeGreaterThanOrEqual(24);
    }
    await page.keyboard.press("Alt+Shift+t");
    await expect(page.getByRole("menuitemradio")).toHaveText(["System", "Light", "Dark"]);
    await expect(page.getByRole("menuitemradio", { name: "System" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
    await page.keyboard.press("Escape");
    await expect(bar.getByRole("combobox", { name: "Build profile" })).toBeVisible();
    await expect(bar).toHaveCSS("height", "40px");
    const title = bar.getByRole("heading", { name: "MolCrafts CI", level: 1 });
    const mark = title.getByRole("img", { name: "MolCrafts CI" });
    await expect(bar).not.toContainText("MolCrafts CI");
    await expect(title).toHaveText("");
    await mark.hover();
    await expect(page.getByRole("tooltip", { name: "MolCrafts CI" })).toBeVisible();
    const nav = page.getByRole("navigation", { name: "Projects" });
    const navBox = await nav.boundingBox();
    assert(navBox);
    expect(navBox.width).toBe(216);
    const other = nav.getByRole("button", { name: "molpy", exact: true });
    const resting = await other.evaluate((el) => getComputedStyle(el).backgroundColor);
    await expect(nav).toHaveCSS("background-color", resting);
    const panel = page.getByRole("tabpanel");
    const frame = await panel.boundingBox();
    assert(frame);
    expect(frame.x).toBe(240);
    expect(frame.width).toBe(1176);
    for (const tab of await page
      .getByRole("tablist", { name: "Record views" })
      .getByRole("tab")
      .all()) {
      const label = (await tab.innerText()).trim();
      expect(label.length).toBeGreaterThan(0);
      await expect(tab).toHaveAccessibleName(label);
    }
    await page.getByRole("tab", { name: "Benchmark", exact: true }).click();
    await expect(panel.getByText("Mean time (ns)", { exact: true })).toBeVisible();
    const detailFrame = await panel.boundingBox();
    assert(detailFrame);
    expect([detailFrame.x, detailFrame.y, detailFrame.width]).toEqual([
      frame.x,
      frame.y,
      frame.width,
    ]);
    await other.click();
    await expect(bar.getByRole("combobox", { name: "Build profile" })).toHaveCount(0);
    await expect(bar).toHaveCSS("height", "40px");
    const provider = page.locator("body");
    const colors = await provider.evaluate(
      (el, names) => {
        const probe = document.createElement("span");
        el.append(probe);
        const values = Object.fromEntries(
          names.map((name) => {
            probe.style.color = `var(--${name})`;
            return [name, getComputedStyle(probe).color];
          }),
        );
        probe.remove();
        return values;
      },
      [...text, ...indicators, ...surfaces, ...fills, "colorNeutralForegroundOnBrand"],
    );
    const rows: Record<string, number[]> = {};
    for (const token of [...text, ...indicators]) {
      rows[token] = surfaces.map((bg) => ratio(colors[token], colors[bg]));
      expect(Math.min(...rows[token]), token).toBeGreaterThanOrEqual(
        indicators.includes(token) ? 3 : 4.5,
      );
    }
    rows.onBrand = fills.map((bg) => ratio(colors.colorNeutralForegroundOnBrand, colors[bg]));
    expect(Math.min(...rows.onBrand)).toBeGreaterThanOrEqual(4.5);
  });
  test(`Frames 02 and 04, C5.1 C5.2 C5.8 fields and drawer commands in ${mode}`, async ({
    page,
  }) => {
    await prepare(page);
    await page.goto("/#/molrs/benchmark");
    for (const label of ["Build profile", "Published generation"]) {
      const field = page.getByRole("combobox", { name: label });
      await expect(field).toBeVisible();
      await expect(field).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
      await expect(field).toHaveCSS("border-top-color", "rgba(0, 0, 0, 0)");
      await expect(field).toHaveCSS("border-right-color", "rgba(0, 0, 0, 0)");
      await expect(field).not.toHaveCSS("border-bottom-color", "rgba(0, 0, 0, 0)");
      await expect(field).toHaveCSS("border-bottom-width", "1px");
    }
    const run = page.getByRole("link", { name: "Open workflow run", exact: true });
    await expect(run).toBeVisible();
    await page.keyboard.press("Tab");
    await run.focus();
    await expect(
      page.getByRole("tooltip", { name: "Open workflow run", exact: true }),
    ).toBeVisible();
    const runBox = await run.boundingBox();
    assert(runBox);
    expect(Math.min(runBox.height, runBox.width)).toBeGreaterThanOrEqual(24);
    await page.keyboard.press("Alt+Shift+l");
    const drawer = page.getByRole("dialog", { name: "Operations log" });
    const close = drawer.getByRole("button", { name: "Close log (Escape)", exact: true });
    await expect(close).toBeVisible();
    await close.hover();
    await expect(
      page.getByRole("tooltip", { name: "Close log (Escape)", exact: true }),
    ).toBeVisible();
    const closeBox = await close.boundingBox();
    assert(closeBox);
    expect(Math.min(closeBox.height, closeBox.width)).toBeGreaterThanOrEqual(24);
    await close.click();
    await expect(drawer).toBeHidden();
  });
  test(`C5.5 C7.1 coverage numbers and thresholds in ${mode}`, async ({ page }) => {
    await prepare(page);
    await page.goto("/#/molcrafts-ci/conv");
    const table = page.getByRole("table", { name: "Coverage by file" });
    const header = table.getByRole("columnheader", { name: "Untested lines" });
    await expect(header).toBeVisible();
    const cell = table.getByRole("row").nth(1).getByRole("cell").last();
    const rightEdge = (el: Element) => {
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      const range = document.createRange();
      let right = 0;
      for (let n = walker.nextNode(); n; n = walker.nextNode()) {
        range.selectNodeContents(n);
        for (const rect of range.getClientRects())
          if (rect.width) right = Math.max(right, rect.right);
      }
      return right;
    };
    expect(await cell.evaluate(rightEdge)).toBeCloseTo(await header.evaluate(rightEdge), 0);
    await expect(cell).toHaveCSS("font-variant-numeric", "tabular-nums");
    await expect(
      table.getByRole("progressbar", { name: "Coverage: 70% to under 85%" }),
    ).toBeVisible();
    await expect(table.getByRole("progressbar", { name: "Coverage: 85% or higher" })).toBeVisible();
  });
  test(`C7.3 C8.1 project, log and filtered operations emptiness in ${mode}`, async ({ page }) => {
    await prepare(page);
    const url = "**/data/index-listing.json";
    await page.route(url, (r) => r.fulfill({ json: { indexes: [], published: {} } }));
    await page.goto("/");
    const title = page.getByText("No projects yet", { exact: true });
    await expect(title).toBeVisible();
    const start = await title.boundingBox();
    assert(start);
    expect(await accessibilityViolations(page)).toEqual([]);
    await page.getByRole("button", { name: "Operations log" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog.getByText("No operations yet", { exact: true })).toBeVisible();
    expect(await accessibilityViolations(page)).toEqual([]);
    await dialog.getByRole("tab", { name: /Problems/ }).click();
    await expect(dialog.getByText("No matches for Problems.", { exact: true })).toBeVisible();
    expect(await accessibilityViolations(page)).toEqual([]);
    await dialog.getByRole("button", { name: "Clear filter" }).click();
    await expect(dialog.getByRole("tab", { name: /^Log/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    await dialog.getByRole("button", { name: "Close log" }).click();
    await page.unroute(url);
    await page.getByRole("button", { name: "Refresh projects" }).click();
    await expect(page.getByRole("table", { name: "Records" })).toBeVisible();
    const fact = await page.getByRole("term").first().boundingBox();
    assert(fact);
    expect(fact.x).toBe(start.x);
  });
  test(`C7.3 C8.1 clearing the untested lines filter in ${mode}`, async ({ page }) => {
    await prepare(page);
    await page.route("**/snapshots/**/coverage/**/*.json", (r) =>
      r.fulfill({
        json: {
          payload: {
            totals: { lines: 100 },
            files: [{ path: "ci.py", lines: 100, uncovered: [] }],
          },
        },
      }),
    );
    await page.goto("/#/molcrafts-ci/conv");
    await expect(page.getByText("No matches for untested lines.", { exact: true })).toBeVisible();
    expect(await accessibilityViolations(page)).toEqual([]);
    await page.getByRole("button", { name: "Clear filter" }).click();
    await expect(
      page.getByRole("table", { name: "Coverage by file" }).getByText("ci.py"),
    ).toBeVisible();
  });
  for (const kind of ["index", "record index", "snapshot"] as const) {
    test(`C7.4 C8.1 discloses and recovers the ${kind} error in ${mode}`, async ({ page }) => {
      await prepare(page);
      const url =
        kind === "index"
          ? "**/data/index-listing.json"
          : kind === "record index"
            ? "**/index/molcrafts-ci/tests.jsonl"
            : "**/snapshots/molcrafts-ci/tests/**/*.json";
      await page.route(url, (r) => r.fulfill({ status: 503 }));
      await page.goto("/#/molcrafts-ci/overview");
      const alert = page.getByRole("alert");
      await expect(alert).toHaveCount(1);
      await expect(alert.getByText(/503/)).toBeHidden();
      await page.getByRole("button", { name: /^Operations log/ }).click();
      const drawer = page.getByRole("dialog", { name: "Operations log" });
      await drawer.getByRole("tab", { name: /Problems/ }).click();
      await expect(page.getByRole("alert")).toHaveCount(1);
      if (kind === "index") {
        await drawer.getByRole("button", { name: "Return to project" }).click();
      } else {
        await drawer.getByRole("link", { name: "Tests", exact: true }).click();
        await expect(page.getByRole("tabpanel", { name: "Tests" })).toBeVisible();
        await inspectError(
          alert,
          kind === "record index"
            ? "Could not load the tests index."
            : "Could not load the tests record.",
        );
        await expect(alert.getByText(/503/)).toBeVisible();
        await page.getByRole("tab", { name: "Overview", exact: true }).click();
      }

      const object = {
        index: "project index",
        "record index": "tests index",
        snapshot: "tests record",
      }[kind];
      await inspectError(alert, `Could not load the ${object}.`);
      await expect(alert.getByText(/503/)).toBeVisible();
      expect(await accessibilityViolations(page)).toEqual([]);
      await page.unroute(url);
      await page
        .getByRole("button", {
          name: kind === "index" ? "Refresh projects" : "Refresh records",
          exact: true,
        })
        .click();
      await expect(
        page
          .getByRole("table", { name: "Records" })
          .getByRole("link", { name: "Tests", exact: true }),
      ).toBeVisible();
      await expect(alert).toHaveCount(0);
    });
  }
  test(`Frame 03 C7.1 C8.1 scientific results and evidence in ${mode}`, async ({ page }) => {
    await prepare(page);
    await campaignData(page);
    await page.goto("/#/atomiverse/benchmark");
    await expect(page.getByRole("table").getByText("Failed", { exact: true })).toBeVisible();
    const hardware = page
      .getByRole("heading", { name: "Hardware H1", exact: true })
      .locator("..")
      .locator("dl");
    await expect(hardware).toBeVisible();
    const box = await hardware.boundingBox();
    assert(box);
    expect(box.width).toBeLessThanOrEqual(768);
    expect(await accessibilityViolations(page)).toEqual([]);
    await page.getByRole("button", { name: "Actual environment and protocol" }).click();
    await expect(page.getByText(/"SLURM_JOB_ID"/)).toBeVisible();
    expect(await accessibilityViolations(page)).toEqual([]);
  });
}

async function expectEightLineScroll(diagnostic: Locator) {
  const geometry = await diagnostic.evaluate((text) => {
    let scroll: Element | null = text;
    while (scroll && getComputedStyle(scroll).overflowY !== "auto") scroll = scroll.parentElement;
    if (!scroll) throw new Error("Missing scrollable diagnostics");
    const lineHeight = parseFloat(getComputedStyle(text).lineHeight);
    scroll.scrollTop = scroll.scrollHeight;
    return {
      lines: scroll.clientHeight / lineHeight,
      scrollsVertically:
        scroll.scrollTop > 0 && scroll.scrollTop + scroll.clientHeight >= scroll.scrollHeight - 1,
      fitsHorizontally: scroll.scrollWidth <= scroll.clientWidth,
    };
  });
  expect(geometry.lines).toBeCloseTo(8, 0);
  expect(geometry.scrollsVertically).toBe(true);
  expect(geometry.fitsHorizontally).toBe(true);
}

test("C7.4 a 60-line project-index diagnostic scrolls inside eight lines", async ({ page }) => {
  const lines = Array.from({ length: 60 }, (_, i) => `invalid path line ${i + 1}`);
  await page.route("**/data/index-listing.json", (route) =>
    route.fulfill({ json: { indexes: [lines.join("\n")], published: {} } }),
  );
  await page.goto("/");
  const bar = page.getByRole("alert");
  await inspectError(bar, "Could not load the project index.");
  const diagnostic = bar.getByRole("code");
  expect(await diagnostic.innerText()).toBe(`Invalid published index path: ${lines.join("\n")}`);
  await expectEightLineScroll(diagnostic);
});

test("C7.4 a long error sentence and diagnostic wrap within the bar at 390px", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 900 });
  const record = "long-running-scientific-benchmark-validation";
  await page.route("**/data/index-listing.json", (route) =>
    route.fulfill({
      json: {
        indexes: [`index/molcrafts-ci/${record}.jsonl`],
        published: {},
      },
    }),
  );
  const longToken = "x".repeat(900);
  const path = `snapshots/molcrafts-ci/${record}/1/${longToken}.json`;
  await page.route(`**/index/molcrafts-ci/${record}.jsonl`, (route) =>
    route.fulfill({ body: JSON.stringify(entry({ record, path })) }),
  );
  await page.route(`**/data/${path}`, (route) => route.fulfill({ status: 503 }));
  await page.goto("/#/molcrafts-ci/overview");
  const bar = page.getByRole("alert");
  await inspectError(bar, `Could not load the ${record} record.`, true);
  const diagnostic = bar.getByRole("code");
  await expect(diagnostic).toContainText(longToken);
  await expectEightLineScroll(diagnostic);
  const bounds = await bar.boundingBox();
  assert(bounds);
  expect(bounds.x + bounds.width).toBeLessThanOrEqual(390);
  const details = bar.getByRole("button", { name: "Details" });
  await details.press("Space");
  await expect(details).toHaveAttribute("aria-expanded", "false");
  await expect(details).toBeFocused();
});

test("C7.4 the chart discloses a renderer failure and refreshes from the records panel", async ({
  page,
}) => {
  await page.setViewportSize({ width: 2560, height: 1291 });
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/#/molcrafts-ci/tests");
  await expect(page.getByRole("combobox", { name: "Published generation" })).toBeVisible();
  const scripts = /\.js(?:\?|$)/;
  await page.route(scripts, (route) => route.abort("failed"));
  await page.getByRole("tab", { name: "Overview", exact: true }).click();
  const figure = page.getByRole("figure", { name: "Record measurement history" }).first();
  const bar = figure.getByRole("alert");
  await inspectError(bar, "Could not display Record measurement history.");
  await expect(bar.getByText(/Loading chunk/)).toBeVisible();
  await page.unroute(scripts);
  await page.getByRole("button", { name: "Refresh records" }).click();
  await expect(figure.locator("svg.marks")).toBeVisible();
  await expect(bar).toHaveCount(0);
});
