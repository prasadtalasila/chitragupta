import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch, sendSteps, seriousViolations, shortcut, textOf } from "./harness";
import { topBarOverlaps } from "./page-checks";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const PANE = '[data-pane="agent"]';
const NAME = 'header a[aria-label="chitragupta, Home"]';
const PLACE_HOME = '[data-places] [data-place="home"]';
const DRAFT = "dt-overview/staleness-tutorial";
const TITLE = "Detect a Stale Digital Twin in Twenty Minutes";
const REPLY = "A reply that outlives the trip home.";

type Way = (page: Page) => Promise<void>;

const BY_NAME: Way = (page) => page.locator(NAME).click();
const BY_PLACE: Way = (page) => page.locator(PLACE_HOME).click();
const BY_KEY: Way = (page) => shortcut(page, "0");

const TRIPS: readonly (readonly [string, string, string, Way])[] = [
  ["the corpus screen", "#/corpus/search", "corpus", BY_PLACE],
  ["the reader", `#/paper/${PAPERS[0]}?q=twin`, "reader", BY_NAME],
  ["the reader", `#/paper/${PAPERS[0]}?q=twin`, "reader", BY_KEY],
  ["the draft", `#/drafts/${DRAFT}`, "draft", BY_KEY],
  ["the draft", `#/drafts/${DRAFT}`, "draft", BY_PLACE],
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
    await page.evaluate((hash) => (location.hash = hash), `#/drafts/${DRAFT}`);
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

  it("leaves Home and Corpus to the place switcher, the breadcrumb going on from there", async () => {
    const crumbs = () => page.evaluate(() => [...document.querySelectorAll('nav[aria-label="Breadcrumb"] li')].map((item) => item.textContent?.replace("▸", "").trim()));
    expect(await crumbs()).toEqual([]);
    await visit(page, "#/corpus/search", "corpus");
    expect(await crumbs()).toEqual(["Papers", "Search"]);
    await visit(page, `#/paper/${PAPERS[0]}?q=twin`, "reader");
    await textOf(page, 'nav[aria-label="Breadcrumb"]', "“twin”");
    expect((await crumbs()).slice(0, 2)).toEqual(["Search", "“twin”"]);
    await visit(page, "#/", "landing");
  });

  const PLACED: readonly (readonly [string, string, string])[] = [
    ["#/", "landing", "home"],
    ["#/corpus/search", "corpus", "corpus"],
    [`#/paper/${PAPERS[0]}`, "reader", "corpus"],
    [`#/drafts/${DRAFT}`, "draft", "home"],
    [`#/drafts/${DRAFT}/-/dossier`, "dossier", "home"],
    [`#/drafts/${DRAFT}/-/reviews`, "review", "home"],
    ["#/book/content/drafts/twin-basics", "book", "home"],
    ["#/activity", "activity", "activity"],
  ];

  it.each([
    [1440, "wide"],
    [1024, "medium"],
    [375, "narrow"],
  ] as const)("names each screen's place in the switcher at %ipx and reaches Activity from it", async (width, tier) => {
    await atWidth(page, width, tier);
    for (const [hash, screen, place] of PLACED) {
      await visit(page, hash, screen);
      if (tier === "wide") {
        expect(await page.$eval('[data-places] [aria-current="page"]', (found) => found.getAttribute("data-place"))).toBe(place);
      } else {
        expect(await (await page.waitForSelector("[data-place-trigger]"))!.evaluate((found) => found.getAttribute("data-place"))).toBe(place);
      }
      if (tier === "narrow") expect({ hash, overlaps: await topBarOverlaps(page) }).toEqual({ hash, overlaps: [] });
    }
    await visit(page, "#/corpus/search", "corpus");
    if (tier !== "wide") await page.locator("[data-place-trigger]").click();
    await page.locator('[data-place="activity"]').click();
    await page.waitForSelector('[data-screen="activity"] [data-activity-row]');
    expect(await seriousViolations(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
    await visit(page, "#/", "landing");
  });

  it.each([
    [375, "narrow", "[data-report-chip] [data-pill]"],
    [1024, "medium", "[data-step-pill], [data-gate-pill], [data-agenda-pill], [data-report-chip] [data-pill]"],
  ] as const)("keeps each Activity pill on one line at %ipx", async (width, tier, pills) => {
    await atWidth(page, width, tier);
    await visit(page, "#/activity", "activity");
    await page.waitForSelector('[data-screen="activity"] [data-activity-row]');
    const lines = await page.$$eval(pills, (found) =>
      found.map((pill) => {
        const style = getComputedStyle(pill);
        const inner = pill.getBoundingClientRect().height - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom) - parseFloat(style.borderTopWidth) - parseFloat(style.borderBottomWidth);
        return { text: pill.textContent, lines: Math.round(inner / parseFloat(style.lineHeight)) };
      }),
    );
    expect(lines.length).toBeGreaterThan(0);
    expect(lines.filter((pill) => pill.lines !== 1)).toEqual([]);
    if (tier === "narrow") expect(Math.min(...(await page.$$eval("[data-report-chip]", (found) => found.map((chip) => chip.getBoundingClientRect().height))))).toBeGreaterThanOrEqual(44);
    await atWidth(page, 1440, "wide");
    await visit(page, "#/", "landing");
  });

  it("reaches home by the place switcher at 375px, a 44px target, keeping the conversation", async () => {
    await atWidth(page, 375, "narrow");
    await visit(page, `#/paper/${PAPERS[0]}`, "reader");
    expect(await page.$(NAME)).toBeNull();
    const box = await page.$eval("[data-place-trigger]", (button) => button.getBoundingClientRect().toJSON() as DOMRect);
    expect(box.width).toBeGreaterThanOrEqual(44);
    expect(box.height).toBeGreaterThanOrEqual(44);
    await page.locator("[data-place-trigger]").click();
    await page.locator('[role="dialog"] [data-place="home"]').click();
    await landed(page);
    await kept(page);
    await atWidth(page, 1440, "wide");
  });

  it.each([320, 375, 390])("lays the top bar out at %ipx with no control over another", async (width) => {
    await atWidth(page, width, "narrow");
    await visit(page, `#/drafts/${DRAFT}`, "draft");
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
