import assert from "node:assert/strict";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { accessibilityViolations, settleAnimations } from "./axe";
import { svgMarkContrast } from "./contrast";
import { expectTheme, selectTheme } from "./theme";

const overview = "/#/molcrafts-ci/overview";
const records = (page: Page) => page.getByRole("table", { name: "Records" });
const history = (page: Page) => page.getByRole("combobox", { name: "Published generation" });

const chart = (page: Page) =>
  page.getByRole("figure", { name: "Record measurement history" }).first();

test("C5.5 C5.1 C7.1 records show verdict text and open a shareable generation", async ({
  page,
}) => {
  await page.goto(overview);
  const table = records(page);
  await expect(
    table.getByRole("row", { name: /^Tests / }).getByRole("cell", { name: "Passed", exact: true }),
  ).toBeVisible();
  const coverage = table.getByRole("row", { name: /^Coverage / });
  await expect(coverage.getByRole("cell", { name: "No verdict" })).toBeVisible();
  await coverage.getByRole("link", { name: "Coverage" }).click();
  await expect(page.getByRole("tabpanel", { name: "Coverage" })).toBeVisible();
  await expect(page.getByRole("table", { name: "Coverage by file" })).toBeVisible();
  const picker = history(page);
  await picker.selectOption({ index: 1 });
  const generation = await picker.inputValue();
  await expect(page).toHaveURL(new RegExp(`#/molcrafts-ci/conv\\?snapshot=${generation}$`));
  await page.reload();
  await expect(history(page)).toHaveValue(generation);
});

test("C8.3 operations log restores focus on close and opens the chosen generation", async ({
  page,
}) => {
  await page.goto(overview);
  const trigger = page.getByRole("button", { name: "Operations log" });
  await trigger.click();
  const log = page.getByRole("dialog", { name: "Operations log" });
  // The non-modal operations drawer leaves the work surface available.
  const surface = page.locator("main");
  expect(
    await surface.evaluate((main) => {
      const box = main.getBoundingClientRect();
      const layers = document.elementsFromPoint(box.left + 12, box.top + 12);
      return layers.findIndex((element) => main.contains(element));
    }),
  ).toBe(0);
  await expect(log).toHaveCSS("width", "620px");
  await log.getByRole("tab", { name: /Problems/ }).click();
  await expect(log.getByText("No matches for Problems.")).toBeVisible();
  await page.setViewportSize({ width: 480, height: 900 });
  await settleAnimations(page);
  const drawer = await log.boundingBox();
  assert(drawer);
  expect(drawer.x).toBeGreaterThanOrEqual(0);
  expect(drawer.x + drawer.width).toBeLessThanOrEqual(480);
  await page.keyboard.press("Escape");
  await expect(log).toBeHidden();
  await expect(trigger).toBeFocused();

  await page.keyboard.press("Enter");
  await log.getByRole("button", { name: "Close log" }).click();
  await expect(log).toBeHidden();
  await expect(trigger).toBeFocused();

  await page.keyboard.press("Enter");
  await log.getByRole("tab", { name: /^Log/ }).click();
  await log.getByRole("link", { name: "coverage-linux-x86_64-7e807d748372", exact: true }).click();
  await expect(log).toBeHidden();
  await expect(page.getByRole("tabpanel", { name: "Coverage" })).toBeVisible();
  await expect(history(page)).toHaveValue("coverage-linux-x86_64-7e807d748372");
});

test("C7.4 C5.1 C8.4 a record shows the original body failure without refetching its index or snapshot", async ({
  page,
}) => {
  let indexReads = 0;
  const bodyReads = new Map<string, number>();
  await page.route("**/data/index/molcrafts-ci/tests.jsonl", (route) => {
    indexReads++;
    return route.continue();
  });
  await page.route("**/data/snapshots/molcrafts-ci/tests/**/*.json", (route) => {
    const url = route.request().url();
    bodyReads.set(url, (bodyReads.get(url) ?? 0) + 1);
    return route.fulfill({ status: 503, body: "Unavailable" });
  });
  await page.goto(overview);
  const message = page.getByRole("alert");
  await expect(message).toContainText("Could not load the tests record.");
  await expect(records(page).getByText("Body unavailable")).toBeVisible();
  await expect(page.getByRole("listitem").getByText("Body unavailable")).toBeVisible();
  await message.getByText("Details").click();
  await expect(message.getByText(/503/)).toBeVisible();
  await page.getByRole("tab", { name: "Tests", exact: true }).click();
  await expect(page.getByRole("button", { name: "Refresh tests record" })).toBeVisible();
  expect(indexReads).toBe(1);
  expect([...bodyReads.values()]).not.toHaveLength(0);
  expect(new Set(bodyReads.values())).toEqual(new Set([1]));
  await page.unroute("**/data/snapshots/molcrafts-ci/tests/**/*.json");
  await page.getByRole("button", { name: "Refresh tests record" }).click();
  await expect(page.getByText("Passed", { exact: true })).toBeVisible();
});

test("C2.1 C2.3 one themed dashboard follows the OS until an explicit choice persists", async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto(overview);
  const surface = page.getByRole("main", { name: "CI records" });
  await expect(surface).toHaveCSS("color-scheme", "light");
  await expect(surface).toHaveCSS("color", "rgb(36, 36, 36)");
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(surface).toHaveCSS("color-scheme", "dark");
  await expect(surface).toHaveCSS("color", "rgb(255, 255, 255)");
  await selectTheme(page, "Light");
  await page.emulateMedia({ colorScheme: "light" });
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(surface).toHaveCSS("color-scheme", "light");
  await expect(surface).toHaveCSS("color", "rgb(36, 36, 36)");
  await page.reload();
  await expectTheme(page, "Light");
  await expect(surface).toHaveCSS("color-scheme", "light");
  await expect(surface).toHaveCSS("color", "rgb(36, 36, 36)");
  await selectTheme(page, "System");
  await expect(surface).toHaveCSS("color-scheme", "dark");
  await page.reload();
  await expectTheme(page, "System");
});

test("C9.1 C9.2 C9.3 chart chrome follows the theme and measured and failed generations retain their colors", async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/#/molpy/overview");
  const suite = page
    .getByRole("listitem")
    .filter({ has: page.getByRole("link", { name: "Tests", exact: true }) })
    .getByRole("figure");
  await expect(suite).toHaveAttribute("data-chart-state", "ready");
  await expect(suite).toHaveAccessibleDescription(/failed/);
  const svg = suite.locator("svg");
  const line = svg.locator(".mark-line path");
  const points = svg.locator(".mark-symbol path");
  const encodings = () =>
    points.evaluateAll((nodes) =>
      nodes.map((node) => ({
        value: node.getAttribute("aria-label"),
        fill: node.getAttribute("fill"),
        size: node.getAttribute("d"),
      })),
    );
  await expect(svg).toHaveCSS("background-color", "rgb(255, 255, 255)");
  expect(await svgMarkContrast(suite)).toBeGreaterThanOrEqual(3);
  const before = await encodings();
  expect(before).toHaveLength(12);
  const regular = before.find((mark) => !mark.value?.includes("failed"));
  const failed = before.find((mark) => mark.value?.includes("failed"));
  assert(regular?.fill && failed?.fill);
  expect(failed.fill).not.toEqual(regular.fill);
  await expect(line).toHaveAttribute("stroke", regular.fill);
  await selectTheme(page, "Dark");
  await expect(svg).toHaveCSS("background-color", "rgb(41, 41, 41)");
  expect(await svgMarkContrast(suite)).toBeGreaterThanOrEqual(3);
  await expect(points.first()).toHaveAttribute("stroke", "rgb(41, 41, 41)");
  expect(await encodings()).toEqual(before);
  await expect(line).toHaveAttribute("stroke", regular.fill);
});

for (const mode of ["light", "dark"] as const) {
  test(`C8.1 the populated overview and record detail pass WCAG 2.1 AA in ${mode} mode`, async ({
    page,
  }, info) => {
    await page.setViewportSize(
      mode === "light" ? { width: 1440, height: 900 } : { width: 2560, height: 1291 },
    );
    await page.emulateMedia({ colorScheme: mode });
    await page.goto(overview);
    await expect(chart(page)).toHaveAttribute("data-chart-state", "ready");
    expect(await accessibilityViolations(page)).toEqual([]);
    const screenshot = info.outputPath(`overview-${mode}.png`);
    await page.screenshot({ fullPage: true, path: screenshot });
    await info.attach(`Overview (${mode})`, { path: screenshot, contentType: "image/png" });
    await page.getByRole("button", { name: "Operations log" }).click();
    const log = page.getByRole("dialog", { name: "Operations log" });
    await expect(log).toBeVisible();
    expect(await accessibilityViolations(page)).toEqual([]);
    await log.getByRole("button", { name: "Close log" }).click();
    await records(page).getByRole("link", { name: "Coverage" }).click();
    await expect(page.getByRole("table", { name: "Coverage by file" })).toBeVisible();
    expect(await accessibilityViolations(page)).toEqual([]);
  });
}

async function expectVisibleFocus(control: Locator) {
  await expect(control).toBeFocused();
  await expect
    .poll(() =>
      control.evaluate((node) => {
        const ring = getComputedStyle(node);
        const after = getComputedStyle(node, "::after");
        return (
          node.matches(":focus-visible") &&
          ((ring.textDecorationLine === "underline" && ring.textDecorationStyle === "double") ||
            (ring.outlineStyle === "solid" && parseFloat(ring.outlineWidth) > 0) ||
            (after.borderTopStyle === "solid" && parseFloat(after.borderTopWidth) > 0))
        );
      }),
    )
    .toBe(true);
}

test("C8.2 keyboard users can reach a record and change its generation with visible focus", async ({
  page,
}) => {
  await page.goto(overview);
  const record = records(page).getByRole("link", { name: "Tests", exact: true });
  await expect(record).toBeVisible();
  for (let step = 0; step < 20; step++) {
    await page.keyboard.press("Tab");
    if (await record.evaluate((node) => node === document.activeElement)) break;
  }
  await expectVisibleFocus(record);
  await page.keyboard.press("Enter");
  const picker = history(page);
  await expect(picker).toBeVisible();
  await expectVisibleFocus(page.getByRole("tab", { name: "Tests", exact: true }));
  await page.keyboard.press("Tab");
  await expectVisibleFocus(page.getByRole("button", { name: "Refresh tests record" }));
  await page.keyboard.press("Tab");
  await expect(picker).toBeFocused();
  const initial = await picker.inputValue();
  // Type-ahead: a closed native select takes the next option whose label
  // starts with the typed character on every platform; macOS Chromium
  // answers an arrow key by opening the popup instead.
  const next = (await picker.locator("option").nth(1).textContent()) ?? "";
  await page.keyboard.type(next.charAt(0));
  await expect(picker).not.toHaveValue(initial);
  await expect(page).toHaveURL(/snapshot=tests-/);
});

test("C4.3 records remain reachable at the layout viewport of 200% zoom", async ({ page }) => {
  // A 1280 × 800 desktop at 200% has 640 × 400 CSS pixels.
  await page.setViewportSize({ width: 640, height: 400 });
  await page.goto(overview);
  await expect(chart(page)).toHaveAttribute("data-chart-state", "ready");
  const overflowsPage = () =>
    page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
  expect(await overflowsPage()).toBe(false);
  await records(page).getByRole("link", { name: "Coverage" }).click();
  await expect(history(page)).toBeVisible();
  await expect(page.getByRole("table", { name: "Coverage by file" })).toBeVisible();
  expect(await overflowsPage()).toBe(false);
});

test("a link to a generation that is gone says so and offers the latest", async ({ page }) => {
  await page.goto("/#/molcrafts-ci/tests?snapshot=tests-gone");
  await expect(page.getByText("Generation tests-gone is not published")).toBeVisible();
  await page.getByRole("button", { name: "Open the latest" }).click();
  await expect(page.getByLabel("Published generation")).toBeVisible();
  await expect(page).not.toHaveURL(/snapshot=/);
});

test("C5.1 build profile selects the matching benchmark generation", async ({ page }) => {
  await page.goto("/#/molrs/benchmark");
  const profile = page.getByRole("combobox", { name: "Build profile" });
  await expect(profile).toHaveValue("");
  for (const machine of ["linux-x86_64", "macos-aarch64"]) {
    await profile.selectOption(machine);
    await expect(
      page.getByRole("tabpanel", { name: "Benchmark" }).getByText(machine, { exact: true }),
    ).toBeVisible();
    await expect(history(page)).toHaveValue(new RegExp(`^benchmark-${machine.length}-${machine}-`));
    await expect(page).toHaveURL(new RegExp(`profile=${machine}`));
  }
});

test("C7.4 C5.4 C8.4 project navigation and an unavailable index", async ({ page }) => {
  await page.goto(overview);
  await page
    .getByRole("navigation", { name: "Projects" })
    .getByRole("button", { name: "molrs" })
    .click();
  await expect(page).toHaveURL(/#\/molrs/);
  await expect(page.getByRole("tab", { name: "Overview", exact: true })).toBeVisible();
  await page.route("**/data/index-listing.json", (route) => route.abort());
  await page.reload();
  await expect(page.getByText("Could not load the project index.", { exact: true })).toBeVisible();
  const reload = page
    .getByRole("navigation", { name: "Projects" })
    .getByRole("button", { name: "Refresh projects" });
  await page.unroute("**/data/index-listing.json");
  await reload.click();
  await expect(records(page)).toBeVisible();
});

function textBox(element: Element) {
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
  const text = walker.nextNode();
  if (!text) throw new Error("Expected visible text");
  const range = document.createRange();
  range.setStart(text, 0);
  let last = text;
  for (let next = walker.nextNode(); next; next = walker.nextNode()) last = next;
  range.setEnd(last, last.textContent?.length ?? 0);
  const { left, right } = range.getBoundingClientRect();
  return { left, right };
}

for (const width of [480, 1440]) {
  test(`C4.3 record names and history measurements align at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/#/molpy/overview");
    const table = records(page);
    const buttons = table
      .getByRole("row")
      .getByRole("cell")
      .filter({ has: page.getByRole("link", { name: /^(Tests|Coverage|Regression|Benchmark)$/ }) })
      .getByRole("link");
    await expect(buttons).toHaveCount(4);
    const heading =
      width === 480
        ? table.getByRole("cell").first().getByText("Record", { exact: true })
        : table.getByRole("columnheader", { name: "Record", exact: true });
    const edge = (await heading.evaluate(textBox)).left;
    for (const button of await buttons.all()) {
      expect((await button.evaluate(textBox)).left).toBeCloseTo(edge, 0);
    }

    const cards = page.getByRole("listitem").filter({ has: page.getByRole("figure") });
    await expect(cards).toHaveCount(4);
    await expect(cards.getByLabel("−0.45 ns (improved)", { exact: true })).toBeVisible();
    for (const card of await cards.all()) {
      const bounds = await card.boundingBox();
      assert(bounds);
      const name = await card.getByRole("link").evaluate(textBox);
      const delta = await card.getByLabel(/\((improved|regressed)\)$/).evaluate(textBox);
      const inset = name.left - bounds.x;
      expect(inset).toBeGreaterThanOrEqual(16);
      expect(bounds.x + bounds.width - delta.right).toBeCloseTo(inset, 0);
    }
  });
}

async function expectTextToFit(element: Locator) {
  const overflow = await element.evaluateAll((elements) => {
    const failures: string[] = [];
    for (const el of elements) {
      const box = el.getBoundingClientRect();
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      const range = document.createRange();
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        range.selectNodeContents(node);
        for (const rect of range.getClientRects()) {
          if (
            rect.left < box.left - 1 ||
            rect.top < box.top - 1 ||
            rect.right > box.right + 1 ||
            rect.bottom > box.bottom + 1
          ) {
            failures.push(node.textContent ?? "");
          }
        }
      }
    }
    return failures;
  });
  expect(overflow).toEqual([]);
}

test("C4.3 C7.1 all six record fields fit at 480px and verdicts stay inside their badges", async ({
  page,
}) => {
  await page.setViewportSize({ width: 480, height: 900 });
  await page.goto(overview);
  const table = records(page);
  const rows = table.getByRole("row").filter({ has: page.getByRole("cell") });
  await expect(rows).toHaveCount(2);
  for (const row of await rows.all()) {
    const cells = row.getByRole("cell");
    await expect(cells).toHaveCount(6);
    for (const [i, label] of [
      "Record",
      "Status",
      "Reading",
      "Commit",
      "Run",
      "Published",
    ].entries()) {
      const cell = cells.nth(i);
      await expect(
        cell.locator(":scope > span[aria-hidden=true]").filter({ hasText: label }),
      ).toBeVisible();
      const box = await cell.boundingBox();
      assert(box);
      expect(box.x).toBeGreaterThanOrEqual(0);
      expect(box.x + box.width).toBeLessThanOrEqual(480);
    }
    await expectTextToFit(cells);
    const badge = cells.nth(1).getByText(/^(Passed|No verdict)$/);
    await expect(badge).toBeVisible();
    await expectTextToFit(badge);
    const status = await badge.boundingBox();
    const name = await cells.first().getByRole("link").boundingBox();
    assert(status && name);
    expect(status.y + status.height / 2).toBeCloseTo(name.y + name.height / 2, 0);
    const reading = cells.nth(2);
    const lines = await reading.evaluate((el) => {
      const range = document.createRange();
      const value = el.lastChild;
      if (!value) throw new Error("Missing record reading");
      range.selectNodeContents(value);
      return range.getClientRects().length;
    });
    expect(lines).toBe(1);
  }
});

function readTheme(element: Element) {
  const style = getComputedStyle(element);
  return {
    font: style.fontFamily,
    color: style.color,
    background: style.backgroundColor,
    brand: style.getPropertyValue("--colorBrandBackground").trim(),
  };
}

test("C3.7 the document, bare elements and portaled operations text follow the root theme", async ({
  page,
}) => {
  await page.route("**/data/index-listing.json", (route) =>
    route.fulfill({ json: { indexes: [], published: {} } }),
  );
  await page.emulateMedia({ colorScheme: "light" });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await expect(page.getByText("No projects yet")).toBeVisible();

  for (const mode of ["light", "dark"] as const) {
    if (mode === "dark") {
      await page.setViewportSize({ width: 2560, height: 1291 });
      await selectTheme(page, "Dark");
    }
    const root = page.locator("#root > *");
    await expect(root).toHaveCSS("color-scheme", mode);
    const theme = await root.evaluate(readTheme);
    expect(theme.font).toContain("Segoe UI");
    expect(theme.brand).not.toBe("");
    expect(theme.background).toBe(mode === "light" ? "rgb(255, 255, 255)" : "rgb(41, 41, 41)");
    expect(await page.locator("body").evaluate(readTheme)).toEqual(theme);

    const reset = await page.evaluate(() => {
      const probe = document.createElement("div");
      document.body.append(probe);
      function add(tag: string, parent: HTMLElement = probe) {
        return parent.appendChild(document.createElement(tag));
      }
      const base = getComputedStyle(probe);
      const lists = ["ol", "ul", "menu"].map((tag) => {
        const list = add(tag);
        return [
          getComputedStyle(add("li", list)).listStyleType,
          getComputedStyle(list).paddingInlineStart,
          getComputedStyle(list).margin,
        ];
      });
      const fieldset = getComputedStyle(add("fieldset"));
      const dl = add("dl");
      const heading = getComputedStyle(add("h2"));
      const result = {
        font: base.fontFamily,
        lists,
        fieldset: [fieldset.borderStyle, fieldset.padding, fieldset.margin],
        definitions: [
          getComputedStyle(dl).margin,
          getComputedStyle(add("dd", dl)).marginInlineStart,
        ],
        heading: [
          heading.fontSize === base.fontSize,
          heading.fontWeight === base.fontWeight,
          heading.margin,
        ],
        paragraph: getComputedStyle(add("p")).margin,
      };
      probe.remove();
      return result;
    });
    expect(reset).toEqual({
      font: theme.font,
      lists: Array(3).fill(["none", "0px", "0px"]),
      fieldset: ["none", "0px", "0px"],
      definitions: ["0px", "0px"],
      heading: [true, true, "0px"],
      paragraph: "0px",
    });

    const trigger = page.getByRole("button", { name: "Operations log" });

    const opener = await trigger.evaluate(readTheme);
    await trigger.press("Enter");
    const log = page.getByRole("dialog", { name: "Operations log" });
    await log.getByRole("tab", { name: /Problems/ }).click();
    const message = log.getByText("No matches for Problems.");
    await expect(message).toBeVisible();
    const text = await message.evaluate(readTheme);
    expect(text.font).toBe(theme.font);
    expect(text.font).toBe(opener.font);
    expect(text.color).toBe(theme.color);
    expect(text.brand).toBe(opener.brand);
    await log.getByRole("button", { name: "Close log (Escape)" }).click();
    await expect(log).toBeHidden();
  }
});
