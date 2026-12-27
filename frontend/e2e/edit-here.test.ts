import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";

import { type App, FIREFOX, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { byMouse, byTouch, LAPTOP, longPress, type Press, sized } from "./popup-kit";
import { type Box, box, CHOSEN, chosen, cursorLine, EDIT_HERE, middle, openDraft, overlap, PHONE, READ, rested, words } from "./read-kit";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const SURVEY = "#/drafts/dt-overview/survey";
const CHAPTER = "#/drafts/dt-overview/trust-chapter";

async function choose(page: Page, press: Press, selector: string, index = 0): Promise<number> {
  const at = await words(page, selector, index);
  // Else two choices at one place are one double-click.
  await rested(page);
  await press(page, at);
  await page.waitForSelector(EDIT_HERE);
  const [line] = await chosen(page);
  return line!;
}

// Drawn whole, on top, within its pane and level with the block it is for.
async function wellPlaced(page: Page): Promise<void> {
  await rested(page, 100);
  const [button, pane, block] = await Promise.all([box(page, EDIT_HERE), box(page, "[data-read-side] [data-read-text]"), box(page, CHOSEN)]);
  expect([button.left >= pane.left, button.right <= pane.right, button.top >= pane.top, button.bottom <= pane.bottom]).toEqual([true, true, true, true]);
  expect(Math.abs(button.top - Math.max(block.top, pane.top))).toBeLessThanOrEqual(1);
  expect(await page.evaluate((x, y) => document.elementFromPoint(x, y)?.closest("button")?.textContent, ...middle(button))).toBe("Edit here");
}

describe("Edit here, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: SURVEY });
    page = app.page;
  });
  afterAll(() => app?.close());

  describe.each([
    { hand: "mouse", press: byMouse, size: { width: LAPTOP.width, height: 900, tier: LAPTOP.tier } },
    { hand: "touch", press: byTouch, size: PHONE },
  ])("by $hand at $size.width px", ({ press, size }) => {
    beforeEach(() => openDraft(page, SURVEY, size));

    it("marks the paragraph pressed, and its button opens Edit at its line, the first time and after", async () => {
      for (const index of [1, 2]) {
        const start = await page.$$eval(`${READ} > p`, (found, nth) => found[nth]!.textContent!.slice(0, 20), index);
        await choose(page, press, `${READ} > p`, index);
        await wellPlaced(page);
        expect(await hasHorizontalScroll(page)).toBe(false);
        const { width, height } = await box(page, EDIT_HERE);
        if (size.tier === "narrow") expect([width >= 44, height >= 44]).toEqual([true, true]);
        await press(page, middle(await box(page, EDIT_HERE)));
        expect(await cursorLine(page)).toContain(start);
        await page.locator('[role="toolbar"][aria-label="Draft"] [data-mode="read"]').click();
        await page.waitForSelector(`${READ} h1`, { visible: true });
        expect(await chosen(page)).toEqual([]);
      }
    });

    it("stands beside a heading's ⋯ and covers neither", async () => {
      for (const index of [0, 2]) {
        await choose(page, press, `${READ} > h2`, index);
        await wellPlaced(page);
        const [edit, more] = await Promise.all([box(page, EDIT_HERE), box(page, "[data-heading-carry] button")]);
        expect(Math.abs(edit.top - more.top)).toBeLessThanOrEqual(1);
        expect(overlap(edit, more)).toBe(false);
        const text = await page.$eval(CHOSEN, (found) => {
          const range = document.createRange();
          range.selectNodeContents(found);
          return [...range.getClientRects()].map((each) => each.toJSON() as Box);
        });
        expect(text.some((each) => overlap(each, edit) || overlap(each, more))).toBe(false);
      }
    });

    it("never stands on a ⋯ by a paragraph under a heading", async () => {
      await press(page, await words(page, `${READ} > h2`));
      await rested(page);
      await choose(page, press, `${READ} > h2 + p`);
      await rested(page, 100);
      const more = await page.$$eval("[data-heading-carry] button", (found) => found.map((each) => each.getBoundingClientRect().toJSON() as Box));
      const edit = await box(page, EDIT_HERE);
      expect(more.some((each) => overlap(each, edit))).toBe(false);
    });

    it("has no serious axe violation in either theme", async () => {
      await choose(page, press, `${READ} > p`, 1);
      for (const theme of ["light", "dark"]) {
        await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
        expect(await seriousViolations(page, "[data-read-side]")).toEqual([]);
      }
      await page.evaluate(() => (document.documentElement.dataset.theme = "light"));
    });

    it("works in a LaTeX draft", async () => {
      await openDraft(page, CHAPTER, size);
      const start = await page.$$eval(`${READ} .cm-line`, (found) => found.findIndex((each) => /^[A-Z]/.test(each.textContent!)));
      const said = await page.$$eval(`${READ} .cm-line`, (found, nth) => found[nth]!.textContent!.slice(0, 12), start);
      await press(page, await words(page, `${READ} .cm-line`, start));
      await page.waitForSelector(EDIT_HERE);
      await wellPlaced(page);
      expect(await hasHorizontalScroll(page)).toBe(false);
      await press(page, middle(await box(page, EDIT_HERE)));
      expect(await cursorLine(page)).toContain(said);
    });
  });

  it("keeps to its paragraph as the cards come and go and the window changes", async () => {
    await openDraft(page, SURVEY, { width: 1440, height: 900, tier: "wide" });
    const line = await choose(page, byMouse, `${READ} > p`, 2);
    await wellPlaced(page);
    await page.locator("[data-read-side] [data-cards-strip]").click();
    await page.waitForSelector("[data-read-side] [data-cards]");
    await wellPlaced(page);
    await page.locator("[data-read-side] [data-cards-hide]").click();
    await page.waitForSelector("[data-read-side] [data-cards-strip]");
    await wellPlaced(page);
    await sized(page, { width: 1250, height: 900, tier: "wide" });
    await wellPlaced(page);
    expect(await chosen(page)).toEqual([line]);
  });

  it("marks nothing at the end of a drag or on a citekey, in Markdown and in LaTeX", async () => {
    for (const [hash, text] of [[SURVEY, `${READ} > p`], [CHAPTER, `${READ} .cm-line`]] as const) {
      await openDraft(page, hash, { width: 1440, height: 900, tier: "wide" });
      const index = await page.$$eval(text, (found) => found.findIndex((each, at) => at > 0 && /^[A-Z]/.test(each.textContent!)));
      const [x, y] = await words(page, text, index);
      await page.mouse.move(x, y);
      await page.mouse.down();
      await page.mouse.move(x + 90, y, { steps: 5 });
      await page.mouse.up();
      expect(await page.evaluate(() => document.getSelection()!.toString())).not.toBe("");
      await rested(page);
      expect(await chosen(page)).toEqual([]);
      await page.mouse.click(x + 40, y);
      await page.waitForSelector(EDIT_HERE);
      expect(await chosen(page)).toHaveLength(1);
      await rested(page);
      await page.click(`${READ} .draft-cite-key`);
      await page.waitForFunction((button) => !document.querySelector(button), {}, EDIT_HERE);
      expect(await chosen(page)).toEqual([]);
    }
  });

  it("does no more on a double-click than on a click, also where its button comes under the pointer", async () => {
    await openDraft(page, SURVEY, { width: 1440, height: 900, tier: "wide" });
    await sized(page, { width: 1024, height: 900, tier: "medium" });
    await choose(page, byMouse, `${READ} > p`, 1);
    const place = middle(await box(page, EDIT_HERE));
    await page.keyboard.press("Escape");
    await page.waitForFunction((button) => !document.querySelector(button), {}, EDIT_HERE);
    const under = await page.evaluate((x, y) => document.elementFromPoint(x, y)?.closest("[data-read-side] p") !== null, ...place);
    await rested(page);
    const at = under ? place : await words(page, `${READ} > p`, 1);
    await page.mouse.click(...at, { count: 2 });
    await rested(page);
    expect(await chosen(page)).toHaveLength(1);
    expect(await page.$eval("[data-document]", (found) => found.getAttribute("data-mode"))).toBe("read");
  });

  it.each([
    ["wider than its pane", PHONE],
    ["no wider than its pane", { width: 1440, height: 900, tier: "wide" }],
  ])("takes the keys after a press on a cell of a table %s", async (_, size) => {
    const row = (cell: string) => `|${` ${cell} |`.repeat(20)}`;
    writeFileSync(join(app.project, "content/drafts/dt-overview/table.md"), `# Table\n\nBefore.\n\n${[row("A"), row("---"), row("x")].join("\n")}\n\nAfter.\n`);
    mkdirSync(join(app.project, "content/dossiers/dt-overview/table"), { recursive: true });
    writeFileSync(join(app.project, "content/dossiers/dt-overview/table/scope.md"), "# Scope\n");
    const key = (name: "ArrowDown" | "ArrowUp" | "Enter") => page.keyboard.press(name);
    const at = () => page.$eval(READ, (pane) => [...pane.children].indexOf(document.activeElement!));
    await openDraft(page, "#/drafts/dt-overview/table", size);
    await page.waitForSelector(`${READ} .help-table td`);
    expect(await page.$eval(`${READ} .help-table`, (box) => [box.scrollWidth > box.clientWidth, box.getAttribute("role")])).toEqual(size === PHONE ? [true, "region"] : [false, null]);
    const table = await page.$eval(READ, (pane) => [...pane.children].findIndex((block) => block.querySelector(".help-table")));
    await page.mouse.click(...(await words(page, `${READ} .help-table td`)));
    await key("ArrowDown");
    expect(await at()).toBe(table + 1);
    await key("ArrowUp");
    expect(await at()).toBe(table);
    await page.mouse.click(...(await words(page, `${READ} .help-table td`)));
    await key("Enter");
    expect(await cursorLine(page)).toContain("|");
  });

  it("marks nothing at the end of a swipe by touch", async () => {
    await openDraft(page, SURVEY, PHONE);
    for (const [dx, dy] of [[0, -30], [30, 0]] as const) {
      const [x, y] = await words(page, `${READ} > p`, 2);
      const finger = await page.touchscreen.touchStart(x, y);
      for (const step of [1, 2, 3, 4]) await finger.move(x + dx * step, y + dy * step);
      await finger.end();
      await rested(page);
      expect(await chosen(page)).toEqual([]);
    }
    await choose(page, byTouch, `${READ} > p`, 2);
  });

  it.skipIf(FIREFOX)("marks nothing at the end of a long press by touch", async () => {
    await openDraft(page, SURVEY, PHONE);
    await longPress(page, await words(page, `${READ} > p`, 2));
    await rested(page);
    expect(await chosen(page)).toEqual([]);
  });

  it("clears on a scroll that takes the paragraph out of view", async () => {
    await openDraft(page, SURVEY, PHONE);
    await choose(page, byTouch, `${READ} > p`, 1);
    await page.$eval(READ, (pane) => (pane.scrollTop = pane.scrollHeight));
    await page.waitForFunction((button) => !document.querySelector(button), {}, EDIT_HERE);
    expect(await chosen(page)).toEqual([]);
  });

  it("opens Edit from the toolbar at the first line in view by touch, and at the editor's own place by mouse", async () => {
    await openDraft(page, SURVEY, PHONE);
    const edit = '[role="toolbar"][aria-label="Draft"] [data-tool][data-mode="edit"]';
    for (const index of [3, 1]) {
      const heading = await page.$$eval(
        `${READ} > h2`,
        (found, nth) => {
          found[nth]!.parentElement!.scrollTop = (found[nth] as HTMLElement).offsetTop;
          return found[nth]!.textContent!;
        },
        index,
      );
      await byTouch(page, middle(await box(page, edit)));
      expect(await cursorLine(page)).toContain(heading);
      await page.locator('[role="toolbar"][aria-label="Draft"] [data-mode="read"]').click();
      await page.waitForSelector(`${READ} h1`, { visible: true });
    }
    const before = await page.$$eval(`${READ} > h2`, (found) => found[1]!.textContent!);
    await page.$eval(READ, (pane) => (pane.scrollTop = pane.scrollHeight));
    await byMouse(page, middle(await box(page, edit)));
    await page.waitForSelector("[data-edit-side] .cm-content", { visible: true });
    await page.focus("[data-edit-side] .cm-content");
    expect(await cursorLine(page)).toContain(before);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
