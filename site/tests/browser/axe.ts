import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { measureIncomplete } from "./contrast";

/** Measure the settled surface after finite entrance and layout animations finish. */
export async function settleAnimations(page: Page) {
  await page.evaluate(async () => {
    const frame = () => new Promise((resolve) => requestAnimationFrame(resolve));
    // Overlays register their entrance animation after mounting.
    await frame();
    await frame();
    while (true) {
      await frame();
      // A document does not list the animations inside its shadow roots.
      const roots: (Document | ShadowRoot)[] = [document];
      for (const root of roots)
        for (const element of root.querySelectorAll("*"))
          if (element.shadowRoot) roots.push(element.shadowRoot);
      const running = roots
        .flatMap((root) => root.getAnimations())
        .filter(
          (animation) =>
            animation.playState === "running" &&
            Number.isFinite(animation.effect?.getComputedTiming().endTime as number),
        );
      if (!running.length) return;
      await Promise.all(
        running.map((animation) =>
          animation.finished.catch((error: unknown) => {
            if (!(error instanceof DOMException && error.name === "AbortError")) throw error;
          }),
        ),
      );
    }
  });
}

/** C8.1 scans visible content and measures unresolved contrast. Tabster focus sentinels are empty. */
export async function accessibilityViolations(page: Page): Promise<string[]> {
  await settleAnimations(page);
  const scan = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  const unresolved = scan.incomplete.filter((rule) => rule.id === "color-contrast");
  const measured = await measureIncomplete(
    page,
    unresolved.flatMap((rule) => rule.nodes.map((node) => node.target)),
  );
  return scan.violations
    .flatMap((violation) =>
      violation.nodes
        .filter((node) => !/^<[^>]*\sdata-tabster-dummy(?:[\s=>])/.test(node.html))
        .map((node) => `${violation.id}: ${node.html}`),
    )
    .concat(measured);
}
