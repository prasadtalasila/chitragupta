import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";

const BOX = "[data-search-box]";
const POPUP = "#quick-find";
const SYNC = "sample_dt_sync_2023";
const KEYS = ["sample_dt_overview_2024", SYNC, "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const HEADING = "[data-screen-heading]";
const ICON = 'header [aria-label="Search"]';
const FACTORY = "sample_dt_factory_2022";

async function controlK(page: Page): Promise<void> {
  await page.keyboard.down("Control");
  await page.keyboard.press("k");
  await page.keyboard.up("Control");
  await page.waitForFunction((box) => document.activeElement?.matches(box), {}, BOX);
}

function valueOf(page: Page): Promise<string> {
  return page.$eval(BOX, (box) => (box as HTMLInputElement).value);
}

function chosen(page: Page): Promise<string | undefined> {
  return page.$eval('[role="search"] [role="radio"][aria-checked="true"]', (found) => found.textContent?.trim());
}

async function phone(page: Page, width = 390, height = 844): Promise<void> {
  await page.setViewport({ width, height });
  await page.waitForSelector('body [data-tier="narrow"]');
}

async function visit(page: Page, hash: string, screen: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(`[data-screen="${screen}"] ${HEADING}`);
}

async function tap(page: Page, selector: string): Promise<void> {
  const found = (await page.waitForSelector(selector, { visible: true }))!;
  await found.tap();
}

async function pressed(page: Page, on: boolean): Promise<void> {
  await page.waitForSelector(`${ICON}[aria-pressed="${on}"]`);
  await page.waitForFunction((box, shown) => Boolean(document.querySelector(box)?.checkVisibility()) === shown, {}, BOX, on);
}

function boxes(page: Page): Promise<{ count: number; pane: string | null }> {
  return page.$$eval(`${BOX}, form[aria-label="Find a paper"]`, (all) => ({ count: all.length, pane: all[0]?.closest("[data-pane]")?.getAttribute("data-pane") ?? null }));
}

// Each option a press reaches, inside the window: what the pane's scrolling or a layer above it would cut off is not.
// The last pixels are left out, where Firefox draws the list's own scrollbar over it.
function reachable(page: Page): Promise<{ options: number; reached: number; inside: boolean; least: number }> {
  return page.$eval(POPUP, (popup) => {
    const box = popup.getBoundingClientRect();
    const options = [...popup.querySelectorAll('[role="option"]')].filter((option) => option.getBoundingClientRect().bottom <= box.bottom);
    const reached = options.filter((option) => {
      const { left, right, top, bottom } = option.getBoundingClientRect();
      return [left + 2, right - 20].every((x) => option.contains(document.elementFromPoint(x, (top + bottom) / 2)));
    });
    return {
      options: options.length,
      reached: reached.length,
      inside: box.left >= 0 && box.top >= 0 && box.right <= innerWidth && box.bottom <= innerHeight,
      least: Math.min(...options.map((option) => option.getBoundingClientRect().height)),
    };
  });
}

describe("one search on Home, in the page on a phone", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: KEYS, start: "" });
    page = app.page;
    await textOf(page, "header", "Connected");
  });

  afterAll(() => app?.close());

  it.each([
    [390, "narrow", "main"],
    [1024, "medium", null],
    [1440, "wide", null],
  ] as const)("draws one box on Home at %ipx", async (width, tier, pane) => {
    await atWidth(page, width, tier);
    expect(await boxes(page)).toEqual({ count: 1, pane });
    expect(await hasHorizontalScroll(page)).toBe(false);
  });

  it("is under Home's heading on a phone, whole, without taking the focus", async () => {
    await phone(page);
    await visit(page, "#/activity", "activity");
    await pressed(page, false);
    await visit(page, "#/", "landing");
    await pressed(page, true);
    await page.waitForFunction((heading) => document.activeElement?.matches(heading), {}, HEADING);
    const place = await page.evaluate(
      (heading, box) => {
        const [above, own, body] = [document.querySelector(heading)!, document.querySelector(box)!, document.querySelector('[data-pane="main"] [data-pane-body]')!].map((found) => found.getBoundingClientRect()) as [DOMRect, DOMRect, DOMRect];
        const radios = [...document.querySelectorAll('[role="search"] [role="radio"]')].map((found) => found.getBoundingClientRect());
        return { below: own.top >= above.bottom, above: own.bottom <= body.top, least: Math.min(own.height, ...radios.flatMap((radio) => [radio.width, radio.height])) };
      },
      HEADING,
      BOX,
    );
    expect(place).toEqual({ below: true, above: true, least: 44 });
  });

  it.each([
    [320, 640],
    [390, 844],
    [844, 390],
  ])("opens the suggestions over the page at %i x %i, each in reach", async (width, height) => {
    await phone(page, width, height);
    await tap(page, BOX);
    await page.keyboard.type("sample");
    await textOf(page, POPUP, "Citekeys");
    const found = await reachable(page);
    expect(found).toMatchObject({ inside: true, reached: found.options });
    expect(found.options).toBeGreaterThan(1);
    expect(found.least).toBeGreaterThanOrEqual(44);
    expect(await hasHorizontalScroll(page)).toBe(false);
    if (height > width) expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLInputElement).value === "", {}, BOX);
  });

  it("opens a paper chosen by touch, and its own screen starts with the bar closed", async () => {
    await phone(page);
    await tap(page, BOX);
    await page.keyboard.type("factory");
    await tap(page, `${POPUP} [role="option"]`);
    await page.waitForFunction((key) => location.hash === `#/paper/${key}`, {}, FACTORY);
    await pressed(page, false);
    await page.waitForSelector(`[data-screen="reader"] ${HEADING}`);
    await visit(page, "#/", "landing");
    expect(await valueOf(page)).toBe("factory");
    await tap(page, BOX);
    await page.keyboard.press("Escape");
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLInputElement).value === "", {}, BOX);
  });

  it("switches to Query by touch and sends one", async () => {
    await tap(page, '[role="search"] [role="radio"][aria-checked="false"]');
    expect(await chosen(page)).toBe("Query");
    await page.keyboard.type("synchronisation");
    await textOf(page, POPUP, "Query the papers for synchronisation");
    await tap(page, `${POPUP} [role="option"]`);
    await page.waitForFunction(() => location.hash === "#/corpus/query?q=synchronisation");
    await pressed(page, false);
    await page.waitForSelector(`[data-query-page] [data-citekey="${SYNC}"]`);
    await visit(page, "#/", "landing");
  });

  it("hides and shows by the icon, keeping the text, with the focus on the icon and then in the box", async () => {
    await tap(page, BOX);
    await page.keyboard.type("twin");
    await tap(page, ICON);
    await pressed(page, false);
    expect(await page.evaluate((icon) => document.activeElement?.matches(icon), ICON)).toBe(true);
    await tap(page, ICON);
    await pressed(page, true);
    await page.waitForFunction((box) => document.activeElement?.matches(box), {}, BOX);
    expect(await valueOf(page)).toBe("twin");
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
  });

  it.each([
    ["#/", "landing", "main"],
    ["#/corpus/search", "corpus", "view"],
    [`#/paper/${SYNC}`, "reader", "paper"],
    ["#/drafts/dt-overview/survey", "draft", "step"],
    ["#/book/content/drafts/twin-basics?stop=outline", "book", "stop"],
    ["#/drafts/dt-overview/survey/-/dossier", "dossier", "file"],
    ["#/drafts/dt-overview/survey/-/reviews", "review", "report"],
    ["#/activity", "activity", "main"],
  ])("opens from the Agent tab of %s, by the icon and by Ctrl+K", async (hash, screen, pane) => {
    await visit(page, hash, screen);
    const toAgent = async () => {
      await tap(page, '[role="tablist"][aria-label="Screens"] [role="tab"]:last-of-type');
      await page.waitForFunction(() => document.querySelector('[data-pane="agent"]')?.checkVisibility());
      await pressed(page, false);
    };
    for (const open of [() => tap(page, ICON), () => controlK(page)]) {
      await toAgent();
      await open();
      await pressed(page, true);
      await page.waitForFunction((box) => document.activeElement?.matches(box), {}, BOX);
      expect(await boxes(page)).toEqual({ count: 1, pane });
    }
  });

  it("opens the suggestions over a topic's details", async () => {
    await visit(page, "#/corpus/topics/table?sel=digital%20twin", "corpus");
    await page.waitForSelector("[data-detail-popup]");
    await controlK(page);
    await page.keyboard.type("sample");
    await textOf(page, POPUP, "Citekeys");
    const found = await reachable(page);
    expect(found).toMatchObject({ inside: true, reached: found.options });
    const [over, under] = await page.evaluate((popup) => [popup, "[data-detail-popup]"].map((at) => document.querySelector(at)!.getBoundingClientRect().toJSON() as DOMRect), POPUP);
    expect(over!.bottom).toBeGreaterThan(under!.top);
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLInputElement).value === "", {}, BOX);
    expect(await page.$("[data-detail-popup]")).not.toBeNull();
  });

  it("keeps the caret and the text while the window changes tier", async () => {
    await visit(page, "#/", "landing");
    await tap(page, BOX);
    await page.keyboard.type("twin");
    for (const [width, tier] of [[1024, "medium"], [390, "narrow"], [1440, "wide"]] as const) {
      await atWidth(page, width, tier);
      await page.waitForFunction((box) => document.activeElement?.matches(box), {}, BOX);
      expect([(await boxes(page)).count, await valueOf(page)]).toEqual([1, "twin"]);
    }
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
