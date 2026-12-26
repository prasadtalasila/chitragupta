import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { writeAsAnaAndBen } from "./authors-kit";
import { go, PAPERS, ROOT, SLOW, SURVEY } from "./docs-shots";
import { type App, atWidth, launch, pythonPath, seriousViolations } from "./harness";

const WAIT = { timeout: 30_000 };
const TEX = "content/drafts/dt-overview/trust-chapter.tex";
const CARD = "[data-edit-side] [data-rewrite-card]";
const BAR = "[data-selection-bar]";
const EDITOR = "[data-edit-side] .cm-content";
const SENTENCE = "In short, a twin that drifts is worse than none.";
const FIRST = "A twin that drifts is worse than none.";
const SECOND = "A twin that drifts misleads its operators.";
const GROUPED = "This survey groups the sample corpus into three themes";
const LONG_REPLY = "This survey sorts the five papers of the sample corpus, each of which reports on twins in use, into the three themes that their authors return to most often";
const TEX_SENTENCE = "honesty moved; trust followed the honesty.";
const TEX_REPLY = "honesty moved, and trust followed.";

interface Row {
  author: string;
  words: number;
}

const pressOnceItIsThere = (page: Page, within: string, name: string) =>
  page.waitForFunction(
    (where, label) => {
      const found = [...(document.querySelector(where)?.querySelectorAll("button") ?? [])].find((each) => each.textContent!.trim() === label && !each.disabled);
      found?.click();
      return Boolean(found);
    },
    { ...WAIT, polling: 200 },
    within,
    name,
  );

const says = (page: Page, words: string) => page.waitForFunction((where, text) => document.querySelector(where)?.textContent?.includes(text), WAIT, CARD, words);

const scrollToAndSelect = (page: Page, words: string) =>
  page.waitForFunction(
    (editor, bar, text) => {
      const content = document.querySelector<HTMLElement>(editor)!;
      const line = [...content.querySelectorAll(".cm-line")].find((each) => each.textContent!.includes(text));
      if (!line) {
        content.parentElement!.scrollBy(0, 200);
        return false;
      }
      line.scrollIntoView({ block: "center" });
      content.focus();
      const range = document.createRange();
      const start = line.textContent!.indexOf(text);
      const walker = document.createTreeWalker(line, NodeFilter.SHOW_TEXT);
      let at = 0;
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const next = at + node.textContent!.length;
        if (at <= start && start < next) range.setStart(node, start - at);
        if (at < start + text.length && start + text.length <= next) range.setEnd(node, start + text.length - at);
        at = next;
      }
      document.getSelection()!.removeAllRanges();
      document.getSelection()!.addRange(range);
      return document.querySelector(`${bar} [data-rewrite-count]`) !== null;
    },
    { ...WAIT, polling: 300 },
    EDITOR,
    BAR,
    words,
  );

describe("rewriting selected words, with a stand-in agent", () => {
  let app: App;
  let page: Page;
  const scratch = mkdtempSync(join(tmpdir(), "rewrite-e2e-"));
  const steps = join(scratch, "steps.json");

  const answers = (text: string) => writeFileSync(steps, JSON.stringify([{ text }]));
  const onDisk = (draft: string) => readFileSync(join(app.project, draft), "utf8");
  const dossier = (name: string, file: string) => readFileSync(join(app.project, "content/dossiers/dt-overview", name, file), "utf8");

  function authors(): Record<string, number> {
    const env = { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: app.project };
    const said = spawnSync(pythonPath(), ["-m", "chitragupta.review", "authorship", SURVEY, "--json"], { cwd: app.project, env, encoding: "utf8" });
    return Object.fromEntries((JSON.parse(said.stdout).rows as Row[]).map((row) => [row.author, row.words]));
  }

  beforeAll(async () => {
    process.env.FAKE_CLAUDE_STEPS = steps;
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    delete process.env.FAKE_CLAUDE_STEPS;
    page = app.page;
    writeAsAnaAndBen(app);
    await atWidth(page, 1440, "wide");
    await go(page, "#/drafts/dt-overview/survey?mode=edit", EDITOR);
  }, SLOW);

  afterAll(async () => {
    await app?.close();
    rmSync(scratch, { recursive: true, force: true });
  });

  it("shows the reply to one click beside the sentence, and refines it", async () => {
    answers(FIRST);
    await scrollToAndSelect(page, SENTENCE);
    await pressOnceItIsThere(page, BAR, "Tighten");
    await says(page, "Suggested · 10 → 8 words");
    expect(await page.$eval(BAR, () => true).catch(() => false)).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
    answers(SECOND);
    await page.type(`${CARD} [data-refine]`, "say what it does to people");
    await page.keyboard.press("Enter");
    await says(page, SECOND);
    await says(page, `Earlier: ${FIRST}`);
    expect(await page.evaluate(() => document.activeElement?.hasAttribute("data-refine"))).toBe(true);
    expect(await seriousViolations(page)).toEqual([]);
    expect(onDisk(SURVEY)).toContain(SENTENCE);
  });

  it("saves the accepted reply, crediting its run and leaving the kept words their author", async () => {
    const before = authors();
    await pressOnceItIsThere(page, CARD, "Accept");
    await page.waitForSelector(`${CARD} [data-accepted]`, WAIT);
    expect(await seriousViolations(page, CARD)).toEqual([]);
    expect(onDisk(SURVEY)).toContain(SENTENCE);
    await page.locator("[data-editor-save]").click();
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, CARD);
    expect(onDisk(SURVEY)).toContain(SECOND);
    expect(dossier("survey", "revisions.md")).toContain('- Tighten: "In short, a twin that drifts');
    await expect.poll(() => dossier("survey", "authorship/journal/person.jsonl"), WAIT).toContain('"action": "tighten"');
    const after = authors();
    expect(after).toEqual({ ...before, agents: before.agents! + 3, ana: 2 });
  });

  it("credits the action whose reply is in the text, not one accepted and undone", async () => {
    const line = "An operator cannot tell which twin to trust.";
    answers("An operator cannot tell which twin is right.");
    await scrollToAndSelect(page, line);
    await pressOnceItIsThere(page, BAR, "Tighten");
    await says(page, "Suggested");
    const first = `${CARD}[data-rewrite-card="${await page.$eval(CARD, (found) => found.getAttribute("data-rewrite-card"))}"]`;
    const other = `${CARD}:not(${first.slice("[data-edit-side] ".length)})`;
    answers("No operator can tell which twin to trust.");
    await scrollToAndSelect(page, line);
    await pressOnceItIsThere(page, BAR, "Clarify");
    await page.waitForFunction((where) => document.querySelector(where)?.textContent?.includes("Suggested"), WAIT, other);
    await pressOnceItIsThere(page, first, "Accept");
    await page.waitForSelector(`${first} [data-accepted]`, WAIT);
    await page.focus(EDITOR);
    await page.keyboard.down("Control");
    await page.keyboard.press("z");
    await page.keyboard.up("Control");
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, `${first} [data-accepted]`);
    await pressOnceItIsThere(page, other, "Accept");
    await page.waitForSelector(`${other} [data-accepted]`, WAIT);
    await page.locator("[data-editor-save]").click();
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, CARD);
    expect(dossier("survey", "revisions.md").match(/^- (Tighten|Clarify): "An operator/gm)).toEqual(['- Clarify: "An operator']);
  });

  it("wraps an accepted reply no wider than its paragraph was", async () => {
    const paragraph = (words: string) => onDisk(SURVEY).split("\n\n").find((each) => each.replace(/\s+/g, " ").includes(words))!;
    const longest = (text: string) => Math.max(...text.split("\n").map((line) => line.length));
    const widest = longest(paragraph(GROUPED));
    answers(LONG_REPLY);
    await scrollToAndSelect(page, GROUPED);
    await pressOnceItIsThere(page, BAR, "Tighten");
    await says(page, LONG_REPLY);
    await pressOnceItIsThere(page, CARD, "Accept");
    await page.waitForSelector(`${CARD} [data-accepted]`, WAIT);
    await page.locator("[data-editor-save]").click();
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, CARD);
    const saved = paragraph(LONG_REPLY);
    expect(LONG_REPLY.length).toBeGreaterThan(widest);
    expect(longest(saved)).toBeLessThanOrEqual(widest);
  });

  it("brings no card back after a reload", async () => {
    answers(FIRST);
    await scrollToAndSelect(page, "No operator can tell which twin to trust.");
    await pressOnceItIsThere(page, BAR, "Clarify");
    await page.waitForSelector(CARD, WAIT);
    await says(page, "Suggested");
    // The page left behind asks again for the re-file its last save queued, beside the one the server still runs.
    app.expected.push("503 /api/review/uncited/refile");
    await page.reload();
    await page.waitForSelector(EDITOR, WAIT);
    await page.waitForFunction(() => document.querySelector("[data-pane='agent']")?.textContent?.includes("The rewrite is beside the text"), WAIT);
    expect(await page.$(CARD)).toBeNull();
  });

  it("rewrites part of a sentence in a LaTeX draft", async () => {
    answers(TEX_REPLY);
    await go(page, "#/drafts/dt-overview/trust-chapter?mode=edit", EDITOR);
    await scrollToAndSelect(page, TEX_SENTENCE);
    await pressOnceItIsThere(page, BAR, "Tighten");
    await says(page, `Accuracy was held constant; ${TEX_REPLY}`);
    await pressOnceItIsThere(page, CARD, "Accept");
    await page.waitForSelector(`${CARD} [data-accepted]`, WAIT);
    await page.locator("[data-editor-save]").click();
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, CARD);
    expect(onDisk(TEX).replace(/\s+/g, " ")).toContain(`Accuracy was held constant; ${TEX_REPLY}`);
    expect(dossier("trust-chapter", "revisions.md")).toContain("- Tighten: ");
    expect(app.problems).toEqual([]);
  });
});
