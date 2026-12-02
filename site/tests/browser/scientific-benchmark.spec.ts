import assert from "node:assert/strict";
import { expect, test } from "@playwright/test";
import { campaignData } from "../fixtures/campaign-data";
import { accessibilityViolations } from "./axe";
import { inspectError } from "./error-bar";
import { selectTheme } from "./theme";

test("C7.1 Frame 03 C4.3 C5.1 C8.1 C9.1 scientific matrix, hardware notes, environment and same-commit history", async ({
  page,
}) => {
  await campaignData(page);
  await page.goto("/#/atomiverse/overview");
  await expect(page.getByText("Failed", { exact: true }).first()).toBeVisible();
  await page.getByRole("tab", { name: "Benchmark", exact: true }).click();
  const matrix = page.getByRole("table", { name: "Scientific benchmark matrix" });
  await expect(matrix).toBeVisible();
  const headers = await matrix.getByRole("columnheader").allTextContents();
  expect(headers).toEqual([
    "Method",
    "System",
    "atv.cpu.direct",
    "pyscf.cpu",
    "Hardware",
    "Status",
    "Time (s)",
    "vs pyscf.cpu",
    "Status",
    "Time (s)",
  ]);
  const failed = matrix.getByRole("row").filter({ has: page.getByText("Failed", { exact: true }) });
  await expect(failed).toContainText("water-1");
  await expect(failed).toContainText("Energy mismatch");
  await expect(page.getByText(/Synthetic test CPU ·/)).toBeVisible();
  await page.getByText("Actual environment and protocol", { exact: true }).click();
  await expect(page.getByText(/"SLURM_JOB_ID": "test-only"/)).toBeVisible();
  const history = page.getByRole("combobox", { name: "Published generation" });
  await expect(history.locator("option")).toHaveText([/campaign-two/, /campaign-one/]);
  await history.selectOption("benchmark-5-gh200-g1-campaign-one");
  await expect(
    matrix
      .getByRole("row")
      .filter({ has: page.getByText("water-1", { exact: true }) })
      .getByRole("cell", { name: "1.5×", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Baseline", { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 896, height: 720 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)).toBe(false);
  await matrix.focus();
  const region = page.getByRole("region", { name: "Scrollable benchmark results" });
  await Promise.all([
    region.evaluate(
      (el) =>
        new Promise<void>((resolve) =>
          el.addEventListener("scrollend", () => resolve(), { once: true }),
        ),
    ),
    page.keyboard.press("ArrowRight"),
  ]);
  await expect.poll(() => region.evaluate((node) => node.scrollLeft)).toBeGreaterThan(0);
  expect(await accessibilityViolations(page)).toEqual([]);
  await page.setViewportSize({ width: 480, height: 900 });
  const cells = matrix.getByRole("cell");
  await expect(cells).toHaveCount(14);
  for (const cell of await cells.all()) {
    const box = await cell.boundingBox();
    assert(box);
    expect(box.x).toBeGreaterThanOrEqual(0);
    expect(box.x + box.width).toBeLessThanOrEqual(480);
  }
  await selectTheme(page, "Dark");
  expect(await accessibilityViolations(page)).toEqual([]);
});

test("C7.1 C7.4 invalid scientific payload cannot render generic passing counts", async ({
  page,
}) => {
  await campaignData(page, true);
  await page.goto("/#/atomiverse/overview");
  await expect(page.getByText("Invalid benchmark", { exact: true }).first()).toBeVisible();
  await page.getByRole("tab", { name: "Benchmark", exact: true }).click();
  const bar = page.getByRole("alert");
  await inspectError(bar, "Could not load the benchmark record.");
  const explanation = bar.getByText(/supported campaign schema/);
  const diagnostic = bar.getByRole("code");
  const statement = bar.getByText("Could not load the benchmark record.", { exact: true });
  await expect(explanation).toBeVisible();
  for (const property of ["font-family", "font-size", "line-height"]) {
    const expected = await statement.evaluate(
      (el, name) => getComputedStyle(el).getPropertyValue(name),
      property,
    );
    await expect(explanation).toHaveCSS(property, expected);
  }
  const proseBox = await explanation.boundingBox();
  const codeBox = await diagnostic.boundingBox();
  assert(proseBox && codeBox);
  expect(proseBox.x).toBeCloseTo(codeBox.x, 0);
  expect(codeBox.y - proseBox.y - proseBox.height).toBe(4);
  await expect(diagnostic).toHaveCSS("font-size", "12px");
  const mono = await bar.evaluate((el) => {
    const css = document.createElement("span").style;
    css.fontFamily = getComputedStyle(el).getPropertyValue("--fontFamilyMonospace");
    return css.fontFamily;
  });
  await expect(diagnostic).toHaveCSS("font-family", mono);
  await expect(page.getByRole("table", { name: "Scientific benchmark matrix" })).toHaveCount(0);
  await expect(page.getByText("999", { exact: true })).toHaveCount(0);
});
