import { appendFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, hasHorizontalScroll, launch, seriousViolations, visiblePanes } from "./harness";
import { clickTool } from "./page-checks";

const TOOLBAR = '[role="toolbar"][aria-label="Draft"]';
const READ = "[data-read-side] [data-read]";
const SURVEY = "content/drafts/dt-overview/survey.md";
const ORDER = ["split", "revise", "hand", "gate", "stamp", "tint", "carry", "references"];
const TREE = '[role="tree"][aria-label="Drafts"]';

async function sized(page: Page, width: number, height: number, tier: string): Promise<void> {
  await page.setViewport({ width, height });
  await page.waitForSelector(`body [data-tier="${tier}"]`);
}

async function go(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready, { visible: true });
}

function lineLengths(page: Page): Promise<number[]> {
  return page.$$eval(`${READ} > p`, (all) => {
    const text = all.reduce((a, b) => (b.textContent!.length > a.textContent!.length ? b : a));
    const walker = document.createTreeWalker(text, NodeFilter.SHOW_TEXT);
    const lines = new Map<number, number>();
    for (let node = walker.nextNode() as Text | null; node; node = walker.nextNode() as Text | null) {
      if (node.parentElement!.closest(".draft-cite")) continue;
      for (let at = 0; at < node.length; at += 1) {
        const range = document.createRange();
        range.setStart(node, at);
        range.setEnd(node, at + 1);
        const box = range.getBoundingClientRect();
        if (box.width) lines.set(Math.round(box.top), (lines.get(Math.round(box.top)) ?? 0) + 1);
      }
    }
    return [...lines.values()];
  });
}

describe("a phone, a tablet and a wide screen", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"] });
    page = app.page;
    const columns = [...Array(14).keys()].map((at) => `Measured column ${at}`);
    appendFileSync(join(app.project, SURVEY), `\n| ${columns.join(" | ")} |\n|${columns.map(() => "---|").join("")}\n| ${columns.join(" | ")} |\n`);
  });

  afterAll(() => app?.close());

  it.each([
    [1024, 768, "medium"],
    [390, 844, "narrow"],
  ] as const)("shows New draft above the tree at %i x %i, with no scrolling", async (width, height, tier) => {
    await sized(page, width, height, tier);
    await go(page, "#/", `${TREE} [data-kind="draft"]`);
    const place = await page.$eval("[data-new-draft]", (found) => {
      const box = found.getBoundingClientRect();
      const body = found.closest("[data-pane-body]")!.getBoundingClientRect();
      return { bottom: box.bottom, tree: document.querySelector('[role="tree"]')!.getBoundingClientRect().top, end: body.bottom };
    });
    expect(place.bottom).toBeLessThanOrEqual(place.tree);
    expect(place.bottom).toBeLessThanOrEqual(place.end);
  });

  it("opens a draft chosen on Home on its text at 390px, one tap from its steps, and keeps a link that names a pane", async () => {
    await sized(page, 390, 844, "narrow");
    await go(page, "#/", `${TREE} [data-kind="draft"]`);
    await page.locator(`${TREE} [data-kind="draft"]`).click();
    await page.locator('[role="dialog"] a::-p-text(Open the draft)').click();
    await page.waitForSelector(`${READ} h1`, { visible: true });
    expect(await visiblePanes(page)).toEqual(["step"]);
    await page.locator('[role="tab"]::-p-text(Steps)').click();
    await page.waitForFunction(() => document.querySelector('[data-pane="rail"]')?.checkVisibility());
    await go(page, "#/drafts/dt-overview/survey?pane=steps", '[data-pane="rail"]');
    expect(await visiblePanes(page)).toEqual(["rail"]);
    await go(page, "#/drafts/dt-overview/survey?pane=draft", `${READ} h1`);
    expect(await visiblePanes(page)).toEqual(["step"]);
  });

  it.each([320, 390])("draws the toolbar as one row of 44px targets at %ipx, with every other action in its menu", async (width) => {
    await sized(page, width, 844, "narrow");
    await go(page, "#/drafts/dt-overview/survey", `${READ} h1`);
    const boxes = await page.$$eval(`${TOOLBAR} [data-tool]`, (all) => all.map((found) => found.getBoundingClientRect()).map(({ top, width, height }) => ({ top, width, height })));
    expect(new Set(boxes.map(({ top }) => top)).size).toBe(1);
    for (const box of boxes) expect(Math.min(box.width, box.height)).toBeGreaterThanOrEqual(44);
    expect(await hasHorizontalScroll(page)).toBe(false);
    await page.locator(`${TOOLBAR} [data-more]`).click();
    await page.waitForSelector("[data-more-item]", { visible: true });
    const items = await page.$$eval("[data-more-item]", (all) => all.map((found) => [found.getAttribute("data-more-item"), found.getBoundingClientRect().height] as const));
    expect(items.map(([id]) => id)).toEqual(["split", ...ORDER.slice(1 - items.length)]);
    for (const [, height] of items) expect(height).toBeGreaterThanOrEqual(44);
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => document.activeElement?.matches("[data-more]"));
  });

  it.each([
    [390, 844, "narrow"],
    [768, 1024, "narrow"],
    [1024, 768, "medium"],
    [1366, 768, "wide"],
    [1920, 1080, "wide"],
  ] as const)("keeps the toolbar to one row in the order of use at %i x %i", async (width, height, tier) => {
    await sized(page, width, height, tier);
    await go(page, "#/drafts/dt-overview/survey", `${READ} h1`);
    await page.waitForSelector(`${TOOLBAR} [data-mode="read"]`);
    await page.waitForFunction((at) => {
      const bar = document.querySelector(at)!;
      return bar.scrollWidth <= bar.clientWidth;
    }, {}, TOOLBAR);
    const row = await page.$$eval(`${TOOLBAR} [data-tool-id]`, (all) => all.map((found) => found.getAttribute("data-tool-id")));
    const tops = await page.$$eval(`${TOOLBAR} [data-tool]`, (all) => all.map((found) => found.getBoundingClientRect().top));
    expect(new Set(tops).size).toBe(1);
    const split = (await page.$(`${TOOLBAR} [data-mode="split"]`)) !== null;
    let menu: (string | null)[] = [];
    if (await page.$(`${TOOLBAR} [data-more]`)) {
      await page.locator(`${TOOLBAR} [data-more]`).click();
      await page.waitForSelector("[data-more-item]", { visible: true });
      menu = await page.$$eval("[data-more-item]", (all) => all.map((found) => found.getAttribute("data-more-item")));
      await page.keyboard.press("Escape");
      await page.waitForFunction(() => !document.querySelector("[data-more-item]"));
    }
    if (width !== 390) expect(row.length).toBeGreaterThan(0);
    expect([...(split ? ["split"] : menu.splice(0, 1)), ...row, ...menu]).toEqual(ORDER);
  });

  it("opens the Revise form from the menu on a phone", async () => {
    await sized(page, 320, 844, "narrow");
    await clickTool(page, "revise");
    await page.waitForSelector("[data-revise-form]", { visible: true });
    expect(await hasHorizontalScroll(page)).toBe(false);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("[data-revise-form]"));
  });

  it("keeps a paragraph near 80 characters a line on a 1920px screen, and a table at the pane's width", async () => {
    await sized(page, 1920, 1080, "wide");
    await go(page, "#/drafts/dt-overview/survey", `${READ} h1`);
    const longest = Math.max(...(await lineLengths(page)));
    expect(longest).toBeGreaterThanOrEqual(68);
    expect(longest).toBeLessThanOrEqual(92);
    const widths = await page.$eval(READ, (pane) => {
      const style = getComputedStyle(pane);
      const room = pane.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
      const table = pane.querySelector(":scope > [data-line] > .help-table > table")!;
      return { room, table: table.getBoundingClientRect().width, cap: getComputedStyle(table).maxWidth, text: pane.querySelector(":scope > p")!.getBoundingClientRect().width };
    });
    expect(widths.cap).toBe("none");
    expect(widths.text).toBeLessThan(widths.room);
    expect(widths.table).toBeGreaterThan(widths.text);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
