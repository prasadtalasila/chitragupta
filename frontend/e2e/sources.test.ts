import { readFileSync } from "node:fs";
import { join } from "node:path";

import type { ElementHandle, Page } from "puppeteer-core";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const ACCEPTED = "content/review/dt-overview/survey.accepted.json";
const START = "#/drafts/dt-overview/survey?mode=edit";
const WAIT = { timeout: 60_000 };

function flagged(page: Page) {
  return page.waitForFunction(() => [...document.querySelectorAll("[data-source-card]")].find((each) => ["weak", "no support"].includes(each.getAttribute("data-state") ?? "")), WAIT);
}

function recorded(app: App): unknown[] {
  return JSON.parse(readFileSync(join(app.project, ACCEPTED), "utf8")).accepted;
}

async function opened(card: ElementHandle<HTMLElement>): Promise<void> {
  const toggle = (await card.$("[data-row-toggle]"))!;
  if ((await toggle.evaluate((button) => button.getAttribute("aria-expanded"))) === "false") await toggle.click();
}

async function named(within: ElementHandle<Element>, name: string): Promise<ElementHandle<HTMLButtonElement>> {
  const found = await within.waitForSelector(`::-p-xpath(.//button[normalize-space(.)="${name}"])`, { timeout: 10_000 });
  return found as ElementHandle<HTMLButtonElement>;
}

describe("Source cards in Edit, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: START, refiled: true });
    page = app.page;
    await atWidth(page, 1440, "wide");
    await page.waitForFunction(() => [...document.querySelectorAll("[data-edit-side] [data-source-card]")].some((each) => (each.textContent ?? "").includes("“")), WAIT);
  });

  afterAll(() => app?.close());

  afterEach(async (context) => {
    if (context.task.result?.state !== "fail") return;
    const seen = await page.evaluate(() => ({
      hash: location.hash,
      focus: document.activeElement?.outerHTML.slice(0, 160),
      stored: Object.fromEntries(Object.keys(localStorage).filter((key) => key.startsWith("chitragupta.cards")).map((key) => [key, localStorage.getItem(key)])),
      sides: [...document.querySelectorAll("[data-edit-side], [data-read-side]")].map((side) => ({
        side: side.hasAttribute("data-edit-side") ? "edit" : "read",
        shown: (side as HTMLElement).checkVisibility(),
        capsules: [...side.querySelectorAll("[data-cards-head] [data-type-chip]")].map((chip) => `${chip.getAttribute("data-type-chip")}=${chip.getAttribute("aria-pressed")}`),
        strip: Boolean(side.querySelector("[data-cards-strip]")),
        cards: [...side.querySelectorAll("[data-source-card]")].map((card) => `${card.getAttribute("data-state")}:${card.textContent!.replace(/\s+/g, " ").slice(0, 60)}`),
        head: side.querySelector("[data-cards-head]")?.textContent?.replace(/\s+/g, " "),
        width: Math.round(side.getBoundingClientRect().width),
      })),
      menu: Boolean(document.querySelector("[data-cards-menu]")),
      overlay: document.querySelector("[data-source-overlay]")?.textContent?.replace(/\s+/g, " ").slice(0, 300) ?? null,
      dialogs: [...document.querySelectorAll('[role="dialog"]')].map((dialog) => dialog.getAttribute("data-state")),
      problems: app.problems,
    }));
    console.log(`SOURCES-DIAGNOSTIC ${context.task.name}: ${JSON.stringify(seen)}`);
  });

  it("opens a flagged source, accepts it in one click, and Undo takes the acceptance back", async () => {
    const card = (await flagged(page)) as unknown as ElementHandle<HTMLElement>;
    const id = await card.evaluate((each) => each.getAttribute("data-source-card")!);
    const toggle = (await card.$("[data-row-toggle]"))!;
    if ((await toggle.evaluate((button) => button.getAttribute("aria-expanded"))) === "false") await toggle.click();
    const accept = await page.waitForFunction((key) => [...document.querySelectorAll(`[data-source-card="${key}"] button`)].find((button) => button.textContent?.trim() === "Accept"), {}, id);
    await (accept as unknown as ElementHandle<HTMLButtonElement>).click();
    await page.waitForFunction((key) => document.querySelector("[data-accepted-toast]") && !document.querySelector(`[data-source-card="${key}"]`), WAIT, id);
    expect(recorded(app).length).toBeGreaterThan(0);
    await page.locator("[data-accepted-toast] button").click();
    await page.waitForFunction((key) => !document.querySelector("[data-accepted-toast]") && document.querySelector(`[data-source-card="${key}"]`), WAIT, id);
    expect(recorded(app)).toEqual([]);
  });

  it("opens a card's source in the overlay on its passage, shows the passages either side, and Esc closes it", async () => {
    const card = (await page.waitForFunction(
      () => [...document.querySelectorAll("[data-edit-side] [data-source-card]")].find((each) => each.getAttribute("data-state") !== "edited" && / · p\. \d+/.test(each.textContent ?? "")),
      WAIT,
    )) as unknown as ElementHandle<HTMLElement>;
    await opened(card);
    await (await named(card, "See source")).click();
    await page.waitForSelector("[data-source-overlay] [data-matched]", WAIT);
    const overlay = (await page.$("[data-source-overlay]"))!;
    const shown = () => page.$$eval("[data-source-overlay] article[data-passage]", (found) => found.length);
    expect(await shown()).toBe(1);
    for (const name of ["▲ Show the passage before", "▼ Show the passage after"]) {
      const before = await shown();
      const button = await overlay.$(`::-p-xpath(.//button[normalize-space(.)="${name}"])`);
      if (!button) continue;
      await button.click();
      await page.waitForFunction((count) => document.querySelectorAll("[data-source-overlay] article[data-passage]").length === count + 1, WAIT, before);
    }
    expect(await shown()).toBeGreaterThan(1);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("[data-source-overlay]"), WAIT);
    expect(await page.evaluate(() => document.activeElement?.textContent?.trim())).toBe("See source");
  });

  it("shows the Source cards beside Read view when asked, and Rephrase there selects the sentence in Edit view", async () => {
    await page.evaluate(() => (location.hash = "#/drafts/dt-overview/survey?mode=read"));
    await (await page.waitForSelector("[data-read-side] [data-cards-strip]", WAIT))!.click();
    const card = (await page.waitForFunction(
      () => [...document.querySelectorAll("[data-read-side] [data-source-card]")].find((each) => ["weak", "no support", "check"].includes(each.getAttribute("data-state") ?? "")),
      WAIT,
    )) as unknown as ElementHandle<HTMLElement>;
    await opened(card);
    await (await named(card, "Rephrase")).click();
    const citekey = await card.$eval("[data-row-toggle] .truncate", (found) => found.textContent!.split(" · ")[0]!.trim());
    await page.waitForFunction(() => location.hash.includes("mode=edit") && document.activeElement?.closest("[data-edit-side] .cm-content") && String(window.getSelection()).length > 0, WAIT);
    expect(await page.evaluate(() => String(window.getSelection()))).toContain(citekey);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
