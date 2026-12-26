import { copyFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch } from "./harness";
import { byMouse, byTouch, clearOf, closeBy, focusIsOn, furthest, keysScroll, node, nodeShown, openedAs, POPUP, type Press, pressNode, settledPopup, WAYS, wellPlaced } from "./popup-kit";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const NETWORK = resolve(fileURLToPath(new URL("../..", import.meta.url)), "tests", "fixtures", "citations", "network.gexf");
const TOPICS = "#/corpus/topics/graph?groups=2";
const CITATIONS = "#/corpus/citations/graph";
const HOLM = "W1000000001";
const TWIN = "digital twin";
const GROUP = "interoperability standards +3";

const PHONE = { width: 390, height: 844, tier: "narrow", hand: "touch", press: byTouch, side: "bottom", axis: "y" } as const;
const TABLET = { ...PHONE, width: 1024, height: 768, tier: "medium" } as const;
const LAPTOP = { width: 1440, height: 640, tier: "wide", hand: "mouse", press: byMouse, side: "right", axis: "x" } as const;

async function sized(page: Page, { width, height, tier }: { width: number; height: number; tier: string }): Promise<void> {
  await page.setViewport({ width, height });
  await page.waitForSelector(`body [data-tier="${tier}"]`);
}

async function open(page: Page, hash: string, first: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.reload();
  await nodeShown(page, first);
}

const hashOf = (page: Page) => page.evaluate(() => location.hash);

async function pressButton(page: Page, name: string, press: Press): Promise<void> {
  const { left, top, width, height } = await page.$eval(`${POPUP} ::-p-xpath(.//button[normalize-space(.)='${name}'])`, (found) => found.getBoundingClientRect().toJSON() as DOMRect);
  await press(page, [left + width / 2, top + height / 2]);
}

async function chooseAndClose(page: Page, id: string, way: (typeof WAYS)[number], { press, side }: { press: Press; side: "right" | "bottom" }): Promise<void> {
  const before = await hashOf(page);
  await pressNode(page, id, press);
  await page.waitForSelector(POPUP);
  await page.waitForFunction((was) => location.hash !== was, {}, before);
  await clearOf(page, id);
  await wellPlaced(page, side);
  const { pan } = (await node(page, id))!;
  await closeBy(page, way, press);
  expect((await node(page, id))!.pan).toEqual(pan);
  expect(await hashOf(page)).toBe(before);
}

async function tableRow(page: Page, row: string, name: string, side: "right" | "bottom", press: Press): Promise<void> {
  for (const way of WAYS) {
    await page.waitForSelector(`${row} button`);
    await page.$eval(`${row} button`, (found) => found.scrollIntoView({ block: "center" }));
    await page.click(`${row} button`);
    await openedAs(page, name);
    await keysScroll(page);
    await wellPlaced(page, side);
    await closeBy(page, way, press);
    await focusIsOn(page, `${row} button`);
  }
}

describe("details in a popup, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    copyFileSync(NETWORK, join(app.project, "papers", "citation-network.gexf"));
  });

  afterAll(() => app?.close());

  it.each([TABLET, LAPTOP])("opens and closes a topic group at $width px by $hand", async (at) => {
    await sized(page, at);
    const group = `g:${GROUP}`;
    await open(page, TOPICS, group);
    await pressNode(page, group, at.press);
    await openedAs(page, GROUP);
    await clearOf(page, group);
    await wellPlaced(page, at.side);
    expect(await page.$eval(POPUP, (found) => found.textContent)).not.toMatch(/double-click/i);
    for (const [name, shown] of [["Open group", true], ["Close group", false], ["Open group", true]] as const) {
      await pressButton(page, name, at.press);
      await nodeShown(page, "t:anomaly detection", shown);
      expect(await page.$eval(POPUP, (found) => [found.getAttribute("aria-label"), found.contains(document.activeElement)])).toEqual([GROUP, true]);
    }
    await closeBy(page, "✕", at.press);
  });

  it.each([PHONE, TABLET, LAPTOP])("opens a topic at $width px by $hand, clear of the popup, scrolls it by the keys and closes it each way", async (at) => {
    await sized(page, at);
    await open(page, "#/corpus/topics/graph?groups=5", `t:${TWIN}`);
    for (const way of WAYS) {
      await chooseAndClose(page, await furthest(page, at.axis), way, at);
      await focusIsOn(page, "[data-topic-canvas]");
    }
    await open(page, "#/corpus/topics/graph?groups=5", `t:${TWIN}`);
    await pressNode(page, `t:${TWIN}`, at.press);
    await openedAs(page, TWIN);
    await keysScroll(page);
    await closeBy(page, "Esc", at.press);
    await page.click('[data-view-bar] [data-view-id="topics-table"]');
    await tableRow(page, `[data-topic-row][data-label="${TWIN}"]`, TWIN, at.side, at.press);
  });

  it.each([PHONE, LAPTOP])("opens a cited paper at $width px by $hand, clear of the popup, scrolls it by the keys and closes it each way", async (at) => {
    await sized(page, at);
    await open(page, CITATIONS, `p:${HOLM}`);
    for (const way of WAYS) {
      await chooseAndClose(page, await furthest(page, at.axis), way, at);
      await focusIsOn(page, "[data-citation-canvas]");
    }
    await open(page, CITATIONS, `p:${HOLM}`);
    await pressNode(page, `p:${HOLM}`, at.press);
    await openedAs(page, "Holm 2017");
    await keysScroll(page);
    await closeBy(page, "Esc", at.press);
    await page.click('[data-view-bar] [data-view-id="citations-table"]');
    await tableRow(page, `[data-citation-row][data-id="${HOLM}"]`, "Holm 2017", at.side, at.press);
  });

  it.each([TABLET, LAPTOP])("keeps open at $width px what a double press by $hand chose", async (at) => {
    await sized(page, at);
    await open(page, TOPICS, `g:${GROUP}`);
    const { point } = (await node(page, `g:${GROUP}`))!;
    if (at.hand === "mouse") await page.mouse.click(...point, { count: 2 });
    else {
      await at.press(page, point);
      await at.press(page, point);
    }
    await openedAs(page, GROUP);
    await settledPopup(page);
    await openedAs(page, GROUP);
  });

  it("keeps the focus in the popup after a click on its title, where Page Down scrolls and Esc closes", async () => {
    await sized(page, LAPTOP);
    await open(page, `#/corpus/topics/graph?groups=5&sel=${encodeURIComponent(TWIN)}`, `t:${TWIN}`);
    await openedAs(page, TWIN);
    await page.click(`${POPUP} h2`);
    await keysScroll(page);
    await page.click(`${POPUP} h2`);
    await closeBy(page, "Esc", byMouse);
    expect(await hashOf(page)).toBe("#/corpus/topics/graph?groups=5");
  });

  it.each([TABLET, LAPTOP])("chooses nothing behind at $width px on the second press of a double press by $hand that closes it", async (at) => {
    await sized(page, at);
    await open(page, `#/corpus/topics/graph?groups=5&sel=${encodeURIComponent(TWIN)}`, `t:${TWIN}`);
    await openedAs(page, TWIN);
    await settledPopup(page);
    const { point } = (await node(page, "t:topic-0"))!;
    if (at.hand === "mouse") await page.mouse.click(...point, { count: 2 });
    else {
      await at.press(page, point);
      await at.press(page, point);
    }
    await page.waitForFunction((popup) => !document.querySelector(popup), {}, POPUP);
    await new Promise((done) => setTimeout(done, 700));
    expect(await hashOf(page)).toBe("#/corpus/topics/graph?groups=5");
    await at.press(page, point);
    await openedAs(page, "topic-0");
  });

  it.each([TABLET, LAPTOP])("stays open at $width px when the second press of a double press by $hand on a row lands on Close", async (at) => {
    await sized(page, at);
    await open(page, "#/corpus/topics/graph?groups=5", `t:${TWIN}`);
    await page.click('[data-view-bar] [data-view-id="topics-table"]');
    const row = `[data-topic-row][data-label="${TWIN}"] button`;
    await page.waitForSelector(row);
    await page.click(row);
    await openedAs(page, TWIN);
    const middle = (selector: string) => page.$eval(selector, (found) => {
      const { left, top, width, height } = found.getBoundingClientRect();
      return [left + width / 2, top + height / 2] as [number, number];
    });
    const [x, y] = await middle(`${POPUP} [aria-label="Close"]`);
    await closeBy(page, "Esc", at.press);
    await page.$eval(row, (found, left, top) => {
      Object.assign((found as HTMLElement).style, { position: "fixed", left: `${left - 10}px`, top: `${top - 10}px` });
    }, x, y);
    expect(await page.evaluate((left, top) => document.elementFromPoint(left, top)?.textContent?.trim(), x, y)).toBe(TWIN);
    if (at.hand === "mouse") await page.mouse.click(x, y, { count: 2 });
    else {
      await at.press(page, [x, y]);
      await at.press(page, [x, y]);
    }
    await openedAs(page, TWIN);
    await settledPopup(page);
    await openedAs(page, TWIN);
    await closeBy(page, "✕", at.press);
  });

  it("scrolls the toolbar away on a short phone, so the chosen topic shows above the popup", async () => {
    await sized(page, { ...PHONE, height: 640 });
    await open(page, "#/corpus/topics/graph?groups=5", `t:${TWIN}`);
    await page.evaluate((sel) => (location.hash = `#/corpus/topics/graph?groups=5&sel=${sel}`), encodeURIComponent(TWIN));
    await openedAs(page, TWIN);
    await clearOf(page, `t:${TWIN}`);
  });

  it("keeps the popup, its focus and its choice in view when a side pane folds and the window changes tier", async () => {
    await sized(page, LAPTOP);
    await open(page, `#/corpus/topics/graph?groups=5&sel=${encodeURIComponent(TWIN)}`, `t:${TWIN}`);
    await openedAs(page, TWIN);
    await page.click('[aria-label="Hide the Agent pane"]');
    await page.waitForFunction(() => document.querySelector('[data-pane="view"]')!.getBoundingClientRect().width > 1_000);
    await page.waitForSelector(`${POPUP}[aria-label="${TWIN}"]`);
    await clearOf(page, `t:${TWIN}`);
    for (const at of [TABLET, PHONE, LAPTOP]) {
      await sized(page, at);
      await nodeShown(page, `t:${TWIN}`);
      await openedAs(page, TWIN);
      await clearOf(page, `t:${TWIN}`);
      await wellPlaced(page, at.side);
    }
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
