import { rmSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import {
  CHAPTER, check, closesWithNoPreviewAfter, focusChip, focusedHere, LINE_10, LINE_14, MATCHED_PAGE, noPreviewComes, openedIn, opensAt, OVERLAY, OVERRIDES,
  plantTheCitedPassages, point, PREVIEW, previewSays, selected, selectWords, shiftClick, spot, STALENESS, SURVEY, WAIT, wheelUnderPointer,
} from "./citekey-kit";
import { PAPERS } from "./docs-shots";
import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";

const BAR = "[data-selection-bar]";
const EDITOR = "[data-edit-side] .cm-content";
const IN_LINE_10 = { line: 10, after: "both ways [" };
const IN_LINE_14 = { line: 14, after: "definition, shadows [" };
const read = ({ line }: { line: number }) => ({ line });
const edit = ({ after }: { after: string }) => ({ after });

const inBar = (page: Page) => page.evaluate((where) => document.activeElement!.closest(where) !== null, BAR);

describe("a citekey opens its paper, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    plantTheCitedPassages(app);
    check(app, SURVEY);
    check(app, CHAPTER);
    await atWidth(page, 1440, "wide");
  });

  afterAll(() => app?.close());

  it.each([
    ["Read view", SURVEY, "read", read(IN_LINE_14), LINE_14],
    ["Edit view", SURVEY, "edit", edit(IN_LINE_14), LINE_14],
    ["Read view of a LaTeX draft", CHAPTER, "read", { line: 26 }, STALENESS],
  ] as const)("by Shift+click in %s, at its own sentence's passage, and Esc gives the focus back", async (_view, draft, mode, key, passage) => {
    await openedIn(page, draft, mode);
    await page.focus(mode === "edit" ? EDITOR : '[role="toolbar"] [data-mode="read"]');
    const before = await focusedHere(page);
    await shiftClick(page, key);
    expect(await opensAt(page, passage)).toContain("matched passage");
    expect(await closesWithNoPreviewAfter(page)).toBe(true);
    expect(await focusedHere(page)).toBe(before);
    expect(await selected(page)).toBe("");
  });

  it("by Enter in Read view with the cards hidden, and no preview comes back with the focus", async () => {
    await openedIn(page, SURVEY, "read");
    expect(await page.$("[data-read-side] [data-cards-strip]")).not.toBeNull();
    await page.mouse.move(2, 2);
    await focusChip(page, IN_LINE_10.line, LINE_10);
    const before = await focusedHere(page);
    await page.keyboard.press("Enter");
    await opensAt(page, LINE_10);
    expect(await page.$(PREVIEW)).toBeNull();
    expect(await closesWithNoPreviewAfter(page)).toBe(true);
    expect(await focusedHere(page)).toBe(before);
  });

  it("previews the evidence of each sentence of a paragraph at its own citekey, and is accessible while open", async () => {
    await openedIn(page, SURVEY, "read");
    await point(page, read(IN_LINE_10));
    await previewSays(page, LINE_10);
    await page.keyboard.press("Escape");
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, PREVIEW);
    await point(page, read(IN_LINE_14));
    await previewSays(page, LINE_14);
    expect(await page.$eval(`${PREVIEW} [data-preview-facts]`, (found) => found.textContent)).toContain("p. 1 · wording:");
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, PREVIEW);
  });

  it.each([
    ["Read", "read", read(IN_LINE_14)],
    ["Edit", "edit", edit(IN_LINE_14)],
  ] as const)("previews nothing the wheel brings under a still pointer in %s view, until the pointer moves", async (_view, mode, key) => {
    await openedIn(page, SURVEY, mode);
    const { x, y } = await wheelUnderPointer(page, mode, key);
    expect(await noPreviewComes(page)).toBe(true);
    await page.mouse.move(x + 2, y);
    await previewSays(page, LINE_14);
    await page.keyboard.press("Escape");
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, PREVIEW);
  });

  it("at the page, in view, when only a whole page matched", async () => {
    await openedIn(page, SURVEY, "read");
    await point(page, { line: 39 });
    await previewSays(page, "a whole page, not a passage");
    await shiftClick(page, { line: 39 });
    expect(await opensAt(page, OVERRIDES)).toContain(`p. ${MATCHED_PAGE} · matched page`);
    await page.waitForFunction((where) => {
      const block = document.querySelector(`${where} [data-matched]`)!.closest("article")!;
      const feed = block.closest('[role="feed"]')!.parentElement!.getBoundingClientRect();
      const { top } = block.getBoundingClientRect();
      return top >= feed.top - 2 && top < feed.bottom - 40;
    }, WAIT, OVERLAY);
    expect(await seriousViolations(page)).toEqual([]);
    expect(await closesWithNoPreviewAfter(page)).toBe(true);
  });

  it("at the same passage after an unsaved line is typed above it in Edit view", async () => {
    await openedIn(page, SURVEY, "edit");
    await page.$eval("[data-edit-side] .cm-scroller", (found) => (found.scrollTop = 0));
    await page.locator("[data-edit-side] .cm-line").click();
    await page.keyboard.press("Home");
    await page.keyboard.type("A line above.\n");
    await page.waitForFunction((where) => document.querySelector(where)!.textContent!.includes("A line above."), WAIT, EDITOR);
    await shiftClick(page, edit(IN_LINE_14));
    await opensAt(page, LINE_14);
    expect(await closesWithNoPreviewAfter(page)).toBe(true);
    expect(await focusedHere(page)).toBe("editor");
    await page.keyboard.down("Control");
    for (let undone = 0; undone < 5; undone++) await page.keyboard.press("z");
    await page.keyboard.up("Control");
    expect(await page.$eval(EDITOR, (found) => found.textContent)).not.toContain("A line above.");
  });

  it("fills in an open preview when the first check ends, the pointer still", async () => {
    await openedIn(page, SURVEY, "read");
    for (const kind of ["json", "md"]) rmSync(join(app.project, `content/review/dt-overview/survey.provenance.${kind}`));
    await page.reload();
    await openedIn(page, SURVEY, "read");
    await page.evaluate((where) => {
      const seen: string[] = [];
      Object.assign(window, { previewsSeen: seen });
      new MutationObserver(() => {
        const says = document.querySelector(`${where} [data-preview-says]`)?.textContent;
        if (says && says !== seen.at(-1)) seen.push(says);
      }).observe(document.body, { childList: true, subtree: true, characterData: true });
    }, PREVIEW);
    await point(page, read(IN_LINE_14));
    await previewSays(page, LINE_14);
    expect(await page.evaluate(() => (window as unknown as { previewsSeen: string[] }).previewsSeen)).toEqual(["Not checked yet.", LINE_14]);
  });

  it.each([
    ["Read", "read", read(IN_LINE_14)],
    ["Edit", "edit", edit(IN_LINE_14)],
  ] as const)("with words selected in %s view, whose bar and the preview leave each other alone", async (_view, mode, key) => {
    await openedIn(page, SURVEY, mode);
    await selectWords(page, mode);
    await page.waitForSelector(BAR, WAIT);
    const words = await selected(page);
    expect(words).not.toBe("");
    await point(page, key);
    await previewSays(page, LINE_14);
    expect(await page.$(BAR)).not.toBeNull();
    await page.keyboard.press("Escape");
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, PREVIEW);
    expect(await selected(page)).toBe(words);
    expect(await page.$(BAR)).not.toBeNull();
    await shiftClick(page, key);
    await opensAt(page, LINE_14);
    expect(await closesWithNoPreviewAfter(page)).toBe(true);
    expect(await selected(page)).toBe(words);
    await page.waitForSelector(`${BAR} button:not([disabled])`, WAIT);
    await page.focus(`${BAR} button:not([disabled])`);
    expect(await inBar(page)).toBe(true);
    await point(page, key);
    await previewSays(page, LINE_14);
    expect(await inBar(page)).toBe(true);
  });

  it("shows the preview whole inside a 390 px window on a tap, and its button opens the paper", async () => {
    await openedIn(page, SURVEY, "read");
    await atWidth(page, 390, "narrow");
    await page.locator('[role="tab"]::-p-text(Draft)').click();
    await page.waitForSelector("[data-read-side] .draft-cite[data-at]", { ...WAIT, visible: true });
    const { x, y } = await spot(page, read(IN_LINE_14));
    await page.touchscreen.tap(x, y);
    await previewSays(page, LINE_14);
    await page.waitForFunction((where) => {
      const { left, right, top, bottom } = document.querySelector(where)!.getBoundingClientRect();
      return left >= 0 && right <= innerWidth && top >= 0 && bottom <= innerHeight;
    }, WAIT, PREVIEW);
    expect(await hasHorizontalScroll(page)).toBe(false);
    const button = await page.$eval(`${PREVIEW} button`, (found) => found.getBoundingClientRect().toJSON() as DOMRect);
    await page.touchscreen.tap(button.x + button.width / 2, button.y + button.height / 2);
    await opensAt(page, LINE_14);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
