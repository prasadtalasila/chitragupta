import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { writeAsAnaAndBen } from "./authors-kit";
import { SLOW } from "./docs-shots";
import { type App, FIREFOX, hasHorizontalScroll, launch } from "./harness";
import { clickTool } from "./page-checks";
import { byTouch, clearOf, closeBy, nodeShown, open, openedAs, PHONE, POPUP, pressButton, pressNode, sized, TABLET } from "./popup-kit";
import { box, chosen, cursorLine, EDIT_HERE, middle, openDraft, READ, rested, words } from "./read-kit";

const PAPERS = ["--paragraphs", "sample_dt_overview_2024", "sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const SURVEY = "#/drafts/dt-overview/survey";
const GROUP = "interoperability standards +3";
const TOOLBAR = '[role="toolbar"][aria-label="Draft"]';
const EDIT = `${TOOLBAR} [data-tool][data-mode="edit"]`;
const PICK = "[data-hit] [data-pick]";
const AUTHOR = "[data-tint-author]";
const PREVIEW = "[data-cite-preview]";
const MARK = `${READ} mark.agent-tint`;
const HANDLES = '[aria-label^="Resize "]';

const gone = (page: Page, selector: string) => page.waitForFunction((found) => !document.querySelector(found), {}, selector);

async function tap(page: Page, selector: string): Promise<void> {
  await page.waitForSelector(selector, { visible: true });
  await byTouch(page, middle(await box(page, selector)));
}

describe.each([PHONE, TABLET])("one tap chooses and a button acts, on a touch screen at $width px", (at) => {
  const size = { ...at, hasTouch: true };
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    writeAsAnaAndBen(app);
    await sized(page, size);
  });
  afterAll(() => app?.close());

  it.skipIf(FIREFOX)("is a touch screen to the page", async () => {
    expect(await page.evaluate(() => [navigator.maxTouchPoints > 0, matchMedia("(pointer: coarse)").matches])).toEqual([true, true]);
  });

  it("opens and closes a topic group", async () => {
    await open(page, "#/corpus/topics/graph?groups=2&grouped=1", `g:${GROUP}`);
    await pressNode(page, `g:${GROUP}`, byTouch);
    await openedAs(page, GROUP);
    await clearOf(page, `g:${GROUP}`);
    for (const [name, shown] of [["Open group", true], ["Close group", false]] as const) {
      await pressButton(page, name, byTouch);
      await nodeShown(page, "t:anomaly detection", shown);
    }
    await closeBy(page, "✕", byTouch);
    expect(await page.$(POPUP)).toBeNull();
  });

  it("dims an unavailable Pick, whose reason stands above it before and after a tap that does nothing", async () => {
    await page.evaluate((to) => (location.hash = to), `${SURVEY}?step=retrieval`);
    await page.locator("#retrieval-query").fill("digital twin");
    await tap(page, "[data-retrieval-form] button[type=submit]");
    await page.waitForSelector(PICK);
    await page.$eval(PICK, (pick) => pick.scrollIntoView({ block: "nearest" }));
    await rested(page);
    const seen = () =>
      page.$eval(PICK, (pick) => {
        const line = document.getElementById(pick.getAttribute("aria-describedby")!)!;
        const { left, top, height } = line.getBoundingClientRect();
        return {
          reason: line.innerText,
          read: document.elementFromPoint(left + 2, top + height / 2) === line && line.getBoundingClientRect().bottom <= pick.getBoundingClientRect().top,
          dimmed: Number(getComputedStyle(pick).opacity) < 1,
          picked: document.querySelector("[data-picked]") !== null,
          onTop: pick.contains(document.elementFromPoint(pick.getBoundingClientRect().left + 5, pick.getBoundingClientRect().bottom - 5)),
          address: location.hash,
        };
      });
    const before = await seen();
    expect(before).toMatchObject({ reason: "Pick is unavailable: choose a section in the outline first.", read: true, dimmed: true, picked: false, onTop: true });
    await tap(page, PICK);
    await rested(page);
    expect(await seen()).toEqual(before);
  });

  it("opens the editor from the toolbar at the section being read", async () => {
    await openDraft(page, SURVEY, size);
    const heading = await page.$$eval(`${READ} > h2`, (found) => {
      const third = found[2] as HTMLElement;
      third.parentElement!.scrollTop = third.offsetTop;
      return third.textContent!;
    });
    expect(heading).toMatch(/^3\. /);
    await tap(page, EDIT);
    expect(await cursorLine(page)).toContain(heading);
  });

  it("opens the editor at a paragraph by its Edit here", async () => {
    await openDraft(page, SURVEY, size);
    const start = await page.$$eval(`${READ} > p`, (found) => found[2]!.textContent!.slice(0, 20));
    await byTouch(page, await words(page, `${READ} > p`, 2));
    await page.waitForSelector(EDIT_HERE);
    expect(await chosen(page)).toHaveLength(1);
    await tap(page, EDIT_HERE);
    expect(await cursorLine(page)).toContain(start);
  });

  it("names who wrote a tinted word, and previews a citekey with no word of the keyboard", { timeout: SLOW }, async () => {
    await openDraft(page, SURVEY, size);
    await clickTool(page, "tint");
    await page.waitForSelector(MARK, { visible: true });
    await rested(page);
    const at = await words(page, MARK);
    await rested(page);
    await byTouch(page, at);
    await page.waitForSelector(AUTHOR);
    expect(await page.$eval(AUTHOR, (found) => found.textContent!.trim())).toBe(await page.$eval(MARK, (mark) => (mark as HTMLElement).title));
    const key = await words(page, `${READ} .draft-cite-key`);
    await gone(page, AUTHOR);
    await rested(page);
    await byTouch(page, key);
    await page.waitForSelector(PREVIEW);
    expect(await page.$eval(PREVIEW, (found) => [found.textContent!.includes("Open paper"), /shift|click|enter/i.test(found.textContent!)])).toEqual([true, false]);
    expect(await hasHorizontalScroll(page)).toBe(false);
  });

  it("offers a pane's width and its hiding from its handle, where a pane has one", async () => {
    await openDraft(page, SURVEY, size);
    const handles = await page.$$eval(HANDLES, (found) => found.filter((each) => each.checkVisibility()).map((each) => each.getAttribute("aria-label")));
    expect(handles.includes("Resize Agent pane")).toBe(at.tier !== "narrow");
    for (const name of handles) {
      await tap(page, `[aria-label="${name}"]`);
      await page.waitForSelector('[data-handle-menu][data-state="open"]');
      expect(await page.$$eval("[data-handle-menu] button", (found) => found.map((each) => each.textContent!.trim()))).toEqual(["Reset width", "Hide pane"]);
      await page.keyboard.press("Escape");
      await gone(page, "[data-handle-menu]");
      await rested(page);
    }
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems.filter((problem) => !problem.includes("Unable to preventDefault inside passive event listener"))).toEqual([]);
  });
});
