import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { closeBy, LAPTOP, openedAs, PHONE, POPUP, READING, sized, TABLET } from "./popup-kit";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const CANVAS = "[data-topic-canvas] canvas";

const VIEWS = ["table", "graph", "path", "disagreements"] as const;
const READY: Readonly<Record<(typeof VIEWS)[number], string>> = {
  table: "[data-topic-row]",
  graph: `${CANVAS}, [data-topics-start]`,
  path: "[data-topic-search]",
  disagreements: "[data-answer-card] [data-semantic-only]",
};

async function visit(page: Page, hash: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector('[data-screen="corpus"] [data-topics-view] [data-popup-view]');
}

async function pin(page: Page, label: string, chips: number): Promise<void> {
  const shown = () => page.waitForFunction((want) => document.querySelectorAll("[data-around]").length === want, { timeout: 5_000 }, chips);
  await page.$eval(`[aria-label="Pin ${label}"]`, (tick) => (tick as HTMLInputElement).click());
  await shown().catch(async () => {
    await page.$eval(`[aria-label="Pin ${label}"]:not(:checked)`, (tick) => (tick as HTMLInputElement).click());
    await shown();
  });
}

async function readsWell(page: Page, what: string, part: string): Promise<void> {
  for (const theme of ["dark", "light"]) {
    await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
    expect(await seriousViolations(page), `${what}, ${theme}`).toEqual([]);
  }
  expect(await hasHorizontalScroll(page)).toBe(false);
  expect(await page.$eval(part, (found) => found.scrollWidth - found.clientWidth), what).toBeLessThanOrEqual(0);
}

async function choose(page: Page, view: (typeof VIEWS)[number]): Promise<void> {
  await page.$eval(`[data-view-bar] [data-view-id="topics-${view}"]`, (link) => (link as HTMLElement).click());
  await page.waitForSelector(`[data-topics-view="${view}"] ${READY[view]}`);
}

describe("the corpus screen's Topics views, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it("draws cytoscape's canvas under style-src 'self' with no <style> of cytoscape's and no CSP refusal (B3)", async () => {
    await page.evaluate(() => {
      const seen: string[] = [];
      (window as unknown as { violations: string[] }).violations = seen;
      document.addEventListener("securitypolicyviolation", (event) => seen.push(`${event.effectiveDirective}: ${event.sample}`));
      (window as unknown as { styles: number }).styles = document.querySelectorAll("style").length;
    });
    await visit(page, "#/corpus/topics/graph?pin=digital+twin");
    await page.waitForSelector(CANVAS);
    const found = await page.evaluate(() => {
      const container = document.querySelector("[data-topic-canvas]") as HTMLElement;
      return {
        violations: (window as unknown as { violations: string[] }).violations,
        added: document.querySelectorAll("style").length - (window as unknown as { styles: number }).styles,
        placeholder: document.getElementById("__________cytoscape_stylesheet")?.tagName ?? null,
        managed: container.classList.contains("__________cytoscape_container"),
        position: getComputedStyle(container).position,
        canvases: container.querySelectorAll("canvas").length,
        policy: document.querySelector('meta[http-equiv="Content-Security-Policy"]') === null,
      };
    });
    expect(found).toEqual({ violations: [], added: 0, placeholder: "SPAN", managed: true, position: "relative", canvases: 3, policy: true });
  });

  it("keeps the Groups cut between the Table and the Graph from the menu, in the URL too", async () => {
    await visit(page, "#/corpus/topics/table");
    await page.waitForSelector("[data-topic-row]");
    await page.click('[data-picker="Groups"]');
    await page.waitForSelector("#topic-groups");
    await page.$eval("#topic-groups", (slider) => {
      (slider as HTMLInputElement).value = "2";
      slider.dispatchEvent(new Event("input"));
      slider.dispatchEvent(new Event("change"));
    });
    await page.waitForFunction(() => document.querySelectorAll("[data-topic-table] tbody").length === 2);
    await choose(page, "graph");
    expect(await page.evaluate(() => location.hash)).toBe("#/corpus/topics/graph?groups=2");
    await page.$$eval("[data-topics-start] button", (buttons) => buttons[0]!.click());
    await page.waitForSelector('[data-picker="Groups"]');
    expect(await page.$eval('[data-picker="Groups"]', (button) => button.textContent?.trim())).toBe("Groups: 2");
    await choose(page, "table");
    expect(await page.$$eval("[data-topic-table] tbody", (bodies) => bodies.map((body) => body.getAttribute("data-group")))).toEqual(["interoperability standards +3", "digital twin"]);
  });

  it("answers Why no edge in Path for two topics pinned in the table, with the core's sentence, the pins kept on the graph", async () => {
    await visit(page, "#/corpus/topics/table");
    await page.waitForSelector("[data-topic-row]");
    for (const [count, label] of ["digital twin", "anomaly detection"].entries()) {
      await pin(page, label, count + 1);
    }
    expect(await page.$('[data-pair-row] [data-ask="why"]')).toBeNull();
    await choose(page, "path");
    await page.$eval('[data-pair-row] [data-ask="why"]', (found) => (found as HTMLElement).click());
    const says = await page.waitForSelector("[data-popup-view] [data-answer-card] [data-says]");
    expect(await says!.evaluate((found) => found.textContent)).toContain("is what chance predicts");
    await choose(page, "graph");
    expect(await page.$$eval("[data-around]", (chips) => chips.map((chip) => chip.textContent?.trim()))).toEqual(["digital twin", "anomaly detection"]);
    await page.evaluate(() => (location.hash = "#/corpus/topics/table"));
  });

  it("asks for the disagreement grid on opening Disagreements, with no popup", async () => {
    await visit(page, "#/corpus/topics/disagreements");
    await page.waitForSelector("[data-popup-view] [data-answer-card] [data-semantic-only]");
    expect(await page.evaluate(() => location.hash)).toBe("#/corpus/topics/disagreements?ask=grid");
    expect(await page.$(POPUP)).toBeNull();
  });

  it("sends the old topic links to the Table and the Graph, keeping their query", async () => {
    await page.evaluate(() => (location.hash = "#/topics?groups=2"));
    await page.waitForFunction(() => location.hash === "#/corpus/topics/table?groups=2");
    await page.evaluate(() => (location.hash = "#/topics/graph?groups=3"));
    await page.waitForFunction(() => location.hash === "#/corpus/topics/graph?groups=3");
    await page.waitForSelector("[data-topics-start]");
  });

  it.each([PHONE, TABLET, LAPTOP])("has no serious axe-core violation and no sideways scroll at $width px with the menu, Groups or the popup open, in both themes", async (at) => {
    await sized(page, at);
    await visit(page, `#/corpus/topics/table${at.tier === "narrow" ? "?pane=corpus" : ""}`);
    if (at.tier === "medium") await page.click('nav[aria-label="Corpus, icons"] button[aria-label="Topics"]');
    await page.waitForSelector('[data-corpus-menu] [data-view-id="topics"]', { visible: true });
    await readsWell(page, "the menu", "[data-corpus-menu]");
    if (at.tier === "medium") await page.keyboard.press("Escape");
    await visit(page, "#/corpus/topics/table");
    await page.waitForSelector("[data-topic-row]", { visible: true });
    await page.click('[data-picker="Groups"]');
    await page.waitForSelector("#topic-groups");
    await readsWell(page, "Groups", '[data-slot="popover-content"]');
    await page.keyboard.press("Escape");
    await visit(page, "#/corpus/topics/table?sel=digital%20twin");
    await openedAs(page, "digital twin");
    await readsWell(page, "the details", `${POPUP} [data-popup-body]`);
    await page.click(`${POPUP} [data-papers-table] button`);
    await page.waitForSelector(`${READING} article[data-passage]`);
    await readsWell(page, "a paper", READING);
    await closeBy(page, "✕", at.press);
    await atWidth(page, 1440, "wide");
  });

  it.each([PHONE, TABLET, LAPTOP])("has no serious axe-core violation on a graph around a topic at $width px, nor with its Filters open, in both themes", async (at) => {
    await sized(page, at);
    await visit(page, "#/corpus/topics/graph?pin=digital+twin&hops=2&papers=2");
    await page.waitForSelector(CANVAS);
    await readsWell(page, "the graph", "[data-topic-toolbar]");
    await page.click("[data-filters]");
    await page.waitForSelector("[data-steps]");
    await readsWell(page, "Filters", '[data-slot="popover-content"]');
    await page.keyboard.press("Escape");
    await atWidth(page, 1440, "wide");
  });

  it.each(VIEWS)("has no serious axe-core violation on %s, in both themes at 1440, 1024 and 375px, and no horizontal scroll", async (view) => {
    await atWidth(page, 1440, "wide");
    await visit(page, `#/corpus/topics/${view}`);
    await page.waitForSelector(READY[view]);
    for (const [width, tier] of [[1440, "wide"], [1024, "medium"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      for (const theme of ["light", "dark"]) {
        await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
        expect(await seriousViolations(page)).toEqual([]);
      }
      expect(await hasHorizontalScroll(page)).toBe(false);
    }
    await page.evaluate(() => (document.documentElement.dataset.theme = "light"));
    await atWidth(page, 1440, "wide");
  });

  it("keeps the Groups popover whole inside a 390 by 844 window, with 44px targets and a list that scrolls to its last row", async () => {
    await page.setViewport({ width: 390, height: 844 });
    await page.waitForSelector('body [data-tier="narrow"]');
    await visit(page, "#/corpus/topics/table");
    await page.waitForSelector("[data-topic-row]");
    await page.click('[data-picker="Groups"]');
    await page.waitForSelector("#topic-groups");
    const found = await page.evaluate(() => {
      const box = (selector: string) => document.querySelector(selector)!.getBoundingClientRect();
      const popover = document.querySelector('[data-slot="popover-content"]') as HTMLElement;
      const list = document.querySelector("[data-hierarchy]") as HTMLElement;
      const rows = list.querySelectorAll("li");
      rows[rows.length - 1]!.scrollIntoView();
      const last = rows[rows.length - 1]!.getBoundingClientRect();
      const inside = list.getBoundingClientRect();
      const { left, right, top, bottom } = popover.getBoundingClientRect();
      return {
        within: left >= 0 && top >= 0 && right <= innerWidth && bottom <= innerHeight,
        popoverScrolls: popover.scrollWidth > popover.clientWidth,
        slider: box("#topic-groups").height,
        button: box('[data-picker="Groups"]').height,
        lastReached: last.top >= inside.top && last.bottom <= inside.bottom,
      };
    });
    expect(found).toMatchObject({ within: true, popoverScrolls: false, lastReached: true });
    expect(found.slider).toBeGreaterThanOrEqual(44);
    expect(found.button).toBeGreaterThanOrEqual(44);
    expect(await hasHorizontalScroll(page)).toBe(false);
    await page.keyboard.press("Escape");
    await atWidth(page, 1440, "wide");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
