import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { ElementHandle, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const ACCEPTED = "content/review/dt-overview/survey.accepted.json";
const START = "#/drafts/dt-overview/survey?mode=edit";
const WAIT = { timeout: 60_000 };

function flagged(page: Page) {
  return page.waitForFunction(() => [...document.querySelectorAll("[data-source-card]")].find((each) => ["weak", "no support"].includes(each.getAttribute("data-state") ?? "")), WAIT);
}

function recorded(app: App): unknown[] {
  return JSON.parse(readFileSync(join(app.project, ACCEPTED), "utf8")).accepted;
}

describe("Source cards in Edit, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: START });
    page = app.page;
    await atWidth(page, 1440, "wide");
  });

  afterAll(() => app?.close());

  it("opens a flagged source, accepts it in one click, and Undo takes the acceptance back", async () => {
    const card = (await flagged(page)) as unknown as ElementHandle<HTMLElement>;
    const id = await card.evaluate((each) => each.getAttribute("data-source-card")!);
    const toggle = (await card.$("[data-row-toggle]"))!;
    if ((await toggle.evaluate((button) => button.getAttribute("aria-expanded"))) === "false") await toggle.click();
    const accept = await page.waitForFunction((key) => [...document.querySelectorAll(`[data-source-card="${key}"] button`)].find((button) => button.textContent?.trim() === "Accept"), {}, id);
    await (accept as unknown as ElementHandle<HTMLButtonElement>).click();
    await page.waitForFunction((key) => document.querySelector("[data-accepted-toast]") && !document.querySelector(`[data-source-card="${key}"]`), WAIT, id);
    expect(recorded(app).length).toBeGreaterThan(0);
    await page.locator("[data-accepted-toast] button").click();
    await page.waitForFunction((key) => !document.querySelector("[data-accepted-toast]") && document.querySelector(`[data-source-card="${key}"]`), WAIT, id);
    expect(recorded(app)).toEqual([]);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
