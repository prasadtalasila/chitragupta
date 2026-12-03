import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, OUTLINE, widthOf } from "./harness";

const OVERVIEW = "sample_dt_overview_2024";
const SCREENS = ["#/", "#/corpus", `#/paper/${OVERVIEW}`, OUTLINE];
const NAMES: Readonly<Record<string, string>> = { "#/": "landing", "#/corpus": "explorer", [`#/paper/${OVERVIEW}`]: "reader", [OUTLINE]: "draft" };
const HANDLES: Readonly<Record<string, readonly string[]>> = {
  "#/": ["Resize Agent pane"],
  "#/corpus": ["Resize details", "Resize Agent pane"],
  [`#/paper/${OVERVIEW}`]: ["Resize results list", "Resize Agent pane"],
  [OUTLINE]: ["Resize draft steps", "Resize Corpus pane", "Resize Agent pane"],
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
    for (const hash of SCREENS) {
      await visit(page, hash);
      const named = await page.$$eval('[role="separator"]', (found) => found.map((handle) => handle.getAttribute("aria-label")));
      expect(named).toEqual(HANDLES[hash]);
      for (const name of named) {
        const handle = `[aria-label="${name}"]`;
        const before = await page.$eval(handle, (found) => found.getAttribute("aria-valuenow"));
        await page.focus(handle);
        await page.keyboard.press("ArrowRight");
        await page.waitForFunction((where, was) => document.querySelector(where)?.getAttribute("aria-valuenow") !== was, {}, handle, before);
        await page.keyboard.press("ArrowLeft");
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
    await page.click('[aria-label="Resize Agent pane"]', { count: 2 });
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

  it("takes a drag past a neighbour's minimum from that neighbour alone, never the pane beyond it (X1)", async () => {
    await visit(page, "#/corpus");
    const before = await widths(page);
    await page.focus('[aria-label="Resize Agent pane"]');
    for (let press = 0; press < 30; press += 1) await page.keyboard.press("ArrowLeft");
    const after = await widths(page);
    expect(Math.abs(after.table! - before.table!)).toBeLessThan(3);
    expect(after.agent).toBeGreaterThan(before.agent! + 200);
    await page.click('[aria-label="Resize Agent pane"]', { count: 2 });
  });

  it("keeps the neighbours rule with four panels and three handles on the Outline step (Y2)", async () => {
    await atWidth(page, 1440, "wide");
    await visit(page, OUTLINE);
    const before = await widths(page);
    expect(Object.keys(before)).toEqual(["rail", "corpus", "step", "agent"]);
    await page.focus('[aria-label="Resize Corpus pane"]');
    for (let press = 0; press < 4; press += 1) await page.keyboard.press("ArrowRight");
    const after = await widths(page);
    expect(Math.abs(after.rail! - before.rail!)).toBeLessThan(3);
    expect(Math.abs(after.agent! - before.agent!)).toBeLessThan(3);
    expect(after.corpus).toBeGreaterThan(before.corpus! + 50);
    expect(before.step! - after.step!).toBeCloseTo(after.corpus! - before.corpus!, -1);
    await page.click('[aria-label="Resize Corpus pane"]', { count: 2 });
  });
});
