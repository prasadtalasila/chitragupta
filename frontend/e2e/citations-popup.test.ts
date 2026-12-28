import { copyFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, seriousViolations } from "./harness";
import { closeBy, focusIsOn, hashOf, LAPTOP, nodeShown, open, openedAs, PHONE, POPUP, pressButton, pressNode, READING, reads, settledPopup, sized, TABLET } from "./popup-kit";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const NETWORK = resolve(fileURLToPath(new URL("../..", import.meta.url)), "tests", "fixtures", "citations", "network.gexf");
const OVERVIEW = "sample_dt_overview_2024";
const HOLM = "W1000000001";
const GRAPH = "#/corpus/citations/graph";
const TABLE = "#/corpus/citations/table";
const CANVAS = "[data-citation-scroll]";
const AROUND = `around=${OVERVIEW}`;
const ROW = `[data-citation-row][data-id="${OVERVIEW}"]`;
const BODY = `${POPUP} [data-popup-body]`;
const BAR = `${POPUP} [data-popup-actions]`;

const still = (ms: number) => new Promise((done) => setTimeout(done, ms));
const box = (page: Page, selector: string) => page.$eval(selector, (found) => found.getBoundingClientRect().toJSON() as DOMRect);
const closed = (page: Page) => page.waitForFunction((popup) => !document.querySelector(popup), {}, POPUP);

async function middle(page: Page, selector: string): Promise<[number, number]> {
  const { left, top, width, height } = await box(page, selector);
  return [left + width / 2, top + height / 2];
}

async function twoInARow(page: Page, other: string, rows: boolean): Promise<void> {
  const seen = await page.$$eval(`${BAR} button`, (all) => all.map((each) => [each.textContent!.trim(), each.getBoundingClientRect().top] as const));
  expect(seen.map(([name]) => name)).toEqual(["Cites and cited by", other]);
  if (rows) expect(new Set(seen.map(([, top]) => top)).size).toBe(1);
}

function smallButtons(page: Page): Promise<(string | null)[]> {
  return page.$$eval(`${POPUP} button`, (all) => all.filter((each) => each.getBoundingClientRect().height < 44).map((each) => each.textContent));
}

async function buttonsStayInView(page: Page): Promise<void> {
  await page.$eval(BODY, (body) => (body.scrollTop = 9_999));
  expect(await page.$eval(BODY, (body) => body.scrollTop)).toBeGreaterThan(20);
  const [body, bar] = [await box(page, BODY), await box(page, BAR)];
  expect(bar.top).toBeGreaterThanOrEqual(body.top - 1);
  expect(bar.bottom).toBeLessThanOrEqual(body.bottom);
  const [x, y] = await middle(page, `${BAR} button`);
  expect(await page.evaluate((left, top) => document.elementFromPoint(left, top)?.textContent?.trim(), x, y)).toBe("Cites and cited by");
}

describe("what a cited paper's popup offers, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    copyFileSync(NETWORK, join(app.project, "papers", "citation-network.gexf"));
  });

  afterAll(() => app?.close());

  it.each([PHONE, TABLET, LAPTOP])("lists what a paper cites and is cited by at $width px by $hand, reads it and comes back with the list open", async (at) => {
    await sized(page, at);
    await open(page, `${GRAPH}?sel=${OVERVIEW}&${AROUND}`, `p:${OVERVIEW}`);
    await openedAs(page, OVERVIEW);
    await page.waitForFunction((popup) => document.querySelector(`${popup} [data-detail-summary]`) && !document.querySelector(popup)!.textContent!.includes("Loading…"), {}, POPUP);
    await twoInARow(page, "Open in table", at.tier !== "wide");
    await settledPopup(page);
    await pressButton(page, "Cites and cited by", at.press);
    await page.waitForSelector("#citation-links");
    await settledPopup(page);
    expect(await seriousViolations(page)).toEqual([]);
    await buttonsStayInView(page);
    if (at.tier === "narrow") expect(await smallButtons(page)).toEqual([]);
    await pressButton(page, "Open paper", at.press);
    await reads(page, OVERVIEW);
    await still(600);
    await pressButton(page, "‹ Details", at.press);
    await page.waitForFunction((popup) => !document.querySelector(popup), {}, READING);
    expect(await page.$("#citation-links")).not.toBeNull();
    await settledPopup(page);
    await page.$eval(`${POPUP} ::-p-xpath(.//button[normalize-space(.)='Holm 2017'])`, (found) => found.scrollIntoView({ block: "center" }));
    await still(200);
    await pressButton(page, "Holm 2017", at.press);
    await openedAs(page, "Holm 2017");
    expect(await page.$("#citation-links")).toBeNull();
    await closeBy(page, "Esc", at.press);
  });

  it.each([PHONE, TABLET, LAPTOP])("goes to the table and back to the graph at $width px by $hand, the paper marked and in view each time", async (at) => {
    await sized(page, at);
    await open(page, `${GRAPH}?sel=${OVERVIEW}&filter=cited_by_count:10..&${AROUND}`, `p:${OVERVIEW}`);
    await openedAs(page, OVERVIEW);
    await settledPopup(page);
    await pressButton(page, "Open in table", at.press);
    await closed(page);
    await focusIsOn(page, `${ROW}[aria-selected="true"] button`);
    expect(await hashOf(page)).toBe(`${TABLE}?filter=cited_by_count:10..&sel=${OVERVIEW}&${AROUND}&show=row`);
    await still(600);
    await at.press(page, await middle(page, `${ROW} button`));
    await openedAs(page, OVERVIEW);
    await settledPopup(page);
    await pressButton(page, "Open in graph", at.press);
    await closed(page);
    await nodeShown(page, `p:${OVERVIEW}`);
    await focusIsOn(page, CANVAS);
    expect(await hashOf(page)).toBe(`${GRAPH}?filter=cited_by_count:10..&sel=${OVERVIEW}&${AROUND}&show=node`);
    await still(400);
    await pressNode(page, `p:${OVERVIEW}`, at.press);
    await openedAs(page, OVERVIEW);
  });

  it.each([TABLET, LAPTOP])("lets the paper shown go at $width px by Esc and by a press by $hand on empty canvas", async (at) => {
    await sized(page, at);
    for (const way of ["Esc", "press"]) {
      await open(page, `${GRAPH}?sel=${OVERVIEW}&${AROUND}&show=node`, `p:${OVERVIEW}`);
      await focusIsOn(page, CANVAS);
      expect(await page.$(POPUP)).toBeNull();
      const { left, top } = await box(page, CANVAS);
      if (way === "Esc") await page.keyboard.press("Escape");
      else await at.press(page, [left + 60, top + 3]);
      await page.waitForFunction((to) => location.hash === to, {}, `${GRAPH}?${AROUND}`);
      expect(await page.$(POPUP)).toBeNull();
    }
  });

  it.each([PHONE, LAPTOP])("opens the popup with a line at $width px when a filter hides the paper shown, and keeps the filter", async (at) => {
    await sized(page, at);
    await page.evaluate((to) => (location.hash = to), `${TABLE}?sel=${HOLM}&find=zzz&filter=work_type%3Areview&show=row`);
    await page.reload();
    await openedAs(page, "Holm 2017");
    expect(await page.$eval(`${POPUP} [data-hidden]`, (line) => line.textContent)).toBe("A filter hides this paper in the table.");
    expect(await hashOf(page)).toBe(`${TABLE}?filter=work_type:review&sel=${HOLM}`);
  });

  it("keeps the words typed after a paper was shown, and opens no popup when they hide it", async () => {
    await sized(page, LAPTOP);
    await page.evaluate((to) => (location.hash = to), `${TABLE}?sel=${HOLM}&show=row`);
    await page.reload();
    await focusIsOn(page, `[data-citation-row][data-id="${HOLM}"][aria-selected="true"] button`);
    await page.type('[data-citations-toolbar] input[placeholder="Filter papers…"]', "anomaly");
    await page.waitForFunction((to) => location.hash === to, {}, `${TABLE}?find=anomaly&sel=${HOLM}&show=row`);
    await still(800);
    expect([await page.$eval('[data-citations-toolbar] input[placeholder="Filter papers…"]', (box) => (box as HTMLInputElement).value), await page.$(POPUP)]).toEqual(["anomaly", null]);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
