import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { ElementHandle, Page } from "puppeteer-core";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import { type App, atWidth, launch, widthOf } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const ACCEPTED = "content/review/dt-overview/survey.accepted.json";
const START = "#/drafts/dt-overview/survey?mode=edit";
const WAIT = { timeout: 60_000 };

function flagged(page: Page) {
  return page.waitForFunction(() => [...document.querySelectorAll("[data-source-card]")].find((each) => ["weak", "no support"].includes(each.getAttribute("data-state") ?? "")), WAIT);
}

function recorded(app: App): unknown[] {
  return JSON.parse(readFileSync(join(app.project, ACCEPTED), "utf8")).accepted;
}

async function opened(card: ElementHandle<HTMLElement>): Promise<void> {
  const toggle = (await card.$("[data-row-toggle]"))!;
  if ((await toggle.evaluate((button) => button.getAttribute("aria-expanded"))) === "false") await toggle.click();
}

async function named(within: ElementHandle<Element>, name: string): Promise<ElementHandle<HTMLButtonElement>> {
  const found = await within.waitForSelector(`::-p-xpath(.//button[normalize-space(.)="${name}"])`, { timeout: 10_000 });
  return found as ElementHandle<HTMLButtonElement>;
}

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

async function dragHandle(page: Page, side: string, by: number): Promise<number> {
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

async function waitUntilUnpushedCardsAreLevel(page: Page, side: string): Promise<void> {
  await vi.waitFor(async () => {
    const off = await unpushedCardsDistancesFromTheirLines(page, side);
    expect(off.length).toBeGreaterThan(0);
    expect(Math.max(...off)).toBeLessThanOrEqual(2);
  }, 10_000);
}

function focusedControlInCards(page: Page, side: string) {
  return page.evaluate((where) => {
    const root = document.querySelector(where)!;
    const box = root.querySelector('[aria-label="Cards"]')!.parentElement!;
    const outer = box.getBoundingClientRect();
    const inner = document.activeElement!.getBoundingClientRect();
    return { inCards: box.contains(document.activeElement), whole: inner.top >= outer.top && inner.bottom <= outer.bottom, boxScroll: box.scrollTop, textScroll: root.querySelector(".cm-scroller, [data-read]")!.scrollTop };
  }, side);
}

describe("Source cards in Edit, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: START, refiled: true });
    page = app.page;
    await atWidth(page, 1440, "wide");
    await page.waitForFunction(() => [...document.querySelectorAll("[data-edit-side] [data-source-card]")].some((each) => (each.textContent ?? "").includes("“")), WAIT);
  });

  afterAll(() => app?.close());

  afterEach(async (context) => {
    if (context.task.result?.state !== "fail") return;
    const seen = await page.evaluate(() => ({
      hash: location.hash,
      focus: document.activeElement?.outerHTML.slice(0, 160),
      stored: Object.fromEntries(Object.keys(localStorage).filter((key) => key.startsWith("chitragupta.cards")).map((key) => [key, localStorage.getItem(key)])),
      sides: [...document.querySelectorAll("[data-edit-side], [data-read-side]")].map((side) => ({
        side: side.hasAttribute("data-edit-side") ? "edit" : "read",
        shown: (side as HTMLElement).checkVisibility(),
        capsules: [...side.querySelectorAll("[data-cards-head] [data-type-chip]")].map((chip) => `${chip.getAttribute("data-type-chip")}=${chip.getAttribute("aria-pressed")}`),
        strip: Boolean(side.querySelector("[data-cards-strip]")),
        cards: [...side.querySelectorAll("[data-source-card]")].map((card) => `${card.getAttribute("data-state")}:${card.textContent!.replace(/\s+/g, " ").slice(0, 60)}`),
        head: side.querySelector("[data-cards-head]")?.textContent?.replace(/\s+/g, " "),
        width: Math.round(side.getBoundingClientRect().width),
      })),
      menu: Boolean(document.querySelector("[data-cards-menu]")),
      overlay: document.querySelector("[data-source-overlay]")?.textContent?.replace(/\s+/g, " ").slice(0, 300) ?? null,
      dialogs: [...document.querySelectorAll('[role="dialog"]')].map((dialog) => dialog.getAttribute("data-state")),
      problems: app.problems,
    }));
    console.log(`SOURCES-DIAGNOSTIC ${context.task.name}: ${JSON.stringify(seen)}`);
  });

  it("opens a flagged source, accepts it in one click, and Undo takes the acceptance back", async () => {
    const card = (await flagged(page)) as unknown as ElementHandle<HTMLElement>;
    const id = await card.evaluate((each) => each.getAttribute("data-source-card")!);
    const toggle = (await card.$("[data-row-toggle]"))!;
    if ((await toggle.evaluate((button) => button.getAttribute("aria-expanded"))) === "false") await toggle.click();
    const accept = await page.waitForFunction((key) => [...document.querySelectorAll(`[data-source-card="${key}"] button`)].find((button) => button.textContent?.trim() === "Accept"), {}, id);
    await (accept as unknown as ElementHandle<HTMLButtonElement>).click();
    await page.waitForFunction((key) => document.querySelector("[data-accepted-toast]") && !document.querySelector(`[data-source-card="${key}"]`), WAIT, id);
    expect(recorded(app).length).toBeGreaterThan(0);
    await page.locator("[data-accepted-toast] button").click();
    await page.waitForFunction((key) => !document.querySelector("[data-accepted-toast]") && document.querySelector(`[data-source-card="${key}"]`), WAIT, id);
    expect(recorded(app)).toEqual([]);
  });

  it("opens a card's source in the overlay on its passage, shows the passages either side, and Esc closes it", async () => {
    const card = (await page.waitForFunction(
      () => [...document.querySelectorAll("[data-edit-side] [data-source-card]")].find((each) => each.getAttribute("data-state") !== "edited" && / · p\. \d+/.test(each.textContent ?? "")),
      WAIT,
    )) as unknown as ElementHandle<HTMLElement>;
    await opened(card);
    await (await named(card, "See source")).click();
    await page.waitForSelector("[data-source-overlay] [data-matched]", WAIT);
    const overlay = (await page.$("[data-source-overlay]"))!;
    const shown = () => page.$$eval("[data-source-overlay] article[data-passage]", (found) => found.length);
    expect(await shown()).toBe(1);
    for (const name of ["▲ Show the passage before", "▼ Show the passage after"]) {
      const before = await shown();
      const button = await overlay.$(`::-p-xpath(.//button[normalize-space(.)="${name}"])`);
      if (!button) continue;
      await button.click();
      await page.waitForFunction((count) => document.querySelectorAll("[data-source-overlay] article[data-passage]").length === count + 1, WAIT, before);
    }
    expect(await shown()).toBeGreaterThan(1);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("[data-source-overlay]"), WAIT);
    expect(await page.evaluate(() => document.activeElement?.textContent?.trim())).toBe("See source");
  });

  it("shows the Source cards beside Read view when asked, and Rephrase there selects the sentence in Edit view", async () => {
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/survey?mode=read"));
    await (await page.waitForSelector("[data-read-side] [data-cards-strip]", WAIT))!.click();
    const card = (await page.waitForFunction(
      () => [...document.querySelectorAll("[data-read-side] [data-source-card]")].find((each) => ["weak", "no support", "check"].includes(each.getAttribute("data-state") ?? "")),
      WAIT,
    )) as unknown as ElementHandle<HTMLElement>;
    await opened(card);
    await (await named(card, "Rephrase")).click();
    const citekey = await card.$eval("[data-row-toggle] .truncate", (found) => found.textContent!.split(" · ")[0]!.trim());
    await page.waitForFunction(() => location.hash.includes("mode=edit") && document.activeElement?.closest("[data-edit-side] .cm-content") && String(window.getSelection()).length > 0, WAIT);
    expect(await page.evaluate(() => String(window.getSelection()))).toContain(citekey);
  });

  it("widens the cards by their handle in each view, each card staying level with its line, and keeps the width over a narrow window and a reload", async () => {
    await page.setViewport({ width: 1800, height: 900 });
    await page.reload();
    for (const [mode, by] of [["edit", -200], ["read", -120]] as const) {
      const side = `[data-${mode}-side]`;
      await page.evaluate((name) => (location.hash = `#/drafts/dt-overview/survey?mode=${name}`), mode);
      await page.waitForFunction((where) => document.querySelector(`${where} [data-cards-handle]`)?.checkVisibility(), WAIT, side);
      if (mode === "edit") await page.click(`${side} .cm-scroller`);
      expect(await dragHandle(page, side, by)).toBe(320 - by);
      await waitUntilUnpushedCardsAreLevel(page, side);
      if (mode === "edit") expect(await page.evaluate(() => Boolean(document.activeElement?.closest(".cm-content")))).toBe(true);
    }
    await page.setViewport({ width: 800, height: 900 });
    await page.locator('::-p-xpath(//button[@role="tab"][normalize-space(.)="Draft"])').click();
    await page.waitForFunction(() => document.querySelector("[data-read-side] [data-cards][data-wide]")?.checkVisibility(), WAIT);
    expect(await widthOf(page, "[data-read-side] [data-cards-handle]")).toBe(1);
    expect(await widthOf(page, "[data-read-side] [data-read]")).toBeGreaterThanOrEqual(320);
    await page.setViewport({ width: 600, height: 900 });
    await page.waitForFunction(() => document.querySelector("[data-read-side] [data-cards]:not([data-wide])")?.checkVisibility(), WAIT);
    expect(await page.$eval("[data-read-side] [data-read]", (text) => text.clientHeight)).toBeGreaterThanOrEqual(150);
    await page.setViewport({ width: 1800, height: 900 });
    await page.reload();
    await page.waitForFunction(() => document.querySelector("[data-read-side] [data-cards][data-wide]")?.checkVisibility(), WAIT);
    expect(Math.round(await widthOf(page, "[data-read-side] [data-cards]"))).toBe(440);
  });

  it.each(["edit", "read"])("brings a card tabbed to out of view into view in %s, by scrolling the text, every card staying level with its line", async (mode) => {
    const side = `[data-${mode}-side]`;
    await page.evaluate((name) => (location.hash = `#/drafts/dt-overview/survey?mode=${name}`), mode);
    await page.waitForFunction((where) => document.querySelector(`${where} [data-cards-handle]`)?.checkVisibility(), WAIT, side);
    await page.focus(`${side} [data-row-toggle]`);
    let scrolled = 0;
    for (let tab = 0; tab < 40 && scrolled < 300; tab++) {
      await page.keyboard.press("Tab");
      await vi.waitFor(async () => expect(await focusedControlInCards(page, side)).toMatchObject({ inCards: true, whole: true, boxScroll: 0 }), 5_000);
      scrolled = (await focusedControlInCards(page, side)).textScroll;
    }
    expect(scrolled).toBeGreaterThanOrEqual(300);
    await waitUntilUnpushedCardsAreLevel(page, side);
    expect(await focusedControlInCards(page, side)).toMatchObject({ inCards: true, whole: true, boxScroll: 0 });
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
