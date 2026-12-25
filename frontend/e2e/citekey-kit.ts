import { spawnSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { expect, vi } from "vitest";

import { ROOT, SURVEY } from "./docs-shots";
import { type App, pythonPath } from "./harness";

export const CHAPTER = "content/drafts/dt-overview/trust-chapter.tex";
export const PREVIEW = "[data-cite-preview]";
export const OVERLAY = "[data-source-overlay]";
export const WAIT = { timeout: 30_000 };

// The sample papers' own sentences.
export const LINE_10 = "A digital shadow adds an automatic data flow in one direction, so the representation tracks reality without human effort. A digital twin closes the loop: data flows automatically in both directions.";
export const LINE_14 = "In our synthetic survey of forty deployments, twenty-eight systems described as twins were, by the definition above, shadows: they monitored faithfully but actuated nothing.";
export const STALENESS = "Marking staleness cut operator mistrust incidents roughly in half, because the twin stopped being confidently wrong.";
export const OVERRIDES = "The deciding argument for each extension was never model accuracy in the abstract; it was the override log, which showed supervisors agreeing with the twin's choice in over ninety-five percent of cases.";
export const MATCHED_PAGE = 20;
const PAGES = 30;

const pause = (ms: number) => new Promise((done) => setTimeout(done, ms));

const passage = (text: string, page: number) => ({ text, label: "text", page });

export function plantTheCitedPassages({ project }: App): void {
  const content = (...path: string[]) => join(project, "content", ...path);
  writeFileSync(content("docling", "sample_dt_overview_2024.passages.json"), JSON.stringify([passage("We compare terms.", 1), passage(LINE_10, 1), passage(LINE_14, 1), passage("Costs rise at each level.", 2)]));
  writeFileSync(content("parsed", "sample_dt_sync_2023.passages.json"), JSON.stringify([passage("Flows were timed.", 1), passage(STALENESS, 2)]));
  const pages = Array.from({ length: PAGES }, (_, index) => (index + 1 === MATCHED_PAGE ? OVERRIDES : `Interview notes, part ${index + 1}. ${"Nothing was decided that week. ".repeat(20)}`));
  writeFileSync(content("parsed", "sample_dt_factory_2022.txt"), pages.join("\f"));
}

export function check({ project }: App, draft: string): void {
  const env = { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: project };
  const checked = spawnSync(pythonPath(), ["-m", "chitragupta.review", "provenance", draft, "--formats", "md"], { cwd: project, env, stdio: ["ignore", "ignore", "inherit"] });
  if (checked.status !== 0) throw new Error(`the provenance check failed (${checked.status ?? checked.signal})`);
}

export async function openedIn(page: Page, draft: string, mode: "read" | "edit"): Promise<void> {
  const [, , folder, file] = draft.split("/");
  await page.evaluate((hash) => (location.hash = hash), `#/drafts/${folder}/${file!.replace(/\.\w+$/, "")}?mode=${mode}`);
  await page.waitForSelector(mode === "read" ? "[data-read-side] .draft-cite[data-at]" : "[data-edit-side] .cm-content .cm-line", { ...WAIT, visible: true });
  await page.waitForFunction((side) => document.querySelector(`${side} [data-cites], ${side} .cm-content`), WAIT, `[data-${mode}-side]`);
}

export interface Key {
  // Read view's chip, by the line of its citekey; Edit view's citekey, by the words before it.
  line?: number;
  after?: string;
}

function placed(page: Page, { line, after }: Key): Promise<{ x: number; y: number } | null> {
  return page.evaluate(async (at, words) => {
    let found: Element | Range | undefined | null = document.querySelector(`[data-read-side] .draft-cite[data-at^="${at}:"]`);
    if (words !== null) {
      const row = [...document.querySelectorAll("[data-edit-side] .cm-line")].find((each) => each.textContent!.includes(words));
      if (!row) {
        document.querySelector("[data-edit-side] .cm-scroller")!.scrollBy(0, 200);
        return null;
      }
      const start = row.textContent!.indexOf(words) + words.length;
      const walker = document.createTreeWalker(row, NodeFilter.SHOW_TEXT);
      let before = 0;
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const inside = start + 4 - before;
        if (inside >= 0 && inside < node.textContent!.length) {
          found = document.createRange();
          found.setStart(node, inside);
          found.setEnd(node, inside + 1);
          break;
        }
        before += node.textContent!.length;
      }
    }
    const drawn = found instanceof Range ? found.startContainer.parentElement! : (found as Element | null);
    if (!found || !drawn) return null;
    drawn.scrollIntoView({ block: "center" });
    const middle = () => {
      const box = found.getBoundingClientRect();
      return { x: box.x + Math.min(box.width / 2, 20), y: box.y + box.height / 2 };
    };
    const first = middle();
    await new Promise((done) => setTimeout(done, 100));
    const second = middle();
    return first.x === second.x && first.y === second.y ? second : null;
  }, line ?? null, after ?? null);
}

// The middle of a citekey once it is in view and no longer moves.
export async function spot(page: Page, key: Key): Promise<{ x: number; y: number }> {
  for (let tries = 0; tries < 60; tries++) {
    const at = await placed(page, key);
    if (at) return at;
  }
  throw new Error(`no citekey at ${JSON.stringify(key)}`);
}

export async function point(page: Page, key: Key): Promise<void> {
  await page.mouse.move(2, 2);
  const { x, y } = await spot(page, key);
  await page.mouse.move(x, y, { steps: 3 });
}

// Turns the wheel until the citekey is under a pointer that rests where it will come, and says where that is.
export async function wheelUnderPointer(page: Page, mode: "read" | "edit", key: Key): Promise<{ x: number; y: number }> {
  const at = await spot(page, key);
  const scroller = mode === "read" ? "[data-read-side] [data-read]" : "[data-edit-side] .cm-scroller";
  const top = () => page.$eval(scroller, (found) => found.scrollTop);
  const there = await top();
  await page.$eval(scroller, (found) => found.scrollBy(0, 150));
  await pause(200);
  const away = Math.round((await top()) - there); // Firefox takes whole pixels only
  if (away === 0) throw new Error("the text has no room to scroll");
  await page.mouse.move(at.x, at.y, { steps: 3 });
  await page.mouse.wheel({ deltaY: -away });
  await page.waitForFunction((where, wanted) => Math.abs(document.querySelector(where)!.scrollTop - wanted) < 2, WAIT, scroller, there);
  return at;
}

export async function shiftClick(page: Page, key: Key): Promise<void> {
  const { x, y } = await spot(page, key);
  await page.keyboard.down("Shift");
  await page.mouse.click(x, y);
  await page.keyboard.up("Shift");
}

export const previewSays = (page: Page, words: string) => page.waitForFunction((where, text) => document.querySelector(where)?.textContent?.includes(text), WAIT, PREVIEW, words);

// Until its preview says `words`: a redraw, as the ledger's titles arrive, takes the focus to the chip's block.
export const focusChip = (page: Page, line: number, words: string) =>
  page.waitForFunction(
    (where, chip, text) => {
      if (document.querySelector(where)?.textContent?.includes(text)) return true;
      const button = document.querySelector<HTMLElement>(chip);
      if (document.activeElement !== button) button?.focus();
      return false;
    },
    { ...WAIT, polling: 200 },
    PREVIEW,
    `[data-read-side] .draft-cite[data-at^="${line}:"] button`,
    words,
  );

// The marked passage, once the paper is open on it.
export async function opensAt(page: Page, words: string): Promise<string> {
  await page.waitForFunction((where, text) => document.querySelector(`${where} [data-matched]`)?.closest("article")?.textContent?.includes(text), WAIT, OVERLAY, words);
  return page.$eval(`${OVERLAY} [data-matched]`, (found) => found.textContent!);
}

export async function noPreviewComes(page: Page): Promise<boolean> {
  await pause(1000);
  return (await page.$(PREVIEW)) === null;
}

export async function closesWithNoPreviewAfter(page: Page): Promise<boolean> {
  await page.keyboard.press("Escape");
  await page.waitForFunction((where) => !document.querySelector(where), WAIT, OVERLAY);
  return noPreviewComes(page);
}

export const focusedHere = (page: Page) =>
  page.evaluate(() => {
    const at = document.activeElement!;
    return at.closest(".draft-cite")?.getAttribute("data-at") ?? at.getAttribute("data-mode") ?? (at.closest(".cm-content") ? "editor" : at.tagName);
  });

export const selected = (page: Page) => page.evaluate(() => String(document.getSelection()));

// Words by a drag, since a double click in Read view opens Edit view; dragged again until some are selected. Not the
// title's: on a hosted runner Chrome selects nothing there, whatever the draft cites.
export async function selectWords(page: Page, mode: "read" | "edit"): Promise<void> {
  const words = (await page.waitForSelector(`[data-${mode}-side] ${mode === "read" ? "[data-read] > p" : ".cm-line"}`, { visible: true }))!;
  await vi.waitFor(async () => {
    const { x, y } = await words.evaluate((found) => {
      found.scrollIntoView({ block: "center" });
      return found.getBoundingClientRect().toJSON() as DOMRect;
    });
    await page.mouse.move(x + 60, y + 12);
    await page.mouse.down();
    await page.mouse.move(x + 200, y + 12, { steps: 5 });
    await page.mouse.up();
    expect(await selected(page)).not.toBe("");
  }, { timeout: 15_000, interval: 500 });
}

export { SURVEY };
