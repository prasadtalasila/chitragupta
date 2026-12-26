import { spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { SURVEY } from "./docs-shots";
import { type App, atWidth, launch, pythonPath, sendSteps, seriousViolations, textOf } from "./harness";

const WAIT = { timeout: 30_000 };
const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const ROOT = join(import.meta.dirname, "..", "..");
const HANDOFF = "content/dossiers/dt-overview/survey/feedback.json";
const SECTION = "2. Keeping the twin true";
const QUOTE = "Trust is behavioural as much as technical.";
const REWRITE = "Trust is a habit as much as a measurement.";
const COMMENTS = [
  { kind: "rewrite", quote: QUOTE, text: REWRITE },
  { kind: "note", quote: "A twin is only as trustworthy as its last synchronisation.", text: "Say what it means to synchronise." },
  { kind: "note", quote: QUOTE, text: "See [@not_in_ledger_2020]." },
];
const CARD = '[role="alertdialog"]';
const CARDS = "[data-edit-side] [data-feedback-card]";

const kinds = (page: Page) => page.$$eval(CARDS, (found) => found.map((each) => each.getAttribute("data-kind")));

// On the elements and until it lands: cards still arriving move a row and can fold one the panel opened by itself.
const press = (page: Page, within: string, name: string) =>
  page.waitForFunction(
    (where, label) => {
      const card = document.querySelector(where);
      const found = [...(card?.querySelectorAll("button") ?? [])].find((each) => each.textContent!.trim() === label && !each.disabled);
      if (found) found.click();
      else card?.querySelector<HTMLElement>('[data-row-toggle][aria-expanded="false"]')?.click();
      return Boolean(found);
    },
    { ...WAIT, polling: 200 },
    within,
    name,
  );

function authorship(app: App): string {
  const env = { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: app.project };
  return spawnSync(pythonPath(), ["-m", "chitragupta.review", "authorship", SURVEY, "--json"], { cwd: app.project, env, encoding: "utf8" }).stdout;
}

describe("feedback on one section, from a stand-in agent that runs the real command", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "#/drafts/dt-overview/survey?mode=edit" });
    page = app.page;
    await atWidth(page, 1440, "wide");
    await page.waitForSelector("[data-edit-side] .cm-content", WAIT);
  });

  afterAll(() => app?.close());

  it("fills the agent's prompt from the form, and sends nothing", async () => {
    await page.locator("[data-feedback]").click();
    await page.waitForFunction(() => document.querySelectorAll("[data-feedback-section] option").length > 1, WAIT);
    expect(await seriousViolations(page)).toEqual([]);
    const value = await page.$$eval("[data-feedback-section] option", (found, title) => found.find((each) => each.textContent === title)!.value, SECTION);
    await page.select("[data-feedback-section]", value);
    await page.type("[data-feedback-words]", "Is it clear to a second-year student?");
    await page.click("[data-feedback-add]");
    const asked = await page.waitForFunction(() => (document.querySelector("#agent-prompt") as HTMLTextAreaElement).value, WAIT);
    expect(await asked.jsonValue()).toContain(`Section: ${SECTION} (line 20)\nLook for: Is it clear to a second-year student?`);
  });

  it("puts the checked comments beside the text, asking twice for a draft not handed over", async () => {
    const write = { tool: "Write", input: { file_path: join(app.project, HANDOFF), content: JSON.stringify({ section: SECTION, comments: COMMENTS }) }, apply: true };
    const command = { tool: "Bash", input: { command: `python -m chitragupta.review feedback ${SURVEY} --json`, description: "d" }, run: 1, raw: true };
    await sendSteps(page, [write, command]);
    for (const subject of [HANDOFF, "review feedback"]) {
      await textOf(page, `${CARD} #approval-subject`, subject);
      await page.locator(`${CARD} button::-p-text(Once)`).click();
    }
    await page.waitForSelector(CARDS, WAIT);
    expect((await kinds(page)).sort()).toEqual(["note", "rewrite"]);
    expect(existsSync(join(app.project, HANDOFF))).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("accepts a rewrite into the unsaved text, and the Save credits the agent's run", async () => {
    const rewrite = `${CARDS}[data-kind="rewrite"]`;
    await press(page, rewrite, "Accept");
    await page.waitForSelector(`${rewrite} [data-settled^=accepted]`, WAIT);
    expect(readFileSync(join(app.project, SURVEY), "utf8")).toContain(QUOTE);
    await page.locator("[data-editor-save]").click();
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, rewrite);
    expect(readFileSync(join(app.project, SURVEY), "utf8")).toContain(REWRITE);
    expect(await kinds(page)).toEqual(["note"]);
    await expect.poll(() => /"suggestion": "[0-9a-f]{8}"/.test(readFileSync(join(app.project, "content/dossiers/dt-overview/survey/authorship/journal/person.jsonl"), "utf8")), WAIT).toBe(true);
    expect(authorship(app)).toContain("claude-code");
  });

  it("brings no comment back after a reload", async () => {
    await page.reload();
    await page.waitForSelector("[data-edit-side] .cm-content", WAIT);
    await page.waitForFunction(() => document.querySelector("[data-pane='agent']")?.textContent?.includes("review feedback"), WAIT);
    expect(await kinds(page)).toEqual([]);
    expect(app.problems).toEqual([]);
  });
});
