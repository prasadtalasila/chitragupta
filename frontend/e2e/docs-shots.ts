import { spawnSync } from "node:child_process";
import { mkdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page } from "puppeteer-core";
import { expect } from "vitest";

// Regenerates docs/images/web and docs/images/discovery; never part of the normal e2e run.
export const SHOTS = Boolean(process.env.E2E_DOCS_SHOTS);
export const ROOT = fileURLToPath(new URL("../..", import.meta.url));
export const WEB = join(ROOT, "docs", "images", "web");
export const DISCOVERY = join(ROOT, "docs", "images", "discovery");

export const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
export const OVERVIEW = "sample_dt_overview_2024";
export const SURVEY = "content/drafts/dt-overview/survey.md";
export const CHAPTER = "content/drafts/dt-overview/staleness-chapter.md";
export const BOOK = "content/drafts/twin-basics";
export const SECOND = "2. Keeping the twin true";
export const READ = "[data-read-side] [data-read]";
export const TOOLBAR = '[role="toolbar"][aria-label="Draft"]';
export const MENU = 'nav[aria-label="Draft steps"]';
export const VIEW = "[data-step-view]";
export const CORPUS_VIEW = '[data-pane="view"]';
export const LOG = '[role="log"]';
export const PANE = '[data-pane="agent"]';
export const LONG = "A digital twin is more than a simulation";

// The demo recorder's 704x648 frame, doubled for the desktop and at twice the density for the narrow layout;
// the Topics pictures at the size and density docs/web/EXPLORE.md names.
export const DESKTOP = { width: 1408, height: 1296, deviceScaleFactor: 1 };
export const NARROW = { width: 704, height: 648, deviceScaleFactor: 2 };
export const TOPICS = { width: 1200, height: 760, deviceScaleFactor: 1.5 };
export const PHONE = { width: 390, height: 800, deviceScaleFactor: 1.5 };
export const SLOW = 240_000;
export const WIDTHS = { "chitragupta.layout.draft.rail": "200", "chitragupta.layout.reader.list": "200", "chitragupta.layout.agent": "300" };

export const STILL = "*, *::before, *::after { transition: none !important; animation: none !important; caret-color: transparent !important; }";
export const PNGQUANT = spawnSync("pngquant", ["--version"]).status === 0;

export async function settle(page: Page): Promise<void> {
  await page.evaluate(async (still) => {
    if (!document.documentElement.hasAttribute("data-docs-still")) {
      const sheet = new CSSStyleSheet();
      sheet.replaceSync(still);
      document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
      document.documentElement.setAttribute("data-docs-still", "");
    }
    // A screen's heading takes focus on arriving, and its ring is not part of the screen.
    if (document.activeElement?.matches("[data-screen-heading]")) (document.activeElement as HTMLElement).blur();
    await document.fonts.ready;
    await new Promise((done) => setTimeout(done, 600));
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
  }, STILL);
}

export async function shot(page: Page, directory: string, name: string, around?: string, below = 8): Promise<void> {
  await settle(page);
  const clip = around ? await page.$eval(around, (found, extra) => {
    const box = found.getBoundingClientRect();
    return { x: Math.max(0, box.x - 8), y: Math.max(0, box.y - 8), width: box.width + 16, height: box.height + 8 + extra };
  }, below) : undefined;
  mkdirSync(directory, { recursive: true });
  const path = join(directory, `${name}.png`);
  await page.screenshot(clip ? { path, clip } : { path });
  if (PNGQUANT) spawnSync("pngquant", ["--force", "--skip-if-larger", "--strip", "--output", path, "--", path]);
  expect(statSync(path).size).toBeGreaterThan(0);
}

export async function size(page: Page, viewport: typeof DESKTOP, tier: string): Promise<void> {
  await page.setViewport(viewport);
  await page.waitForSelector(`body [data-tier="${tier}"]`);
}

export async function go(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready, { timeout: SLOW });
}

export async function logged(page: Page, said: string): Promise<void> {
  await page.waitForFunction((where, words) => document.querySelector(where)?.textContent?.includes(words), { timeout: SLOW }, LOG, said);
}

// No host path may reach a picture: the console is cleared after a command that prints one (render, a verbatim
// scan, the ledger's PDF paths), and Doctor is shown but not run.
export async function clearConsole(page: Page): Promise<void> {
  await clickText(page, "[data-console]", "Clear", true);
  await page.waitForFunction((where) => document.querySelector(where)?.textContent?.includes("Nothing has run yet."), {}, LOG);
}

export async function dismissToast(page: Page): Promise<void> {
  if (await page.$("[data-toast] button")) await page.click("[data-toast] button");
  await page.waitForFunction(() => !document.querySelector("[data-toast]"));
}

export async function foldConsole(page: Page): Promise<void> {
  if (await page.$('[data-console-toggle][aria-expanded="true"]')) await page.click("[data-console-toggle]");
}

export async function clickText(page: Page, scope: string, words: string, optional = false): Promise<void> {
  await page.$$eval(
    `${scope} button`,
    (buttons, wanted, maybe) => {
      const found = buttons.find((button) => button.textContent?.trim() === wanted) as HTMLButtonElement | undefined;
      if (!found && !maybe) throw new Error(`no button says ${wanted}`);
      if (found && !found.disabled) found.click();
    },
    words,
    optional,
  );
}

export async function clickIn(page: Page, selector: string): Promise<void> {
  await page.$eval(selector, (found) => (found as HTMLElement).click());
}

export async function selectLong(page: Page): Promise<void> {
  await page.waitForFunction((long) => [...document.querySelectorAll("article[data-passage]")].some((article) => article.textContent?.includes(long)), {}, LONG);
  await page.evaluate((long) => [...document.querySelectorAll<HTMLElement>("article[data-passage]")].find((article) => article.textContent?.includes(long))!.click(), LONG);
  await page.waitForSelector("article[data-passage][aria-current] [data-pick]");
}

export async function chooseOverview(page: Page): Promise<void> {
  await page.type('[aria-label="Find a paper"]', OVERVIEW);
  await page.waitForSelector(`[data-choose-paper][data-citekey="${OVERVIEW}"]`);
  await page.click(`[data-choose-paper][data-citekey="${OVERVIEW}"]`);
  await selectLong(page);
}

export async function confirmWrite(page: Page): Promise<void> {
  await page.waitForSelector("[data-confirm-write] [data-confirm-go]:not([disabled])");
  await page.click("[data-confirm-write] [data-confirm-go]");
}
