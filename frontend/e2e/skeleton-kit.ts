import { spawnSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";

import { ROOT } from "./docs-shots";
import { pythonPath } from "./harness";

export const DRAFT = "content/drafts/staleness.md";
export const DOSSIER = "content/dossiers/staleness";
export const PAGE = "#/drafts/staleness";
export const SYNC = "sample_dt_sync_2023";
export const FACTORY = "sample_dt_factory_2022";
export const OVERVIEW = "sample_dt_overview_2024";
export const LOOP = "A digital twin closes the loop.";
export const EDITOR = "[data-edit-side] .cm-content";
export const CARD = "[data-edit-side] [data-skeleton-card]";
export const STRIP = "[data-skeleton-strip]";
export const PROMPT = "#agent-prompt";

export const REQUEST = `Expand the skeleton in ${DRAFT} to a full draft with the skeleton-expander skill.`;

// What the agent would write: the stand-in cannot, so a test puts it on disk as the skill leaves it.
export const POINTS = `# Staleness

## Before You Start

### Learning Objectives

1. Say how old a reading is.
2. Choose a freshness budget.
3. Say when a reading is useless.

## How old is a reading?

**Serves:** Objective 1

**Point:** A twin's value has an age, and the age grows between readings.
Synchronisation decides how state moves to the twin [@${SYNC}].

**Point:** A reading without a timestamp cannot be judged at all.
Two readings of 40 degrees may be one second or one hour old. (uncited)

**Point:** Dashboards should show the network's delay.
The factory showed it [@${FACTORY}].

**Not grounded:** Operators notice a stale dashboard within a minute.

**Unused pick:** \`${OVERVIEW}\`, p. 1: ${LOOP}

## Choosing a freshness budget

**Serves:** Objective 2

**Point:** The network sets the budget.
A factory case study ran as a shadow for six months [@${FACTORY}].
`;

export const OUTLINE = `# Staleness

## How old is a reading?

claim: Operators notice a stale dashboard within a minute.

picks:
- \`${OVERVIEW}\`, p. 1: ${LOOP}

## Staleness budgets

queries:
- digital twin state synchronisation

picks:
- \`${FACTORY}\`, p. 1: The shadow ran for six months.
`;

export const read = (project: string, file: string) => readFileSync(join(project, file), "utf8");
export const write = (project: string, file: string, text: string) => writeFileSync(join(project, file), text);

export function cli(project: string, ...argv: string[]): string {
  const env = { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: project };
  const done = spawnSync(pythonPath(), ["-m", "chitragupta", "draft", "dossier", ...argv], { cwd: project, env, encoding: "utf8" });
  if (done.status !== 0) throw new Error(`${argv.join(" ")} exited ${done.status}: ${done.stdout}${done.stderr}`);
  return done.stdout;
}

export function agentWritesTheSkeleton(project: string): void {
  write(project, DRAFT, POINTS);
  write(project, `${DOSSIER}/evidence.md`, [SYNC, FACTORY].map((key) => `## \`${key}\`\n\nclaim: x\n`).join("\n"));
  write(project, `${DOSSIER}/outline.md`, OUTLINE);
  cli(project, "stage", DRAFT, "skeleton");
}

// Edits the open text as typing does, through the editor's own input.
export async function typeOver(page: Page, old: string, now: string): Promise<void> {
  await page.waitForFunction(
    (editor, words) => {
      const content = document.querySelector<HTMLElement>(editor);
      if (!content) return false;
      const line = [...content.querySelectorAll(".cm-line")].find((each) => each.textContent!.includes(words));
      if (!line) {
        content.parentElement!.scrollBy(0, 200);
        return false;
      }
      line.scrollIntoView({ block: "center" });
      content.focus();
      const range = document.createRange();
      const walker = document.createTreeWalker(line, NodeFilter.SHOW_TEXT);
      const start = line.textContent!.indexOf(words);
      let at = 0;
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const next = at + node.textContent!.length;
        if (at <= start && start < next) range.setStart(node, start - at);
        if (at < start + words.length && start + words.length <= next) range.setEnd(node, start + words.length - at);
        at = next;
      }
      document.getSelection()!.removeAllRanges();
      document.getSelection()!.addRange(range);
      return document.getSelection()!.toString() === words;
    },
    { polling: 200, timeout: 30_000 },
    EDITOR,
    old,
  );
  await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => setTimeout(done, 50))));
  if (now) await page.keyboard.type(now);
  else await page.keyboard.press("Backspace");
}

// Takes out a two-line point, with the blank line after it.
export async function cutPoint(page: Page, words: string): Promise<void> {
  await typeOver(page, words, words);
  await page.evaluate(
    (editor, text) => {
      const lines = [...document.querySelectorAll(`${editor} .cm-line`)];
      const at = lines.findIndex((line) => line.textContent!.includes(text));
      const range = document.createRange();
      range.setStart(lines[at]!, 0);
      range.setEnd(lines[at + 3]!, 0);
      document.getSelection()!.removeAllRanges();
      document.getSelection()!.addRange(range);
    },
    EDITOR,
    words,
  );
  await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => setTimeout(done, 50))));
  await page.keyboard.press("Backspace");
}

export async function press(page: Page, within: string, name: string): Promise<void> {
  await page.waitForFunction(
    (where, label) => {
      const found = [...document.querySelectorAll(where)].flatMap((each) => [...each.querySelectorAll("button")]).find((each) => each.textContent!.trim() === label && !each.disabled);
      found?.click();
      return Boolean(found);
    },
    { polling: 200, timeout: 30_000 },
    within,
    name,
  );
}

// Pressed in the page: once the text on disk is read, the line with the last result comes above Save and moves it.
export async function save(page: Page): Promise<void> {
  await page.$eval("[data-editor-save]", (button) => (button as HTMLButtonElement).click());
  await page.waitForFunction(() => document.querySelector("[data-edit-side]")!.textContent!.includes("Saved on disk") && !document.querySelector<HTMLButtonElement>("[data-editor-save]")!.disabled);
}

export const card = (kind: string) => `${CARD}[data-kind="${kind}"]`;
