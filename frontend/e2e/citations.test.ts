import { copyFileSync, readFileSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import type { Core } from "cytoscape";
import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { fitted, graph, over } from "./citations-kit";
import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const FIXTURE = resolve(fileURLToPath(new URL("../..", import.meta.url)), "tests", "fixtures", "citations", "network.gexf");
const CANVAS = "[data-citation-canvas] canvas";
const READY = { table: "[data-citation-row]", graph: CANVAS } as const;
const HOLM = "W1000000001";
const OVERVIEW = "sample_dt_overview_2024";
const CITED = "cited_by_count:10..";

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
  await answered(page, papers);
}

async function choose(page: Page, view: View): Promise<void> {
  await page.evaluate((to) => {
    const query = location.hash.split("?")[1];
    location.hash = query ? `${to}?${query}` : to;
  }, `#/corpus/citations/${view}`);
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
    await page.waitForSelector(CANVAS);
    expect((await graph(page)).ids).toHaveLength(11);
    expect(asked).toHaveLength(2);
    expect(app.problems).toEqual([]);
  });

  it("draws the graph under style-src 'self' with no <style> of cytoscape's and no CSP refusal", async () => {
    await visit(page, "table");
    const styles = await page.$$eval("style", (found) => found.length);
    await visit(page, "graph");
    expect(await page.$$eval("style", (found) => found.length)).toBe(styles);
    expect(await page.$eval("[data-citation-canvas]", (host) => getComputedStyle(host).position)).toBe("relative");
    expect(app.problems).toEqual([]);
  });

  it("shows the same papers in the Table and the Graph for no filter, a range and each preset", async () => {
    await visit(page, "table");
    expect(await table(page)).toEqual((await visit(page, "graph"), await graph(page)).ids);
    await visit(page, "graph", `?filter=${CITED}`, 9);
    const { ids } = await graph(page);
    expect(ids).toHaveLength(9);
    await choose(page, "table");
    expect(await page.evaluate(() => location.hash)).toBe(`#/corpus/citations/table?filter=${CITED}`);
    expect(await table(page)).toEqual(ids);
    for (const [preset, papers] of [["Missing from my corpus", 5], ["Influential in my corpus", 5]] as const) {
      await press(page, preset);
      await page.waitForFunction((label) => [...document.querySelectorAll('[aria-pressed="true"]')].some((each) => each.textContent?.trim() === label), {}, preset);
      await answered(page, papers);
      const listed = await table(page);
      expect(listed).toHaveLength(papers);
      await choose(page, "graph");
      expect((await graph(page)).ids).toEqual(listed);
      await choose(page, "table");
    }
  });

  it("moves no paper when a filter is set or cleared, nor the zoom", async () => {
    await visit(page, "graph");
    const before = await graph(page);
    await visit(page, "graph", `?filter=${CITED}`, 9);
    const filtered = await graph(page);
    expect(filtered.ids).toHaveLength(9);
    await press(page, "Clear filters");
    await answered(page, 11);
    for (const after of [filtered, await graph(page)]) expect({ ...after, ids: [] }).toEqual({ ...before, ids: [] });
  });

  it("has every paper inside the pane when the filter it opened with is cleared, the view unmoved", async () => {
    await page.evaluate(() => (location.hash = "#/corpus/ledger"));
    await page.waitForFunction(() => !document.querySelector("[data-citations-view]"));
    await reload(page);
    await visit(page, "graph", "?filter=work_type:review", 2);
    const before = await graph(page);
    expect(before.ids).toHaveLength(2);
    await press(page, "Clear filters");
    await answered(page, 11);
    expect({ ...(await graph(page)), ids: [] }).toEqual({ ...before, ids: [] });
    expect((await fitted(page)).margin).toBeGreaterThanOrEqual(0);
  });

  it("selects by a click, follows it in Details, and lets go on Esc and on empty space", async () => {
    await visit(page, "graph");
    const corner = await page.$eval("[data-citation-canvas]", (host) => [host.getBoundingClientRect().left + 3, host.getBoundingClientRect().top + 3] as const);
    for (const release of [() => page.keyboard.press("Escape"), () => page.mouse.click(...corner)]) {
      await page.mouse.click(...(await over(page, HOLM)));
      await page.waitForFunction(() => document.querySelector("[data-citation-details] h3")?.textContent?.includes("Shadow Models for Machines"));
      expect(await page.evaluate(() => location.hash)).toContain(`sel=${HOLM}`);
      await release();
      await page.waitForFunction(() => document.querySelector("[data-citation-details]")?.textContent?.includes("Choose a paper"));
    }
  });

  it.each(["Esc", "✕"])("opens a corpus paper over the graph, and %s closes it with nothing moved and the focus on Open", async (way) => {
    await visit(page, "graph", `?filter=${CITED}&sel=${OVERVIEW}`, 9);
    const open = (await page.waitForSelector("[data-citation-details] ::-p-xpath(.//button[normalize-space(.)='Open'])"))!;
    const before = await graph(page);
    const hash = await page.evaluate(() => location.hash);
    await open.click();
    await page.waitForSelector("[data-source-overlay] article[data-passage]");
    expect(await page.$eval("[data-source-overlay] h2", (found) => found.textContent)).toContain(OVERVIEW);
    expect(await seriousViolations(page)).toEqual([]);
    if (way === "Esc") await page.keyboard.press("Escape");
    else await page.click('[data-source-overlay] > button:last-child');
    await page.waitForFunction(() => !document.querySelector("[data-source-overlay]"));
    await page.waitForFunction(() => document.activeElement?.textContent?.trim() === "Open");
    expect(await graph(page)).toEqual(before);
    expect(await page.evaluate(() => location.hash)).toBe(hash);
    expect(hash).toContain(`sel=${OVERVIEW}`);
  });

  it("keeps the filter, the paper, the zoom, the pan and the places over a visit to the Table", async () => {
    await visit(page, "graph", `?filter=${CITED}&sel=${HOLM}`, 9);
    const box = await page.$eval("[data-citation-canvas]", (host) => [host.getBoundingClientRect().left + 40, host.getBoundingClientRect().top + 40] as const);
    const first = await graph(page);
    await page.mouse.move(...box);
    for (let attempt = 0; (await graph(page)).zoom === first.zoom; attempt += 1) {
      if (attempt === 50) throw new Error("the wheel never zoomed the graph");
      await page.mouse.wheel({ deltaY: -200 });
      await new Promise((done) => setTimeout(done, 100));
    }
    await page.mouse.down();
    await page.mouse.move(box[0] + 30, box[1] + 20, { steps: 4 });
    await page.mouse.up();
    const before = await graph(page);
    expect(before.pan).not.toEqual(first.pan);
    const hash = await page.evaluate(() => location.hash);
    expect(hash).toContain(`sel=${HOLM}`);
    await choose(page, "table");
    expect(await page.$eval('[data-citation-row][aria-selected="true"]', (row) => row.getAttribute("data-id"))).toBe(HOLM);
    await choose(page, "graph");
    expect(await graph(page)).toEqual(before);
    expect(await page.evaluate(() => location.hash)).toBe(hash);
  });

  it("opens a corpus paper's reader page on a double-click", async () => {
    await reload(page);
    await visit(page, "graph");
    await page.mouse.click(...(await over(page, OVERVIEW)), { count: 2 });
    await page.waitForFunction((key) => location.hash.startsWith(`#/paper/${key}`), {}, OVERVIEW);
  });

  it.each(["table", "graph"] as const)("has no serious axe-core violation on the %s, in both themes at 1440 and 390px, and no sideways scroll", async (view) => {
    for (const [width, tier] of [[1440, "wide"], [390, "narrow"]] as const) {
      await atWidth(page, width, tier);
      await visit(page, view);
      for (const theme of ["light", "dark"]) {
        await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
        expect(await seriousViolations(page)).toEqual([]);
      }
      expect(await hasHorizontalScroll(page)).toBe(false);
    }
    await page.evaluate(() => (document.documentElement.dataset.theme = "light"));
    await atWidth(page, 1440, "wide");
  });

  it("fits the graph on a phone where it was drawn behind the Details tab", async () => {
    await reload(page);
    await atWidth(page, 390, "narrow");
    await visit(page, "table");
    await page.click(`[data-citation-row][data-id="${HOLM}"] button`);
    await page.waitForSelector('[data-split-second] [data-citation-details]', { visible: true });
    await page.evaluate(() => (location.hash = "#/corpus/citations/graph"));
    await page.waitForSelector(CANVAS);
    await page.locator('[data-split] [role="tab"]::-p-text(Graph)').click();
    await page.waitForSelector("[data-citation-canvas]", { visible: true });
    await page.waitForFunction(() => (document.querySelector("[data-citation-canvas]") as unknown as { _cyreg: { cy: Core } })._cyreg.cy.zoom() !== 1);
    const { across, height, margin } = await fitted(page);
    expect(height).toBeGreaterThan(300);
    expect(across).toBeGreaterThan(100);
    expect(margin).toBeGreaterThanOrEqual(0);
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
    await page.locator('[aria-label="H index from"]').fill("5");
    await answered(page, 1);
    expect(await table(page)).toEqual([HOLM]);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
