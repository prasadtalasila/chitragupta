import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { DatabaseSync } from "node:sqlite";

import type { Page } from "puppeteer-core";

export interface Line {
  words: string;
  left: number;
  right: number;
  middle: number;
}

// The lines of text laid over the drawn page, top to bottom, that hold `least` words or more, each as far as it is in
// view: a zoomed page is wider than its frame.
export async function linesOf(page: Page, scope: string, least = 6): Promise<Line[]> {
  const find = (where: string, count: number) =>
    [...document.querySelectorAll(`${where} [data-text-layer] span`)]
      .map((span) => ({ words: (span.textContent ?? "").trim(), box: span.getBoundingClientRect() }))
      .filter(({ words }) => words.split(/\s+/).length >= count)
      .map(({ words, box }) => ({ words, left: box.left, right: Math.min(box.right, document.querySelector(`${where} [data-text-layer]`)!.closest('[role="region"]')!.getBoundingClientRect().right - 20), middle: box.top + box.height / 2 }));
  // A zoom or a new page draws the lines again: read them once they have stood still for a moment.
  await page.waitForFunction((where) => {
    const own = window as unknown as { linesAt?: string; linesSince?: number };
    const at = JSON.stringify([...document.querySelectorAll(`${where} [data-text-layer] span`)].slice(0, 5).map((span) => [span.textContent, span.getBoundingClientRect()]));
    if (own.linesAt !== at) Object.assign(own, { linesAt: at, linesSince: performance.now() });
    return at !== "[]" && performance.now() - own.linesSince! > 300;
  }, { polling: 50 }, scope);
  return (await page.evaluate(find, scope, least)).sort((one, other) => one.middle - other.middle);
}

// A headless browser starts no selection from some points at a line's edge, in pdf.js's own viewer too: try the next.
export async function drag(page: Page, from: Line, to: Line = from): Promise<string> {
  for (const inset of [1, 3, 6, 10, 15]) {
    // A press on text already selected would drag it, not select anew.
    await page.evaluate(() => document.getSelection()!.removeAllRanges());
    await page.mouse.move(from.left + inset, from.middle);
    await page.mouse.down();
    await page.mouse.move(to.right - 1, to.middle, { steps: 8 });
    await page.mouse.up();
    const chosen = await page.evaluate(() => document.getSelection()!.toString().replace(/\s+/g, " ").trim());
    if (chosen) return chosen;
  }
  throw new Error(`no selection from "${from.words}"`);
}

const OVERVIEW = "sample_dt_overview_2024";
type Boxed = [page: number, box: [number, number, number, number], text: string];

// The paper's own paragraphs, at the places `pdftotext -bbox-layout` gives them in its committed PDF.
export const PARAGRAPHS: readonly Boxed[] = [
  [1, [134, 443, 212, 430], "Introduction"],
  [1, [133, 417, 479, 373], "A digital twin is a virtual representation of a physical system that is kept consistent with that system for the length of its operating life. The phrase is often used loosely, and much of the early literature disagrees about where a simulation ends and a twin begins. This short overview fixes the vocabulary used across our sample corpus."],
  [1, [133, 326, 479, 245], "We distinguish three levels of integration between a physical object and its virtual counterpart. A digital model exchanges data with its physical counterpart only through manual steps: an engineer updates the model when the plant changes, and nothing flows back automatically."],
  [1, [133, 236, 477, 191], "The distinction matters in practice because the engineering cost rises sharply at each level. In our synthetic survey of forty deployments, twenty-eight systems described as twins were, by the definition above, shadows: they monitored faithfully but actuated nothing."],
  [2, [133, 572, 477, 504], "Fidelity is not free, and it is not always desirable. A twin that models every bolt of a wind turbine costs more to keep synchronised than the turbine costs to run."],
];

export const pdfOf = (project: string) => join(project, "papers", "files", `${OVERVIEW}.pdf`);

export function plantThePdf(project: string): void {
  const ledger = new DatabaseSync(join(project, "content", "ledger.sqlite"));
  ledger.prepare("UPDATE items SET pdf_path = ? WHERE citekey = ?").run(`files/${OVERVIEW}.pdf`, OVERVIEW);
  ledger.close();
  const records = PARAGRAPHS.map(([page, bbox, text]) => ({ text, label: "text", page, bbox }));
  writeFileSync(join(project, "content", "docling", `${OVERVIEW}.passages.json`), JSON.stringify(records));
}

export async function openPdf(page: Page, scope: string): Promise<void> {
  await page.waitForFunction((where) => {
    const found = [...document.querySelectorAll(`${where} [data-view-switch] [role="tab"]`)].find((tab) => tab.textContent?.trim() === "PDF");
    return found && found.getAttribute("aria-disabled") === null;
  }, {}, scope);
  const tab = await page.$(`${scope} [data-view-switch] [role="tab"]:last-child`);
  await tab!.click();
  await page.waitForSelector(`${scope} [data-text-layer] span`);
}

export async function saysOfChoice(page: Page, scope: string, line: string): Promise<void> {
  await page.waitForFunction((where, words) => document.querySelector(`${where} [data-pdf-choice]`)?.textContent === words, {}, scope, line);
}
