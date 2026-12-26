import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, seriousViolations } from "./harness";
import { closeBy, focusIsOn, hashOf, keysScroll, LAPTOP, openedAs, PHONE, POPUP, pressButton, READING, reads, settledPopup, sized, TABLET, WAYS } from "./popup-kit";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const OVERVIEW = "sample_dt_overview_2024";
const TITLE = "Digital Twins: Definitions, Distinctions, and a Short Taxonomy";
const GRID = "[data-results-grid]";
const SCROLLER = "[data-results-scroller]";
const FIND = "#/corpus/search?q=twin";
const CHOSEN = `${FIND}&sel=${OVERVIEW}`;
const DETAILS = `${CHOSEN}&view=detail`;
const FULL = `#/paper/${OVERVIEW}?q=twin&sel=${OVERVIEW}`;

const rowOf = (citekey = OVERVIEW) => `:is(${GRID} [role="row"], [aria-label="Papers"] button)[data-citekey="${citekey}"]`;
const OPENS = `${rowOf()}:is(button), ${rowOf()} [role="gridcell"]`;
const position = (page: Page) => page.evaluate(() => (history.state as { position: number }).position);
const still = (ms: number) => new Promise((done) => setTimeout(done, ms));

async function middle(page: Page, selector: string): Promise<[number, number]> {
  const { left, top, width, height } = await page.$eval(selector, (found) => (found.scrollIntoView({ block: "nearest" }), found).getBoundingClientRect().toJSON() as DOMRect);
  return [left + width / 2, top + height / 2];
}

async function list(page: Page, hash = FIND): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.reload();
  await page.waitForSelector(rowOf());
  await still(100);
}

async function detailsShow(page: Page): Promise<void> {
  await page.waitForSelector(`${POPUP}:not([data-reading])[aria-label="${TITLE}"]`);
  await settledPopup(page);
}

async function closed(page: Page): Promise<void> {
  await page.waitForFunction((popup) => !document.querySelector(popup), {}, POPUP);
}

async function columns(page: Page): Promise<string[]> {
  return page.$$eval(`${GRID} [role="columnheader"]`, (heads) => heads.filter((head) => head.checkVisibility()).map((head) => head.textContent!.trim()));
}

async function sideways(page: Page): Promise<number[]> {
  return page.evaluate((scroller) => [document.documentElement, document.querySelector(scroller)!, document.querySelector("[data-popup-view]")!].map((found) => found.scrollWidth - found.clientWidth), SCROLLER);
}

function coversHeader(page: Page): Promise<boolean> {
  return page.$eval("[data-popup-view]", (view, grid) => {
    const { left, top } = document.querySelector(`${grid} [role="columnheader"]`)!.getBoundingClientRect();
    (view as HTMLElement).inert = false;
    const found = document.elementFromPoint(left + 4, top + 4);
    (view as HTMLElement).inert = true;
    return Boolean(found?.closest("[data-detail-popup]"));
  }, GRID);
}

const PLACES = [LAPTOP, TABLET, PHONE].map((at) => ({ ...at, back: at.tier === "narrow" ? `button[data-citekey="${OVERVIEW}"]` : GRID }));

describe("Find and All papers, their details in the popup, on the sample project's papers", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it.each(PLACES)("opens a row's details at $width px by $hand, scrolls them by key, and closes them each way onto the list", async (at) => {
    await sized(page, { ...at, height: 480 });
    await list(page);
    const start = await position(page);
    for (const way of [...WAYS, "Back"] as const) {
      await at.press(page, await middle(page, OPENS));
      await detailsShow(page);
      expect([await hashOf(page), await position(page)]).toEqual([DETAILS, start + 1]);
      if (way === "✕") {
        await keysScroll(page);
        expect(await seriousViolations(page)).toEqual([]);
      }
      if (way === "Back") await page.goBack();
      else await closeBy(page, way, at.press);
      await closed(page);
      expect([await hashOf(page), await position(page)]).toEqual([CHOSEN, start]);
      await focusIsOn(page, at.back);
      await still(600);
    }
  });

  it.each([LAPTOP, TABLET])("opens the paper from its title at $width px by $hand, and leaves it by ‹ Details and ✕", async (at) => {
    await sized(page, at);
    await list(page);
    const start = await position(page);
    await at.press(page, await middle(page, `${rowOf()} a`));
    await reads(page, OVERVIEW);
    expect([await hashOf(page), await position(page)]).toEqual([`${DETAILS}&read=${OVERVIEW}`, start + 1]);
    const [over, pane] = await page.evaluate((popup) => [popup, '[data-pane="view"]'].map((found) => document.querySelector(found)!.getBoundingClientRect().width), READING);
    expect(over).toBeCloseTo(pane!, 0);
    expect(await coversHeader(page)).toBe(true);
    expect(await seriousViolations(page)).toEqual([]);
    await still(600);
    await pressButton(page, "‹ Details", at.press);
    await detailsShow(page);
    expect([await hashOf(page), await position(page)]).toEqual([DETAILS, start + 1]);
    await pressButton(page, "Open paper", at.press);
    await reads(page, OVERVIEW);
    expect(await position(page)).toBe(start + 2);
    await still(600);
    await closeBy(page, "✕", at.press);
    expect([await hashOf(page), await position(page)]).toEqual([CHOSEN, start]);
    await focusIsOn(page, GRID);
  });

  it.each([LAPTOP, TABLET])("goes from a paper opened by its title straight back to the list by Back at $width px by $hand", async (at) => {
    await sized(page, at);
    await list(page);
    const start = await position(page);
    await at.press(page, await middle(page, `${rowOf()} a`));
    await reads(page, OVERVIEW);
    await page.goBack();
    await closed(page);
    expect([await hashOf(page), await position(page)]).toEqual([CHOSEN, start]);
    await focusIsOn(page, GRID);
  });

  it.each([LAPTOP, TABLET, PHONE])("says at $width px why a linked paper is not in the list, reads the one the link names, and closes each by $hand", async (at) => {
    await sized(page, at);
    const back = at.tier === "narrow" ? "[data-popup-view]" : GRID;
    for (const way of WAYS) {
      await list(page, `${FIND}&sel=gone&view=detail`);
      await openedAs(page, "gone");
      expect(await page.$eval(`${POPUP} [data-popup-body]`, (body) => body.textContent!.trim())).toBe("This paper is not in this list.");
      await settledPopup(page);
      const start = await position(page);
      await closeBy(page, way, at.press);
      expect([await hashOf(page), await position(page)]).toEqual([`${FIND}&sel=gone`, start]);
      await focusIsOn(page, back);
    }
    for (const way of ["✕", "Esc"] as const) {
      await list(page, `${FIND}&sel=gone&view=detail&read=${OVERVIEW}`);
      await reads(page, OVERVIEW);
      expect(await page.$(`${POPUP} ::-p-xpath(.//button[normalize-space(.)='‹ Details'])`)).toBeNull();
      if (way === "✕") expect(await seriousViolations(page)).toEqual([]);
      await closeBy(page, way, at.press);
      expect(await hashOf(page)).toBe(`${FIND}&sel=gone`);
      await focusIsOn(page, back);
    }
  });

  it.each([LAPTOP, TABLET, PHONE])("goes to the full page and back at $width px by $hand, with the same results", async (at) => {
    await sized(page, at);
    await list(page);
    const start = await position(page);
    await at.press(page, await middle(page, OPENS));
    await detailsShow(page);
    await pressButton(page, "Open paper", at.press);
    await reads(page, OVERVIEW);
    await still(600);
    const full = async () => at.press(page, await middle(page, `${READING} ::-p-xpath(.//a[normalize-space(.)='Open full page'])`));
    await full();
    await page.waitForSelector('[data-pane="paper"] article[data-passage]');
    expect(await hashOf(page)).toBe(FULL);
    if (at.tier === "wide") expect(await page.$$eval("[data-reader-list] [role='option']", (found) => found.length)).toBe(4);
    await page.goBack();
    await reads(page, OVERVIEW);
    expect([await hashOf(page), await position(page)]).toEqual([`${DETAILS}&read=${OVERVIEW}`, start + 2]);
    await full();
    await page.waitForSelector('[data-pane="paper"] article[data-passage]');
    await page.click("[data-results-back]");
    await page.waitForSelector(rowOf());
    expect(await page.$(POPUP)).toBeNull();
    expect([await hashOf(page), await position(page)]).toEqual([CHOSEN, start]);
    if (at.tier !== "narrow") await focusIsOn(page, GRID);
  });

  it("follows a title in a new tab with Ctrl, and leaves the list as it was", async () => {
    await sized(page, LAPTOP);
    await list(page, "#/corpus/ledger?status=parsed");
    const link = await middle(page, `${rowOf()} a`);
    for (const button of ["left", "middle"] as const) {
      const opened = new Promise<string>((done) => page.browserContext().once("targetcreated", (target) => done(target.url())));
      if (button === "left") await page.keyboard.down("Control");
      await page.mouse.click(...link, { button });
      if (button === "left") await page.keyboard.up("Control");
      await opened;
      const tabs = await page.browserContext().pages();
      await Promise.all(tabs.filter((tab) => tab !== page).map((tab) => tab.close()));
    }
    await page.bringToFront();
    expect([await hashOf(page), await page.$(POPUP)]).toEqual(["#/corpus/ledger?status=parsed", null]);
    expect(await page.$eval(`${rowOf()} a`, (found) => found.getAttribute("href"))).toBe(`#/paper/${OVERVIEW}?status=parsed&sel=${OVERVIEW}`);
  });

  it.each([LAPTOP, TABLET])("keeps the table's scroll offset at $width px while the details open and close", async (at) => {
    await sized(page, { ...at, height: 400 });
    await list(page, "#/corpus/search");
    const offset = () => page.$eval(SCROLLER, (found) => found.scrollTop);
    await page.$eval(SCROLLER, (found) => (found.scrollTop = 25));
    await still(100);
    expect(await offset()).toBe(25);
    const shown = await page.$eval(SCROLLER, (scroller) => {
      const box = scroller.getBoundingClientRect();
      const row = [...scroller.querySelectorAll('[role="row"][data-citekey]')].find((found) => found.getBoundingClientRect().bottom > box.top + 40)!;
      const at = row.getBoundingClientRect();
      return [at.left + 30, at.bottom - 6] as [number, number];
    });
    await at.press(page, shown);
    await page.waitForSelector(POPUP);
    await settledPopup(page);
    expect(await offset()).toBe(25);
    await closeBy(page, "✕", at.press);
    await still(200);
    expect(await offset()).toBe(25);
    await focusIsOn(page, GRID);
  });

  it("never scrolls the table sideways: Status goes first, then Year and Authors, and the title stays", async () => {
    const all = ["Citekey", "Title", "Authors", "Year", "Status"];
    for (const at of [LAPTOP, TABLET]) {
      await sized(page, at);
      await list(page);
      expect(await sideways(page)).toEqual([0, 0, 0]);
      expect(await columns(page)).toEqual(all.slice(0, at === LAPTOP ? 5 : 3));
    }
    await sized(page, LAPTOP);
    const seen = new Set<string>();
    for (const width of [1100, 760, 704, 660, 592, 560, 512, 480, 380]) {
      await page.$eval('[data-pane="view"]', (pane, px) => (pane as HTMLElement).style.setProperty("width", `${px}px`), width);
      await still(50);
      expect(await page.$eval(SCROLLER, (found) => found.scrollWidth - found.clientWidth)).toBe(0);
      const shown = await columns(page);
      expect(shown).toEqual(all.slice(0, shown.length));
      expect(shown).toContain("Title");
      seen.add(String(shown.length));
    }
    expect([...seen]).toEqual(["5", "4", "3", "2"]);
    await page.$eval('[data-pane="view"]', (pane) => (pane as HTMLElement).style.removeProperty("width"));
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
