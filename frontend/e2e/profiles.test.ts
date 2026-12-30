import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";
import { cliJson, smallTargets } from "./reads";

const WAIT = { timeout: 30_000 };
const CARDS = "#/profiles/readers/cards";
const ROOT = join(import.meta.dirname, "..", "..");
const SAMPLE = readFileSync(join(ROOT, "assets/profiles/readers/cards/ece.md"), "utf8");
const MARKDOWN = "[data-card-markdown]";
const BYTES = "Programs in Python and for microcontrollers.";

const mine = (app: App) => join(app.project, "content/profiles/readers/cards/my-ece.md");
const names = (page: Page) => page.$$eval("[data-card-row]", (rows) => rows.map((row) => row.getAttribute("data-card-row")));
const stateOf = (page: Page) => page.$eval("[data-card-state]", (found) => found.textContent);

async function go(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready, WAIT);
}

async function save(page: Page): Promise<void> {
  await page.locator("[data-card-save]").click();
  await textOf(page, "[data-card-state]", "Saved");
}

async function copyAs(page: Page, name: string): Promise<void> {
  await page.$eval("#copy-card-name", (box) => {
    (box as HTMLInputElement).value = "";
    box.dispatchEvent(new Event("input"));
  });
  await page.type("#copy-card-name", name);
  await page.locator("[data-copy-card] button[type=submit]").click();
}

describe("Profiles, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, start: CARDS });
    page = app.page;
    await page.waitForSelector("[data-card-row]", WAIT);
  });

  afterAll(() => app?.close());

  it("lists the samples and the project's own card, as the command line does", async () => {
    const { cards } = cliJson<{ cards: { name: string; sample: boolean }[] }>(app.project, ["chitragupta.profile", "card", "list"]);
    expect(await names(page)).toEqual(cards.map((card) => card.name));
    expect(cards.filter((card) => !card.sample).map((card) => card.name)).toEqual(["my-engineers"]);
  });

  it("copies a sample under a new name, and refuses one in use", async () => {
    await page.locator('[data-card-row="ece"] button').click();
    await copyAs(page, "ece-cs");
    await page.waitForSelector("[data-copy-card] [role=alert]", WAIT);
    expect(existsSync(join(app.project, "content/profiles/readers/cards/ece-cs.md"))).toBe(false);
    await copyAs(page, "my-ece");
    await page.waitForSelector("[data-card-save]", WAIT);
    expect(page.url()).toContain(`${CARDS}/my-ece`);
    expect(readFileSync(mine(app), "utf8")).toBe(SAMPLE);
  });

  it("adds a term in Sections and a word in Markdown, and saves the file a person would have written", async () => {
    await page.type('input[name="add-remind"]', "time constant");
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => [...document.querySelectorAll('[data-terms="remind"] [data-term]')].some((term) => term.textContent!.includes("time constant")), WAIT);
    await page.locator('[data-card-mode="markdown"]').click();
    await page.waitForSelector(MARKDOWN, WAIT);
    await page.$eval(MARKDOWN, (box, words) => {
      const area = box as HTMLTextAreaElement;
      area.value = area.value.replace(words, `${words} Has built a robot.`);
      area.dispatchEvent(new Event("input"));
    }, BYTES);
    await page.waitForFunction(() => document.querySelector('[data-card-mode="sections"]')!.getAttribute("aria-disabled") === null, WAIT);
    await page.locator('[data-card-mode="sections"]').click();
    await page.waitForSelector("[data-card-sections]", WAIT);
    expect(await page.$$eval("[data-card-sections] textarea", (boxes) => boxes.some((box) => (box as HTMLTextAreaElement).value.includes("Has built a robot.")))).toBe(true);
    expect(readFileSync(mine(app), "utf8")).toBe(SAMPLE);
    await save(page);
    const byHand = SAMPLE.replace("- queues ordered by priority\n", "- queues ordered by priority\n- time constant\n").replace(BYTES, `${BYTES} Has built a robot.`);
    expect(byHand).toContain("- time constant");
    expect(readFileSync(mine(app), "utf8")).toBe(byHand);
    expect(cliJson<{ problems: unknown[] }>(app.project, ["chitragupta.profile", "card", "check", "my-ece"]).problems).toEqual([]);
  });

  it("keeps a text that does not parse in Markdown, with its line, until it is mended", async () => {
    await page.locator('[data-card-mode="markdown"]').click();
    await page.waitForSelector(MARKDOWN, WAIT);
    const kept = await page.$eval(MARKDOWN, (box) => (box as HTMLTextAreaElement).value);
    const write = (text: string) =>
      page.$eval(MARKDOWN, (box, words) => {
        (box as HTMLTextAreaElement).value = words;
        box.dispatchEvent(new Event("input"));
      }, text);
    await write(`${kept}\n## Hobbies\n- chess\n`);
    await textOf(page, "[data-card-problems]", `Line ${kept.split("\n").length + 1}:`);
    await page.locator('[data-card-mode="sections"]').click();
    expect(await page.$(MARKDOWN)).not.toBeNull();
    await write(kept);
    await page.waitForFunction(() => !document.querySelector("[data-card-problems]"), WAIT);
    expect(await stateOf(page)).toContain("Saved");
  });

  it("fills the agent's box for a new card, and sends nothing", async () => {
    await go(page, CARDS, "[data-new-card-button]");
    await page.locator("[data-new-card-button]").click();
    await page.type('[data-new-card] textarea[name="reader"]', "A second-year physics student");
    await page.locator("[data-new-card] button[type=submit]").click();
    const asked = await page.waitForFunction(() => (document.querySelector("#agent-prompt") as HTMLTextAreaElement).value, WAIT);
    expect(await asked.jsonValue()).toMatch(/reader-card-writer[\s\S]*A second-year physics student/);
    expect(await page.$$('[data-pane="agent"] [data-item="prompt"]')).toHaveLength(0);
  });

  it.each(["light", "dark"])("has no serious axe-core violation in the %s theme, and on a phone 44px controls and no sideways scroll", async (theme) => {
    await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
    for (const [width, tier] of [[1440, "wide"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      const look = async (where: string) => {
        expect(await seriousViolations(page), `${where}, ${width}`).toEqual([]);
        expect(await hasHorizontalScroll(page), `${where}, ${width}`).toBe(false);
        if (tier === "narrow") expect(await smallTargets(page), `${where}, ${width}`).toEqual([]);
      };
      await go(page, CARDS, "[data-card-row]");
      await look("the list");
      await page.locator('[data-card-row="ece"] button').click();
      await page.waitForSelector("#copy-card-name", WAIT);
      await look("the copy form");
      await page.keyboard.press("Escape");
      await page.waitForFunction(() => !document.querySelector("[data-copy-card]"), WAIT);
      await go(page, `${CARDS}/my-ece`, "[data-card-mode]");
      for (const mode of ["markdown", "sections"]) {
        await page.locator(`[data-card-mode="${mode}"]`).click();
        await page.waitForSelector(mode === "markdown" ? MARKDOWN : "[data-card-sections]", WAIT);
        await look(mode);
      }
    }
    await atWidth(page, 1440, "wide");
  });

  it("deletes a card once asked", async () => {
    await go(page, `${CARDS}/my-ece`, "[data-card-delete]");
    await page.locator("[data-card-delete]").click();
    await page.locator("[data-confirm-go]:not(:disabled)").click();
    await page.waitForSelector("[data-card-row]", WAIT);
    await page.waitForFunction(() => !document.querySelector('[data-card-row="my-ece"]'), WAIT);
    expect(existsSync(mine(app))).toBe(false);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
