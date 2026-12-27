import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, FIREFOX, hasHorizontalScroll, launch, seriousViolations, widthOf } from "./harness";
import { byMouse, byTouch, focusIsOn, sized } from "./popup-kit";
import { type Box, box, middle, openDraft, rested } from "./read-kit";

const MENU = '[data-handle-menu][data-state="open"]';
const AGENT = '[aria-label="Resize Agent pane"]';
const RAIL = '[aria-label="Resize draft steps"]';
const CARDS = "[data-edit-side] [data-cards-handle]";
const WIDE = { width: 1440, height: 900, tier: "wide" };
// Reka's own touch listener on <body>, which each touch of a handle sets off.
const REKA = "Unable to preventDefault inside passive event listener";
const HANDS = [["mouse", byMouse], ["touch", byTouch]] as const;

const labels = (page: Page) => page.$$eval(`${MENU} button`, (found) => found.map((each) => each.textContent!.trim()));
const shut = (page: Page) => page.waitForFunction(() => !document.querySelector("[data-handle-menu]"));
const grip = async (page: Page, handle: string) => middle(await box(page, handle));

async function offers(page: Page, expected: string[]): Promise<void> {
  await page.waitForSelector(MENU);
  await rested(page, 300);
  expect(await labels(page)).toEqual(expected);
}

async function choose(page: Page, label: string, press: (typeof HANDS)[number][1]): Promise<void> {
  const at = await page.$eval(`${MENU} ::-p-xpath(.//button[normalize-space(.)='${label}'])`, (found) => found.getBoundingClientRect().toJSON() as Box);
  await press(page, middle(at));
  await shut(page);
}

async function insideTheScreen(page: Page, { width, height }: { width: number; height: number }): Promise<void> {
  const menu = await box(page, MENU);
  expect([menu.left >= 0, menu.top >= 0, menu.right <= width, menu.bottom <= height], JSON.stringify(menu)).toEqual([true, true, true, true]);
  expect(await page.$$eval(`${MENU} button`, (found) => found.map((each) => each.getBoundingClientRect()).every((each) => each.width >= 44 && each.height >= 44))).toBe(true);
  expect(await hasHorizontalScroll(page)).toBe(false);
}

describe("the menu a click on a pane's handle opens", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["sample_dt_overview_2024"], start: "" });
    page = app.page;
    await openDraft(page, "#/drafts/dt-overview/survey?step=content", WIDE);
  });
  afterAll(() => app?.close());

  it.each(HANDS)("resets a pane's width, hides it and shows it again, by %s", async (_, press) => {
    for (const [handle, pane, side, px] of [[AGENT, "#agent", "ArrowLeft", 380], [RAIL, "#rail", "ArrowRight", 280]] as const) {
      await page.focus(handle);
      await page.keyboard.press(side);
      const wider = await widthOf(page, pane);
      expect(wider).toBeGreaterThan(px + 10);
      await rested(page);
      await press(page, await grip(page, handle));
      await offers(page, ["Reset width", "Hide pane"]);
      expect(await widthOf(page, pane)).toBe(wider);
      await focusIsOn(page, `${MENU} button`);
      await choose(page, "Reset width", press);
      await page.waitForFunction((found, wanted) => Math.abs(document.querySelector(found)!.getBoundingClientRect().width - wanted) < 2, {}, pane, px);
      await focusIsOn(page, handle);
      await press(page, await grip(page, handle));
      await offers(page, ["Reset width", "Hide pane"]);
      await choose(page, "Hide pane", press);
      await page.waitForFunction((found) => document.querySelector(found)!.getBoundingClientRect().width < 60, {}, pane);
      await focusIsOn(page, handle);
      await rested(page);
      await press(page, await grip(page, handle));
      await offers(page, ["Reset width", "Show pane"]);
      await choose(page, "Show pane", press);
      await page.waitForFunction((found, wanted) => Math.abs(document.querySelector(found)!.getBoundingClientRect().width - wanted) < 2, {}, pane, px);
      await rested(page);
    }
  });

  it("stays open through a double-click, which presses nothing and changes no width", async () => {
    const before = await widthOf(page, "#agent");
    const [x, y] = await grip(page, AGENT);
    await page.mouse.click(x, y, { count: 2, delay: 20 });
    await offers(page, ["Reset width", "Hide pane"]);
    expect(await widthOf(page, "#agent")).toBe(before);
    await page.keyboard.press("Escape");
    await shut(page);
    await focusIsOn(page, AGENT);
    const { bottom } = await box(page, AGENT);
    await rested(page);
    await page.mouse.click(x, bottom - 30, { count: 2, delay: 20 });
    await offers(page, ["Reset width", "Hide pane"]);
    expect(await widthOf(page, "#agent")).toBe(before);
    await rested(page);
    await page.mouse.click(x, bottom - 30);
    await shut(page);
    await focusIsOn(page, AGENT);
  });

  it("a drag right after a click moves the pane and closes the menu", async () => {
    const before = await widthOf(page, "#agent");
    const [x, y] = await grip(page, AGENT);
    await rested(page);
    await page.mouse.click(x, y);
    await page.mouse.down();
    for (const by of [-10, -30]) await page.mouse.move(x + by, y);
    await page.mouse.up();
    await shut(page);
    expect(await widthOf(page, "#agent")).toBeCloseTo(before + 30, 0);
    await page.mouse.move(x - 30, y);
    await rested(page);
    await page.mouse.down();
    await page.mouse.move(x, y, { steps: 3 });
    await page.mouse.up();
    expect(await widthOf(page, "#agent")).toBeCloseTo(before, 0);
    await rested(page);
  });

  it.each(["mouse", "touch"])("opens nothing after a drag by %s, not even one back to where it began", async (hand) => {
    const drag = async (path: number[]) => {
      const [x, y] = await grip(page, AGENT);
      if (hand === "mouse") {
        await page.mouse.move(x, y);
        await page.mouse.down();
        for (const by of path) await page.mouse.move(x + by, y);
        await page.mouse.up();
      } else {
        await page.touchscreen.touchStart(x, y);
        for (const by of path) await page.touchscreen.touchMove(x + by, y);
        await page.touchscreen.touchEnd();
      }
      await rested(page);
      expect(await page.$("[data-handle-menu]")).toBeNull();
    };
    const before = await widthOf(page, "#agent");
    await drag([-20, -40]);
    expect(await widthOf(page, "#agent")).toBeCloseTo(before + 40, 0);
    await drag([-20, 40]);
    expect(await widthOf(page, "#agent")).toBeCloseTo(before, 0);
    await drag([-30, -10, 1]);
    expect(Math.abs((await widthOf(page, "#agent")) - before)).toBeLessThan(3);
  });

  it.each([[900, "medium"], [1024, "medium"], [1440, "wide"]] as const)("fits inside the screen at %ipx, at the top, the middle and the foot of the handle", async (width, tier) => {
    const size = { width, height: 700, tier };
    await sized(page, size);
    await rested(page);
    const { left, top, bottom } = await box(page, AGENT);
    for (const y of [top + 3, (top + bottom) / 2, bottom - 3]) {
      await byTouch(page, [left, y]);
      await offers(page, ["Reset width", "Hide pane"]);
      await insideTheScreen(page, size);
      await page.keyboard.press("Escape");
      await shut(page);
      await rested(page);
    }
    await sized(page, WIDE);
  });

  it("closes when the window narrows, with the focus on the handle, or on the heading where that has gone", async () => {
    await rested(page);
    await byMouse(page, await grip(page, RAIL));
    await offers(page, ["Reset width", "Hide pane"]);
    await sized(page, { width: 1300, height: 900, tier: "wide" });
    await shut(page);
    await focusIsOn(page, RAIL);
    await rested(page);
    await byMouse(page, await grip(page, RAIL));
    await offers(page, ["Reset width", "Hide pane"]);
    await sized(page, { width: 1000, height: 900, tier: "medium" });
    await shut(page);
    await focusIsOn(page, "[data-screen-heading]");
    await sized(page, WIDE);
  });

  it.each(HANDS)("makes the cards narrow and hides them, by %s", async (_, press) => {
    await openDraft(page, "#/drafts/dt-overview/survey?step=content", WIDE);
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/survey?step=content&mode=edit"));
    await page.waitForFunction((handle) => document.querySelector(handle)?.checkVisibility(), {}, CARDS);
    await rested(page);
    await page.focus(CARDS);
    await page.keyboard.press("ArrowLeft");
    const wider = await widthOf(page, "[data-edit-side] [data-cards]");
    expect(wider).toBeGreaterThan(325);
    await press(page, await grip(page, CARDS));
    await offers(page, ["Make narrow", "Hide cards"]);
    await insideTheScreen(page, WIDE);
    expect(await widthOf(page, "[data-edit-side] [data-cards]")).toBe(wider);
    await choose(page, "Make narrow", press);
    await page.waitForFunction(() => document.querySelector("[data-edit-side] [data-cards]")!.getBoundingClientRect().width === 320);
    await focusIsOn(page, "[data-cards-handle]");
    await rested(page);
    await press(page, await grip(page, CARDS));
    await offers(page, ["Make narrow", "Hide cards"]);
    await choose(page, "Hide cards", press);
    await rested(page, 100);
    await focusIsOn(page, "[data-cards-strip]");
  });

  it.each(["light", "dark"])("has no serious accessibility violation while open, in %s", async (theme) => {
    await page.evaluate((name) => (document.documentElement.dataset.theme = name), theme);
    await byMouse(page, await grip(page, AGENT));
    await offers(page, ["Reset width", "Hide pane"]);
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await shut(page);
    await rested(page);
  });

  it.skipIf(FIREFOX)("takes a finger within 12px of the line", async () => {
    const client = await page.createCDPSession();
    await client.send("Emulation.setTouchEmulationEnabled", { enabled: true });
    const { left, top } = await box(page, AGENT);
    const reach = await page.evaluate((handle, x, y) => [-10, 10].map((by) => document.querySelector(handle)!.contains(document.elementFromPoint(x + by, y))), AGENT, left, top + 200);
    await byTouch(page, [left - 10, top + 200]);
    await offers(page, ["Reset width", "Hide pane"]);
    await page.keyboard.press("Escape");
    await client.send("Emulation.setTouchEmulationEnabled", { enabled: false });
    await client.detach();
    expect(reach).toEqual([true, true]);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems.filter((problem) => !problem.includes(REKA))).toEqual([]);
  });
});
