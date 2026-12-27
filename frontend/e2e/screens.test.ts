import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, OUTLINE, seriousViolations, textOf, widthOf } from "./harness";

const OVERVIEW = "sample_dt_overview_2024";
const CORPUS = "#/corpus/search";
const SCREENS = ["#/", CORPUS, `#/paper/${OVERVIEW}`, OUTLINE];
const NAMES: Readonly<Record<string, string>> = { "#/": "landing", [CORPUS]: "corpus", [`#/paper/${OVERVIEW}`]: "reader", [OUTLINE]: "draft" };
const HANDLES: Readonly<Record<string, readonly string[]>> = {
  "#/": ["Resize the console", "Resize Agent pane"],
  [CORPUS]: ["Resize the corpus menu", "Resize the console", "Resize Agent pane"],
  [`#/paper/${OVERVIEW}`]: ["Resize results list", "Resize the console", "Resize Agent pane"],
  [OUTLINE]: ["Resize draft steps", "Resize the console", "Resize Agent pane"],
};

async function visit(page: Page, hash: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(`[data-screen="${NAMES[hash]}"] [data-screen-heading]`);
  await page.waitForFunction(() => document.querySelector('#agent [data-pane="agent"]')?.checkVisibility());
}

async function agentWidths(page: Page): Promise<number[]> {
  const widths: number[] = [];
  for (const hash of SCREENS) {
    await visit(page, hash);
    widths.push(Math.round(await widthOf(page, '[data-pane="agent"]')));
  }
  return widths;
}

function widths(page: Page): Promise<Record<string, number>> {
  return page.$$eval("[data-panel]", (panels) => Object.fromEntries(panels.map((panel) => [panel.id, Math.round(panel.getBoundingClientRect().width)])));
}

function settled(page: Page): Promise<void> {
  return page.evaluate(async () => {
    const read = () => [...document.querySelectorAll("[data-panel]")].map((panel) => Math.round(panel.getBoundingClientRect().width)).join();
    const frame = () => new Promise((done) => requestAnimationFrame(done));
    let last = read();
    let steady = 0;
    while (steady < 2) {
      await frame();
      const now = read();
      steady = now === last ? steady + 1 : 0;
      last = now;
    }
  });
}

const SEEDED: Readonly<Record<string, string>> = {
  "chitragupta.layout.agent": "380",
  "chitragupta.layout.console.open": "true",
  "chitragupta.layout.draft.rail": "280",
  "chitragupta.layout.reader.list": "260",
  "chitragupta.layout.corpus.menu": "240",
  ...Object.fromEntries(
    ["draft.rail", "reader.list", "corpus.menu", "draft.agent", "reader.agent", "corpus.agent"].map((pane) => [
      `chitragupta.layout.${pane}.collapsed`,
      "false",
    ]),
  ),
};

function layoutKeys(page: Page, panes: readonly string[]): Promise<Record<string, string>> {
  const keys = Object.keys(SEEDED).filter((key) => panes.some((pane) => key.includes(`.${pane}`)));
  return page.evaluate((wanted) => Object.fromEntries(wanted.map((key) => [key, localStorage.getItem(key) ?? ""])), keys);
}

async function mouseDrag(page: Page, name: string, toX: number): Promise<void> {
  const box = await page.$eval(`[aria-label="${name}"]`, (handle) => {
    const rect = handle.getBoundingClientRect();
    return { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2 };
  });
  await page.mouse.move(box.x, box.y);
  await page.mouse.down();
  await page.mouse.move(toX, box.y, { steps: 12 });
  await page.mouse.up();
  await page.mouse.move(toX, box.y + 300);
}

describe("the screens and their pane widths", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ start: "" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it("names each screen's handles and moves each by keyboard", async () => {
    await atWidth(page, 1440, "wide");
    await page.click('[data-console-toggle][aria-expanded="false"]');
    for (const hash of SCREENS) {
      await visit(page, hash);
      const named = await page.$$eval('[role="separator"]', (found) => found.map((handle) => handle.getAttribute("aria-label")));
      expect(named).toEqual(HANDLES[hash]);
      for (const name of named) {
        const handle = `[aria-label="${name}"]`;
        const before = await page.$eval(handle, (found) => found.getAttribute("aria-valuenow"));
        const [grow, shrink] = name === "Resize the console" ? (["ArrowUp", "ArrowDown"] as const) : (["ArrowRight", "ArrowLeft"] as const);
        await page.focus(handle);
        await page.keyboard.press(grow);
        await page.waitForFunction((where, was) => document.querySelector(where)?.getAttribute("aria-valuenow") !== was, {}, handle, before);
        await page.keyboard.press(shrink);
      }
    }
  });

  it("keeps the Agent one width on every screen after a drag and after a reload", async () => {
    await atWidth(page, 1440, "wide");
    await visit(page, "#/");
    await page.focus('[aria-label="Resize Agent pane"]');
    await page.keyboard.press("ArrowLeft");
    await page.keyboard.press("ArrowLeft");
    const dragged = await agentWidths(page);
    expect(new Set(dragged).size).toBe(1);
    expect(dragged[0]).toBeGreaterThan(400);
    await page.reload();
    await page.waitForSelector("[data-screen-heading]");
    expect(await agentWidths(page)).toEqual(dragged);
    await page.click('[aria-label="Resize Agent pane"]');
    await page.locator("[data-handle-menu] button::-p-text(Reset width)").click();
  });

  it("scrolls no screen sideways at 375px", async () => {
    await atWidth(page, 375, "narrow");
    for (const hash of SCREENS) {
      await page.evaluate((to) => (location.hash = to), hash);
      await page.waitForSelector(`[data-screen="${NAMES[hash]}"] [data-screen-heading]`);
      expect(await hasHorizontalScroll(page)).toBe(false);
    }
    await atWidth(page, 1440, "wide");
  });

  it.each([
    [1440, "wide"],
    [1024, "medium"],
    [375, "narrow"],
  ] as const)("sets each screen's own heading larger than the other panes' at %ipx", async (width, tier) => {
    await atWidth(page, width, tier);
    for (const hash of SCREENS) {
      await page.evaluate((to) => (location.hash = to), hash);
      await page.waitForSelector(`[data-screen="${NAMES[hash]}"] h1[data-screen-heading]`, { visible: true });
      const sizes = await page.$$eval('[id$="-pane-title"]', (all) =>
        all.filter((found) => found.checkVisibility()).map((found) => [found.matches("[data-screen-heading]"), getComputedStyle(found).fontSize] as const),
      );
      expect(sizes.filter(([lead]) => lead)).toEqual([[true, "18px"]]);
      expect(sizes.filter(([lead, size]) => !lead && size !== "14px")).toEqual([]);
      expect(await seriousViolations(page)).toEqual([]);
    }
    await atWidth(page, 1440, "wide");
  });

  it("stops the Agent's drag at the work column's minimum, keeping the side pane's saved width", async () => {
    await visit(page, `#/paper/${OVERVIEW}`);
    const before = await widths(page);
    const saved = await page.evaluate(() => localStorage.getItem("chitragupta.layout.reader.list"));
    await page.focus('[aria-label="Resize Agent pane"]');
    for (let press = 0; press < 30; press += 1) await page.keyboard.press("ArrowLeft");
    await settled(page);
    const after = await widths(page);
    expect(after.list).toBeGreaterThan(198);
    expect(after.reader).toBeGreaterThan(378);
    expect(after.agent).toBeGreaterThan(before.agent! + 200);
    expect(await page.evaluate(() => localStorage.getItem("chitragupta.layout.reader.list"))).toBe(saved);
    await page.click('[aria-label="Resize Agent pane"]');
    await page.locator("[data-handle-menu] button::-p-text(Reset width)").click();
  });

  it("puts the console under the side and flexible panes, the Agent running to the bottom", async () => {
    await atWidth(page, 1440, "wide");
    await visit(page, OUTLINE);
    expect(Object.keys(await widths(page))).toEqual(["work", "rail", "step", "agent"]);
    const boxes = await page.evaluate(() => {
      const box = (selector: string) => document.querySelector(selector)!.getBoundingClientRect().toJSON() as DOMRect;
      return { console: box("[data-console]"), step: box("#step"), rail: box("#rail"), agent: box("#agent") };
    });
    expect(boxes.console.top).toBeGreaterThanOrEqual(boxes.step.bottom - 1);
    expect(Math.abs(boxes.console.left - boxes.rail.left)).toBeLessThan(2);
    expect(boxes.console.right).toBeLessThanOrEqual(boxes.agent.left + 1);
    expect(Math.abs(boxes.agent.bottom - boxes.console.bottom)).toBeLessThan(2);
  });

  it("folds the console with Ctrl+Shift+Backquote to a bar, and keeps the fold after a reload", async () => {
    await atWidth(page, 1440, "wide");
    await visit(page, "#/");
    await page.keyboard.down("Control");
    await page.keyboard.down("Shift");
    await page.keyboard.press("Backquote");
    await page.keyboard.up("Shift");
    await page.keyboard.up("Control");
    await page.waitForSelector('[data-console-toggle][aria-expanded="false"]');
    expect(Math.round(await widthOf(page, "[data-console]"))).toBeGreaterThan(0);
    expect(await page.$eval("[data-console]", (bar) => Math.round(bar.getBoundingClientRect().height))).toBeLessThanOrEqual(29);
    await page.reload();
    await page.waitForSelector('[data-console-toggle][aria-expanded="false"]');
    await page.click("[data-console-toggle]");
    await page.waitForSelector('[data-console-toggle][aria-expanded="true"]');
  });

  it.each([
    [OUTLINE, "Resize Agent pane", "agent", 5, [], ["rail"]],
    [CORPUS, "Resize Agent pane", "agent", 5, [], ["menu"]],
    [`#/paper/${OVERVIEW}`, "Resize Agent pane", "agent", 5, [], ["list"]],
    [`#/paper/${OVERVIEW}`, "Resize results list", "list", 1435, ["agent"], ["agent"]],
  ] as const)("on %s, a mouse drag of %s past the flexible pane's minimum leaves every far pane drawn and stored as it was", async (hash, handle, own, toX, drawn, stored) => {
    await atWidth(page, 1440, "wide");
    await page.evaluate((seeded) => Object.entries(seeded).forEach(([key, value]) => localStorage.setItem(key, value)), SEEDED);
    await page.reload();
    await page.waitForSelector("[data-screen-heading]");
    await visit(page, hash);
    const before = await widths(page);
    const saved = await layoutKeys(page, stored);
    await mouseDrag(page, handle, toX);
    const after = await widths(page);
    for (const pane of drawn) expect(Math.abs(after[pane]! - before[pane]!)).toBeLessThan(2);
    expect(Math.abs(after[own]! - before[own]!)).toBeGreaterThan(100);
    expect(await layoutKeys(page, stored)).toEqual(saved);
    await page.reload();
    await page.waitForSelector("[data-screen-heading]");
    await visit(page, hash);
    const reloaded = await widths(page);
    for (const pane of drawn) expect(Math.abs(reloaded[pane]! - before[pane]!)).toBeLessThan(3);
  });

  it("still collapses a pane dragged to its outer edge by its own handle", async () => {
    await atWidth(page, 1440, "wide");
    await visit(page, `#/paper/${OVERVIEW}`);
    const before = await widths(page);
    await mouseDrag(page, "Resize results list", 5);
    await page.waitForSelector('[aria-label="Show the results list"]');
    expect(Math.abs((await widths(page)).agent! - before.agent!)).toBeLessThan(2);
    await page.click('[aria-label="Show the results list"]');
    await page.waitForFunction(() => (document.querySelector("#list")?.getBoundingClientRect().width ?? 0) > 199);
  });
  it("draws the dossier page as files, file and Agent at 1440px, a strip at 1024px and tabs at 375px", async () => {
    await atWidth(page, 1440, "wide");
    await page.evaluate(() => (location.hash = "#/drafts/notes/-/dossier"));
    await page.waitForSelector('[data-screen="dossier"] [data-dossier-file="scope.md"][aria-current]');
    await page.waitForFunction(() => document.querySelector('[data-pane="file"] [data-read-side]')?.textContent?.includes("Scope"));
    expect(Math.round(await widthOf(page, '[data-pane="files"]'))).toBeGreaterThanOrEqual(200);
    await atWidth(page, 1024, "medium");
    await page.waitForSelector('[aria-label="Show the file list"]');
    expect(await page.$('[data-pane="files"]')).toBeNull();
    await atWidth(page, 375, "narrow");
    const tabs = await page.$$eval('[aria-label="Screens"] [role="tab"]', (found) => found.map((tab) => tab.textContent?.trim()));
    expect(tabs).toEqual(["Files", "File", "Agent"]);
    expect(await hasHorizontalScroll(page)).toBe(false);
    await atWidth(page, 1440, "wide");
  });
  it("draws the review page with every kind not run for a draft never reviewed, and Reviews · Report · Agent at 375px", async () => {
    await atWidth(page, 1440, "wide");
    await page.evaluate(() => (location.hash = "#/drafts/notes/-/reviews"));
    await page.waitForSelector('[data-screen="review"] [data-review-kind="agenda"][aria-current]');
    const rows = await page.$$eval("[data-review-kind]", (found) => found.map((row) => row.textContent?.replace(/\s+/g, " ").trim()));
    expect(rows).toHaveLength(8);
    expect(rows.every((row) => row?.endsWith("not run"))).toBe(true);
    expect(await textOf(page, '[data-pane="report"] code', "chitragupta review agenda")).toBe("chitragupta review agenda content/drafts/notes.md");
    await atWidth(page, 375, "narrow");
    const tabs = await page.$$eval('[aria-label="Screens"] [role="tab"]', (found) => found.map((tab) => tab.textContent?.trim()));
    expect(tabs).toEqual(["Reviews", "Report", "Agent"]);
    expect(await hasHorizontalScroll(page)).toBe(false);
    await atWidth(page, 1440, "wide");
  });
});
