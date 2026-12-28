import type { Page } from "puppeteer-core";
import { expect, vi } from "vitest";

import { widthOf } from "./harness";

function unpushedCardsDistancesFromTheirLines(page: Page, side: string): Promise<number[]> {
  return page.evaluate((where) => {
    const root = document.querySelector(where)!;
    const drawn = [...root.querySelectorAll<HTMLElement>(".cm-lineNumbers .cm-gutterElement, [data-read] [data-line]")].filter((each) => each.style.visibility !== "hidden");
    const tops = new Map(drawn.map((each) => [Number(each.dataset.line ?? each.textContent), each.getBoundingClientRect().top]));
    let floor = root.querySelector('[aria-label="Cards"]')!.getBoundingClientRect().top;
    const off: number[] = [];
    for (const card of root.querySelectorAll<HTMLElement>("[data-card-group]")) {
      const { top, bottom } = card.getBoundingClientRect();
      const line = tops.get(Number(/^Lines? (\d+)/.exec(card.getAttribute("aria-label")!)?.[1]));
      if (line !== undefined && Math.abs(top - floor) > 2) off.push(Math.round(Math.abs(top - line)));
      floor = bottom + 8;
    }
    return off;
  }, side);
}

export async function dragHandle(page: Page, side: string, by: number): Promise<number> {
  const at = await page.$eval(`${side} [data-cards-handle]`, (handle) => {
    const box = handle.getBoundingClientRect();
    return { x: box.x + 4, y: box.y + box.height / 4 };
  });
  await page.mouse.move(at.x, at.y);
  await page.mouse.down();
  await page.mouse.move(at.x + by, at.y, { steps: 8 });
  await page.mouse.up();
  return Math.round(await widthOf(page, `${side} [data-cards]`));
}

export async function waitUntilUnpushedCardsAreLevel(page: Page, side: string): Promise<void> {
  await vi.waitFor(async () => {
    const off = await unpushedCardsDistancesFromTheirLines(page, side);
    expect(off.length).toBeGreaterThan(0);
    expect(Math.max(...off)).toBeLessThanOrEqual(2);
  }, 10_000);
}

export async function waitUntilTheTextIsDrawnAndNoCheckIsRunning(page: Page, side: string): Promise<void> {
  await page.waitForFunction(
    (where) => {
      const root = document.querySelector(where);
      const dots = [...(root?.querySelectorAll("[data-status-dot]") ?? [])];
      return root?.querySelector(".cm-content, [data-read] [data-line]") && root.querySelector("[data-row-toggle]") && dots.length && dots.every((dot) => dot.getAttribute("data-state") !== "busy");
    },
    { timeout: 60_000 },
    side,
  );
}

// A card that arrives later moves the ones below it from under the pointer.
export async function waitUntilEveryCardIsThere(page: Page): Promise<void> {
  for (const type of ["Sources", "Coverage", "Uncited", "Verbatim"]) await page.waitForSelector(`[data-edit-side] [data-status-dot="${type}"]`, { timeout: 60_000 });
  await waitUntilTheTextIsDrawnAndNoCheckIsRunning(page, "[data-edit-side]");
}
