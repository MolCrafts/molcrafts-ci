import type { Locator, Page } from "@playwright/test";

/** WCAG relative luminance, with channels in sRGB byte order. */
export function contrast(a: readonly number[], b: readonly number[]) {
  const lum = (rgb: readonly number[]) =>
    rgb.slice(0, 3).reduce((sum, channel, i) => {
      const v = channel / 255;
      return (
        sum +
        ([0.2126, 0.7152, 0.0722][i] ?? 0) *
          (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
      );
    }, 0);
  const lo = Math.min(lum(a), lum(b)),
    hi = Math.max(lum(a), lum(b));
  return (hi + 0.05) / (lo + 0.05);
}

/** Axe cannot resolve every painted backdrop (notably SVG). Sample the browser's
 * actual backdrop under the glyphs with only their ink temporarily transparent. */
export async function measureIncomplete(page: Page, targets: (string | string[])[][]) {
  if (!targets.length) return [];
  const measurement = await page.evaluateHandle((selectors) => {
    const restore: (() => void)[] = [];
    const probes = selectors.map((path) => {
      let root: Document | ShadowRoot = document;
      let element: Element | null = null;
      for (const selector of path.flat()) {
        element = root.querySelector(selector);
        if (!element) throw new Error(`Missing axe target: ${path.join(" / ")}`);
        if (element.shadowRoot) root = element.shadowRoot;
      }
      if (!(element instanceof HTMLElement || element instanceof SVGElement))
        throw new Error("Unknown text surface");
      const el = element;
      if (!el.textContent?.trim()) return null;
      const style = getComputedStyle(el);
      const svg = el instanceof SVGElement;
      const ink = (svg ? style.fill : style.color).match(/[\d.]+/g)?.map(Number);
      if (!ink || ink.length < 3) throw new Error(`Cannot measure text paint: ${path}`);
      let opacity = (ink[3] ?? 1) * (svg ? Number(style.fillOpacity) : 1);
      const rect = el.getBoundingClientRect();
      let left = rect.left,
        right = rect.right,
        top = rect.top,
        bottom = rect.bottom;
      for (let ancestor: Element | null = el; ancestor; ) {
        const css = getComputedStyle(ancestor);
        opacity *= Number(css.opacity);
        const box = ancestor.getBoundingClientRect();
        if (css.overflowX !== "visible") {
          left = Math.max(left, box.left);
          right = Math.min(right, box.right);
        }
        if (css.overflowY !== "visible") {
          top = Math.max(top, box.top);
          bottom = Math.min(bottom, box.bottom);
        }
        const tree = ancestor.getRootNode();
        ancestor = ancestor.parentElement ?? (tree instanceof ShadowRoot ? tree.host : null);
      }
      if (right <= left || bottom <= top) return null;
      const limit =
        parseFloat(style.fontSize) >= (Number(style.fontWeight) >= 700 ? 18.667 : 24) ? 3 : 4.5;
      const original = el.getAttribute("style");
      restore.push(() =>
        original === null ? el.removeAttribute("style") : el.setAttribute("style", original),
      );
      el.style.setProperty(svg ? "fill" : "-webkit-text-fill-color", "transparent");
      return {
        ink,
        opacity,
        limit,
        label: el.textContent.trim(),
        x: scrollX + (left + right) / 2,
        y: scrollY + (top + bottom) / 2,
      };
    });
    return {
      probes,
      restore: () =>
        restore.reverse().forEach((fn) => {
          fn();
        }),
    };
  }, targets);
  try {
    const image = await page.screenshot({ fullPage: true, scale: "css" });
    const samples = await measurement.evaluate(async ({ probes }, encoded) => {
      const img = new Image();
      img.src = `data:image/png;base64,${encoded}`;
      await img.decode();
      const canvas = document.createElement("canvas");
      canvas.width = img.width;
      canvas.height = img.height;
      const ctx = canvas.getContext("2d", { willReadFrequently: true });
      if (!ctx) throw new Error("Missing pixel sampling context");
      ctx.drawImage(img, 0, 0);
      return probes.flatMap((p) =>
        p ? [{ ...p, bg: [...ctx.getImageData(Math.floor(p.x), Math.floor(p.y), 1, 1).data] }] : [],
      );
    }, image.toString("base64"));
    return samples.flatMap(({ ink, opacity, limit, bg, label }) => {
      const ratio = contrast(
        ink.slice(0, 3).map((v, i) => v * opacity + (bg[i] ?? 0) * (1 - opacity)),
        bg,
      );
      return ratio < limit
        ? [`color-contrast: ${label} measures ${ratio.toFixed(2)}:1 (requires ${limit}:1)`]
        : [];
    });
  } finally {
    await measurement.evaluate((m) => m.restore());
    await measurement.dispose();
  }
}

/** Inspect the paint and opacity of the actual SVG marks on their plot surface. */
export async function svgMarkContrast(figure: Locator) {
  const paints = await figure
    .locator("svg .role-mark > :is(path, rect, line, circle)")
    .evaluateAll((marks) =>
      marks.map((mark) => {
        const channels = (color: string) => color.match(/[\d.]+/g)?.map(Number);
        const style = getComputedStyle(mark);
        let bg: number[] | undefined;
        let opacity = 1;
        for (let el: Element | null = mark; el; el = el.parentElement) {
          const css = getComputedStyle(el);
          opacity *= Number(css.opacity);
          const rgba = channels(css.backgroundColor);
          if (rgba && (rgba[3] ?? 1) === 1) {
            bg = rgba;
            break;
          }
        }
        if (!bg) throw new Error("Missing chart surface");
        const ink = (
          [
            [style.stroke, style.strokeOpacity],
            [style.fill, style.fillOpacity],
          ] as const
        ).flatMap(([color, alpha]) => {
          const rgb = channels(color);
          if (!rgb) return [];
          const a = Number(alpha) * opacity * (rgb[3] ?? 1);
          return [rgb.slice(0, 3).map((v, i) => a * v + (1 - a) * (bg[i] ?? 0))];
        });
        return { bg, ink };
      }),
    );
  if (!paints.length) throw new Error("The SVG chart has no measurable marks");
  return Math.min(...paints.map(({ bg, ink }) => Math.max(...ink.map((rgb) => contrast(rgb, bg)))));
}
