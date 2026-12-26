import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";

const SHEET = '[data-slot="sheet-content"][data-state="open"]';
const ARTICLE = `${SHEET} article`;
const BOX = "#agent-prompt";

async function openPage(page: Page, title: string): Promise<void> {
  await page.locator(`${SHEET} nav a::-p-text(${title})`).click();
  await page.waitForFunction((where) => document.querySelector(where)?.querySelector("h1"), {}, ARTICLE);
}

// The heading stays at the top of the sheet once the pictures above it have loaded.
async function atSection(page: Page, id: string): Promise<void> {
  await page.waitForFunction(
    (where, wanted) => {
      const article = document.querySelector(where);
      const heading = document.getElementById(wanted);
      if (!article || !heading || document.activeElement !== heading) return false;
      if (![...article.querySelectorAll("img")].every((image) => image.complete)) return false;
      const down = heading.getBoundingClientRect().top - article.closest(".overflow-y-auto")!.getBoundingClientRect().top;
      return down >= -1 && down < 60;
    },
    {},
    ARTICLE,
    id,
  );
}

describe("the webapp's Help sheet and shortcut list", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch();
    page = app.page;
    await textOf(page, "header", "Connected");
  });

  afterAll(() => app?.close());

  it("opens Help from the docs button, with the docs site's pages", async () => {
    await page.locator('header button[aria-label="Help"]').click();
    await page.waitForSelector(SHEET);
    expect(await page.evaluate(() => location.hash)).toContain("help=here");
    await atSection(page, "help--step-1-declare-your-own-structure");
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator(`${SHEET} button::-p-text(All help)`).click();
    await page.waitForSelector(`${SHEET} nav a`);
    const titles = await page.$$eval(`${SHEET} nav a`, (links) => links.map((link) => link.textContent));
    expect(await page.$eval(`${SHEET} nav > ul > li:first-child > span`, (span) => span.textContent)).toBe("In the webapp");
    expect(titles[0]).toBe("Overview");
    expect(titles).toContain("Home");
    expect(titles).toContain("Harnesses");
    expect(titles).not.toContain("Documentation index");
    expect(titles).not.toContain("Approval model");
    expect(titles).toContain("docs/APPROVAL-MODEL.md");
    expect(titles).toContain("docs/INDEX.md");
  });

  it("shows a page's diagram from this server, under the page's policy", async () => {
    await openPage(page, "Architecture");
    await page.waitForFunction(
      (where) => {
        const image = document.querySelector<HTMLImageElement>(`${where} img[src^="help/docs/diagrams/svg/"]`);
        return image?.complete && image.naturalWidth > 0;
      },
      {},
      ARTICLE,
    );
    expect(await page.evaluate(() => document.activeElement?.tagName)).toBe("ARTICLE");
  });

  it("follows an in-sheet link to another page", async () => {
    const before = await page.$eval(`${ARTICLE} h1`, (heading) => heading.textContent);
    const target = await page.$eval(`${ARTICLE} a[data-help]:not([data-help="architecture"])`, (link) => {
      (link as HTMLElement).click();
      return (link as HTMLElement).dataset.help;
    });
    await page.waitForFunction((slug) => location.hash.includes(`help=${slug}`), {}, target);
    await page.waitForFunction(
      (where, old) => document.querySelector(`${where} h1`)?.textContent !== old,
      {},
      ARTICLE,
      before,
    );
  });

  it("opens a document outside the docs site's nav in the sheet, from a link written out in full", async () => {
    await page.locator(`${SHEET} button::-p-text(Contents)`).click();
    await openPage(page, "Architecture");
    await page.$eval(`${ARTICLE} a[data-help="security"]`, (link) => (link as HTMLElement).click());
    await page.waitForFunction(
      (where) => location.hash.includes("help=security") && document.querySelector(`${where} h1`)?.textContent?.includes("Security architecture"),
      {},
      ARTICLE,
    );
    await page.locator(`${SHEET} button::-p-text(Contents)`).click();
    expect(await textOf(page, SHEET, "Other documents")).toContain("docs/SECURITY.md");
    await openPage(page, "Architecture");
  });

  it("keeps a wide table inside the sheet at 375px, with no axe-core violation in the dark theme", async () => {
    await page.evaluate(() => localStorage.setItem("chitragupta.theme", "dark"));
    await page.reload();
    await atWidth(page, 375, "narrow");
    await page.waitForFunction((where) => document.activeElement === document.querySelector(where), {}, ARTICLE);
    await page.locator(`${SHEET} button::-p-text(Contents)`).click();
    await openPage(page, "Commands");
    expect(await page.$(`${ARTICLE} .help-table`)).not.toBeNull();
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("opens with F1 from the prompt box and closes with Esc", async () => {
    await page.evaluate(() => localStorage.setItem("chitragupta.theme", "light"));
    await page.evaluate(() => history.replaceState(null, "", "/"));
    await page.reload();
    await atWidth(page, 1440, "wide");
    await textOf(page, "header", "Connected");
    await page.waitForSelector(BOX);
    await page.focus(BOX);
    await page.keyboard.press("F1");
    await page.waitForSelector(SHEET);
    await atSection(page, "help--home");
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !location.hash.includes("help="));
    expect(await page.evaluate(() => document.activeElement?.id)).toBe("agent-prompt");
  });

  it("lists the shortcuts with Ctrl+/ from the prompt box", async () => {
    await page.focus(BOX);
    await page.keyboard.down("Control");
    await page.keyboard.press("Slash");
    await page.keyboard.up("Control");
    const list = await textOf(page, '[role="dialog"]', "Keyboard shortcuts");
    expect(list).toContain("Ctrl+Shift+3");
    expect(list).toContain("F3 / Shift+F3");
    expect(list).not.toContain("Not yet available in the webapp");
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
