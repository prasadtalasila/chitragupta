import type { Page } from "puppeteer-core";

export const PANE = '[data-pane="paper"]';

export function overlaps(page: Page): Promise<number> {
  return page.$$eval(`${PANE} article[data-passage]`, (articles) => {
    const boxes = articles.map((article) => article.getBoundingClientRect()).sort((a, b) => a.top - b.top);
    return boxes.slice(1).filter((box, index) => box.top < (boxes[index] as DOMRect).bottom - 0.5).length;
  });
}

// Characters per rendered line of the longest passage: one rect per character, grouped by its top.
export function lineLengths(page: Page): Promise<number[]> {
  return page.$$eval(`${PANE} article[data-passage] p:last-child`, (texts) => {
    const longest = texts.reduce((a, b) => ((b.textContent ?? "").length > (a.textContent ?? "").length ? b : a));
    const walker = document.createTreeWalker(longest, NodeFilter.SHOW_TEXT);
    const lines = new Map<number, number>();
    for (let node = walker.nextNode() as Text | null; node; node = walker.nextNode() as Text | null) {
      for (let at = 0; at < node.length; at += 1) {
        const range = document.createRange();
        range.setStart(node, at);
        range.setEnd(node, at + 1);
        const top = Math.round(range.getBoundingClientRect().top);
        lines.set(top, (lines.get(top) ?? 0) + 1);
      }
    }
    return [...lines.values()];
  });
}

export function longestText(page: Page): Promise<{ width: number; room: number; measure: number; right: number }> {
  return page.$$eval(`${PANE} article[data-passage] p:last-child`, (texts) => {
    const text = texts.reduce((a, b) => ((b.textContent ?? "").length > (a.textContent ?? "").length ? b : a));
    const article = text.closest("article") as HTMLElement;
    const style = getComputedStyle(article);
    const room = article.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    const box = text.getBoundingClientRect();
    const pane = (text.closest("[data-pane]") as HTMLElement).getBoundingClientRect();
    return { width: box.width, room, measure: parseFloat(getComputedStyle(text).maxWidth), right: box.right - pane.left };
  });
}

export interface Held {
  held: Record<string, (() => void) | undefined>;
}

export async function hold(page: Page, prefix: string): Promise<void> {
  await page.evaluate((path) => {
    const win = window as unknown as Held;
    const before = window.fetch.bind(window);
    win.held = win.held ?? {};
    window.fetch = (input, init) => (String(input).startsWith(path) ? new Promise((done) => (win.held[path] = () => done(before(input, init)))) : before(input, init));
  }, prefix);
}

export async function release(page: Page, prefix: string): Promise<void> {
  await page.evaluate((path) => (window as unknown as Held).held[path]!(), prefix);
}
