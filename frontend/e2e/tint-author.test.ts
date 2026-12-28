import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { writeAsAnaAndBen } from "./authors-kit";
import { spot } from "./citekey-kit";
import { SLOW } from "./docs-shots";
import { type App, FIREFOX, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { answered, saying } from "./page-checks";
import { byMouse, byTouch, longPress, sized } from "./popup-kit";
import { box, chosen, EDIT_HERE, middle, openDraft, overlap, PHONE, READ, rested } from "./read-kit";

const AUTHOR = "[data-tint-author]";
const PREVIEW = "[data-cite-preview]";
const MARK = `${READ} mark.agent-tint`;

interface Word {
  at: [number, number];
  title: string;
  line: number;
}

// The tinted word of the nth paragraph or heading nearest to a corner of it, with the block scrolled to `block`.
function wordAt(page: Page, blocks: string, index: number, corner: "left" | "right" | "second" | "last", block: ScrollLogicalPosition): Promise<Word> {
  return page.evaluate(
    (found, nth, where, to) => {
      const holder = [...document.querySelectorAll<HTMLElement>(found)].filter((each) => each.querySelector("mark.agent-tint"))[nth]!;
      holder.scrollIntoView({ block: to });
      const marks = [...holder.querySelectorAll<HTMLElement>("mark.agent-tint")].map((mark) => ({ mark, box: mark.getBoundingClientRect() }));
      const rows = [...new Set(marks.map((each) => Math.round(each.box.top)))].toSorted((a, b) => a - b);
      const row = rows[where === "last" ? rows.length - 1 : where === "second" ? Math.min(1, rows.length - 1) : 0];
      const inRow = marks.filter((each) => Math.round(each.box.top) === row).toSorted((a, b) => a.box.left - b.box.left);
      const { mark } = where === "left" ? inRow[0]! : inRow.at(-1)!;
      // A paragraph taller than the pane has a word of its own out of sight, where nobody could tap it.
      const pane = holder.parentElement!.getBoundingClientRect();
      const { top, bottom } = mark.getBoundingClientRect();
      if (top < pane.top || bottom > pane.bottom) mark.scrollIntoView({ block: "nearest" });
      const at = mark.getBoundingClientRect();
      return { at: [at.left + at.width / 2, at.top + at.height / 2] as [number, number], title: mark.title, line: Number(holder.dataset.line) };
    },
    blocks,
    index,
    corner,
    block,
  );
}

function keyInView(page: Page): Promise<[number, number]> {
  return page.$$eval(`${READ} .draft-cite-key`, (found) => {
    const shown = found.map((each) => each.getBoundingClientRect()).find((each) => document.elementFromPoint(each.left + 5, each.top + 5)?.closest(".draft-cite-key"))!;
    return [shown.left + 5, shown.top + 5] as [number, number];
  });
}

const gone = (page: Page, selector: string) => page.waitForFunction((found) => !document.querySelector(found), {}, selector);

// Named in whole inside the screen, with Edit here drawn, on top and not under it.
async function bothShown(page: Page, title: string): Promise<void> {
  await saying(page, page.waitForSelector(AUTHOR), () => ({
    chosen: document.querySelector("[data-chosen]")?.textContent?.slice(0, 60) ?? null,
    editHere: document.querySelector("[data-edit-chosen]") !== null,
    selected: document.getSelection()?.toString().slice(0, 60),
    tinted: document.querySelectorAll("mark.agent-tint").length,
    dialogs: [...document.querySelectorAll('[role="dialog"]')].map((each) => each.textContent?.slice(0, 80)),
    focus: document.activeElement?.outerHTML.slice(0, 100),
  }));
  await page.waitForSelector(EDIT_HERE);
  await rested(page, 300);
  const [author, edit] = await Promise.all([box(page, AUTHOR), box(page, EDIT_HERE)]);
  expect(await page.$eval(AUTHOR, (found) => found.textContent!.trim())).toBe(title);
  expect([author.left >= 0, author.top >= 0, author.right <= PHONE.width, author.bottom <= PHONE.height]).toEqual([true, true, true, true]);
  expect(overlap(author, edit), JSON.stringify({ author, edit })).toBe(false);
  const on = await page.evaluate((...points) => points.map(([x, y]) => document.elementFromPoint(x!, y!)?.closest("[data-tint-author], button")?.textContent?.trim()), middle(author), middle(edit));
  expect(on).toEqual([title, "Edit here"]);
  expect(await hasHorizontalScroll(page)).toBe(false);
}

describe("who wrote a tinted word, by touch at 390px", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"], start: "" });
    page = app.page;
    writeAsAnaAndBen(app);
    await openDraft(page, "#/drafts/dt-overview/survey?step=content", { width: 1920, height: 1080, tier: "wide" });
    await page.locator('[role="toolbar"][aria-label="Draft"] [data-tint]').click();
    await page.waitForSelector(MARK);
    await sized(page, PHONE);
    await page.locator('[role="tab"]::-p-text(Draft)').click();
    await page.waitForSelector(MARK, { visible: true });
    await answered(page);
  }, SLOW);
  afterAll(() => app?.close());

  it("names it clear of Edit here, wherever the word and its paragraph stand", { timeout: SLOW }, async () => {
    for (const block of ["start", "center", "end"] as const) {
      for (const [blocks, corner] of [["p", "left"], ["p", "right"], ["p", "second"], ["p", "last"], ["h2", "left"], ["h2", "right"]] as const) {
        const { at, title, line } = await wordAt(page, `${READ} > ${blocks}`, 0, corner, block);
        await rested(page);
        await byTouch(page, at);
        await bothShown(page, title);
        expect(await chosen(page)).toEqual([line]);
        await page.keyboard.press("Escape");
        await gone(page, AUTHOR);
        expect(await chosen(page)).toEqual([line]);
        await page.keyboard.press("Escape");
        await gone(page, EDIT_HERE);
      }
    }
  });

  it("names a whole block taller than the screen", async () => {
    const at = await page.$$eval(`${READ} > p`, (found) => {
      const block = found[1]! as HTMLElement;
      block.classList.add("agent-tint-block");
      block.title = "Created by survey-writer";
      block.style.minHeight = "1200px";
      block.parentElement!.scrollTop = block.offsetTop + 200;
      const { left, top } = block.parentElement!.getBoundingClientRect();
      return [left + 60, top + 300] as [number, number];
    });
    await rested(page);
    await byTouch(page, at);
    await bothShown(page, "Created by survey-writer");
    const [author, pane] = await Promise.all([box(page, AUTHOR), box(page, READ)]);
    expect(author.top - pane.bottom).toBeLessThanOrEqual(8);
    expect(author.top).toBeGreaterThan(pane.top);
    await page.$$eval(`${READ} > p`, (found) => {
      const block = found[1]! as HTMLElement;
      block.classList.remove("agent-tint-block");
      block.removeAttribute("title");
      block.style.removeProperty("min-height");
    });
  });

  it("is closed by a tap elsewhere and by a scroll, which moves no focus, and a tap on Edit here still edits", async () => {
    const tap = async () => {
      const word = await wordAt(page, `${READ} > p`, 0, "right", "center");
      await rested(page);
      await byTouch(page, word.at);
      await bothShown(page, word.title);
      return word;
    };
    await tap();
    await byTouch(page, middle(await box(page, AUTHOR)));
    await rested(page);
    expect(await page.$(AUTHOR)).not.toBeNull();
    const plain = await page.$eval(READ, (pane) => {
      const { left, right, top, bottom } = pane.getBoundingClientRect();
      const on = (x: number, y: number, what: string) => document.elementFromPoint(x, y)?.closest(what) !== null;
      const near = (x: number, y: number) => [-24, 0, 24].some((dx) => [-24, 0, 24].some((dy) => on(x + dx, y + dy, "button, a")));
      for (let y = bottom - 30; y > top + 30; y -= 6) for (let x = left + 30; x < right - 30; x += 6) if (document.elementFromPoint(x, y)?.matches("[data-read] > p") && !near(x, y)) return [x, y] as [number, number];
      throw new Error("no untinted words in view");
    });
    await byTouch(page, plain);
    await gone(page, AUTHOR);
    expect(await chosen(page)).toHaveLength(1);
    const word = await tap();
    const before = await page.$eval(READ, (pane) => pane.scrollTop);
    await page.mouse.move(...word.at);
    await page.mouse.wheel({ deltaY: 60 });
    await gone(page, AUTHOR);
    await rested(page);
    expect(await page.$eval(READ, (pane) => pane.scrollTop)).toBeGreaterThan(before);
    await tap();
    await byTouch(page, middle(await box(page, EDIT_HERE)));
    await page.waitForSelector("[data-edit-side] .cm-content", { visible: true });
    expect(await page.$(AUTHOR)).toBeNull();
    await page.locator('[role="toolbar"][aria-label="Draft"] [data-mode="read"]').click();
    await page.waitForSelector(MARK, { visible: true });
  });

  it.skipIf(FIREFOX)("opens nothing at the end of a long press", async () => {
    const { at } = await wordAt(page, `${READ} > p`, 0, "left", "center");
    await longPress(page, at);
    await rested(page);
    expect(await page.$(AUTHOR)).toBeNull();
  });

  it("opens by a mouse click too, and nothing at the end of a swipe", async () => {
    const { at } = await wordAt(page, `${READ} > p`, 0, "left", "center");
    await rested(page);
    await byMouse(page, at);
    await page.waitForSelector(AUTHOR);
    await page.keyboard.press("Escape");
    await gone(page, AUTHOR);
    await rested(page);
    const finger = await page.touchscreen.touchStart(...at);
    for (const step of [20, 40, 60]) await finger.move(at[0], at[1] - step);
    await finger.end();
    await rested(page);
    expect(await page.$(AUTHOR)).toBeNull();
  });

  it("gives way to a citekey's preview, which has no keyboard hint", async () => {
    const { at } = await wordAt(page, `${READ} > p`, 0, "left", "center");
    await rested(page);
    await byTouch(page, at);
    await page.waitForSelector(AUTHOR);
    await byTouch(page, await keyInView(page));
    await page.waitForSelector(PREVIEW);
    expect(await page.$(AUTHOR)).toBeNull();
    expect(await page.$eval(PREVIEW, (found) => [found.textContent!.includes("Open paper"), found.querySelector("[data-preview-hint]")])).toEqual([true, null]);
    await page.keyboard.press("Escape");
    await gone(page, PREVIEW);
  });

  it("closes for the preview of a citekey the mouse comes to, so one Esc closes one thing", async () => {
    const { at } = await wordAt(page, `${READ} > p`, 0, "left", "center");
    await rested(page);
    await byTouch(page, at);
    await page.waitForSelector(AUTHOR);
    await page.mouse.move(...(await keyInView(page)), { steps: 3 });
    await page.waitForSelector(PREVIEW);
    await gone(page, AUTHOR);
    await page.keyboard.press("Escape");
    await gone(page, PREVIEW);
    await page.mouse.move(2, 2);
  });

  it("a citekey tapped in Edit has its preview without the hint too", async () => {
    await page.locator('[role="toolbar"][aria-label="Draft"] [data-mode="edit"]').click();
    await page.waitForSelector("[data-edit-side] .cm-content", { visible: true });
    const parked = middle(await box(page, '[role="toolbar"][aria-label="Draft"] [data-mode="edit"]'));
    await page.mouse.move(...parked);
    const { x, y } = await spot(page, { after: "both ways [" });
    await byTouch(page, [x, y]);
    // As when the cards come in and move the page: the browser tells again of the mouse, which rests where it was.
    await page.mouse.move(...parked);
    await page.waitForSelector(PREVIEW);
    expect(await page.$eval(PREVIEW, (found) => [found.textContent!.includes("Open paper"), found.querySelector("[data-preview-hint]")])).toEqual([true, null]);
    await page.keyboard.press("Escape");
    await gone(page, PREVIEW);
    await page.locator('[role="toolbar"][aria-label="Draft"] [data-mode="read"]').click();
    await page.waitForSelector(MARK, { visible: true });
  });

  it("has no serious axe violation in either theme", async () => {
    const { at } = await wordAt(page, `${READ} > p`, 0, "left", "center");
    await rested(page);
    await byTouch(page, at);
    await page.waitForSelector(AUTHOR);
    for (const theme of ["light", "dark"]) {
      await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
      expect(await seriousViolations(page)).toEqual([]);
    }
    await page.evaluate(() => (document.documentElement.dataset.theme = "light"));
  });

  it("closes as Side by side gives way to its tabs and hides the text", async () => {
    await sized(page, { width: 1920, height: 1080, tier: "wide" });
    await page.locator('[role="toolbar"][aria-label="Draft"] [data-mode="split"]').click();
    await page.waitForSelector("[data-edit-side] .cm-content", { visible: true });
    await page.$eval(READ, (pane) => (pane.scrollTop = 0));
    const { at } = await wordAt(page, `${READ} > p`, 0, "left", "end");
    expect(await page.$eval(READ, (pane) => pane.scrollTop)).toBe(0);
    await rested(page);
    await byTouch(page, at);
    await page.waitForSelector(AUTHOR);
    await sized(page, { width: 1200, height: 1080, tier: "wide" });
    await page.waitForFunction((read) => !document.querySelector(read)!.checkVisibility(), {}, READ);
    await gone(page, AUTHOR);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
