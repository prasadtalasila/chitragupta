import type { Page } from "puppeteer-core";

import { sized } from "./popup-kit";

export const READ = "[data-read-side] [data-read]";
export const EDIT_HERE = "[data-edit-chosen]";
export const CHOSEN = `${READ} [data-chosen]`;
export const PHONE = { width: 390, height: 844, tier: "narrow" };

export interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
  width: number;
  height: number;
}

export function box(page: Page, selector: string): Promise<Box> {
  return page.$eval(selector, (found) => found.getBoundingClientRect().toJSON() as Box);
}

export function overlap(one: Box, other: Box): boolean {
  return one.left < other.right && other.left < one.right && one.top < other.bottom && other.top < one.bottom;
}

export const middle = ({ left, top, width, height }: Box): [number, number] => [left + width / 2, top + height / 2];

// A point on the first words of the nth block that `selector` finds, scrolled into view. It is waited for: a window that
// changes tier builds the page again, and the text is drawn a moment after.
export async function words(page: Page, selector: string, index = 0): Promise<[number, number]> {
  await page.waitForFunction((wanted, nth) => [...document.querySelectorAll(wanted)].at(nth) !== undefined, {}, selector, index);
  return page.evaluate(
    (wanted, nth) => {
      const found = [...document.querySelectorAll(wanted)].at(nth)!;
      found.scrollIntoView({ block: "center" });
      const text = document.createTreeWalker(found, NodeFilter.SHOW_TEXT).nextNode()!;
      const range = document.createRange();
      range.setStart(text, 0);
      range.setEnd(text, Math.min(4, text.textContent!.length));
      const { left, top, width, height } = range.getBoundingClientRect();
      return [left + width / 2, top + height / 2] as [number, number];
    },
    selector,
    index,
  );
}

// Two frames as well: a scroll is told of with the next frame, which a busy browser may draw later than the time given.
export const rested = (page: Page, ms = 600) => page.evaluate((wait) => new Promise<void>((done) => setTimeout(() => requestAnimationFrame(() => requestAnimationFrame(() => done())), wait)), ms);
export const chosen = (page: Page) => page.$$eval(CHOSEN, (found) => found.map((each) => Number((each as HTMLElement).dataset.line)));

export async function cursorLine(page: Page): Promise<string> {
  const found = await page.waitForFunction(() => {
    const at = document.getSelection()?.anchorNode;
    if (!at || !document.querySelector("[data-edit-side] .cm-content")?.contains(document.activeElement)) return null;
    const line = (at instanceof Element ? at : at.parentElement!).closest("[data-edit-side] .cm-line");
    return line?.checkVisibility() ? line.textContent : null;
  });
  return (await found.jsonValue())!;
}

export async function openDraft(page: Page, hash: string, size: { width: number; height: number; tier: string; hasTouch?: boolean }): Promise<void> {
  await page.evaluate((to) => {
    localStorage.clear();
    location.hash = to;
  }, hash);
  await page.reload();
  await sized(page, size);
  if (size.tier === "narrow") await page.locator('[role="tab"]::-p-text(Draft)').click();
  await page.waitForSelector(`${READ} :is(h1, .cm-line)`, { visible: true });
  await rested(page);
}
