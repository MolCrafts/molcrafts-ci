import assert from "node:assert/strict";
import { expect, type Locator } from "@playwright/test";

import { settleAnimations } from "./axe";

async function box(locator: Locator) {
  const bounds = await locator.boundingBox();
  assert(bounds);
  return bounds;
}

/** C7.4 compares what stays on the first row with the revealed text. */
export async function inspectError(bar: Locator, sentence: string, wrap = false) {
  const title = bar.getByText(sentence, { exact: true });
  const details = bar.getByRole("button", { name: "Details", exact: true });
  await expect(bar.getByRole("button")).toHaveCount(1);
  await expect(bar.getByRole("link")).toHaveCount(0);
  await expect(details).toHaveAttribute("aria-expanded", "false");
  await expect(bar).toHaveText(`${sentence}Details`);
  const fragments = await title.evaluate((el) => {
    const range = document.createRange();
    range.selectNodeContents(el);
    return Array.from(range.getClientRects(), ({ left, right, top, bottom }) => ({
      left,
      right,
      top,
      bottom,
    }));
  });
  const icon = bar.locator("svg").first();
  const firstRow = [icon, title, details];
  const closedPadding = await bar.evaluate((el) => getComputedStyle(el).paddingTop);
  await expect(bar).toHaveCSS("padding-bottom", closedPadding);
  const closed = await Promise.all(firstRow.map(box));
  const bounds = await box(bar);
  const control = await box(details);
  assert(bounds && control && fragments.length);
  const lineCount = new Set(fragments.map(({ top }) => top)).size;
  if (wrap) expect(lineCount).toBeGreaterThan(1);
  else expect(lineCount).toBe(1);
  for (const line of fragments) {
    expect(line.left).toBeGreaterThanOrEqual(bounds.x);
    expect(line.right).toBeLessThanOrEqual(control.x);
    expect(line.top).toBeGreaterThanOrEqual(bounds.y);
    expect(line.bottom).toBeLessThanOrEqual(bounds.y + bounds.height);
  }
  expect(bounds.x + bounds.width - control.x - control.width).toBeLessThanOrEqual(16);
  const firstLine = fragments[0];
  assert(firstLine);
  expect(control.y).toBeLessThanOrEqual(firstLine.bottom);
  expect(control.y + control.height).toBeGreaterThanOrEqual(firstLine.top);
  if (!wrap) expect(bounds.height - control.height).toBeLessThanOrEqual(10);
  const labelRight = await details.evaluate((button) => {
    const text = document.createTreeWalker(button, NodeFilter.SHOW_TEXT).nextNode();
    if (!text) throw new Error("Missing Details label");
    const range = document.createRange();
    range.selectNodeContents(text);
    return range.getBoundingClientRect().right;
  });
  expect((await box(details.locator("svg"))).x).toBeGreaterThanOrEqual(labelRight);
  await details.focus();
  await details.press("Enter");
  await expect(details).toHaveAttribute("aria-expanded", "true");
  await expect(details).toBeFocused();
  await settleAnimations(bar.page());
  const open = await Promise.all(firstRow.map(box));
  for (const [index, before] of closed.entries()) {
    const after = open[index];
    assert(after);
    for (const edge of ["x", "y", "width", "height"] as const)
      expect(Math.abs(after[edge] - before[edge])).toBeLessThanOrEqual(1);
  }
  const diagnostic = bar.getByRole("code");
  const content = await box(diagnostic);
  expect(Math.abs(content.x - firstLine.left)).toBeLessThanOrEqual(1);
  expect(content.y).toBeGreaterThanOrEqual(control.y + control.height);
  const insets = await bar.evaluate((el) => {
    const css = getComputedStyle(el);
    return {
      right: parseFloat(css.paddingRight) + parseFloat(css.borderRightWidth),
      top: parseFloat(css.paddingTop),
      bottom: parseFloat(css.paddingBottom),
    };
  });
  expect(insets.top).toBe(insets.bottom);
  expect(
    Math.abs(bounds.x + bounds.width - insets.right - content.x - content.width),
  ).toBeLessThanOrEqual(1);
  await expect(diagnostic).toHaveCSS("user-select", "text");
}
