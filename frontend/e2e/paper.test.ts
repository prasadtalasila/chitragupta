import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, PAGES, seriousViolations, stop, textOf, widthOf } from "./harness";

const PANE = '[data-pane="paper"]';
const BOX = "#agent-prompt";
const OVERVIEW = "sample_dt_overview_2024";
const FACTORY = "sample_dt_factory_2022";
const ANOMALY = "sample_ml_anomaly_2023";
const INTEROP = "sample_std_interop_2021";
const SYNC = "sample_dt_sync_2023";

async function open(page: Page, citekey: string, query = ""): Promise<void> {
  await page.evaluate((hash) => (location.hash = hash), `#/workspace/${citekey}${query}`);
}

async function focusedName(page: Page): Promise<string | null> {
  return page.evaluate(() => document.activeElement?.getAttribute("aria-label") ?? null);
}

async function showShort(page: Page): Promise<void> {
  await page.click(`${PANE} button[aria-label="Show short passages"]`);
  await page.waitForFunction((pane) => document.querySelectorAll(`${pane} article[data-passage]`).length === 4, {}, PANE);
}

async function prompted(page: Page, text: string): Promise<void> {
  await page.waitForFunction(
    (box, value) => document.activeElement?.id === box && (document.activeElement as HTMLTextAreaElement).value === value,
    {},
    BOX.slice(1),
    text,
  );
}

async function primaryEnter(page: Page): Promise<void> {
  await page.keyboard.down("Control");
  await page.keyboard.press("Enter");
  await page.keyboard.up("Control");
}

function overlaps(page: Page): Promise<number> {
  return page.$$eval(`${PANE} article[data-passage]`, (articles) => {
    const boxes = articles.map((article) => article.getBoundingClientRect()).sort((a, b) => a.top - b.top);
    return boxes.slice(1).filter((box, index) => box.top < (boxes[index] as DOMRect).bottom - 0.5).length;
  });
}

// Characters per rendered line of the longest passage: one rect per character, grouped by its top.
function lineLengths(page: Page): Promise<number[]> {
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

function longestText(page: Page): Promise<{ width: number; room: number; measure: number; right: number }> {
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

describe("the Paper pane, on the sample project's papers", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ papers: [OVERVIEW, FACTORY, ANOMALY, INTEROP] });
    page = app.page;
    await textOf(page, "header", "Connected");
  });

  afterAll(() => app?.close());

  it("shows a paper's Docling passages, labelled with their page, and the count", async () => {
    await open(page, OVERVIEW);
    const text = await textOf(page, PANE, "docling · 4 passages");
    expect(text).toContain("Digital Twins: Definitions, Distinctions, and a Short Taxonomy");
    expect(text).toContain("Page 1 · Heading");
    await showShort(page);
    expect(await textOf(page, PANE, "Page 2 · Table")).toContain("2 short passages shown");
    const table = await page.$$eval(`${PANE} article p:last-child`, (texts) => texts[2]?.textContent);
    expect(table).toBe("| kind | scope |\n| - | - |\n| model | asset |");
    await page.click(`${PANE} button[aria-label="Hide short passages"]`);
    await textOf(page, PANE, "2 short passages hidden");
  });

  it("hides the short passages under config.toml's default minimum, but not a heading", async () => {
    await open(page, OVERVIEW);
    await textOf(page, PANE, "2 short passages hidden");
    const shown = await page.$$eval(`${PANE} article[data-passage]`, (articles) => articles.map((a) => a.getAttribute("aria-label")));
    expect(shown).toEqual(["Passage 1 of 4, page 1", "Passage 4 of 4, page 2"]);
  });

  it("shows a paper read from its parsed pages, each a whole page that is not quotable", async () => {
    await open(page, FACTORY);
    const text = await textOf(page, PANE, `${FACTORY} · pages · 3 pages`);
    expect(text).toContain("Page 2 · Whole page; not quotable");
    expect(text).toContain("Second page.");
  });

  it("shows the empty state with the ladder's reason", async () => {
    await open(page, INTEROP);
    const text = await textOf(page, PANE, "No passages to show");
    expect(text).toContain(`No passages to show for ${INTEROP}.`);
    expect(text).toContain("status is parse_failed -- no current parsed text");
  });

  it("shows the core's words for a key the corpus does not hold", async () => {
    app.expected.push(`404 /api/paper?citekey=${SYNC}`);
    await open(page, SYNC);
    expect(await textOf(page, `${PANE} [role="status"]`, "corpus")).toContain(`${SYNC} is not in the corpus`);
    expect(await page.$$eval(`${PANE} button`, (buttons) => buttons.map((b) => b.textContent?.trim()))).toContain("Try again");
  });

  it("says it is loading while the server's answer is held", async () => {
    await page.evaluate(() => {
      const held = window as unknown as { release?: () => void };
      const real = window.fetch.bind(window);
      window.fetch = (input, init) => {
        if (!String(input).startsWith("/api/paper")) return real(input, init);
        return new Promise((done) => (held.release = () => done(real(input, init))));
      };
    });
    await open(page, ANOMALY);
    expect(await textOf(page, PANE, "Loading the paper…")).toContain(ANOMALY);
    expect(await page.$(`${PANE} [aria-busy="true"]`)).not.toBeNull();
    await page.evaluate(() => (window as unknown as { release: () => void }).release());
    await textOf(page, PANE, `pages · ${PAGES} pages`);
    await page.reload();
    await textOf(page, "header", "Connected");
  });

  it("keeps the focused passage across fifty screens of scrolling, and ↓ continues from it", async () => {
    await open(page, ANOMALY);
    await textOf(page, PANE, `pages · ${PAGES} pages`);
    await page.click(`${PANE} article[data-passage]`);
    expect(await focusedName(page)).toBe(`Page 1 of ${PAGES}`);
    for (let screen = 0; screen < 50; screen += 1) await page.mouse.wheel({ deltaY: 900 });
    await page.waitForFunction((pane) => (document.querySelector(`${pane} [role="feed"]`)?.parentElement?.scrollTop ?? 0) > 20000, {}, PANE);
    expect(await focusedName(page)).toBe(`Page 1 of ${PAGES}`);
    await page.keyboard.press("ArrowDown");
    await page.waitForFunction((name) => document.activeElement?.getAttribute("aria-label") === name, {}, `Page 2 of ${PAGES}`);
    await page.keyboard.press("End");
    await page.waitForFunction((name) => document.activeElement?.getAttribute("aria-label") === name, {}, `Page ${PAGES} of ${PAGES}`);
  });

  it("keeps the passages' measured heights apart after a tier change and a handle drag", async () => {
    await open(page, OVERVIEW);
    await textOf(page, PANE, "docling · 4 passages");
    expect(await overlaps(page)).toBe(0);
    await atWidth(page, 1024, "medium");
    expect(await overlaps(page)).toBe(0);
    const handle = await page.$('[role="separator"]');
    const box = await handle?.boundingBox();
    await page.mouse.move((box?.x ?? 0) + 2, (box?.y ?? 0) + 40);
    await page.mouse.down();
    await page.mouse.move((box?.x ?? 0) - 200, (box?.y ?? 0) + 40, { steps: 5 });
    await page.mouse.up();
    expect(await overlaps(page)).toBe(0);
    await atWidth(page, 1440, "wide");
    expect(await overlaps(page)).toBe(0);
  });

  it.each(["light", "dark"])("fills the pane with a passage's lines, up to the measure, in the %s theme", async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await atWidth(page, 1440, "wide");
    await open(page, OVERVIEW);
    await textOf(page, PANE, "docling · 4 passages");
    const narrow = await longestText(page);
    expect(narrow.width).toBeCloseTo(narrow.room, 0);
    expect(narrow.width).toBeLessThan(narrow.measure);
    expect(narrow.right).toBeLessThanOrEqual(await widthOf(page, PANE));
    await atWidth(page, 3840, "wide");
    const wide = await longestText(page);
    expect(wide.width).toBeCloseTo(wide.measure, 0);
    expect(wide.room).toBeGreaterThan(wide.measure);
    expect(Math.max(...(await lineLengths(page)))).toBeGreaterThan(150);
    await atWidth(page, 1440, "wide");
  });

  it.each([
    ["light", 1440, "wide"],
    ["dark", 1440, "wide"],
    ["light", 375, "narrow"],
    ["dark", 375, "narrow"],
  ])("has no serious or critical axe-core violation in the %s theme at %ipx", async (theme, width, tier) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await atWidth(page, width, tier);
    await open(page, OVERVIEW, "?pane=paper");
    await textOf(page, PANE, "docling · 4 passages");
    await page.click(`${PANE} article[data-passage]`);
    expect(await seriousViolations(page)).toEqual([]);
    if (width === 375) expect(await hasHorizontalScroll(page)).toBe(false);
  });

  it("puts a passage, its key and its page in the prompt by mouse and by Ctrl+Enter, and sends it as typed", async () => {
    const second = `From ${OVERVIEW}, page 1 (passage 2 of 4, docling):\n\n> A digital twin mirrors a physical asset.\n\n`;
    const third = `From ${OVERVIEW}, page 2 (passage 3 of 4, docling):\n\n> | kind | scope |\n> | - | - |\n> | model | asset |\n\n`;
    await page.evaluate(() => localStorage.setItem("chitragupta.theme", "light"));
    await page.reload();
    await atWidth(page, 1440, "wide");
    await open(page, OVERVIEW);
    await textOf(page, PANE, "docling · 4 passages");
    await showShort(page);
    const passages = await page.$$(`${PANE} article[data-passage]`);
    await passages[1]?.click();
    await page.waitForSelector(`${PANE} article[aria-current="true"] button`);
    const ask = await page.$$(`${PANE} article[aria-current="true"] button`);
    await ask[0]?.click();
    await prompted(page, second);
    expect(await textOf(page, "[data-ask-said]", "added")).toBe("Passage added to the prompt");
    await passages[2]?.focus();
    await primaryEnter(page);
    await prompted(page, second + third);
    expect(await page.$eval(BOX, (box) => (box as HTMLTextAreaElement).selectionStart)).toBe((second + third).length);
    await primaryEnter(page);
    await page.waitForFunction(
      (text) => [...document.querySelectorAll('[data-pane="agent"] [data-item="text"]')].some((item) => item.textContent === text),
      {},
      second + third,
    );
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });

  it("keeps a loaded paper's text when the server stops, and cannot load another", async () => {
    await atWidth(page, 1440, "wide");
    await open(page, OVERVIEW);
    await textOf(page, PANE, "2 short passages shown");
    await stop(app.server);
    expect(await textOf(page, PANE, "loaded earlier")).toContain("The server is not answering; this text was loaded earlier.");
    expect(await page.$$(`${PANE} article[data-passage]`)).toHaveLength(4);
    await open(page, SYNC);
    expect(await textOf(page, PANE, "cannot load")).toContain("The paper cannot load while the server is not answering.");
  });
});

// P2, measured first at 4.2 MB, 256 ms to answer and 434 ms to the first passage painted; the times
// leave room for a slower CI runner.
const LONG_BUDGET = { bytes: 5_000_000, route: 2_000, painted: 4_000 };

describe("the Paper pane, on the longest paper measured", () => {
  let app: App;

  beforeAll(async () => {
    app = await launch({ papers: ["--long", OVERVIEW] });
    await textOf(app.page, "header", "Connected");
  });

  afterAll(() => app?.close());

  it("loads 20,300 passages in one answer and paints the first within the budget", async () => {
    const page = app.page;
    await page.evaluate(() => (window as unknown as { asked: number }).asked = performance.now());
    await open(page, OVERVIEW);
    await page.waitForSelector(`${PANE} article[data-passage]`, { timeout: 60_000 });
    const cost = await page.evaluate(async () => {
      await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
      const route = performance.getEntriesByType("resource").find((entry) => entry.name.includes("/api/paper")) as PerformanceResourceTiming;
      return {
        painted: performance.now() - (window as unknown as { asked: number }).asked,
        route: route.responseEnd - route.startTime,
        bytes: route.decodedBodySize,
      };
    });
    expect(cost.bytes).toBeLessThan(LONG_BUDGET.bytes);
    expect(cost.route).toBeLessThan(LONG_BUDGET.route);
    expect(cost.painted).toBeLessThan(LONG_BUDGET.painted);
    expect(await textOf(page, PANE, "docling · 20300 passages")).toContain(OVERVIEW);
    expect(app.problems).toEqual([]);
  });
});
