import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch, sendSteps as send, seriousViolations, textOf } from "./harness";

const PANE = '[data-pane="agent"]';
const HEADER = "header";
const CARD = '[role="alertdialog"]';
const DIALOG = '[role="dialog"]';
const BOX = "#agent-prompt";
const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const PASSING = "content/drafts/dt-overview/staleness-tutorial.md";
const FAILING = "content/drafts/dt-overview/survey.md";
const UNLISTED = "content/drafts/twin-basics/ch-staleness.md";
const PASSING_TITLE = "Detect a Stale Digital Twin in Twenty Minutes";
const FAILING_TITLE = "Digital Twins in Operation: a Short Survey of the Sample Corpus";
const POPOVER = '[data-slot="popover-content"]';
const TRIGGER = `${HEADER} button[aria-haspopup="dialog"]`;
const OLD_TEXT = "# Synchronisation and Staleness";
const NEW_TEXT = "# Synchronisation, and Staleness";

async function openMenu(page: Page): Promise<void> {
  await page.locator(TRIGGER).click();
  await page.waitForSelector(`${POPOVER} [role="treeitem"]`);
  await page.waitForFunction((popover) => !document.querySelector(`${popover} [role="status"]`), {}, POPOVER);
}

async function choose(page: Page, name: string): Promise<void> {
  await openMenu(page);
  await page.locator(`${POPOVER} ::-p-text(${name})`).click();
  await page.waitForFunction((popover) => !document.querySelector(popover), {}, POPOVER);
}

function selectorText(page: Page): Promise<string> {
  return page.$eval(TRIGGER, (button) => button.textContent ?? "");
}

function labels(page: Page, where: string): Promise<string[]> {
  return page.$$eval(`${where} :is(button, [role="treeitem"])`, (found) =>
    found.map((item) => (item.querySelector("[data-part=label]") ?? item).textContent?.trim() ?? ""),
  );
}

async function gateMark(page: Page, mark: string): Promise<void> {
  await page.waitForFunction((want) => document.querySelector(`header [data-gate="${want}"]`), {}, mark);
}

function count(page: Page, selector: string): Promise<number> {
  return page.$$eval(selector, (found) => found.length);
}

async function idle(page: Page): Promise<void> {
  await page.waitForFunction((pane) => ![...document.querySelectorAll(`${pane} button`)].some((b) => b.textContent?.trim() === "Stop"), {}, PANE);
}

async function emptyBox(page: Page): Promise<void> {
  await page.$eval(BOX, (area) => {
    (area as HTMLTextAreaElement).value = "";
    area.dispatchEvent(new Event("input"));
  });
}

describe("the draft scope, on a copy of the sample project with a stand-in Claude Code", () => {
  let app: App;
  let page: Page;
  let draft: (path: string) => string;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS });
    page = app.page;
    draft = (path) => readFileSync(join(app.project, path), "utf8");
    await textOf(page, PANE, "asks you before");
  });

  afterAll(() => app?.close());

  it("lists reading only and the project's dossier drafts as a tree by title, with no serious axe-core violation while it is open", async () => {
    await openMenu(page);
    const listed = await labels(page, POPOVER);
    expect(listed[0]).toBe("No draft: reading only");
    expect(listed).toEqual(expect.arrayContaining(["Survey", "Tutorial", "dt-overview", PASSING_TITLE, FAILING_TITLE]));
    expect(listed.join(" ")).not.toContain("Synchronisation and Staleness");
    expect(await page.$eval(`${POPOVER} [title="${PASSING}"]`, (row) => row.getAttribute("role"))).toBe("treeitem");
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction((popover) => !document.querySelector(popover), {}, POPOVER);
  });

  it("binds a draft from the selector, says so, and gates it with one quiet line", async () => {
    await choose(page, PASSING_TITLE);
    await textOf(page, PANE, `You let the agent write ${PASSING_TITLE}`);
    expect(await textOf(page, `${PANE} [data-item="gate"]`, "passed")).toContain(PASSING_TITLE);
    expect(await page.$(`${PANE} [data-item="gate"] [title="${PASSING}"]`)).not.toBeNull();
    await gateMark(page, "pass");
    expect(await selectorText(page)).toContain(PASSING_TITLE);
  });

  it("shows a failing gate open with each key and line, marks the selector, and Send to the agent sends nothing", async () => {
    await choose(page, FAILING_TITLE);
    const failed = `${PANE} [data-item="gate"] details[open]`;
    expect(await textOf(page, failed, "sample_ml_anomaly_2023")).toContain(`The citation gate failed on ${FAILING_TITLE}`);
    expect(await page.$(`${failed} summary [title="${FAILING}"]`)).not.toBeNull();
    await gateMark(page, "fail");
    await page.locator(`${failed} button::-p-text(Send to the agent)`).click();
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLTextAreaElement).value.includes("The citation gate failed"), {}, BOX);
    expect(await page.$eval(BOX, (area) => (area as HTMLTextAreaElement).value)).toContain(`- ${FAILING}, line 52: sample_ml_anomaly_2023`);
    expect(await count(page, `${PANE} [data-item="prompt"]`)).toBe(0);
    await emptyBox(page);
  });

  it("binds an unlisted draft from a card's For this draft, which names its path, and runs the edit", async () => {
    await choose(page, "No draft: reading only");
    await textOf(page, PANE, "No draft: the agent reads only.");
    const input = { file_path: UNLISTED, old_string: OLD_TEXT, new_string: NEW_TEXT };
    await send(page, [{ tool: "Edit", input, apply: true }]);
    await page.waitForSelector(CARD);
    const named = await page.$$eval(`${CARD} button`, (found) => found.map((b) => b.getAttribute("aria-label") ?? b.textContent?.trim()));
    expect(named).toContain(`For this draft: ${UNLISTED}`);
    await page.locator(`${CARD} button::-p-text(For this draft)`).click();
    await page.waitForFunction((card) => !document.querySelector(card), {}, CARD);
    await textOf(page, PANE, "You let the agent write ch-staleness.md");
    expect(await page.$(`${PANE} [title="${UNLISTED}"]`)).not.toBeNull();
    await textOf(page, PANE, "You allowed this for the draft.");
    await idle(page);
    expect(await selectorText(page)).toContain("ch-staleness.md");
    expect(draft(UNLISTED)).toContain(NEW_TEXT);
  });

  it("rolls the draft back from the selector's dialog, with no serious axe-core violation while it is open", async () => {
    await openMenu(page);
    await page.locator(`${POPOVER} ::-p-text(Roll back…)`).click();
    await page.waitForSelector(DIALOG);
    await page.waitForFunction((dialog) => document.querySelector(dialog)?.contains(document.activeElement), {}, DIALOG);
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator(`${DIALOG} button::-p-text(Roll back)`).click();
    await page.waitForFunction((dialog) => !document.querySelector(dialog), {}, DIALOG);
    const rolled = await textOf(page, `${PANE} [data-item="rollback"]`, "has not been told");
    expect(rolled).toMatch(/You rolled ch-staleness\.md back to \d+-webapp-bind-[\d-]+[0-9a-f]{4}\./);
    expect(await page.$(`${PANE} [data-item="rollback"] [title="${UNLISTED}"]`)).not.toBeNull();
    expect(rolled).toContain("webapp-before-rollback-");
    expect(draft(UNLISTED)).toContain(OLD_TEXT);
    expect(draft(UNLISTED)).not.toContain(NEW_TEXT);
  });

  it("fills the prompt box on Tell the agent, and sends nothing", async () => {
    const prompts = await count(page, `${PANE} [data-item="prompt"]`);
    await page.locator(`${PANE} [data-item="rollback"] button::-p-text(Tell the agent)`).click();
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLTextAreaElement).value.startsWith(`I rolled`), {}, BOX);
    expect(await count(page, `${PANE} [data-item="prompt"]`)).toBe(prompts);
  });

  it("binds a draft from the tree drawn in the menu sheet below 900px, on 44px rows", async () => {
    await atWidth(page, 375, "narrow");
    await page.locator(`${HEADER} button[aria-label="Menu"]`).click();
    const row = `${DIALOG} [role="treeitem"][title="${PASSING}"]`;
    await page.waitForSelector(`${DIALOG} [role="treeitem"]`);
    if (!(await page.$(row))) {
      await page.$$eval(`${DIALOG} [role="treeitem"]`, (found) => {
        const genre = found.find((item) => item.querySelector("[data-part=label]")?.textContent?.trim() === "Tutorial") as HTMLElement;
        genre.click();
      });
    }
    await page.waitForSelector(row);
    expect(await page.$eval(row, (found) => Math.round(found.getBoundingClientRect().height))).toBeGreaterThanOrEqual(44);
    await page.locator(row).click();
    await page.waitForFunction((where) => document.querySelector(where)?.getAttribute("aria-selected") === "true", {}, row);
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
