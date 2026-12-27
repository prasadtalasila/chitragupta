import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { ElementHandle, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { waitUntilTheTextIsDrawnAndNoCheckIsRunning, dragHandle, waitUntilUnpushedCardsAreLevel } from "./cards-level";
import { atWidth, FIREFOX, launch, seriousViolations, type App } from "./harness";
import { saying } from "./page-checks";
import { plantCopiedSentencesAndAFiledRestatement } from "./verbatim-plant";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const DRAFT = "content/drafts/dt-overview/survey.md";
const ACCEPTED = "content/review/dt-overview/survey.accepted.json";
const EDIT = "[data-edit-side]";
const COPIED = "A digital model exchanges data with its physical\ncounterpart only through manual steps";
const WAIT = { timeout: 30_000 };

const draftText = (app: App) => readFileSync(join(app.project, DRAFT), "utf8");
const recorded = (app: App): unknown[] => JSON.parse(readFileSync(join(app.project, ACCEPTED), "utf8")).accepted;

async function cardAt(page: Page, side: string, line: number): Promise<ElementHandle<HTMLElement>> {
  const card = (await page.waitForSelector(`${side} [data-verbatim-card*=":${line}:"]`, WAIT)) as ElementHandle<HTMLElement>;
  const toggle = (await card.$("[data-row-toggle]"))!;
  if ((await toggle.evaluate((button) => button.getAttribute("aria-expanded"))) === "false") await toggle.evaluate((button) => (button as HTMLElement).click());
  return card;
}

async function named(within: ElementHandle<Element>, name: string): Promise<ElementHandle<HTMLButtonElement>> {
  return (await within.waitForSelector(`::-p-xpath(.//button[normalize-space(.)="${name}" and not(@disabled)])`, WAIT)) as ElementHandle<HTMLButtonElement>;
}

async function press(within: ElementHandle<Element>, name: string): Promise<void> {
  const button = await named(within, name);
  await button.focus();
  await button.press("Enter");
}

async function chosen(page: Page, side: string, type: string, filters: readonly string[]): Promise<void> {
  await page.click(`${side} [data-cards-filters-toggle]`);
  for (const filter of filters) await page.locator(`[data-cards-menu] [data-menu-section="${type}"] [data-chip="${filter}"]`).click();
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector("[data-cards-menu]"), WAIT);
}

describe("Verbatim cards on a copy of the sample project's survey", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "", refiled: true });
    plantCopiedSentencesAndAFiledRestatement(app.project);
    page = app.page;
    await atWidth(page, 1440, "wide");
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/survey?mode=edit"));
    await page.waitForFunction(() => document.querySelector('[data-edit-side] [data-status-dot="Verbatim"]')?.textContent?.includes("2 d"), WAIT);
    for (const type of ["Sources", "Style", "Coverage", "Uncited"]) await page.click(`${EDIT} [data-cards-head] [data-type-chip="${type}"]`);
  });

  afterAll(() => app?.close());

  it("shows the copied passages beside their lines, and a cited restatement once asked for", async () => {
    const copied = await cardAt(page, EDIT, 7);
    const said = await copied.evaluate((each) => each.textContent!.replace(/\s+/g, " "));
    expect(said).toContain("Draft and source: the same 13 words");
    expect(said).toContain("sample_dt_overview_2024 · p. 1 · this paragraph cites the paper");
    expect(await page.$(`${EDIT} [data-verbatim-card][data-state="cited"]`)).toBeNull();
    await chosen(page, EDIT, "Verbatim", ["cited"]);
    await saying(page, page.waitForSelector(`${EDIT} [data-verbatim-card][data-state="cited"]`, WAIT), () => ({
      cards: [...document.querySelectorAll("[data-edit-side] [data-verbatim-card]")].map((card) => card.getAttribute("data-state")),
      status: document.querySelector('[data-edit-side] [data-status-dot="Verbatim"]')?.textContent,
      messages: [...document.querySelectorAll('[data-edit-side] [role="alert"], [data-edit-side] [role="status"]')].map((note) => note.textContent),
    }));
    await chosen(page, EDIT, "Verbatim", ["cited"]);
  });

  it("opens the paper on the copied words, and Esc gives focus back", async () => {
    await press(await cardAt(page, EDIT, 7), "See source");
    await page.waitForFunction(() => document.querySelector("[data-source-overlay] [data-matched]")?.closest("article")?.textContent?.includes("only through manual steps"), WAIT);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("[data-source-overlay]"), WAIT);
    expect(await page.evaluate(() => document.activeElement?.textContent?.trim())).toBe("See source");
  });

  it("starts the overlay's focus off its Accept, so Enter pressed twice accepts nothing", async () => {
    await press(await cardAt(page, EDIT, 7), "See source");
    await page.keyboard.press("Enter");
    await page.waitForSelector("[data-source-overlay] [data-matched]", WAIT);
    expect(await page.evaluate(() => document.activeElement?.tagName)).toBe("H2");
    await page.keyboard.press("Enter");
    expect(await page.$("[data-source-overlay]")).not.toBeNull();
    expect(await page.$("[data-verbatim-accepting], [data-verbatim-toast]")).toBeNull();
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("[data-source-overlay]"), WAIT);
    expect(await page.evaluate(() => document.activeElement?.textContent?.trim())).toBe("See source");
  });

  it("re-files the report for a passage it lacks, accepts it, and Undo takes the acceptance back", async () => {
    const card = await cardAt(page, EDIT, 24);
    await press(card, "Accept");
    await page.waitForFunction(() => document.querySelector("[data-verbatim-toast]") && !document.querySelector('[data-edit-side] [data-verbatim-card*=":24:"]'), WAIT);
    expect(await page.$eval("[data-verbatim-toast]", (found) => found.textContent!.replace(/\s+/g, " ").trim())).toBe("Accepted the passage at line 24 · Undo");
    expect(recorded(app).length).toBeGreaterThan(0);
    await page.locator("[data-verbatim-toast] button").click();
    await page.waitForFunction(() => !document.querySelector("[data-verbatim-toast]") && document.querySelector('[data-edit-side] [data-verbatim-card*=":24:"]'), WAIT);
    expect(recorded(app)).toEqual([]);
  });

  it("keeps each card level with its line while the panel is dragged and the text wraps again", async () => {
    await page.setViewport({ width: 1800, height: 900 });
    for (const by of [-280, 160]) {
      await dragHandle(page, EDIT, by);
      await waitUntilUnpushedCardsAreLevel(page, EDIT);
    }
    await page.setViewport({ width: 1440, height: 900 });
  });

  it.skipIf(FIREFOX)("keeps the panel's touch grip off the header's own content", async () => {
    const client = await page.createCDPSession();
    await client.send("Emulation.setTouchEmulationEnabled", { enabled: true });
    const found = await page.evaluate((side) => {
      const handle = document.querySelector(`${side} [data-cards-handle]`)!;
      const { left, top, height } = document.querySelector(`${side} [data-cards-head] > div`)!.getBoundingClientRect();
      const at = (x: number) => handle.contains(document.elementFromPoint(x, top + height / 2));
      return { coarse: matchMedia("(pointer: coarse)").matches, content: at(left + 1), text: at(left - 20), width: parseFloat(getComputedStyle(handle, "::after").width) };
    }, EDIT);
    await client.send("Emulation.setTouchEmulationEnabled", { enabled: false });
    await client.detach();
    expect(found).toEqual({ coarse: true, content: false, text: true, width: 24 });
  });

  it.each(["light", "dark"])("has no serious accessibility violation in %s, its report open or closed", async (theme) => {
    await page.evaluate((name) => (document.documentElement.dataset.theme = name), theme);
    await cardAt(page, EDIT, 7);
    expect(await seriousViolations(page)).toEqual([]);
    await page.click(`${EDIT} [data-status-dot="Verbatim"]`);
    await page.waitForSelector('[data-menu-section="Verbatim"] [data-run]', WAIT);
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
  });

  it("puts quotation marks round the passage in the buffer alone, and the save takes the card away", async () => {
    const before = draftText(app);
    await press(await cardAt(page, EDIT, 7), "Quote it");
    await page.waitForSelector(`${EDIT} [data-verbatim-card*=":7:"][data-edited]`, WAIT);
    expect(draftText(app)).toBe(before);
    await page.click("[data-editor-save]");
    await page.waitForFunction(() => document.querySelector('[data-edit-side] [data-verbatim-card]') && !document.querySelector('[data-edit-side] [data-verbatim-card*=":7:"]'), WAIT);
    expect(draftText(app)).toBe(before.replace(COPIED, `"${COPIED}"`));
  });

  it("offers no Quote it in Read view, and Rephrase there selects the passage in Edit view", async () => {
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/survey?mode=read"));
    await (await page.waitForSelector("[data-read-side] [data-cards-strip]", WAIT))!.click();
    await waitUntilTheTextIsDrawnAndNoCheckIsRunning(page, "[data-read-side]");
    const card = await cardAt(page, "[data-read-side]", 22);
    await named(card, "Accept");
    expect(await card.$$eval('button:not([aria-label="Hide for now"])', (found) => found.map((each) => each.textContent!.trim()).slice(1))).toEqual(["See source", "Accept", "Rephrase"]);
    await press(card, "Rephrase");
    await page.waitForFunction(() => location.hash.includes("mode=edit") && document.activeElement?.closest("[data-edit-side] .cm-content") && String(window.getSelection()).length > 0, WAIT);
    expect(await page.evaluate(() => String(window.getSelection()))).toContain("only as trustworthy as its last synchronisation");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
