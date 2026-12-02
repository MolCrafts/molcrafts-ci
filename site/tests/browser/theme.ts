import { expect, type Page } from "@playwright/test";
export async function selectTheme(page: Page, mode: "System" | "Light" | "Dark") {
  await page.getByRole("button", { name: /^Theme \(/ }).click();
  await page.getByRole("menuitemradio", { name: mode, exact: true }).click();
}
export async function expectTheme(page: Page, mode: string) {
  await page.getByRole("button", { name: /^Theme \(/ }).click();
  await expect(page.getByRole("menuitemradio", { name: mode, exact: true })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  await page.keyboard.press("Escape");
}
