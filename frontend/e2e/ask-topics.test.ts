import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const ANSWER = "[data-answer]";
const PAIR = "a=digital%20twin&b=anomaly%20detection";

async function visit(page: Page, query: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), `#/corpus/discover${query}`);
  await page.waitForSelector("#ask-question");
}

async function shot(page: Page, name: string): Promise<void> {
  const folder = process.env.ASK_SHOTS;
  if (folder) await page.screenshot({ path: `${folder}/${name}.png` });
}

describe("Ask about topics, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it("answers on the page by keyboard alone, with the console left shut", async () => {
    await atWidth(page, 1440, "wide");
    await visit(page, "?ask=share");
    await textOf(page, ANSWER, "Choose two topics to see what they share.");
    await page.focus("#ask-a");
    await page.keyboard.type("digital twin");
    await page.keyboard.press("Tab");
    await page.keyboard.type("anomaly detection");
    await page.keyboard.press("Enter");
    await textOf(page, ANSWER, "digital twin and anomaly detection share 2 papers");
    expect(await page.evaluate(() => location.hash)).toContain("ask=share");
    expect(await page.$$eval('[role="log"]', (logs) => logs.filter((log) => log.checkVisibility()).length)).toBe(0);
    await shot(page, "share-1440");
  });

  it.each([
    ["?ask=subject&about=digital%20twin", "digital twin has"],
    ["?ask=paper&paper=sample_dt_factory_2022", "topics"],
    ["?ask=around&a=digital%20twin&hops=2", "Around digital twin"],
    [`?ask=connect&by=semantic&${PAIR}`, "each with its evidence"],
    [`?ask=why&${PAIR}`, "Read from the stored topic graph"],
  ])("answers %s from the real core", async (query, words) => {
    await visit(page, query);
    await textOf(page, ANSWER, words);
    await shot(page, `${/ask=(\w+)/.exec(query)![1]}-1440`);
  });

  it("writes the overview into a project that has rendered nothing under that name, and offers it", async () => {
    await visit(page, "?ask=subject&about=digital%20twin");
    await textOf(page, ANSWER, "digital twin has");
    await page.click(`${ANSWER} ::-p-xpath(.//button[normalize-space(.)='Save as Markdown'])`);
    await page.waitForSelector('[data-file="content/rendered/topic-overview-digital-twin.md"]');
  });

  it("brings the Nodes filter along from Topics, says so and takes it off", async () => {
    await visit(page, "?ask=around&a=digital%20twin&hops=all&origins=seed,keyword,corroborated");
    await textOf(page, "[data-topics-filter]", "emergent topics are left out");
    await textOf(page, ANSWER, "Around digital twin");
    expect(await page.$eval(ANSWER, (found) => found.textContent)).not.toContain("topic-0");
    await shot(page, "filter-1440");
    await page.click("[data-topics-filter] button");
    await textOf(page, ANSWER, "topic-0");
    expect(await page.$("[data-topics-filter]")).toBeNull();
  });

  it.each([
    [1440, "wide"],
    [1024, "medium"],
    [390, "narrow"],
    [320, "narrow"],
  ])("fits at %ipx, with targets a finger can press and no serious violation", async (width, tier) => {
    await atWidth(page, width, tier);
    await visit(page, `?ask=share&${PAIR}&origins=seed,keyword,corroborated`);
    await textOf(page, ANSWER, "share 2 papers");
    expect(await hasHorizontalScroll(page)).toBe(false);
    const cut = await page.$$eval('[data-pane="view"] :is(input, select, button, a)', (all) =>
      all.filter((one) => one.checkVisibility()).filter((one) => one.getBoundingClientRect().right > document.documentElement.clientWidth).length,
    );
    expect(cut).toBe(0);
    expect(await seriousViolations(page)).toEqual([]);
    await shot(page, `share-${width}`);
  });

  it("met no problem in the browser", () => {
    expect(app.problems).toEqual([]);
  });
});
