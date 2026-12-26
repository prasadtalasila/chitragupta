import type { HTTPRequest, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch, reseed, seriousViolations, textOf } from "./harness";
import { saying } from "./page-checks";

const KEYS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const SYNC = "sample_dt_sync_2023";
const GRID = "[data-results-grid]";
const BOX = "[data-search-box]";

async function visit(page: Page, hash: string, screen: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(`[data-screen="${screen}"] [data-screen-heading]`);
}

async function rowsAre(page: Page, keys: readonly string[]): Promise<void> {
  await page.waitForFunction(
    (grid, want) => JSON.stringify([...document.querySelectorAll(`${grid} [role="row"][data-citekey]`)].map((row) => row.getAttribute("data-citekey"))) === want,
    {},
    GRID,
    JSON.stringify(keys),
  );
}

async function setField(page: Page, name: string): Promise<void> {
  await page.locator(`[aria-label="Search in"] ::-p-text(${name})`).click();
}

async function typeIn(page: Page, selector: string, text: string): Promise<void> {
  await page.$eval(selector, (box) => ((box as HTMLInputElement).value = ""));
  await page.type(selector, text);
}

describe("the corpus explorer and quick-find, on the sample project's papers", () => {
  let app: App;
  let page: Page;
  const requests: string[] = [];
  const count = (request: HTTPRequest) => requests.push(new URL(request.url()).pathname + new URL(request.url()).search);

  beforeAll(async () => {
    app = await launch({ papers: KEYS, start: "" });
    page = app.page;
    page.on("request", count);
    await visit(page, "#/corpus/search", "corpus");
    await page.waitForSelector(`${GRID} [role="row"][data-citekey]`);
  });

  afterAll(() => app?.close());

  it("lists every paper, sorted by citekey, and searches each field on the server", async () => {
    await rowsAre(page, [...KEYS].sort());
    expect(await textOf(page, "[data-count]", "sorted by")).toBe("5 · sorted by citekey");
    for (const [field, text, want] of [
      ["All", "synchronisation", [SYNC]],
      ["Citekey", "sync", [SYNC]],
      ["Author", "devi", [SYNC]],
      ["Title", "synchronisation", [SYNC]],
    ] as const) {
      await setField(page, field);
      await typeIn(page, 'input[aria-label="Find papers"]', text);
      await rowsAre(page, want);
      expect(await page.evaluate(() => location.hash)).toContain(`q=${text}`);
    }
    await typeIn(page, 'input[aria-label="Find papers"]', " ");
    await setField(page, "All");
    await rowsAre(page, [...KEYS].sort());
  });

  it("sorts by a column's header, reversing on a second click, with aria-sort", async () => {
    await page.locator(`${GRID} [role="columnheader"] button::-p-text(Year)`).click();
    await rowsAre(page, ["sample_std_interop_2021", "sample_dt_factory_2022", "sample_dt_sync_2023", "sample_ml_anomaly_2023", "sample_dt_overview_2024"]);
    await page.locator(`${GRID} [role="columnheader"] button::-p-text(Year)`).click();
    await rowsAre(page, ["sample_dt_overview_2024", "sample_ml_anomaly_2023", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_std_interop_2021"]);
    expect(await page.$$eval(`${GRID} [role="columnheader"]`, (heads) => heads.map((head) => head.getAttribute("aria-sort")))).toEqual(["none", "none", "none", "descending", "none"]);
  });

  it("selects with the arrows by replace, loads the details once per rest, and opens R1 with Enter", async () => {
    const before = await page.evaluate(() => history.length);
    requests.length = 0;
    await page.focus(GRID);
    for (let press = 0; press < 30; press += 1) await page.keyboard.press("ArrowDown");
    await page.waitForFunction(() => location.hash.includes("sel=sample_std_interop_2021"));
    await textOf(page, "[data-detail-figures]", "no figure index");
    expect(await page.evaluate(() => history.length)).toBe(before);
    expect(requests.filter((path) => path.startsWith("/api/draft/figures")).length).toBe(1);
    expect(requests.filter((path) => path.startsWith("/api/paper")).length).toBeLessThanOrEqual(1);
    expect(await page.$eval(GRID, (grid) => grid.getAttribute("aria-activedescendant"))).toBe("result-row-4");
    await page.keyboard.press("Home");
    await page.waitForFunction(() => location.hash.includes("sel=sample_dt_overview_2024"));
    await textOf(page, "[data-detail-parse]", "docling");
    await page.keyboard.press("Enter");
    await page.waitForSelector('[data-screen="reader"]');
    expect(await page.evaluate(() => location.hash)).toContain("#/paper/sample_dt_overview_2024?");
    await page.goBack();
    await page.waitForSelector('[data-screen="corpus"]');
  });

  it("finds a paper from the top bar with Ctrl+K, and opens it from a title", async () => {
    await page.waitForFunction(() => document.activeElement !== document.body);
    await page.keyboard.down("Control");
    await page.keyboard.press("KeyK");
    await page.keyboard.up("Control");
    await page.waitForFunction((box) => document.activeElement?.matches(box), {}, BOX);
    await page.keyboard.type("factory");
    await page.waitForSelector("#quick-find [role='option']");
    const groups = await page.$$eval("#quick-find [role='group']", (found) => found.map((group) => [...group.children].map((part) => part.textContent?.trim())));
    expect(groups).toEqual([
      ["Citekeys 1", "sample_dt_factory_2022"],
      ["Titles 1", "A Digital Twin on the Factory Floor: an Eighteen-Month Case Study"],
    ]);
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("ArrowDown");
    expect(await page.$eval(BOX, (box) => box.getAttribute("aria-activedescendant"))).toBe("quick-option-1");
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => location.hash === "#/paper/sample_dt_factory_2022");
    await page.keyboard.press("Escape");
  });

  it("closes the popup on the first Esc and clears on the second, and lists an author's papers on a choice", async () => {
    await page.focus(BOX);
    await page.$eval(BOX, (box) => ((box as HTMLInputElement).value = ""));
    await page.keyboard.type("chen");
    await textOf(page, "#quick-find", "C. Chen (1)");
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("#quick-find"));
    expect(await page.$eval(BOX, (box) => (box as HTMLInputElement).value)).toBe("chen");
    await page.keyboard.press("ArrowDown");
    await page.waitForSelector("#quick-find [aria-selected='true']");
    await page.keyboard.press("Enter");
    await page.waitForSelector('[data-screen="corpus"] [data-author-heading]');
    expect(await textOf(page, "[data-author-heading]", "in the corpus")).toBe("C. Chen · Author · 1 paper in the corpus");
    await rowsAre(page, [SYNC]);
  });

  it.each([
    [1024, "medium"],
    [375, "narrow"],
  ] as const)("shows the details at %ipx in the Details tab or full screen, and goes back to the table", async (width, tier) => {
    await atWidth(page, width, tier);
    await visit(page, "#/corpus/search", "corpus");
    if (tier === "medium") {
      const split = () => ({
        title: document.querySelector("[data-detail-title]")?.textContent,
        tabs: [...document.querySelectorAll('[role="tab"]')].map((tab) => `${tab.textContent}:${tab.getAttribute("aria-selected")}`),
        selected: [...document.querySelectorAll('[aria-selected="true"][data-citekey]')].map((row) => row.getAttribute("data-citekey")),
        width: window.innerWidth,
      });
      await page.locator(`${GRID} [data-citekey="${SYNC}"]`).click();
      await saying(page, textOf(page, "[data-split-second] [data-detail-title]", "Synchronisation"), split);
      expect(await seriousViolations(page)).toEqual([]);
      await page.locator('[role="tablist"][aria-label="Table | Details"] [role="tab"]::-p-text(Table)').click();
      await saying(page, page.waitForSelector(`${GRID} [data-citekey="${SYNC}"]`, { visible: true }), split);
    } else {
      await page.locator(`[aria-label="Papers"] button[data-citekey="${SYNC}"]`).click();
      await textOf(page, "[data-detail-title]", "Synchronisation");
      expect(await seriousViolations(page)).toEqual([]);
      await page.goBack();
      await page.waitForSelector(`[aria-label="Papers"] button[data-citekey="${SYNC}"]`);
    }
    await atWidth(page, 1440, "wide");
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation on the grid in the %s theme", async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await page.waitForSelector(`${GRID} [role="row"][data-citekey]`);
    await page.focus(GRID);
    await page.keyboard.press("ArrowDown");
    await page.waitForSelector(`${GRID} [aria-selected="true"]`);
    expect(await seriousViolations(page)).toEqual([]);
    await page.focus(BOX);
    await page.keyboard.type("twin");
    await page.waitForSelector("#quick-find [role='option']");
    await page.keyboard.press("ArrowDown");
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
  });

  it.each([[1440, "wide"], [1024, "medium"]] as const)("the Collection select stays inside the results column at %ipx", async (width, tier) => {
    reseed(app.project, ["--collection-name", "twins", "A collection name long enough to cross the results column ".repeat(4).slice(0, 200)]);
    await atWidth(page, width, tier);
    await visit(page, "#/corpus/search", "corpus");
    await page.reload();
    await page.waitForFunction((grid) => {
      const option = document.querySelector('[data-split-first] option[value="twins"]');
      return document.querySelector(`${grid} [role="row"]`) && (option?.textContent?.length ?? 0) > 200;
    }, {}, GRID);
    const [right, edge] = await page.$eval("[data-split-first]", (pane): [number, number] => [
      pane.querySelector('option[value="twins"]')!.closest("select")!.getBoundingClientRect().right,
      pane.getBoundingClientRect().right,
    ]);
    expect(right).toBeLessThanOrEqual(edge);
    await atWidth(page, 1440, "wide");
  });
});
