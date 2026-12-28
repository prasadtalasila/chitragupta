import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, violationsUnderThePointer } from "./harness";
import { saying, tooltip } from "./page-checks";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const OVERVIEW = "sample_dt_overview_2024";
const SURVEY = "content/drafts/dt-overview/survey.md";
const LONG = "A digital twin is more than a simulation";
const DIALOG = "[data-confirm-write]";
const ABSENT = "sample_absent_2020";

interface Outline {
  sections: { heading: string; queries: string[]; picks: { citekey: string; page: number | null; span: string }[] }[];
}

const LOG = '[role="log"]';
const SECOND = "2. Keeping the twin true";

async function go(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready);
}

async function logged(page: Page, said: string): Promise<void> {
  await page.waitForFunction((where, words) => document.querySelector(where)?.textContent?.includes(words), { timeout: 60_000 }, LOG, said);
}

async function selectLong(page: Page): Promise<void> {
  await page.waitForFunction((long) => [...document.querySelectorAll("article[data-passage]")].some((article) => article.textContent?.includes(long)), {}, LONG);
  await page.evaluate((long) => [...document.querySelectorAll<HTMLElement>("article[data-passage]")].find((article) => article.textContent?.includes(long))!.click(), LONG);
  await page.waitForSelector("article[data-passage][aria-current] [data-pick]");
}

async function chooseOverview(page: Page): Promise<void> {
  if (!(await page.$("[data-retrieval-toggle][aria-pressed=true]"))) await page.click("[data-retrieval-toggle]");
  await page.locator('[data-retrieval-tab="paper"]').click();
  await page.type('[aria-label="Find a paper"]', OVERVIEW);
  await page.waitForSelector(`[data-choose-paper][data-citekey="${OVERVIEW}"]`);
  expect(await violationsUnderThePointer(page, `[data-choose-paper][data-citekey="${OVERVIEW}"]`)).toEqual([]);
  await page.click(`[data-choose-paper][data-citekey="${OVERVIEW}"]`);
  await selectLong(page);
}

async function editOutline(page: Page, typed: string): Promise<void> {
  await page.click('[data-outline-view="edit"]');
  await page.locator("[data-outline] .cm-content").click();
  await page.keyboard.type(typed);
  await page.waitForFunction(() => document.querySelector("[data-outline]")?.textContent?.includes("Unsaved changes"));
}

async function askToDiscard(page: Page, answer: string): Promise<string> {
  await page.click("[data-outline-body] [data-outline-unsaved] [data-discard]");
  await page.waitForSelector(`[data-confirm-discard] ${answer}`);
  return page.$eval("[data-confirm-discard]", (found) => found.textContent ?? "");
}

async function pickSays(page: Page): Promise<{ text: string; why: string | null }> {
  return page.$eval("article[data-passage][aria-current] [data-pick]", (found) => ({ text: found.textContent?.trim() ?? "", why: found.getAttribute("aria-disabled") }));
}

async function toast(page: Page, said: string): Promise<void> {
  await saying(page, page.waitForFunction((words) => document.querySelector("[data-toast]")?.textContent?.includes(words), {}, said), () => ({
    toast: document.querySelector("[data-toast]")?.textContent,
    console: [document.querySelector("[data-console-last]")?.textContent, ...[...document.querySelectorAll("[data-console-log] [data-entry]")].slice(-3).map((entry) => entry.textContent)],
  }));
}

function headerOverlaps(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const header = document.querySelector("[data-split-first] header")!;
    const title = header.querySelector("h3")!.getBoundingClientRect();
    return [...header.querySelectorAll("button, select")]
      .filter((found) => {
        const box = found.getBoundingClientRect();
        return box.width > 0 && box.left < title.right && box.right > title.left && box.top < title.bottom && box.bottom > title.top;
      })
      .map((found) => found.textContent?.trim() ?? found.tagName);
  });
}

function encoded(section: string): string {
  return encodeURIComponent(section);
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
    app = await launch({ sample: true, papers: ["--paragraphs", OVERVIEW, ...PAPERS], start: `#/paper/${OVERVIEW}` });
    page = app.page;
  });

  afterAll(async () => {
    await app?.close();
  });

  it("starts the survey's outline from the draft's headings through its confirmation", async () => {
    await go(page, `#/drafts/dt-overview/survey?step=outline`, "[data-from-headings]:not([disabled])");
    expect(await seriousViolations(page)).toEqual([]);
    await page.click("[data-from-headings]");
    await page.waitForSelector(`${DIALOG} [data-confirm-go]:not([disabled])`);
    await page.click(`${DIALOG} [data-confirm-go]`);
    await logged(page, "chitragupta draft dossier skeleton");
    expect((await outline(page)).sections).toHaveLength(6);
    expect(app.problems).toEqual([]);
  });

  it("picks from one paper beside Prepare › Outline into the cursor section at once: the file lands, the count rises, the console says it", async () => {
    await go(page, `#/drafts/dt-overview/survey?step=outline&section=${encoded(SECOND)}`, "[data-section][aria-current]");
    await chooseOverview(page);
    expect(await pickSays(page)).toEqual({ text: `Pick → ${SECOND}`, why: null });
    await page.click("article[data-passage][aria-current] [data-pick]");
    await toast(page, `Filed under §2 ${SECOND} in outline.md`);
    await logged(page, `chitragupta draft dossier pick ${SURVEY}`);
    const kept = (await outline(page)).sections.find((section) => section.heading === SECOND)!;
    expect(kept.picks.map((pick) => pick.citekey)).toEqual([OVERVIEW]);
    expect(kept.picks[0]!.span.startsWith(LONG)).toBe(true);
    await page.waitForFunction(() => document.querySelector("[data-outline-section]:has([data-section][aria-current])")?.textContent?.includes("1 pick"));
    expect(readFileSync(join(app.project, "content", "dossiers", "dt-overview", "survey", "outline.md"), "utf8")).toContain(OVERVIEW);
    expect(app.problems).toEqual([]);
  });

  it("searches all papers beside the outline, from an old link, with no dialog, files one at once, and adds the query to the outline after asking", async () => {
    const third = (await outline(page)).sections[2]!.heading;
    const hit = `[data-hit][data-citekey="${OVERVIEW}"]`;
    await go(page, `#/drafts/dt-overview/survey?step=scope`, '[data-step="scope"]');
    await go(page, `#/drafts/dt-overview/survey?step=retrieval&section=${encoded(third)}`, "#retrieval-query");
    await page.$eval("#retrieval-query", (found) => ((found as HTMLInputElement).value = ""));
    await page.type("#retrieval-query", "digital twin simulation");
    await page.click("[data-retrieval-form] button[type=submit]");
    await logged(page, "chitragupta draft retrieve search");
    await page.waitForSelector(`${hit} [data-pick]:not([aria-disabled])`);
    expect(await page.$(`${DIALOG}, [data-confirm-query]`)).toBeNull();
    expect(await page.$eval(hit, (found) => found.textContent ?? "")).toContain(LONG);
    await page.click(`${hit} [data-pick]`);
    await toast(page, `Filed under §3 ${third}`);
    const filed = (await outline(page)).sections[2]!;
    expect(filed.picks.map((pick) => pick.citekey)).toEqual([OVERVIEW]);
    expect(filed.picks[0]!.span.startsWith(LONG)).toBe(true);
    await page.click("[data-add-query]");
    await page.waitForSelector("[data-confirm-query] [data-confirm-add]");
    expect(await page.$eval("[data-confirm-query]", (found) => found.textContent ?? "")).toContain(`Add 'digital twin simulation' to ${third}'s queries in outline.md?`);
    await page.click("[data-confirm-query] [data-confirm-add]");
    await logged(page, `webapp: add a query to ${third}`);
    await page.waitForFunction(() => !document.querySelector("[data-confirm-query]") && !document.querySelector("[data-add-query]"));
    expect((await outline(page)).sections[2]!.queries).toEqual(["digital twin simulation"]);
    expect(app.problems).toEqual([]);
  });

  it("discards outline edits kept from a step left unsaved, from the sections after asking, and Pick comes back", async () => {
    const file = join(app.project, "content", "dossiers", "dt-overview", "survey", "outline.md");
    const before = readFileSync(file, "utf8");
    await go(page, `#/drafts/dt-overview/survey?step=outline&section=${encoded(SECOND)}`, "[data-section][aria-current]");
    await editOutline(page, "Unsaved. ");
    await go(page, `#/drafts/dt-overview/survey?step=skeleton`, '[data-step-view][data-step="skeleton"]');
    await go(page, `#/drafts/dt-overview/survey?step=outline&section=${encoded(SECOND)}`, "[data-outline-body] [data-outline-unsaved]");
    await chooseOverview(page);
    expect(await pickSays(page)).toEqual({ text: `Pick → ${SECOND}`, why: "true" });
    await tooltip(page, "Save or discard the outline first");
    expect(await page.$eval("[data-outline-body] [data-outline-unsaved]", (found) => found.textContent ?? "")).toContain("Save or discard the outline first");
    expect(await askToDiscard(page, "[data-discard-cancel]")).toContain("Discard your unsaved changes to outline.md?");
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("[data-confirm-discard]"));
    expect((await pickSays(page)).why).toBe("true");
    await askToDiscard(page, "[data-discard-confirm]");
    await page.click("[data-confirm-discard] [data-discard-confirm]");
    await page.waitForFunction(() => !document.querySelector("[data-outline-unsaved]"));
    expect(await pickSays(page)).toEqual({ text: `Pick → ${SECOND}`, why: null });
    expect(readFileSync(file, "utf8")).toBe(before);
    expect(await page.$eval(LOG, (found) => found.textContent ?? "")).not.toContain("iscard");
    expect(app.problems).toEqual([]);
  });

  it("picks from the reader through its draft selector, disabled with why until a draft and a section are chosen", async () => {
    await page.evaluate(() => localStorage.removeItem("chitragupta.lastDraft"));
    await go(page, `#/paper/${OVERVIEW}`, "[data-draft-chooser]");
    await page.reload();
    await page.waitForSelector("[data-draft-chooser] option:nth-child(2)");
    expect(await page.$eval("[data-draft-chooser]", (found) => (found as HTMLSelectElement).value)).toBe("");
    await selectLong(page);
    await tooltip(page, "Choose a draft first");
    await page.select("[data-draft-chooser]", SURVEY);
    await page.waitForSelector("[data-section]");
    await page.focus("[data-draft-chooser]");
    await tooltip(page, "Choose a section in the outline first");
    const fourth = (await outline(page)).sections[3]!.heading;
    await page.evaluate((heading) => [...document.querySelectorAll<HTMLElement>("[data-section]")].find((found) => found.textContent?.includes(heading))!.click(), fourth);
    await page.waitForFunction(() => document.querySelector("article[data-passage][aria-current] [data-pick]")?.getAttribute("aria-disabled") === null);
    await page.click("article[data-passage][aria-current] [data-pick]");
    await toast(page, `Filed under §4 ${fourth}`);
    expect(await page.$eval("[data-toast]", (found) => found.textContent ?? "")).toContain("Open outline");
    expect(await page.evaluate(() => localStorage.getItem("chitragupta.lastDraft"))).toBe(SURVEY);
    expect(app.problems).toEqual([]);
  });

  it.each(["light", "dark"])("has no serious axe-core violation on the reader's and the Outline step's splits in the %s theme", async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await go(page, `#/paper/${OVERVIEW}?section=${encoded(SECOND)}`, "[data-split]");
    await page.reload();
    await page.waitForSelector("[data-section][aria-current]");
    for (const [width, tier] of [[1440, "wide"], [1024, "medium"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      expect(await seriousViolations(page)).toEqual([]);
    }
    await atWidth(page, 1440, "wide");
    for (const [width, tier] of [[1440, "wide"], [1024, "medium"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      for (const open of ["", "&retrieval=open"]) {
        await go(page, `#/drafts/dt-overview/survey?step=scope`, '[data-step="scope"]');
        await go(page, `#/drafts/dt-overview/survey?step=outline&section=${encoded(SECOND)}${open}`, open ? "#retrieval-query" : "[data-section][aria-current]");
        expect(await seriousViolations(page), `${width} ${open}`).toEqual([]);
      }
    }
    await atWidth(page, 1440, "wide");
  });

  it("draws the reader's split as Paper | Outline tabs at 1024 and 375px, its header clear of the title", async () => {
    await go(page, `#/paper/${OVERVIEW}`, "[data-split]");
    for (const [width, tier] of [[1024, "medium"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      await page.waitForSelector('[data-split][data-tabbed] [role="tablist"][aria-label="Paper | Outline"]');
      expect(await hasHorizontalScroll(page)).toBe(false);
      expect(await headerOverlaps(page)).toEqual([]);
    }
    await atWidth(page, 1440, "wide");
    expect(await page.$('[data-split][data-tabbed]')).toBeNull();
  });

  it("asks before a snapshot, with focus on Cancel, and takes it only on its button", async () => {
    await go(page, "#/drafts/dt-overview/survey?step=versions", "[data-versions-snapshot]");
    const versions = join(app.project, "content", "dossiers", "dt-overview", "survey", "versions");
    const before = existsSync(versions) ? readdirSync(versions).length : 0;
    await page.click("[data-versions-snapshot]");
    await page.waitForSelector(DIALOG);
    expect(await page.evaluate(() => document.activeElement?.hasAttribute("data-confirm-cancel"))).toBe(true);
    await page.type(`${DIALOG} input[name="label"]`, "before the edit");
    await page.waitForSelector(`${DIALOG} [data-confirm-go]:not([disabled])`);
    expect(await seriousViolations(page)).toEqual([]);
    expect(await page.$eval(DIALOG, (found) => found.textContent ?? "")).toContain("labelled `before the edit`");
    await page.click(`${DIALOG} [data-confirm-go]`);
    await page.waitForFunction(() => document.querySelector('[role="log"]')?.textContent?.includes("chitragupta draft dossier snapshot"));
    expect(readdirSync(versions).length).toBe(before + 1);
    expect(app.problems).toEqual([]);
  });

  it("edits the draft in CodeMirror with no CSP refusal (E1), spell checking on (E4), and shows a failing gate's citekey at its line", async () => {
    await page.evaluate((draft) => (location.hash = `#/drafts/${draft}?step=content`), "dt-overview/survey");
    await page.waitForSelector('[role="toolbar"] [data-mode="edit"]');
    await page.click('[role="toolbar"] [data-mode="edit"]');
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
    expect(await page.$eval('[data-result-line][data-state="failed"]', (found) => found.textContent ?? "")).toContain("in your corpus");
    expect(app.problems).toEqual([]);
  });
});
