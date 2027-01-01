import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { HTTPRequest, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { waitUntilEveryCardIsThere } from "./cards-level";
import { go, PAPERS, SLOW, SURVEY } from "./docs-shots";
import { type App, atWidth, FIREFOX, launch, seriousViolations, violationsUnderThePointer } from "./harness";
import { BAR, EDITOR, scrollToAndSelect, WAIT } from "./rewrite-kit";

const FLAWED = "The staleness mark is obviously late.";
const CARD = "[data-edit-side] [data-style-card]";
const HEADER = "[data-edit-side] [data-cards-head]";
const ORDER = ["Tighten", "Clarify", "Add citation", "Ask for…", "My actions", "Copy to…", "Move to…", "Edit actions"];

describe("the selection bar's one row, and cards that close", () => {
  let app: App;
  let page: Page;

  const rules = () => page.$$eval(CARD, (found) => found.map((each) => each.textContent));
  const settled = () => page.$$eval(`${CARD} [data-settled]`, (found) => found.map((each) => each.textContent));
  const undo = async () => {
    await page.focus(EDITOR);
    await page.keyboard.down("Control");
    await page.keyboard.press("z");
    await page.keyboard.up("Control");
  };

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    const draft = join(app.project, SURVEY);
    writeFileSync(draft, readFileSync(draft, "utf8").replace("## References", `${FLAWED}\n\n## References`));
    mkdirSync(join(app.project, "content/style"), { recursive: true });
    writeFileSync(join(app.project, "content/style/actions.json"), JSON.stringify({ v: 1, actions: [{ name: "Numbers first", instruction: "Lead with the numbers." }] }));
    await atWidth(page, 1440, "wide");
    await go(page, "#/drafts/dt-overview/survey?mode=edit", EDITOR);
    await page.waitForSelector(CARD, WAIT);
  }, SLOW);

  afterAll(async () => {
    await app?.close();
  });

  async function reachable(): Promise<string[]> {
    const shown = await page.$$eval(`${BAR} [data-bar-row] button`, (all) => all.map((found) => (found.getAttribute("aria-label") ?? found.textContent!).trim()));
    if (!shown.includes("More actions")) return shown;
    await page.focus(`${BAR} [data-more]`);
    await page.keyboard.press("Enter");
    await page.waitForSelector("[data-more-item]", WAIT);
    const under = await page.$$eval("[data-more-item]", (all) => all.map((found) => found.textContent!.trim()));
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("[data-more-item]"), WAIT);
    return [...shown.filter((one) => one !== "More actions"), ...under];
  }

  it.each([
    [1440, "wide"],
    [1024, "medium"],
    [375, "narrow"],
  ])("holds every action in one row and ⋯ at %i px", async (width, tier) => {
    await atWidth(page, width, tier);
    await go(page, "#/drafts/dt-overview/survey?mode=edit", EDITOR);
    await scrollToAndSelect(page, "mark is obviously late");
    await page.waitForSelector(`${BAR} [data-bar-row] button`, WAIT);
    const tops = await page.$$eval(`${BAR} [data-bar-row] button`, (all) => all.map((found) => Math.round(found.getBoundingClientRect().top)));
    expect(new Set(tops).size).toBe(1);
    const [inside, all] = [await page.$eval(BAR, (found) => found.scrollWidth <= found.clientWidth), await reachable()];
    expect(inside).toBe(true);
    const plain = (words: string) => words.replace(/[ ▾…]+$/, "");
    expect(all.map(plain).sort()).toEqual(ORDER.map(plain).sort());
    expect(all.slice(0, 3)).toEqual(ORDER.slice(0, 3));
  });

  it("keeps an own action's instruction readable under the pointer", async () => {
    await atWidth(page, 1440, "wide");
    await go(page, "#/drafts/dt-overview/survey?mode=edit", EDITOR);
    await scrollToAndSelect(page, "mark is obviously late");
    await page.locator(`${BAR} [data-bar-row] button::-p-text(My actions)`).click();
    await page.waitForSelector("[data-rewrite-form] button::-p-text(Numbers first)", WAIT);
    expect(await violationsUnderThePointer(page, "[data-rewrite-form] button::-p-text(Numbers first)")).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("[data-rewrite-form]"), WAIT);
  });

  it("keeps the selected words marked in forced colours while a form has the focus", async () => {
    await atWidth(page, 1440, "wide");
    await go(page, "#/drafts/dt-overview/survey?mode=edit", EDITOR);
    if (FIREFOX) return;
    const session = await page.createCDPSession();
    await session.send("Emulation.setEmulatedMedia", { features: [{ name: "forced-colors", value: "active" }] });
    try {
      await scrollToAndSelect(page, "mark is obviously late");
      await page.focus(`${BAR} [data-bar-row] button`);
      const style = await page.waitForFunction(() => {
        const held = document.querySelector(".cm-held");
        return held && getComputedStyle(held).outlineStyle;
      }, WAIT);
      expect(await style.jsonValue()).toBe("solid");
    } finally {
      await session.send("Emulation.setEmulatedMedia", { features: [] });
      await page.focus(EDITOR);
    }
  });

  it("folds a card once its sentence is edited, unfolds it by Undo, and brings it back after a save that leaves the flaw", async () => {
    await scrollToAndSelect(page, "obviously late");
    await page.keyboard.type("obviously slow");
    await page.waitForSelector(`${CARD} [data-settled]`, WAIT);
    expect(new Set(await settled())).toEqual(new Set(["edited · checked when you save"]));
    for (const theme of ["light", "dark"]) {
      await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
      expect(await seriousViolations(page)).toEqual([]);
    }
    await undo();
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, `${CARD} [data-settled]`);
    await page.keyboard.type("obviously slow");
    await page.waitForSelector(`${CARD} [data-settled]`, WAIT);
    await page.locator("[data-editor-save]").click();
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, `${CARD} [data-settled]`);
    expect(readFileSync(join(app.project, SURVEY), "utf8")).toContain("obviously slow.");
    expect((await rules()).some((text) => text!.includes("DefectMarkers"))).toBe(true);
  });

  it("hides a card, writing nothing, and Show brings it back", async () => {
    await scrollToAndSelect(page, "obviously slow");
    const sent: string[] = [];
    const heard = (request: HTTPRequest) => {
      const { pathname } = new URL(request.url());
      // The typing checks' POST reads only, and follows the typing of the test before.
      if (request.method() !== "GET" && pathname !== "/api/draft/style/live") sent.push(pathname);
    };
    const before = await page.$$eval(CARD, (all) => all.length);
    page.on("request", heard);
    await page.$$eval(CARD, (all) => all.find((found) => found.textContent!.includes("DefectMarkers"))!.querySelector<HTMLElement>('[aria-label="Hide for now"]')!.click());
    await page.waitForSelector(`${HEADER} [data-hidden-rows]`, WAIT);
    expect(await page.$$eval(CARD, (all) => all.length)).toBe(before - 1);
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator(`${HEADER} [data-hidden-rows] button`).click();
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, `${HEADER} [data-hidden-rows]`);
    page.off("request", heard);
    expect(await page.$$eval(CARD, (all) => all.length)).toBe(before);
    expect(sent).toEqual([]);
    expect(app.problems).toEqual([]);
  });

  it.each([
    [375, "narrow"],
    [880, "narrow"],
  ])("gives a card's close button and Show a 44px target at %i px", async (width, tier) => {
    await atWidth(page, width, tier);
    await go(page, "#/drafts/dt-overview/survey?mode=edit", EDITOR);
    const close = `${CARD} [aria-label="Hide for now"]`;
    const show = `${HEADER} [data-hidden-rows] button`;
    await waitUntilEveryCardIsThere(page);
    await page.waitForSelector(close, WAIT);
    const small = (where: string) => page.$$eval(where, (found) => found.map((each) => each.getBoundingClientRect()).filter((box) => box.width < 44 || box.height < 44).length);
    expect(await small(close)).toBe(0);
    await page.locator(close).click();
    await page.waitForSelector(show, WAIT);
    expect(await small(show)).toBe(0);
    await page.locator(show).click();
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, show);
  });
});
