import { spawnSync } from "node:child_process";
import { mkdirSync, readdirSync, readFileSync, rmSync, statSync, utimesSync, writeFileSync } from "node:fs";
import { basename, join } from "node:path";
import { fileURLToPath } from "node:url";

import type { Page } from "puppeteer-core";
import { expect } from "vitest";

import { type App, launch, type ServerOptions, textOf } from "./harness";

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
const VERSION = /^version = "(.+)"$/m.exec(readFileSync(join(ROOT, "pyproject.toml"), "utf8"))![1]!;
const DAY = 86_400_000;
const CHANGED_SINCE_ITS_REVIEWS = "trust-chapter.tex";

function reviewedTheDayAfterTheyWereWritten(project: string): void {
  const content = join(project, "content");
  const daysAgo = (days: number) => new Date(Date.now() - days * DAY);
  for (const entry of readdirSync(join(content, "drafts"), { recursive: true, withFileTypes: true })) {
    if (!entry.isFile()) continue;
    const written = daysAgo(entry.name === CHANGED_SINCE_ITS_REVIEWS ? 1 : 3);
    utimesSync(join(entry.parentPath, entry.name), written, written);
  }
  const filed = daysAgo(2);
  for (const entry of readdirSync(join(content, "review"), { recursive: true, withFileTypes: true })) {
    if (!entry.isFile()) continue;
    const path = join(entry.parentPath, entry.name);
    if (path.endsWith(".verbatim.json")) {
      writeFileSync(path, JSON.stringify({ ...JSON.parse(readFileSync(path, "utf8")), tiers_not_run: [] }));
      writeFileSync(path.replace(/json$/, "run.json"), JSON.stringify({ at: filed.toISOString(), seconds: 101 }));
    }
    if (path.endsWith(".reader.json")) {
      const { draft, parts } = JSON.parse(readFileSync(path, "utf8")) as { draft: string; parts: Record<"card" | "section" | "nth", unknown>[] };
      const read = parts.map(({ card, section, nth }) => ({ card, section, nth, at: filed.toISOString() }));
      writeFileSync(path.replace(/json$/, "run.json"), JSON.stringify({ read, draft: basename(draft) }));
    }
    utimesSync(path, filed, filed);
  }
}

export async function launchSample(options: ServerOptions): Promise<App> {
  process.env.FAKE_CLAUDE_MODELS = "1";
  const app = await launch({ sample: true, start: "", version: VERSION, ...options });
  rmSync(join(app.project, "content", "drafts", "notes.md"), { force: true });
  rmSync(join(app.project, "content", "dossiers", "notes"), { recursive: true, force: true });
  reviewedTheDayAfterTheyWereWritten(app.project);
  return app;
}

export async function openWide({ page }: App): Promise<void> {
  await page.evaluate((widths) => {
    for (const [key, px] of Object.entries(widths)) localStorage.setItem(key, px);
  }, WIDTHS);
  await size(page, DESKTOP, "wide");
  await page.reload();
  await textOf(page, PANE, "asks you before");
  await page.waitForSelector("[data-model-control]");
}

// More colours fill the Help bundle to its cap. Fewer than 80 change the graphs' colours, and fewer than 128 the tints here.
const TINTED: ReadonlySet<string> = new Set(["authorship-tint-desktop", "authorship-authors-desktop", "draft-split-desktop", "skeleton-desktop", "tutorial-edit-desktop", "verbatim-cards-desktop"]);
export const PNGQUANT = spawnSync("pngquant", ["--version"]).status === 0;

export async function settle(page: Page): Promise<void> {
  await page.evaluate(async (still) => {
    if (!document.documentElement.hasAttribute("data-docs-still")) {
      const sheet = new CSSStyleSheet();
      sheet.replaceSync(still);
      document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
      document.documentElement.setAttribute("data-docs-still", "");
    }
    // A screen's heading takes focus on arriving, as a details popup does on opening, and the ring is not part of the screen.
    if (document.activeElement?.matches("[data-screen-heading], [data-popup-body]")) (document.activeElement as HTMLElement).blur();
    await document.fonts.ready;
    await new Promise((done) => setTimeout(done, 600));
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
  }, STILL);
}

export async function shot(page: Page, directory: string, name: string, around?: string, below = 8, beside = 8): Promise<void> {
  await settle(page);
  const clip = around ? await page.$eval(around, (found, extra, right) => {
    const box = found.getBoundingClientRect();
    return { x: Math.max(0, box.x - 8), y: Math.max(0, box.y - 8), width: box.width + 8 + right, height: box.height + 8 + extra };
  }, below, beside) : undefined;
  mkdirSync(directory, { recursive: true });
  const path = join(directory, `${name}.png`);
  await page.screenshot(clip ? { path, clip } : { path });
  if (PNGQUANT) spawnSync("pngquant", [TINTED.has(name) ? "128" : "80", "--force", "--skip-if-larger", "--strip", "--output", path, "--", path]);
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
// scan, the ledger's PDF paths), and Doctor is shown but not run. It is left folded, as a new browser starts it.
export async function clearConsole(page: Page): Promise<void> {
  if (await page.$('[data-console-toggle][aria-expanded="false"]')) await page.click("[data-console-toggle]");
  await clickText(page, "[data-console]", "Clear", true);
  await page.waitForFunction((where) => document.querySelector(where)?.textContent?.includes("Nothing has run yet."), {}, LOG);
  await foldConsole(page);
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
  if (!(await page.$("[data-retrieval-toggle][aria-pressed=true]"))) await page.click("[data-retrieval-toggle]");
  await page.locator('[data-retrieval-tab="paper"]').click();
  await page.type('[aria-label="Find a paper"]', OVERVIEW);
  await page.waitForSelector(`[data-choose-paper][data-citekey="${OVERVIEW}"]`);
  await page.click(`[data-choose-paper][data-citekey="${OVERVIEW}"]`);
  await selectLong(page);
}

export async function scrollToTop(page: Page, selector: string): Promise<void> {
  await page.$eval(selector, (found) => {
    for (let up: Element | null = found; up; up = up.parentElement) up.scrollTop = 0;
  });
}

export async function confirmWrite(page: Page): Promise<void> {
  await page.waitForSelector("[data-confirm-write] [data-confirm-go]:not([disabled])");
  await page.click("[data-confirm-write] [data-confirm-go]");
}
