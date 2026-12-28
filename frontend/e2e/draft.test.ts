import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch, sendSteps as send, seriousViolations, textOf } from "./harness";
import { clickTool, draftTools, saying } from "./page-checks";

const PANE = '[data-pane="agent"]';
const CARD = '[role="alertdialog"]';
const DIALOG = '[role="dialog"]';
const BOX = "#agent-prompt";
const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const PASSING = "content/drafts/dt-overview/staleness-tutorial.md";
const FAILING = "content/drafts/dt-overview/survey.md";
const UNLISTED = "content/drafts/twin-basics/ch-staleness.md";
const PASSING_TITLE = "Detect a Stale Digital Twin in Twenty Minutes";
const FAILING_TITLE = "Digital Twins in Operation: a Short Survey of the Sample Corpus";
const GRANT = "[data-agent-grant]";
const OLD_TEXT = "# Synchronisation and Staleness";
const NEW_TEXT = "# Synchronisation, and Staleness";

async function open(page: Page, path: string): Promise<void> {
  await page.evaluate((hash) => (location.hash = hash), `#/drafts/${path.replace(/^content\/drafts\//, "").replace(/\.\w+$/, "")}`);
  await page.waitForSelector('[role="toolbar"][aria-label="Draft"] :is([data-hand], [data-agent-menu], [data-more])');
}

async function gateMark(page: Page, mark: string): Promise<void> {
  await page.waitForFunction((want) => document.querySelector(`[data-agent-grant] [data-gate="${want}"]`), {}, mark);
}

async function agentMenu(page: Page, item: string): Promise<void> {
  const press = async () => {
    await page.locator("[data-agent-menu]").click();
    await page.locator(item).click();
  };
  await saying(page, press(), draftTools);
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
    await page.setViewport({ width: 1920, height: 1080 });
  });

  afterAll(() => app?.close());

  it("names no draft in the Agent pane's header, and hands one to the agent from its toolbar, which gates it with one quiet line", async () => {
    expect(await textOf(page, GRANT, "Reads only")).toContain("Reads only");
    await open(page, PASSING);
    await clickTool(page, "hand");
    await textOf(page, PANE, `You let the agent write ${PASSING_TITLE}`);
    expect(await textOf(page, `${PANE} [data-item="gate"]`, "passed")).toContain(PASSING_TITLE);
    expect(await page.$(`${PANE} [data-item="gate"] [title="${PASSING}"]`)).not.toBeNull();
    await gateMark(page, "pass");
    expect(await textOf(page, GRANT, "Writes:")).toContain(`Writes: ${PASSING_TITLE}`);
    expect(await page.$eval(`${GRANT} a`, (link) => link.getAttribute("href"))).toBe("#/drafts/dt-overview/staleness-tutorial");
    await page.waitForSelector("[data-agent-menu]");
  });

  it("moves the grant from another draft only after a confirmation naming both, with no serious axe-core violation while it is open", async () => {
    await open(page, FAILING);
    expect(await textOf(page, "[data-agent-note]", PASSING_TITLE)).toBe(`The agent writes ${PASSING_TITLE}`);
    await clickTool(page, "hand");
    await page.waitForSelector(DIALOG);
    expect(await page.$eval(DIALOG, (found) => found.textContent ?? "")).toContain(`It will write ${FAILING_TITLE} instead`);
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator("[data-move-grant]").click();
    await page.waitForFunction((dialog) => !document.querySelector(dialog), {}, DIALOG);
    const failed = `${PANE} [data-item="gate"] details[open]`;
    expect(await textOf(page, failed, "sample_ml_anomaly_2023")).toContain(`The citation check failed on ${FAILING_TITLE}`);
    expect(await page.$(`${failed} summary [title="${FAILING}"]`)).not.toBeNull();
    await gateMark(page, "fail");
    await page.locator(`${failed} button::-p-text(Send to the agent)`).click();
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLTextAreaElement).value.includes("The citation gate failed"), {}, BOX);
    expect(await page.$eval(BOX, (area) => (area as HTMLTextAreaElement).value)).toContain(`- ${FAILING}, line 52: sample_ml_anomaly_2023`);
    expect(await count(page, `${PANE} [data-item="prompt"]`)).toBe(0);
    await emptyBox(page);
  });

  it("takes the draft back from the toolbar's menu, then binds an unlisted draft from a card's For this draft, which names its path, and runs the edit", async () => {
    await agentMenu(page, "[data-take-back]");
    await textOf(page, PANE, "No draft: the agent reads only.");
    await textOf(page, GRANT, "Reads only");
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
    expect(await textOf(page, GRANT, "Writes:")).toContain("ch-staleness.md");
    expect(draft(UNLISTED)).toContain(NEW_TEXT);
  });

  it("keeps text the agent streams after an edit in one block, with the edit's gate line after it", async () => {
    const sentence = "One sentence made precise, streamed while the citation gate checks the edit.";
    const input = { file_path: UNLISTED, old_string: NEW_TEXT, new_string: OLD_TEXT };
    const gates = await count(page, `${PANE} [data-item="gate"]`);
    await send(page, [{ tool: "Edit", input, apply: true }, { text: sentence, chunks: 20, delay: 0.1 }]);
    await idle(page);
    await page.waitForFunction((pane, before) => document.querySelectorAll(`${pane} [data-item="gate"]`).length > before, {}, PANE, gates);
    const order = await page.$$eval(`${PANE} [data-item]`, (found) => found.map((item) => ({ kind: item.getAttribute("data-item"), text: (item.textContent ?? "").trim() })));
    const at = order.findIndex(({ text }) => text.includes(sentence));
    expect(at).toBeGreaterThan(-1);
    expect(order.slice(at + 1).map(({ kind }) => kind)).toContain("gate");
    expect(order.filter(({ kind, text }) => kind === "text" && sentence.includes(text) && text !== sentence)).toEqual([]);
  });

  it("rolls the draft back from its toolbar's menu once a dossier lists it, with no serious axe-core violation while the dialog is open", async () => {
    const dossier = join(app.project, "content", "dossiers", "twin-basics", "ch-staleness");
    mkdirSync(dossier, { recursive: true });
    writeFileSync(join(dossier, "scope.md"), "# Scope\n");
    await open(page, UNLISTED);
    await agentMenu(page, "[data-roll-back]");
    await page.waitForSelector(DIALOG);
    await page.waitForFunction((dialog) => document.querySelector(dialog)?.contains(document.activeElement), {}, DIALOG);
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator(`${DIALOG} button::-p-text(Roll back)`).click();
    await page.waitForFunction((dialog) => !document.querySelector(dialog), {}, DIALOG);
    const rolled = await textOf(page, `${PANE} [data-item="rollback"]`, "has not been told");
    expect(rolled).toMatch(/You rolled ch-staleness\.md back to \d+-webapp-bind-[\d-]+[0-9a-f]{4}\./);
    expect(await page.$(`${PANE} [data-item="rollback"] [title="${UNLISTED}"]`)).not.toBeNull();
    expect(rolled).toContain("-before-rollback-");
    expect(draft(UNLISTED)).toContain(OLD_TEXT);
    expect(draft(UNLISTED)).not.toContain(NEW_TEXT);
  });

  it("fills the prompt box on Tell the agent, and sends nothing", async () => {
    const prompts = await count(page, `${PANE} [data-item="prompt"]`);
    await page.locator(`${PANE} [data-item="rollback"] button::-p-text(Tell the agent)`).click();
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLTextAreaElement).value.startsWith(`I rolled`), {}, BOX);
    expect(await count(page, `${PANE} [data-item="prompt"]`)).toBe(prompts);
  });

  it("draws the toolbar on the Draft tab below 900px, on 44px targets", async () => {
    await atWidth(page, 375, "narrow");
    await page.locator('[role="tab"]::-p-text(Draft)').click();
    await page.waitForFunction(() => document.querySelector("[data-more]")?.checkVisibility());
    expect(await page.$eval("[data-more]", (found) => Math.round(found.getBoundingClientRect().height))).toBeGreaterThanOrEqual(44);
    expect(await seriousViolations(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
