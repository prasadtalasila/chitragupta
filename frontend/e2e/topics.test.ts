import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const CANVAS = "[data-topic-canvas] canvas";

async function visit(page: Page, hash: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector('[data-screen="topics"] [data-screen-heading]');
}

describe("the topic screen, on a copy of the sample project", () => {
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
    await visit(page, "#/topics/graph");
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

  it("keeps the Groups cut across the switch both ways, in the URL too", async () => {
    await visit(page, "#/topics");
    await page.waitForSelector("[data-topic-row]");
    await page.$eval("#topic-groups", (slider) => {
      (slider as HTMLInputElement).value = "2";
      slider.dispatchEvent(new Event("input"));
      slider.dispatchEvent(new Event("change"));
    });
    await page.waitForFunction(() => document.querySelectorAll("[data-topic-table] tbody").length === 2);
    await page.click('[data-view="graph"]');
    await page.waitForSelector(CANVAS);
    expect(await page.evaluate(() => location.hash)).toBe("#/topics/graph?groups=2");
    expect(await page.$eval("#topic-groups-reached", (out) => out.textContent)).toBe("2");
    await page.click('[data-view="table"]');
    await page.waitForSelector("[data-topic-row]");
    expect(await page.$$eval("[data-topic-table] tbody", (bodies) => bodies.map((body) => body.getAttribute("data-group")))).toEqual(["topic-0 +1", "digital twin +2"]);
  });

  it("answers Why no edge for two topics pinned in the table with the core's sentence, kept on the graph", async () => {
    await visit(page, "#/topics");
    await page.waitForSelector("[data-topic-row]");
    for (const label of ["digital twin", "anomaly detection"]) {
      await page.$eval(`[aria-label="Pin ${label}"]`, (tick) => (tick as HTMLInputElement).click());
    }
    await page.waitForSelector('[data-pair-row] [data-ask="why"]');
    await page.$eval('[data-pair-row] [data-ask="why"]', (found) => (found as HTMLElement).click());
    const says = await page.waitForSelector("[data-answer-card] [data-says]");
    expect(await says!.evaluate((found) => found.textContent)).toContain("is what chance predicts");
    await page.click('[data-view="graph"]');
    await page.waitForSelector(CANVAS);
    expect(await page.$eval("[data-answer-card] [data-says]", (found) => found.textContent)).toContain("is what chance predicts");
    expect(await page.$$eval("[data-chip]", (chips) => chips.map((chip) => chip.textContent?.trim()))).toEqual(["digital twin", "anomaly detection"]);
    await page.evaluate(() => (location.hash = "#/topics"));
  });

  it.each(["#/topics", "#/topics/graph"])("has no serious axe-core violation at %s, in both themes and at 375px", async (hash) => {
    await atWidth(page, 1440, "wide");
    await visit(page, hash);
    await page.waitForSelector(hash.endsWith("graph") ? CANVAS : "[data-topic-row]");
    for (const theme of ["light", "dark"]) {
      await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
      expect(await seriousViolations(page)).toEqual([]);
    }
    await atWidth(page, 375, "narrow");
    expect(await seriousViolations(page)).toEqual([]);
    expect(await hasHorizontalScroll(page)).toBe(false);
    await atWidth(page, 1440, "wide");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
