import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, seriousViolations } from "./harness";
import { clearOf, closeBy, focusIsOn, hashOf, LAPTOP, node, nodeShown, open, openedAs, PHONE, POPUP, type Press, pressButton, pressNode, READING, reads, settledPopup, sized, TABLET } from "./popup-kit";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const TWIN = "digital twin";
const FACTORY = "sample_dt_factory_2022";
const TITLE = "A Digital Twin on the Factory Floor: an Eighteen-Month Case Study";
const GRAPH = "#/corpus/topics/graph";
const TABLE = "#/corpus/topics/table";
const PINNED = `${GRAPH}?pin=digital+twin`;
const CANVAS = "[data-topic-canvas]";
const ROW = `[data-topic-row][data-label="${TWIN}"]`;
const BODY = `${POPUP} [data-popup-body]`;
const BAR = `${POPUP} [data-popup-actions]`;

const still = (ms: number) => new Promise((done) => setTimeout(done, ms));
const box = (page: Page, selector: string) => page.$eval(selector, (found) => found.getBoundingClientRect().toJSON() as DOMRect);
const closed = (page: Page) => page.waitForFunction((popup) => !document.querySelector(popup), {}, POPUP);

async function middle(page: Page, selector: string): Promise<[number, number]> {
  const { left, top, width, height } = await box(page, selector);
  return [left + width / 2, top + height / 2];
}

async function choose(page: Page, at: { press: Press }): Promise<void> {
  await open(page, PINNED, `t:${TWIN}`);
  await still(600);
  await pressNode(page, `t:${TWIN}`, at.press);
  await openedAs(page, TWIN);
  await clearOf(page, `t:${TWIN}`);
}

async function twoInARow(page: Page): Promise<void> {
  const seen = await page.$$eval(`${BAR} button`, (all) => all.map((each) => [each.textContent!.trim(), each.getBoundingClientRect().top] as const));
  expect(seen.map(([name]) => name)).toEqual(["Remove from graph", "Open in table"]);
  expect(new Set(seen.map(([, top]) => top)).size).toBe(1);
}

async function inView(page: Page, { left, top, right, bottom }: Pick<DOMRect, "left" | "top" | "right" | "bottom">): Promise<void> {
  const view = await box(page, "[data-popup-view]");
  expect([left >= view.left, top >= view.top, right <= view.right, bottom <= view.bottom]).toEqual([true, true, true, true]);
}

async function buttonsStayInView(page: Page): Promise<void> {
  await page.$eval(BODY, (body) => (body.scrollTop = 9_999));
  expect(await page.$eval(BODY, (body) => body.scrollTop)).toBeGreaterThan(20);
  const [body, bar] = [await box(page, BODY), await box(page, BAR)];
  expect(bar.top).toBeGreaterThanOrEqual(body.top - 1);
  expect(bar.bottom).toBeLessThanOrEqual(body.bottom);
  const [x, y] = await middle(page, `${BAR} button`);
  expect(await page.evaluate((left, top) => document.elementFromPoint(left, top)?.textContent?.trim(), x, y)).toBe("Remove from graph");
}

describe("what a topic's popup offers, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it.each([PHONE, TABLET, LAPTOP])("shows a topic's papers at $width px by $hand, reads one and comes back to the list where it was", async (at) => {
    await sized(page, at);
    await choose(page, at);
    await twoInARow(page);
    expect(await page.$$eval(`${POPUP} [data-papers-table] tbody tr`, (rows) => rows.length)).toBe(5);
    expect(await seriousViolations(page)).toEqual([]);
    await buttonsStayInView(page);
    if (at.tier === "narrow") {
      const small = await page.$$eval(`${POPUP} button`, (all) => all.filter((each) => each.getBoundingClientRect().height < 44).map((each) => each.textContent));
      expect(small).toEqual([]);
    }
    await page.$eval(BODY, (body) => (body.scrollTop = 40));
    const left = await page.$eval(BODY, (body) => body.scrollTop);
    await pressButton(page, TITLE, at.press);
    await reads(page, FACTORY);
    await still(600);
    await pressButton(page, "‹ Details", at.press);
    await page.waitForFunction((popup) => !document.querySelector(popup), {}, READING);
    await page.waitForFunction((title) => document.activeElement?.textContent?.trim() === title, {}, TITLE);
    expect(await page.$eval(BODY, (body) => body.scrollTop)).toBe(left);
    expect(await page.$("[data-papers-table]")).not.toBeNull();
    await settledPopup(page);
    await closeBy(page, "✕", at.press);
  });

  it.each([PHONE, TABLET, LAPTOP])("opens a link at $width px by $hand on the graph, reads a paper of both topics, and Esc leads back step by step", async (at) => {
    await sized(page, at);
    await open(page, PINNED, "t:anomaly detection");
    await still(600);
    const [one, other] = [(await node(page, `t:${TWIN}`))!.point, (await node(page, "t:anomaly detection"))!.point];
    await at.press(page, [(one[0] + other[0]) / 2 + 4, (one[1] + other[1]) / 2 + 4]);
    await page.waitForSelector(`${POPUP} [data-link-card]`);
    expect(await page.$eval(POPUP, (found) => found.getAttribute("aria-label"))).toMatch(/digital twin/);
    expect(await seriousViolations(page)).toEqual([]);
    await settledPopup(page);
    const citekey = await page.$eval(`${POPUP} [data-papers-table] button`, (found) => found.textContent!.trim());
    await pressButton(page, citekey, at.press);
    await reads(page, citekey);
    await still(600);
    await page.keyboard.press("Escape");
    await page.waitForFunction((popup) => !document.querySelector(popup), {}, READING);
    await page.waitForSelector(`${POPUP} [data-link-card]`);
    await settledPopup(page);
    await closeBy(page, "Esc", at.press);
    expect(await hashOf(page)).toBe(PINNED);
  });

  it.each([PHONE, TABLET, LAPTOP])("goes on to a linked topic at $width px by $hand, and adds it to the graph", async (at) => {
    await sized(page, at);
    await choose(page, at);
    await page.$eval(`${POPUP} [data-linked] li button`, (found) => found.scrollIntoView({ block: "center" }));
    await still(200);
    await pressButton(page, "anomaly detection", at.press);
    await openedAs(page, "anomaly detection");
    await clearOf(page, "t:anomaly detection");
    await pressButton(page, "Add to graph", at.press);
    await closed(page);
    await page.waitForFunction(() => document.querySelectorAll("[data-around]").length === 2);
    expect(await hashOf(page)).toBe(`${GRAPH}?pin=digital+twin&pin=anomaly+detection`);
  });

  it.each([PHONE, TABLET, LAPTOP])("goes to the table and back to the graph at $width px by $hand, the topic marked and in view each time", async (at) => {
    await sized(page, at);
    await open(page, `${PINNED}&groups=2`, `t:${TWIN}`);
    await page.evaluate((to) => (location.hash = to), `${PINNED}&groups=2&sel=${encodeURIComponent(TWIN)}`);
    await openedAs(page, TWIN);
    await settledPopup(page);
    await pressButton(page, "Open in table", at.press);
    await closed(page);
    await focusIsOn(page, `${ROW}[aria-selected="true"] button`);
    expect(await hashOf(page)).toBe(`${TABLE}?pin=digital+twin&sel=digital+twin&groups=2&show=row`);
    await inView(page, await box(page, `${ROW} button`));
    await still(600);
    await at.press(page, await middle(page, `${ROW} button`));
    await openedAs(page, TWIN);
    await settledPopup(page);
    await pressButton(page, "Open in graph", at.press);
    await closed(page);
    await nodeShown(page, `t:${TWIN}`);
    await focusIsOn(page, CANVAS);
    expect(await hashOf(page)).toBe(`${PINNED}&sel=digital+twin&groups=2&show=node`);
    await still(400);
    const { x1, y1, x2, y2 } = (await node(page, `t:${TWIN}`))!.box;
    await inView(page, { left: x1, top: y1, right: x2, bottom: y2 });
    await pressNode(page, `t:${TWIN}`, at.press);
    await openedAs(page, TWIN);
  });

  it.each([PHONE, TABLET, LAPTOP])("reads a path's evidence over the path at $width px by $hand, and leaves it each way with the path as it was", async (at) => {
    await sized(page, at);
    const path = "#/corpus/topics/path?pin=digital+twin&pin=interoperability+standards&ask=path-semantic";
    await page.evaluate((to) => (location.hash = to), path);
    await page.reload();
    const link = "[data-path-hops] li li:first-child a";
    await page.waitForSelector(link);
    const [citekey, href] = await page.$eval(link, (found) => [found.textContent!, found.getAttribute("href")]);
    expect(href).toBe(`#/paper/${citekey}`);
    const position = () => page.evaluate(() => (history.state as { position: number }).position);
    const start = await position();
    for (const way of ["✕", "Esc", "Back"] as const) {
      await page.focus(link);
      await at.press(page, await middle(page, link));
      await reads(page, citekey!);
      expect([await hashOf(page), await position()]).toEqual([`${path}&read=${citekey}`, start + 1]);
      await still(600);
      if (way === "Back") await page.goBack();
      else await closeBy(page, way, at.press);
      await closed(page);
      expect([await hashOf(page), await position()]).toEqual([path, start]);
      await focusIsOn(page, link);
      await still(600);
    }
  });

  it.each([TABLET, LAPTOP])("lets the topic shown go at $width px by Esc and by a press by $hand on empty canvas", async (at) => {
    await sized(page, at);
    const link = `${PINNED}&sel=${encodeURIComponent(TWIN)}&show=node`;
    for (const way of ["Esc", "press"]) {
      await open(page, link, `t:${TWIN}`);
      await focusIsOn(page, CANVAS);
      expect(await page.$(POPUP)).toBeNull();
      const { left, top } = await box(page, CANVAS);
      if (way === "Esc") await page.keyboard.press("Escape");
      else await at.press(page, [left + 3, top + 3]);
      await page.waitForFunction((to) => location.hash === to, {}, PINNED);
      expect(await page.$(POPUP)).toBeNull();
    }
  });

  it.each([TABLET, LAPTOP])("chooses nothing in the table at $width px on the second press of a double press by $hand on Open in table", async (at) => {
    await sized(page, at);
    await choose(page, at);
    await pressButton(page, "Open in table", async (on, point) => {
      if (at.hand === "mouse") return on.mouse.click(...point, { count: 2 });
      await at.press(on, point);
      await at.press(on, point);
    });
    await focusIsOn(page, `${ROW} button`);
    await still(700);
    expect([await page.$(POPUP), await hashOf(page)]).toEqual([null, `${TABLE}?pin=digital+twin&sel=digital+twin&show=row`]);
  });

  it("lets the buttons scroll away on a phone under 700px high, for the list", async () => {
    await sized(page, { ...PHONE, height: 667 });
    await choose(page, PHONE);
    await page.$eval(BODY, (body) => (body.scrollTop = 200));
    const [body, bar] = [await box(page, BODY), await box(page, BAR)];
    expect(bar.bottom).toBeLessThan(body.top);
  });

  it("keeps the filter typed beside a marked row over a new width, and places the row again after a reload", async () => {
    await sized(page, LAPTOP);
    await page.evaluate((to) => (location.hash = to), `${TABLE}?sel=${encodeURIComponent(TWIN)}&show=row`);
    await focusIsOn(page, `${ROW} button`);
    await page.reload();
    await focusIsOn(page, `${ROW} button`);
    await page.type("[data-topic-search] input", "anomaly");
    const typed = `${TABLE}?sel=digital+twin&q=anomaly&show=row`;
    await page.waitForFunction((to) => location.hash === to, {}, typed);
    for (const at of [{ ...TABLET, width: 1000 }, PHONE, LAPTOP]) {
      await sized(page, at);
      await still(300);
      expect([await hashOf(page), await page.$(ROW), await page.$(POPUP)]).toEqual([typed, null, null]);
    }
    await page.reload();
    await focusIsOn(page, `${ROW} button`);
    expect(await hashOf(page)).toBe(`${TABLE}?sel=digital+twin&show=row`);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
