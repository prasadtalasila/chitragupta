import { copyFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, reseed, seriousViolations } from "./harness";
import {
  clearOf, closeBy, fillsView, hashOf, LAPTOP, node, open, openedAs, PHONE, POPUP, type Press, pressButton, pressNode, READING, reads, settledPopup, sized, TABLET, topPassage,
} from "./popup-kit";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const NETWORK = resolve(fileURLToPath(new URL("../..", import.meta.url)), "tests", "fixtures", "citations", "network.gexf");
const CITATIONS = "#/corpus/citations/graph?around=sample_dt_overview_2024&fit=1";
const FACTORY = "sample_dt_factory_2022";
const OVERVIEW = "sample_dt_overview_2024";
const LINKED = `${CITATIONS}&sel=${OVERVIEW}&read=${OVERVIEW}`;

const PLACES = [
  { ...TABLET, from: "Topics", citekey: FACTORY, id: "t:digital twin", label: "digital twin", opener: FACTORY, chosen: "#/corpus/topics/graph?pin=digital+twin" },
  { ...LAPTOP, from: "Citations", citekey: OVERVIEW, id: `p:${OVERVIEW}`, label: OVERVIEW, opener: "Open paper", chosen: CITATIONS },
];

const still = (ms: number) => new Promise((done) => setTimeout(done, ms));

interface Place {
  id: string;
  opener: string;
  citekey: string;
  press: Press;
  details: string;
  pan: { x: number; y: number };
}

async function readAndBack(page: Page, way: "‹ Details" | "Esc" | "Back", { id, opener, citekey, press, details, pan }: Place): Promise<void> {
  await pressButton(page, opener, press);
  await reads(page, citekey);
  expect(await hashOf(page)).toBe(`${details}&read=${citekey}`);
  await fillsView(page);
  await still(600);
  if (way === "Esc") await page.keyboard.press("Escape");
  else if (way === "Back") await page.goBack();
  else await pressButton(page, way, press);
  await page.waitForFunction((popup) => !document.querySelector(popup), {}, READING);
  await page.waitForFunction((text) => document.activeElement?.textContent?.trim() === text, {}, opener);
  expect(await hashOf(page)).toBe(details);
  await settledPopup(page);
  expect((await node(page, id))!.pan).toEqual(pan);
}

describe("a paper read in the details popup, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    copyFileSync(NETWORK, join(app.project, "papers", "citation-network.gexf"));
  });

  afterAll(() => app?.close());

  it.each(PLACES)("reads a paper from $from at $width px by $hand in the pane's whole view, and goes back to its details each way", async (at) => {
    await sized(page, at);
    await open(page, at.chosen, at.id);
    await still(600);
    await pressNode(page, at.id, at.press);
    await openedAs(page, at.label);
    await clearOf(page, at.id);
    const details = await hashOf(page);
    const { pan } = (await node(page, at.id))!;
    for (const way of ["‹ Details", "Esc", "Back"] as const) await readAndBack(page, way, { ...at, details, pan });
    await pressButton(page, at.opener, at.press);
    await reads(page, at.citekey);
    expect(await seriousViolations(page)).toEqual([]);
    await page.reload();
    await reads(page, at.citekey);
    await fillsView(page);
    await still(600);
    await closeBy(page, "✕", at.press);
    expect(await hashOf(page)).toBe(at.chosen);
  });

  it.each(PLACES)("acts once on a double press by $hand at $width px on Open paper and on ‹ Details", async (at) => {
    const twice: Press = async (on, point) => {
      if (at.hand === "mouse") return on.mouse.click(...point, { count: 2 });
      await at.press(on, point);
      await at.press(on, point);
    };
    await sized(page, at);
    await open(page, at.chosen, at.id);
    await still(600);
    await pressNode(page, at.id, at.press);
    await openedAs(page, at.label);
    await settledPopup(page);
    const details = await hashOf(page);
    await pressButton(page, at.opener, twice);
    await reads(page, at.citekey);
    await still(700);
    expect(await hashOf(page)).toBe(`${details}&read=${at.citekey}`);
    await pressButton(page, "‹ Details", twice);
    await page.waitForFunction((popup) => !document.querySelector(popup), {}, READING);
    await still(700);
    expect(await hashOf(page)).toBe(details);
    await page.waitForFunction((text) => document.activeElement?.textContent?.trim() === text, {}, at.opener);
  });

  it.each(["closed", "changed"])("goes back to the details of the paper read after they were %s and the browser's Forward", async (how) => {
    await sized(page, LAPTOP);
    await open(page, `${CITATIONS}&sel=${OVERVIEW}`, `p:${OVERVIEW}`);
    await openedAs(page, OVERVIEW);
    await settledPopup(page);
    await pressButton(page, "Open paper", LAPTOP.press);
    await reads(page, OVERVIEW);
    await page.keyboard.press("Escape");
    await page.waitForFunction((popup) => !document.querySelector(popup), {}, READING);
    await settledPopup(page);
    await closeBy(page, "✕", LAPTOP.press);
    if (how === "changed") {
      await still(600);
      await pressNode(page, "p:W1000000001", LAPTOP.press);
      await openedAs(page, "Holm 2017");
    }
    await page.goForward();
    await reads(page, OVERVIEW);
    await page.keyboard.press("Escape");
    await page.waitForFunction((popup) => !document.querySelector(popup), {}, READING);
    await page.waitForSelector(`${POPUP}[aria-label="${OVERVIEW}"]`);
    expect(await hashOf(page)).toBe(`${CITATIONS}&sel=${OVERVIEW}`);
  });

  it("follows the pane when its handle is dragged and the window changes, and hides nothing", async () => {
    await sized(page, LAPTOP);
    await open(page, LINKED, `p:${OVERVIEW}`);
    await reads(page, OVERVIEW);
    const first = await fillsView(page);
    const handle = await page.$eval('[aria-label="Resize Agent pane"]', (found) => found.getBoundingClientRect().toJSON() as DOMRect);
    const [x, y] = [handle.left + handle.width / 2, handle.top + 200];
    await page.mouse.move(x, y);
    await page.mouse.down();
    for (const [by, least] of [[60, 30], [120, 60]] as const) {
      await page.mouse.move(x - by, y, { steps: 3 });
      await page.waitForFunction((popup, was) => document.querySelector(popup)!.getBoundingClientRect().width < was, {}, READING, first - least);
      await fillsView(page);
    }
    await page.mouse.up();
    const dragged = await fillsView(page);
    await sized(page, { ...LAPTOP, width: 1300 });
    await page.waitForFunction((popup, was) => document.querySelector(popup)!.getBoundingClientRect().width < was, {}, READING, dragged);
    await fillsView(page);
    for (const at of [TABLET, PHONE]) {
      await sized(page, at);
      await reads(page, OVERVIEW);
      await fillsView(page);
      const wide = await page.$eval(READING, (found) => found.scrollWidth - found.clientWidth);
      expect(wide).toBeLessThanOrEqual(0);
    }
  });

  it.each([TABLET, LAPTOP])("goes on at $width px on the full page where the popup stood, and comes back to it", async (at) => {
    reseed(app.project, ["--long", OVERVIEW]);
    await sized(page, at);
    await open(page, LINKED, `p:${OVERVIEW}`);
    await reads(page, OVERVIEW);
    for (let pressed = 0; pressed < 40; pressed += 1) {
      await page.keyboard.press("PageDown");
      await page.evaluate(() => new Promise((done) => requestAnimationFrame(done)));
    }
    await page.waitForFunction((popup) => document.querySelector(`${popup} [role="feed"]`)!.parentElement!.scrollTop > 0, {}, READING);
    await still(300);
    const before = Number(await topPassage(page, READING));
    expect(before).toBeGreaterThan(50);
    await page.click(`${READING} ::-p-xpath(.//a[normalize-space(.)='Open full page'])`);
    await page.waitForSelector('[data-pane="paper"] article[data-passage]');
    expect(await hashOf(page)).toBe(`#/paper/${OVERVIEW}`);
    await still(300);
    expect(Math.abs(Number(await topPassage(page, '[data-pane="paper"]')) - before)).toBeLessThanOrEqual(1);
    await page.goBack();
    await page.waitForSelector(`${READING} article[data-passage]`);
    await still(300);
    expect(Math.abs(Number(await topPassage(page, READING)) - before)).toBeLessThanOrEqual(1);
    await page.keyboard.press("Escape");
  });

  const SHORT = { ...LAPTOP, height: 370 };
  const FULL = { hash: `#/paper/${OVERVIEW}`, within: '[data-pane="paper"]', what: "the draft chooser", held: "select" };
  const POPPED = { hash: LINKED, within: READING, what: "Open full page", held: "::-p-xpath(.//a[normalize-space(.)='Open full page'])" };

  it.each([LAPTOP, TABLET, PHONE, SHORT].flatMap((at) => [{ ...at, ...POPPED }, { ...at, ...FULL }]))("keeps $what in place while the paper loads at $width by $height px", async ({ hash, within, held, ...at }) => {
    await sized(page, at);
    const script = await page.evaluateOnNewDocument(() => {
      const real = window.fetch;
      const go = new Promise<void>((done) => Object.assign(window, { letPaperLoad: done }));
      window.fetch = async (...call) => {
        if (String(call[0] instanceof Request ? call[0].url : call[0]).includes("/api/paper")) await go;
        return real(...call);
      };
    });
    const place = () => page.$eval(`${within} ${held}`, (found) => {
      const { x, y } = found.getBoundingClientRect();
      return { x, y };
    });
    await page.evaluate((to) => (location.hash = to), hash);
    await page.reload();
    await page.waitForSelector(`${within} ${held}`);
    await page.removeScriptToEvaluateOnNewDocument(script.identifier);
    await still(300);
    expect(await page.$(`${within} [data-write-summary]`)).toBeNull();
    const before = await place();
    await page.evaluate(() => (window as unknown as { letPaperLoad: () => void }).letPaperLoad());
    await page.waitForSelector(`${within} [data-write-summary]`);
    expect(await place()).toEqual(before);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
