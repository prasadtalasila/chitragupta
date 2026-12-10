import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch, sendSteps, seriousViolations, shortcut, textOf } from "./harness";
import { topBarOverlaps } from "./page-checks";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const PANE = '[data-pane="agent"]';
const NAME = 'header a[aria-label="chitragupta, Home"]';
const CRUMB_HOME = 'nav[aria-label="Breadcrumb"] a::-p-text(Home)';
const DRAFT = "content/drafts/dt-overview/staleness-tutorial.md";
const TITLE = "Detect a Stale Digital Twin in Twenty Minutes";
const REPLY = "A reply that outlives the trip home.";

type Way = (page: Page) => Promise<void>;

const BY_NAME: Way = (page) => page.locator(NAME).click();
const BY_CRUMB: Way = (page) => page.locator(CRUMB_HOME).click();
const BY_KEY: Way = (page) => shortcut(page, "0");

const TRIPS: readonly (readonly [string, string, string, Way])[] = [
  ["the corpus screen", "#/corpus/search", "corpus", BY_CRUMB],
  ["the reader", `#/paper/${PAPERS[0]}?q=twin`, "reader", BY_NAME],
  ["the reader", `#/paper/${PAPERS[0]}?q=twin`, "reader", BY_KEY],
  ["the draft", `#/draft/${DRAFT}`, "draft", BY_KEY],
  ["the draft", `#/draft/${DRAFT}`, "draft", BY_CRUMB],
  ["the book", "#/book/content/drafts/twin-basics", "book", BY_NAME],
  ["the book", "#/book/content/drafts/twin-basics", "book", BY_KEY],
];

async function visit(page: Page, hash: string, screen: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(`[data-screen="${screen}"] [data-screen-heading]`);
}

async function landed(page: Page): Promise<void> {
  await page.waitForSelector('[data-screen="landing"] [data-screen-heading]');
  expect(await page.evaluate(() => location.hash)).toBe("#/");
}

async function kept(page: Page): Promise<void> {
  expect(await page.evaluate((pane) => document.querySelector(pane) === (window as unknown as { agentPane: Element }).agentPane, PANE)).toBe(true);
  expect(await page.$eval(PANE, (pane) => pane.textContent ?? "")).toContain(REPLY);
  expect(await page.$eval(PANE, (pane) => pane.textContent ?? "")).toContain(`You let the agent write ${TITLE}`);
}

describe("the way home, on a copy of the sample project with a stand-in Claude Code", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    await textOf(page, PANE, "asks you before");
    await page.evaluate((hash) => (location.hash = hash), `#/draft/${DRAFT}`);
    await page.locator("[data-hand]").click();
    await textOf(page, PANE, `You let the agent write ${TITLE}`);
    await sendSteps(page, [{ text: REPLY }]);
    await textOf(page, PANE, REPLY);
    await page.evaluate((pane) => ((window as unknown as { agentPane: Element | null }).agentPane = document.querySelector(pane)), PANE);
  });

  afterAll(() => app?.close());

  it.each(TRIPS)("goes home from %s (%s), keeping the conversation and the bound draft", async (_, hash, screen, way) => {
    await visit(page, hash, screen);
    await way(page);
    await landed(page);
    await kept(page);
    expect(await textOf(page, "[data-agent-grant]", TITLE)).toContain(`Writes: ${TITLE}`);
  });

  it("starts every breadcrumb with Home", async () => {
    const crumbs = () => page.$eval('nav[aria-label="Breadcrumb"]', (nav) => [...nav.querySelectorAll("li")].map((item) => item.textContent?.replace("▸", "").trim()));
    expect(await crumbs()).toEqual(["Home"]);
    await visit(page, "#/corpus/search", "corpus");
    expect(await crumbs()).toEqual(["Home", "Corpus", "Papers", "Search"]);
    await visit(page, `#/paper/${PAPERS[0]}?q=twin`, "reader");
    await textOf(page, 'nav[aria-label="Breadcrumb"]', "“twin”");
    expect((await crumbs()).slice(0, 4)).toEqual(["Home", "Corpus", "Search", "“twin”"]);
    await visit(page, "#/", "landing");
  });

  it("reaches home by the name at 375px, a 44px target, keeping the conversation", async () => {
    await atWidth(page, 375, "narrow");
    await visit(page, `#/paper/${PAPERS[0]}`, "reader");
    const box = await page.$eval(NAME, (link) => link.getBoundingClientRect().toJSON() as DOMRect);
    expect(box.width).toBeGreaterThanOrEqual(44);
    expect(box.height).toBeGreaterThanOrEqual(44);
    await page.locator(NAME).click();
    await landed(page);
    await kept(page);
    await atWidth(page, 1440, "wide");
  });

  it.each([320, 375, 390])("lays the top bar out at %ipx with no control over another", async (width) => {
    await atWidth(page, width, "narrow");
    await visit(page, `#/draft/${DRAFT}`, "draft");
    expect(await topBarOverlaps(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
    await visit(page, "#/", "landing");
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation on the reader's breadcrumb in the %s theme", async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await landed(page);
    await visit(page, `#/paper/${PAPERS[0]}?q=twin`, "reader");
    await textOf(page, 'nav[aria-label="Breadcrumb"]', "“twin”");
    expect(await seriousViolations(page)).toEqual([]);
    await atWidth(page, 375, "narrow");
    expect(await seriousViolations(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
    await visit(page, "#/", "landing");
  });

  it("raised no unexpected console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
