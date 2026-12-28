import type { HTTPRequest, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";
import { chooseTab, DOSSIER, edit, open, PAPERS, SURVEY } from "./notes-kit";
import { clickTool, goToStart, pressWhatShows } from "./page-checks";
import { smallTargets } from "./reads";

const HELD = "The agent is writing this draft. Take it back to edit it.";
const READ = "[data-read-side] [data-read]";
const AFTER = "Written by the agent, below the reader.";
const SIZES = [[1440, "wide"], [1024, "medium"], [390, "narrow"]] as const;
// The page asks every two seconds, and a loaded runner is slower than that.
const SOON = { timeout: 15_000 };

const views = (page: Page) =>
  page.$$eval("[data-tool][data-mode]", (found) => Object.fromEntries(found.map((each) => [(each as HTMLElement).dataset.mode, `${each.getAttribute("aria-pressed")} ${each.getAttribute("aria-disabled")}`])));

const locked = (page: Page, line: string) =>
  page.waitForFunction((said) => document.querySelector("[data-held]")?.textContent === said && document.querySelector('[data-mode=read][aria-pressed="true"]'), {}, line);

async function takeBack(page: Page): Promise<void> {
  await page.locator("[data-take-back-here]").click();
  await page.waitForFunction(() => !document.querySelector("[data-held]"));
}

async function type(page: Page, words: string): Promise<void> {
  await page.waitForSelector(".cm-content");
  await page.click(".cm-content");
  await page.keyboard.type(words);
  await page.waitForFunction(() => document.querySelector("[data-edit-side]")?.textContent?.includes("Unsaved changes"));
}

// The block at the top of Read's view and how far it is scrolled past.
const place = (page: Page) =>
  page.$eval(READ, (pane) => {
    const top = pane.getBoundingClientRect().top;
    const seen = [...pane.querySelectorAll(":scope > [data-line]")].find((block) => block.getBoundingClientRect().bottom > top)!;
    return [seen.textContent, Math.round(seen.getBoundingClientRect().top - top)] as const;
  });

describe("a draft handed to the agent, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it("goes from Side by side to Read, follows the file on disk without moving the reader, and is given back", async () => {
    await open(page, "step=content&mode=split", ".cm-content");
    await clickTool(page, "hand");
    await locked(page, HELD);
    expect(await views(page)).toEqual({ split: "false true", read: "true null", edit: "false true" });
    expect(await page.$("[data-edit-side]")).toBeNull();
    await page.waitForSelector(`${READ} [data-line]`);
    await page.$eval(READ, (pane) => (pane.scrollTop = pane.scrollHeight / 2));
    const before = await place(page);
    edit(app, SURVEY, (text) => `${text.replace("\n## 1. ", `\nA first paragraph the agent puts above.\n\n${"More of it. ".repeat(80)}\n\n## 1. `)}\n${AFTER}\n`);
    await page.waitForFunction((where, words) => document.querySelector(where)!.textContent!.includes(words), SOON, READ, AFTER);
    const now = await place(page);
    expect(now[0]).toBe(before[0]);
    expect(Math.abs(now[1] - before[1])).toBeLessThanOrEqual(2);
    for (const [width, tier] of SIZES) {
      await atWidth(page, width, tier);
      expect(await hasHorizontalScroll(page)).toBe(false);
      expect(await seriousViolations(page)).toEqual([]);
    }
    expect(await smallTargets(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
    await takeBack(page);
    expect(await views(page)).toEqual({ split: "false null", read: "true null", edit: "false null" });
    await page.locator("[data-mode=edit]").click();
    await page.waitForSelector(".cm-content");
    expect(app.problems).toEqual([]);
  });

  it("shows Read and Edit with the text, and no other tool before the steps say which there are, so a press on Hand to agent never meets another", async () => {
    const other = await page.browserContext().newPage();
    pressWhatShows(other);
    const held: HTTPRequest[] = [];
    let waits = true;
    await other.setRequestInterception(true);
    other.on("request", (request) => void (waits && request.url().includes("steps=true") ? held.push(request) : request.continue()));
    await other.setViewport({ width: 1920, height: 1080 });
    await other.goto(app.url);
    await goToStart(other, "#/drafts/dt-overview/survey?step=content");
    await other.waitForSelector(`${READ} [data-line]`);
    expect(held.length).toBeGreaterThan(0);
    const seen = (which: string) => other.$$eval(`[role="toolbar"][aria-label="Draft"] [data-tool]${which}`, (found) => found.map((each) => each.checkVisibility({ visibilityProperty: true })));
    expect(new Set(await seen(":not([data-mode])"))).toEqual(new Set([false]));
    expect(new Set(await seen("[data-mode]"))).toEqual(new Set([true]));
    const at = () => other.$eval("[data-tool][data-mode=read]", (found) => JSON.stringify(found.getBoundingClientRect()));
    const before = await at();
    waits = false;
    await Promise.all(held.map((request) => request.continue()));
    await other.waitForSelector("[data-hand]", { visible: true });
    expect(await at()).toBe(before);
    await clickTool(other, "hand");
    await locked(other, HELD);
    expect(await other.$$eval("[data-tool-id]", (found) => found.slice(0, 2).map((each) => (each as HTMLElement).dataset.toolId))).toEqual(["revise", "hand"]);
    await takeBack(other);
    await other.close();
  });

  it("keeps its toolbar in sight on each return to Content, while the text is read again", async () => {
    await open(page, "step=content", `${READ} [data-line]`);
    await page.waitForSelector("[data-hand]", { visible: true });
    await open(page, "step=scope", "[data-step=scope] [data-read] [data-line]");
    await page.evaluate(() => {
      const seen: boolean[] = ((window as unknown as { seen: boolean[] }).seen = []);
      const look = () => {
        const tools = [...document.querySelectorAll('[data-step=content] [role="toolbar"][aria-label="Draft"] [data-tool]')];
        if (tools.length) seen.push(tools.every((each) => each.checkVisibility({ visibilityProperty: true })));
        requestAnimationFrame(look);
      };
      look();
    });
    await open(page, "step=content", `[data-step=content] ${READ} [data-line]`);
    const seen = await page.evaluate(() => (window as unknown as { seen: boolean[] }).seen);
    expect(new Set(seen)).toEqual(new Set([true]));
  });

  it("opens in Read in a second tab, which gets Edit again once the first takes the draft back", async () => {
    await open(page, "step=content", "[data-read]");
    const other = await page.browserContext().newPage();
    pressWhatShows(other);
    await other.goto(app.url);
    await goToStart(other, "#/drafts/dt-overview/survey?step=content&mode=edit");
    await other.waitForSelector(".cm-content");
    await page.bringToFront();
    await clickTool(page, "hand");
    await locked(page, HELD);
    await locked(other, "The agent is writing this draft from another tab. Take it back there to edit it.");
    expect(await other.$("[data-edit-side]")).toBeNull();
    await takeBack(page);
    await other.waitForFunction(() => !document.querySelector("[data-held]"), SOON);
    await other.close();
  });

  it("stays in Read in a tab whose duplicate took its conversation over, until the duplicate takes the draft back", async () => {
    await open(page, "step=content", "[data-read]");
    await clickTool(page, "hand");
    await locked(page, HELD);
    const copied = await page.evaluate(() => Object.entries({ ...sessionStorage }));
    const other = await page.browserContext().newPage();
    pressWhatShows(other);
    await other.evaluateOnNewDocument((entries) => entries.forEach(([name, value]) => sessionStorage.setItem(name, value)), copied);
    await other.goto(page.url());
    await locked(other, HELD);
    await locked(page, "The agent is writing this draft from another tab. Take it back there to edit it.");
    expect(await page.$("[data-take-back-here]")).toBeNull();
    await takeBack(other);
    await page.waitForFunction(() => !document.querySelector("[data-held]"), SOON);
    await other.close();
    await page.reload();
    await page.waitForSelector("[data-hand]:enabled, [data-more]");
  });

  it("asks to save first, and holds the dossier's files to Read as well", async () => {
    await open(page, "step=working-notes&tab=steering&mode=edit", ".cm-content");
    await type(page, "Mine. ");
    await clickTool(page, "hand");
    await page.waitForSelector("[data-save-hand]");
    expect(await textOf(page, "[data-unsaved-file]", "steering.md")).toBe("steering.md");
    expect(await seriousViolations(page)).toEqual([]);
    await page.click("[data-save-hand]");
    await locked(page, "The agent may change steering.md while it writes this draft. Take the draft back to edit it.");
    edit(app, `${DOSSIER}/steering.md`, (text) => `${text}\n${AFTER}\n`);
    await page.waitForFunction((where, words) => document.querySelector(where)!.textContent!.includes(words), SOON, READ, AFTER);
    expect(await textOf(page, READ, "Mine.")).toContain("Mine.");
    await chooseTab(page, "Sections");
    await locked(page, "The agent may change sections.md while it writes this draft. Take the draft back to edit it.");
    expect(await seriousViolations(page)).toEqual([]);
    await takeBack(page);
  });
});
