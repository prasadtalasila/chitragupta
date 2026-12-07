import { existsSync, readdirSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, foldConsole, launch, seriousViolations } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const OVERVIEW = "sample_dt_overview_2024";
const SURVEY = "content/drafts/dt-overview/survey.md";
const TITLE = "Digital Twins in Operation: a Short Survey of the Sample Corpus";
const LONG = "A digital twin is more than a simulation";
const POPOVER = "[data-pick]";
const DIALOG = "[data-confirm-write]";
const ABSENT = "sample_absent_2020";

interface Outline {
  sections: { heading: string; picks: { citekey: string; page: number | null; span: string }[] }[];
}

async function clickText(page: Page, scope: string, text: string): Promise<void> {
  await page.waitForFunction(
    (where, said) => [...document.querySelectorAll(`${where} button, ${where} [role="treeitem"], ${where} [role="option"]`)].some((found) => found.textContent?.includes(said)),
    {},
    scope,
    text,
  );
  await page.evaluate(
    (where, said) => {
      const found = [...document.querySelectorAll<HTMLElement>(`${where} button, ${where} [role="treeitem"], ${where} [role="option"]`)].filter((element) => element.textContent?.includes(said));
      found.at(-1)!.click();
    },
    scope,
    text,
  );
}

async function selectLong(page: Page): Promise<void> {
  await page.waitForFunction((long) => [...document.querySelectorAll("article[data-passage]")].some((article) => article.textContent?.includes(long)), {}, LONG);
  await page.evaluate((long) => [...document.querySelectorAll<HTMLElement>("article[data-passage]")].find((article) => article.textContent?.includes(long))!.click(), LONG);
  await page.waitForFunction(() => [...document.querySelectorAll("button")].some((button) => button.textContent?.trim() === "Pick ▾"));
}

async function openPick(page: Page): Promise<void> {
  await page.evaluate(() => [...document.querySelectorAll<HTMLElement>("button")].find((button) => button.textContent?.trim() === "Pick ▾")!.click());
  await page.waitForSelector(POPOVER);
}

async function outline(page: Page): Promise<Outline> {
  return page.evaluate(async (draft) => {
    const token = sessionStorage.getItem("chitragupta.token");
    const answer = await fetch(`/api/draft/dossier/outline?${new URLSearchParams({ draft })}`, { headers: { Authorization: `Bearer ${token}` } });
    return (await answer.json()) as Outline;
  }, SURVEY);
}

describe("authored content, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: `#/paper/${OVERVIEW}` });
    page = app.page;
  });

  afterAll(async () => {
    await app?.close();
  });

  it("picks a passage into the survey's outline, draft then section, and reads it back through the outline's route", async () => {
    await selectLong(page);
    await openPick(page);
    await clickText(page, POPOVER, TITLE);
    await page.waitForFunction((popover) => document.querySelector(`${popover} [role="listbox"]`), {}, POPOVER);
    expect(await page.$eval(POPOVER, (found) => found.textContent ?? "")).toContain("No outline.md yet: this pick creates it from the draft's headings.");
    await clickText(page, POPOVER, "2. Keeping the twin true");
    await clickText(page, POPOVER, "Pick");
    await page.waitForSelector("[data-picked]");
    expect(await page.$eval("[data-picked]", (found) => found.textContent)).toBe("✓ Picked into §2 2. Keeping the twin true");
    expect(await page.$eval("[data-toast]", (found) => found.textContent ?? "")).toContain("Open outline");
    const read = await outline(page);
    const kept = read.sections.find((section) => section.heading === "2. Keeping the twin true")!;
    expect(kept.picks.map((pick) => pick.citekey)).toEqual([OVERVIEW]);
    expect(kept.picks[0]!.span.startsWith(LONG)).toBe(true);
    expect(read.sections).toHaveLength(6);
    expect(app.problems).toEqual([]);
  });

  it("picks at 375px into the last draft, Enter on the default, and says a duplicate added nothing", async () => {
    await atWidth(page, 375, "narrow");
    await foldConsole(page);
    await selectLong(page);
    await openPick(page);
    await page.waitForSelector(`${POPOVER} [data-pick-default]`);
    await page.click(`${POPOVER} [data-pick-default]`);
    await page.waitForSelector(`${POPOVER} [role="listbox"] [aria-selected="true"]`);
    expect(await page.$eval(`${POPOVER} [aria-selected="true"]`, (found) => found.textContent ?? "")).toContain("last used");
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => document.querySelector("[data-picked]")?.textContent?.startsWith("Already picked under §2"));
    expect((await outline(page)).sections.find((section) => section.heading === "2. Keeping the twin true")!.picks).toHaveLength(1);
    await atWidth(page, 1440, "wide");
    expect(app.problems).toEqual([]);
  });

  it("asks before a snapshot, with focus on Cancel, and takes it only on its button", async () => {
    await page.evaluate((draft) => (location.hash = `#/draft/${draft}?step=scope`), SURVEY);
    await page.waitForSelector('[data-pane="step"] [data-action="snapshot"]');
    const versions = join(app.project, "content", "dossiers", "dt-overview", "survey", "versions");
    const before = existsSync(versions) ? readdirSync(versions).length : 0;
    await page.click('[data-pane="step"] [data-action="snapshot"]');
    await page.waitForSelector(DIALOG);
    expect(await page.evaluate(() => document.activeElement?.hasAttribute("data-confirm-cancel"))).toBe(true);
    expect(await seriousViolations(page)).toEqual([]);
    await page.type(`${DIALOG} input`, "before the edit");
    await page.waitForSelector(`${DIALOG} [data-confirm-go]:not([disabled])`);
    expect(await page.$eval(DIALOG, (found) => found.textContent ?? "")).toContain("labelled `before the edit`");
    await page.click(`${DIALOG} [data-confirm-go]`);
    await page.waitForFunction(() => document.body.textContent?.includes("Snapshot before the edit taken."));
    expect(readdirSync(versions).length).toBe(before + 1);
    await page.keyboard.press("Escape");
    expect(app.problems).toEqual([]);
  });

  it("edits the draft in CodeMirror with no CSP refusal (E1), spell checking on (E4), and shows a failing gate's citekey at its line", async () => {
    await page.evaluate((draft) => (location.hash = `#/draft/${draft}?step=draft`), SURVEY);
    await page.waitForSelector('[data-pane="step"] [data-action="edit"]');
    await page.click('[data-pane="step"] [data-action="edit"]');
    await page.waitForSelector(".cm-content");
    expect(await page.$eval(".cm-content", (found) => found.getAttribute("spellcheck"))).toBe("true");
    expect(await page.evaluate(() => [...document.querySelectorAll("style")].some((style) => style.nonce && style.textContent?.includes(".cm-")))).toBe(true);
    await page.click(".cm-content");
    await page.keyboard.down("Control");
    await page.keyboard.press("End");
    await page.keyboard.up("Control");
    await page.keyboard.type(`\nA misspeled sentence cites [@${ABSENT}].\n`);
    await page.click("[data-editor-save]");
    await page.waitForFunction((key) => document.querySelector('[aria-label="Findings"]')?.textContent?.includes(key), { timeout: 60_000 }, ABSENT);
    expect(await page.$$(".cm-lint-marker-error")).not.toHaveLength(0);
    expect(await page.$eval('[aria-label="Draft editor"]', (found) => found.textContent ?? "")).toContain("The gate fails");
    expect(app.problems).toEqual([]);
  });
});
