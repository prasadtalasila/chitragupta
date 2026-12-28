import { copyFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import type { HTTPRequest, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { axes, graph, over, pointOf, stands } from "./citations-kit";
import { type App, FIREFOX, launch } from "./harness";
import { LAPTOP, openedAs, PHONE, POPUP, type Press, pressButton, settledPopup, sized, TABLET } from "./popup-kit";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const FIXTURE = resolve(fileURLToPath(new URL("../..", import.meta.url)), "tests", "fixtures", "citations", "network.gexf");
const CANVAS = "[data-citation-canvas] canvas";
const READY = { table: "[data-citation-row]", graph: CANVAS } as const;
const HOLM = "W1000000001";
const OVERVIEW = "sample_dt_overview_2024";
const AROUND = `?around=${OVERVIEW}`;
const SCROLLER = "[data-citation-scroll]";

type View = keyof typeof READY;

async function answered(page: Page, papers: number): Promise<void> {
  await page.waitForFunction(
    (want) => document.querySelector('[data-citations-toolbar] [role="status"][aria-busy="false"]')?.textContent?.startsWith(`${want} of 11 papers`),
    {},
    papers,
  );
}

async function visit(page: Page, view: View, query = "", papers = 11): Promise<void> {
  await page.evaluate((to) => (location.hash = to), `#/corpus/citations/${view}${query}`);
  await page.waitForSelector(`[data-citations-view="${view}"] ${READY[view]}`);
  if (view === "table") await answered(page, papers);
  else await stands(page);
}

async function pressOn(page: Page, selector: string, by: Press): Promise<void> {
  const box = await page.$eval(selector, (found) => {
    found.scrollIntoView({ block: "center" });
    return found.getBoundingClientRect().toJSON() as DOMRect;
  });
  await by(page, [box.left + box.width / 2, box.top + box.height / 2]);
}

const chosen = (page: Page) => page.$$eval("[data-around]", (chips) => chips.map((chip) => chip.textContent!.trim()));

async function choose(page: Page, view: View): Promise<void> {
  await page.$eval(`[data-view-bar] [data-view-id="citations-${view}"]`, (link) => (link as HTMLElement).click());
  await page.waitForSelector(`[data-citations-view="${view}"] ${READY[view]}`);
}

async function startWithTheFirst(page: Page, by: Press) {
  await page.evaluate(() => (location.hash = "#/corpus/citations/graph"));
  await page.waitForSelector("[data-citations-start] li button");
  expect(await page.$eval("[data-citations-start] li button", (found) => found.textContent)).toBe(`${OVERVIEW} 9 links`);
  await pressOn(page, "[data-citations-start] li button", by);
  await page.waitForSelector(CANVAS);
  return stands(page);
}

describe("the citation graph by hand, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    copyFileSync(FIXTURE, join(app.project, "papers", "citation-network.gexf"));
  });

  afterAll(() => app?.close());

  it.each([PHONE, TABLET, LAPTOP])("grows from a start paper at $width px by $hand: a second one typed, every paper, one direction, and a reload shows the same", async (at) => {
    await sized(page, at);
    const one = await startWithTheFirst(page, at.press);
    expect(one.ids).toHaveLength(10);
    await pressOn(page, '[role="combobox"][aria-label^="Around"]', at.press);
    await page.keyboard.type("holm");
    await page.waitForSelector('[role="option"]');
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => document.querySelectorAll("[data-around]").length === 2);
    expect(await chosen(page)).toEqual([OVERVIEW, "Holm 2017"]);
    await stands(page);
    if (at.tier === "narrow") {
      await pressOn(page, "[data-filters]", at.press);
      await page.waitForSelector('[role="dialog"][aria-label="Filters"] [role="group"] button');
    }
    await page.$$eval('[role="group"] button', (all) => all.find((each) => each.textContent?.trim() === "Cites")!.click());
    if (at.tier === "narrow") await page.keyboard.press("Escape");
    await page.waitForFunction(() => location.hash.includes("dir=cited-by"));
    const cited = await stands(page);
    expect(cited.ids.length).toBeLessThan(one.ids.length);
    await page.reload();
    await page.waitForSelector(CANVAS);
    expect((await stands(page)).places).toEqual(cited.places);
    expect(await chosen(page)).toEqual([OVERVIEW, "Holm 2017"]);
    await sized(page, LAPTOP);
  });

  it.each([PHONE, TABLET, LAPTOP])("scrolls at $width px with the years at the bottom and the counts at the left, the papers under the pointer where they are drawn", async (at) => {
    await sized(page, at);
    await visit(page, "graph", `${AROUND}&names=1`);
    const wide = await axes(page);
    expect([wide.across, wide.years <= 1, wide.counts <= 1]).toEqual([true, true, true]);
    await page.$eval('[aria-label="Stretch the citation axis"]', (found) => (found as HTMLElement).click());
    await stands(page);
    await page.$eval(SCROLLER, (scroller) => scroller.scrollTo(1e6, 1e6));
    await stands(page);
    const corner = await axes(page);
    expect([corner.down, corner.years <= 1, corner.counts <= 1]).toEqual([true, true, true]);
    const { pan } = await graph(page);
    expect(await page.$eval(SCROLLER, (scroller) => [scroller.scrollLeft, scroller.scrollTop])).toEqual([-pan.x, -pan.y].map(Math.abs));
    await page.$$eval("[data-citations-view] button", (buttons) => buttons.find((found) => found.textContent?.trim() === "Fit")!.click());
    await stands(page);
    const { across, down } = await axes(page);
    expect([across, down]).toEqual([false, false]);
    await sized(page, LAPTOP);
  });

  it("scrolls by the wheel and by a finger over the papers", async () => {
    await visit(page, "graph", `${AROUND}&names=1`);
    await page.$eval(SCROLLER, (scroller) => scroller.scrollTo(0, 0));
    const { left, top, width, height } = await page.$eval(SCROLLER, (found) => found.getBoundingClientRect().toJSON() as DOMRect);
    await page.mouse.move(left + width / 2, top + height / 2);
    await page.mouse.wheel({ deltaX: 200 });
    await page.waitForFunction((scroller) => document.querySelector(scroller)!.scrollLeft > 100, {}, SCROLLER);
    const moved = await page.$eval(SCROLLER, (found) => found.scrollLeft);
    await page.touchscreen.touchStart(left + width / 2, top + height / 2);
    for (let step = 1; step <= 10; step += 1) await page.touchscreen.touchMove(left + width / 2 + step * 10, top + height / 2);
    await page.touchscreen.touchEnd();
    if (!FIREFOX) await page.waitForFunction((scroller, was) => document.querySelector(scroller)!.scrollLeft < was, {}, SCROLLER, moved);
  });

  it("tells of the paper under the pointer, and keeps the graph as it was over a visit to the Table", async () => {
    await visit(page, "graph", AROUND);
    await page.reload();
    await page.waitForSelector(CANVAS);
    await stands(page);
    expect(await over(page, OVERVIEW)).toContain("2024 · 46 citations");
    await page.$eval(SCROLLER, (scroller) => scroller.scrollTo(60, 0));
    const before = await stands(page);
    await choose(page, "table");
    await choose(page, "graph");
    const { pan, places } = await stands(page);
    expect({ pan, places }).toEqual({ pan: before.pan, places: before.places });
  });

  it("keeps the papers over their years when an answer comes while another tab of a phone shows", async () => {
    await sized(page, PHONE);
    await visit(page, "graph", AROUND);
    await page.$eval(SCROLLER, (scroller) => scroller.scrollTo(200, 0));
    await stands(page);
    const before = (await graph(page)).ids.length;
    const tab = (name: string) => page.click(`[aria-label="Screens"] [role="tab"] ::-p-text(${name})`);
    let answer = () => {};
    const held = new Promise<void>((done) => (answer = done));
    await page.setRequestInterception(true);
    const hold = (request: HTTPRequest) => void (request.url().includes("/api/corpus/citations") ? held.then(() => request.continue()) : request.continue());
    page.on("request", hold);
    await page.evaluate((to) => (location.hash = to), `#/corpus/citations/graph${AROUND}&filter=cited_by_count:10..`);
    await tab("Agent");
    await page.waitForFunction((scroller) => document.querySelector(scroller)!.clientWidth === 0, {}, SCROLLER);
    answer();
    await page.waitForNetworkIdle();
    page.off("request", hold);
    await page.setRequestInterception(false);
    await tab("View");
    await page.waitForFunction((scroller) => document.querySelector(scroller)!.clientWidth > 0, {}, SCROLLER);
    const { ids, pan } = await stands(page);
    expect(ids.length).toBeLessThan(before);
    expect(await page.$eval(SCROLLER, (scroller) => [scroller.scrollLeft, scroller.scrollTop])).toEqual([-pan.x, -pan.y].map(Math.abs));
    await sized(page, LAPTOP);
  });

  it.each([PHONE, LAPTOP])("adds a paper from its popup at $width px by $hand, and takes it off again", async (at) => {
    await sized(page, at);
    await visit(page, "graph", `${AROUND}&fit=1`);
    await at.press(page, await pointOf(page, HOLM));
    await openedAs(page, "Holm 2017");
    await settledPopup(page);
    await pressButton(page, "Add to graph", at.press);
    await page.waitForFunction((popup) => !document.querySelector(popup), {}, POPUP);
    await stands(page);
    expect(await chosen(page)).toEqual([OVERVIEW, "Holm 2017"]);
    await at.press(page, await pointOf(page, HOLM));
    await openedAs(page, "Holm 2017");
    await settledPopup(page);
    await pressButton(page, "Remove from graph", at.press);
    await page.waitForFunction(() => document.querySelectorAll("[data-around]").length === 1);
    await sized(page, LAPTOP);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems.filter((problem) => !/Unable to preventDefault inside passive event listener|attempt to cancel a touchend event/.test(problem))).toEqual([]);
  });
});
