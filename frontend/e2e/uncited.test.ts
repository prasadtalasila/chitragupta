import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { ElementHandle, HTTPRequest, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { waitUntilEveryCardIsThere } from "./cards-level";
import { type App, atWidth, launch } from "./harness";
import { saying } from "./page-checks";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const ACCEPTED = "content/review/dt-overview/survey.accepted.json";
const START = "#/drafts/dt-overview/survey?mode=edit";
const SENTENCE = "This survey groups the sample corpus into three themes";
const WAIT = { timeout: 60_000 };
const STEP = { timeout: 20_000 };

function recorded(app: App): unknown[] {
  return JSON.parse(readFileSync(join(app.project, ACCEPTED), "utf8")).accepted;
}

async function bare(page: Page, side: string): Promise<ElementHandle<HTMLElement>> {
  const found = await page.waitForFunction(
    (where, words) => [...document.querySelectorAll(`${where} [data-uncited-card]`)].find((each) => each.getAttribute("data-state") === "bare" && each.textContent!.includes(words)),
    STEP,
    side,
    SENTENCE,
  );
  const card = found as unknown as ElementHandle<HTMLElement>;
  const toggle = (await card.$("[data-row-toggle]"))!;
  if ((await toggle.evaluate((button) => button.getAttribute("aria-expanded"))) === "false") await toggle.click();
  return card;
}

async function named(within: ElementHandle<Element>, name: string): Promise<ElementHandle<HTMLButtonElement>> {
  return (await within.waitForSelector(`::-p-xpath(.//button[normalize-space(.)="${name}" and not(@disabled)])`, STEP)) as ElementHandle<HTMLButtonElement>;
}

const cardsNow = () => ({
  toast: document.querySelector("[data-uncited-messages]")?.textContent ?? null,
  cards: [...document.querySelectorAll("[data-edit-side] [data-uncited-card]")].map((each) => [each.getAttribute("data-uncited-card"), each.getAttribute("data-state"), [...each.querySelectorAll("button")].map((button) => `${button.textContent!.trim()}${button.disabled ? " (off)" : ""}`)]),
  dots: [...document.querySelectorAll("[data-status-dot]")].map((each) => each.textContent),
  focus: document.activeElement?.outerHTML.slice(0, 120),
  dialogs: [...document.querySelectorAll('[role="dialog"], [role="alert"]')].map((each) => each.textContent?.slice(0, 120)),
});

describe("Uncited cards on a copy of the sample project's survey", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: START });
    page = app.page;
    await atWidth(page, 1440, "wide");
    await page.waitForFunction(() => (document.querySelector('[data-status-dot="Uncited"]')?.textContent ?? "").includes("current"), WAIT);
    await waitUntilEveryCardIsThere(page);
  });

  afterAll(() => app?.close());

  it("shows the bare sentence beside Sources and Style, and Find a source lists passages from the ledger", async () => {
    const card = await bare(page, "[data-edit-side]");
    const chips = await page.$$eval("[data-edit-side] [data-type-chip]", (found) => found.map((each) => each.getAttribute("data-type-chip")));
    expect(chips).toEqual(["Rewrite", "Feedback", "Sources", "Style", "Coverage", "Uncited", "Verbatim", "Reader"]);
    await (await named(card, "Find a source")).click();
    await page.waitForFunction((key) => document.querySelector(`[data-uncited-card="${key}"] [data-find-source] [data-hit], [data-uncited-card="${key}"] [data-no-passage]`), STEP, await card.evaluate((each) => each.getAttribute("data-uncited-card")));
    const keys = await card.$$eval("[data-hit-key]", (found) => found.map((each) => each.textContent!.split(" · ")[0]!.trim()));
    for (const key of keys) expect(PAPERS).toContain(key);
  });

  it("accepts the sentence once its report is current, and Undo takes the acceptance back", async () => {
    await waitUntilEveryCardIsThere(page);
    const card = await bare(page, "[data-edit-side]");
    const id = await card.evaluate((each) => each.getAttribute("data-uncited-card")!);
    await (await named(card, "Accept")).click();
    await saying(page, page.waitForFunction((key) => document.querySelector("[data-uncited-toast]") && !document.querySelector(`[data-uncited-card="${key}"]`), STEP, id), cardsNow);
    expect(await page.$eval("[data-uncited-toast]", (found) => found.textContent!.replace(/\s+/g, " ").trim())).toBe("Accepted the uncited sentence at line 16 · Undo");
    expect(recorded(app).length).toBeGreaterThan(0);
    await page.locator("[data-uncited-toast] button").click();
    await saying(page, page.waitForFunction((key) => !document.querySelector("[data-uncited-toast]") && document.querySelector(`[data-uncited-card="${key}"]`), STEP, id), cardsNow);
    expect(recorded(app)).toEqual([]);
  });

  it("keeps Undo for its full time when the cards come back after the toast would have gone", async () => {
    const card = await bare(page, "[data-edit-side]");
    const id = await card.evaluate((each) => each.getAttribute("data-uncited-card")!);
    const held: HTTPRequest[] = [];
    let holding = true;
    const hold = (request: HTTPRequest) => void (holding && request.url().includes("/api/review/uncited-cards") ? held.push(request) : request.continue());
    await page.setRequestInterception(true);
    page.on("request", hold);
    await (await named(card, "Accept")).click();
    await page.waitForFunction(() => document.querySelector("[data-uncited-toast]"), STEP);
    const since = await page.evaluate(() => performance.now());
    await page.waitForFunction((start) => performance.now() - start > 6_000, STEP, since);
    expect(held.length).toBeGreaterThan(0);
    holding = false;
    for (const request of held) await request.continue();
    await page.setRequestInterception(false);
    page.off("request", hold);
    await page.waitForFunction((key) => !document.querySelector(`[data-uncited-card="${key}"]`), STEP, id);
    expect(await page.$("[data-uncited-toast]")).not.toBeNull();
    await page.locator("[data-uncited-toast] button").click();
    await page.waitForFunction((key) => document.querySelector(`[data-uncited-card="${key}"]`), STEP, id);
    expect(recorded(app)).toEqual([]);
  });

  it("shows the cards beside Read view when asked, and Edit here selects the sentence in Edit view", async () => {
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/survey?mode=read"));
    await (await page.waitForSelector("[data-read-side] [data-cards-strip]", STEP))!.click();
    const card = await bare(page, "[data-read-side]");
    await (await named(card, "Edit here")).click();
    await page.waitForFunction(() => location.hash.includes("mode=edit") && document.activeElement?.closest("[data-edit-side] .cm-content") && String(window.getSelection()).length > 0, STEP);
    expect(await page.evaluate(() => String(window.getSelection()).replace(/\s+/g, " "))).toContain(SENTENCE);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
