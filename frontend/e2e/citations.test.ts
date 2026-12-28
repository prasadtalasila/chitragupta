import { copyFileSync, readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { graph, pointOf, stands } from "./citations-kit";
import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { byMouse, closeBy, openedAs, settledPopup } from "./popup-kit";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const FIXTURE = resolve(fileURLToPath(new URL("../..", import.meta.url)), "tests", "fixtures", "citations", "network.gexf");
const CANVAS = "[data-citation-canvas] canvas";
const READY = { table: "[data-citation-row]", graph: CANVAS } as const;
const HOLM = "W1000000001";
const OVERVIEW = "sample_dt_overview_2024";
const CITED = "cited_by_count:10..";
const AROUND = `?around=${OVERVIEW}`;

type View = keyof typeof READY;

function table(page: Page): Promise<string[]> {
  return page.$$eval("[data-citation-row]", (rows) => rows.map((row) => row.getAttribute("data-id")!).sort());
}

async function answered(page: Page, papers: number): Promise<void> {
  await page.waitForFunction(
    (want) => document.querySelector('[data-citations-toolbar] [role="status"][aria-busy="false"]')?.textContent?.startsWith(`${want} of 11 papers`),
    {},
    papers,
  );
}

async function reload(page: Page): Promise<void> {
  await page.reload();
  await page.waitForSelector("[data-screen-heading]");
}

async function visit(page: Page, view: View, query = "", papers = 11): Promise<void> {
  await page.evaluate((to) => (location.hash = to), `#/corpus/citations/${view}${query}`);
  await page.waitForSelector(`[data-citations-view="${view}"] ${READY[view]}`);
  if (view === "table") await answered(page, papers);
  else await stands(page);
}

async function choose(page: Page, view: View): Promise<void> {
  await page.$eval(`[data-view-bar] [data-view-id="citations-${view}"]`, (link) => (link as HTMLElement).click());
  await page.waitForSelector(`[data-citations-view="${view}"] ${READY[view]}`);
}

async function press(page: Page, words: string): Promise<void> {
  await page.$$eval("[data-citations-view] button", (buttons, wanted) => buttons.find((found) => found.textContent?.trim() === wanted)!.click(), words);
}

describe("the corpus screen's Citations views, on a copy of the sample project", () => {
  let app: App;
  let page: Page;
  let file: string;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    file = join(app.project, "papers", "citation-network.gexf");
  });

  afterAll(() => app?.close());

  it("says how to build the file where there is none, with one request, and shows the network on Check again", async () => {
    const asked: string[] = [];
    page.on("request", (request) => {
      if (request.url().includes("/api/corpus/citations")) asked.push(request.url());
    });
    await page.evaluate(() => (location.hash = "#/corpus/citations/graph"));
    await page.waitForFunction(() => document.querySelector("[data-citations-view]")?.textContent?.includes("chitragupta-importer network --out papers"));
    await page.waitForNetworkIdle();
    expect(asked).toHaveLength(1);
    expect(await page.$("[data-citations-toolbar], [data-citation-canvas], [data-citation-details]")).toBeNull();
    expect(await seriousViolations(page)).toEqual([]);
    copyFileSync(FIXTURE, file);
    await press(page, "Check again");
    await page.waitForSelector("[data-citations-start]");
    expect(await page.$(CANVAS)).toBeNull();
    expect(asked).toHaveLength(2);
    expect(await seriousViolations(page)).toEqual([]);
    expect(app.problems).toEqual([]);
  });

  it("draws the graph under style-src 'self' with no <style> of cytoscape's and no CSP refusal", async () => {
    await visit(page, "table");
    const styles = await page.$$eval("style", (found) => found.length);
    await visit(page, "graph", AROUND);
    expect(await page.$$eval("style", (found) => found.length)).toBe(styles);
    expect(await page.$eval("[data-citation-canvas]", (host) => getComputedStyle(host).position)).toBe("relative");
    expect(app.problems).toEqual([]);
  });

  it("shows around a paper the same papers in the Table and the Graph, with a filter and without", async () => {
    for (const [filter, papers] of [["", 10], [`&filter=${CITED}`, 9]] as const) {
      await visit(page, "graph", `${AROUND}${filter}`);
      const { ids } = await graph(page);
      expect(ids).toHaveLength(papers);
      await choose(page, "table");
      expect(await page.evaluate(() => location.hash)).toBe(`#/corpus/citations/table?${filter ? `filter=${CITED}&` : ""}around=${OVERVIEW}`);
      await page.waitForFunction((want) => document.querySelectorAll("[data-citation-row]").length === want, {}, papers);
      expect(await table(page)).toEqual(ids);
    }
  });

  it("shows the same papers in the Table for each preset as before", async () => {
    await visit(page, "table");
    expect(await table(page)).toHaveLength(11);
    for (const preset of ["Missing from my corpus", "Influential in my corpus"]) {
      await press(page, preset);
      await answered(page, 5);
      expect(await table(page)).toHaveLength(5);
    }
  });

  it("draws at once what a filter leaves, and the same places again when it is cleared", async () => {
    await visit(page, "graph", AROUND);
    const before = await graph(page);
    await visit(page, "graph", `${AROUND}&filter=work_type:review`);
    expect((await graph(page)).ids).toHaveLength(2);
    await press(page, "Clear filters");
    await page.waitForFunction(() => !location.hash.includes("filter"));
    expect((await stands(page)).places).toEqual(before.places);
  });

  it("does no more on a double-click than on a click", async () => {
    await reload(page);
    await visit(page, "graph", AROUND);
    await page.mouse.click(...(await pointOf(page, OVERVIEW)), { count: 2 });
    await openedAs(page, OVERVIEW);
    await settledPopup(page);
    expect(await page.evaluate(() => location.hash)).toBe(`#/corpus/citations/graph?sel=${OVERVIEW}&around=${OVERVIEW}`);
    await closeBy(page, "Esc", byMouse);
    await choose(page, "table");
    await page.click(`[data-citation-row][data-id="${HOLM}"] button`, { count: 2 });
    await openedAs(page, "Holm 2017");
    await settledPopup(page);
    await closeBy(page, "Esc", byMouse);
  });

  it.each(["table", "graph"] as const)("has no serious axe-core violation on the %s, in both themes at 1440 and 390px, and no sideways scroll", async (view) => {
    for (const [width, tier] of [[1440, "wide"], [390, "narrow"]] as const) {
      await atWidth(page, width, tier);
      await visit(page, view, view === "graph" ? AROUND : "");
      for (const theme of ["light", "dark"]) {
        await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
        expect(await seriousViolations(page)).toEqual([]);
      }
      expect(await hasHorizontalScroll(page)).toBe(false);
    }
    await page.evaluate(() => (document.documentElement.dataset.theme = "light"));
    await atWidth(page, 1440, "wide");
  });

  it("gives an attribute added to the file a control and a column", async () => {
    const text = readFileSync(FIXTURE, "utf8");
    const added = text.replace("</attributes>", '<attribute id="99" title="h_index" type="long" /></attributes>').replace("<attvalues>", '<attvalues><attvalue for="99" value="7" />');
    await visit(page, "table");
    writeFileSync(file, added);
    await page.evaluate(() => (location.hash = "#/corpus/ledger"));
    await page.waitForFunction(() => !document.querySelector("[data-citations-view]"));
    await visit(page, "table");
    expect(await page.$$eval("[data-citation-table] th", (found) => found.map((each) => each.textContent?.trim()))).toContain("H index");
    await page.click("[data-filters]");
    await page.click('[role="dialog"][aria-label="Filters"] summary');
    await page.locator('[aria-label="H index from"]').fill("5");
    await answered(page, 1);
    expect(await table(page)).toEqual([HOLM]);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
