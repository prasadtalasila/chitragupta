import { cpSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { dirname, join } from "node:path";

import puppeteer, { type Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { DESKTOP, go, LOG, NARROW, READ, TOOLBAR, WIDTHS } from "../../../../frontend/e2e/docs-shots";
import { BUILT_INDEX, browserPath, demand, startServer, stop, watchedPage } from "../../../../frontend/e2e/harness";
import { goToStart } from "../../../../frontend/e2e/page-checks";
import { featureSteps } from "./tour_features";
import {
  caption, LAYOUT, quietConsole, Recorder, resetPage, type Step, tapText, tapTool, tapWithin,
} from "./tour_recorder";

// The webapp tour on a real project's own drafts (private; never published): run by webapp_private_tour.sh.
// The server runs on a throwaway copy of SRC's config-free content, so nothing in the real project changes.
const OUT = process.env.TOUR_OUT ?? "";
const SRC = process.env.TOUR_SRC ?? "/workspace";
const FOUND = JSON.parse(readFileSync(process.env.TOUR_DISCOVERY ?? "/dev/null", "utf8") || "{}") as {
  focus?: string | null;
  book?: string | null;
  carry?: { source: string; section: string; target: string } | null;
};
const STEP_WAIT = 15_000;
const LONG_WAIT = 240_000;
const DIALOG = "[data-carry-dialog]";
const keyOf = (path: string) => path.replace(/^content\/drafts\//, "").replace(/\.(md|tex)$/, "");

function tap(page: Page, selector: string): Promise<void> {
  return tapWithin(page, selector, STEP_WAIT);
}

async function onDraftTab(page: Page, selector: string): Promise<void> {
  const shown = await page.waitForSelector(selector, { visible: true, timeout: 3000 }).catch(() => null);
  if (shown) return;
  await tapText(page, '[role="tab"]', "Draft");
  await page.waitForSelector(selector, { visible: true, timeout: STEP_WAIT });
}

async function openDraft(page: Page, path: string): Promise<void> {
  await go(page, `#/drafts/${keyOf(path)}${LAYOUT === "narrow" ? "?pane=draft" : ""}`, `${TOOLBAR} :is([data-carry], [data-more])`);
  await onDraftTab(page, `${READ} h1`);
}

async function goTo(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready, { timeout: STEP_WAIT });
}

function sawLog(page: Page, words: string): Promise<unknown> {
  return page.waitForFunction((where, said) => document.querySelector(where)?.textContent?.includes(said), { timeout: STEP_WAIT }, LOG, words);
}

async function step(page: Page, r: Recorder, steps: Step[], id: string, run: () => Promise<void>): Promise<void> {
  const first = r.frames.length;
  const seen = r.leaks.length;
  let reason = "";
  try {
    await run();
    if (r.leaks.length > seen) reason = "a host path was on screen";
  } catch (error) {
    reason = (error instanceof Error ? error.message : String(error)).split("\n")[0]!.slice(0, 160);
    await caption(page, r, `This step failed: ${reason}`, 2);
    await resetPage(page);
  }
  steps.push({ id, ok: reason === "", reason, first, last: r.frames.length });
}

async function carryStep(page: Page, r: Recorder): Promise<void> {
  const found = FOUND.carry;
  if (!found) throw new Error("no carry pair discovered in the drafts");
  await openDraft(page, found.source);
  const heading = await page.waitForFunction((where, text) => [...document.querySelectorAll(`${where} > h2`)].find((one) => one.textContent === text), { timeout: STEP_WAIT }, READ, found.section);
  await heading.asElement()!.evaluate((one) => (one as HTMLElement).focus());
  await page.waitForSelector("[data-heading-carry] button");
  await caption(page, r, "Carry: copy or move this section into another draft", 3);
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await page.waitForSelector("[data-heading-menu] [data-carry-copy]");
  await tap(page, "[data-heading-menu] [data-carry-copy]");
  await page.waitForSelector(`${DIALOG} [data-target-row]`, { timeout: STEP_WAIT });
  await caption(page, r, "Drafts it can go into; a book's chapters are grouped, each with its state", 4);
  await tap(page, `${DIALOG} input[value="${found.target}"]`);
  await tap(page, `${DIALOG} [data-carry-next]`);
  await page.waitForSelector(`${DIALOG}[data-step="review"], ${DIALOG}[data-step="choices"]`, { timeout: STEP_WAIT });
  if (await page.$(`${DIALOG}[data-step="choices"]`)) await tap(page, `${DIALOG} [data-carry-next]`);
  await page.waitForSelector(`${DIALOG}[data-step="review"] [data-where]`, { timeout: STEP_WAIT });
  await caption(page, r, "Review: what travels, and the checks, before any write", 3.5);
  if (await page.$(`${DIALOG} [data-review="book"]`)) {
    await page.$eval(`${DIALOG} [data-review="book"]`, (one) => one.scrollIntoView({ block: "center" }));
    await caption(page, r, "The Book panel: the chapter's state, new registry and outline findings, and what is left for you", 5);
  }
  await tap(page, `${DIALOG} [data-carry-apply]`);
  await page.waitForSelector("[data-carry-banner] [data-carry-undo]", { timeout: STEP_WAIT });
  await caption(page, r, "Carried, with Undo; every write was snapshotted first", 3.5);
}

async function tour(page: Page, r: Recorder): Promise<Step[]> {
  const steps: Step[] = [];
  const narrow = LAYOUT === "narrow";
  await step(page, r, steps, "home", async () => {
    await go(page, "#/", '[data-screen="landing"] [data-screen-heading]');
    await caption(page, r, narrow ? "The webapp on real drafts, at a narrow width" : "The webapp on a real project's own drafts", 3);
    await page.waitForSelector('[aria-label="Drafts"] [role="treeitem"]', { timeout: STEP_WAIT });
    await caption(page, r, "Home: every draft, grouped by kind", 3);
  });
  await step(page, r, steps, "read", async () => {
    if (!FOUND.focus) throw new Error("no draft that passes the gate was discovered");
    await openDraft(page, FOUND.focus);
    await caption(page, r, "A real draft, rendered: each citation a chip on a paper in the ledger", 3.5);
  });
  await step(page, r, steps, "gate", async () => {
    await tapTool(page, "gate", STEP_WAIT);
    await sawLog(page, "chitragupta draft gate");
    await caption(page, r, "Gate: every citekey is checked against the ledger", 3.5);
    await quietConsole(page);
  });
  await step(page, r, steps, "carry", () => carryStep(page, r));
  await step(page, r, steps, "book", async () => {
    if (!FOUND.book) throw new Error("no book discovered");
    await go(page, `#/book/${FOUND.book}`, 'nav[aria-label="Book pipeline"] a');
    await quietConsole(page);
    await caption(page, r, "The Book screen: the outline, the chapters and the assembly", 4);
  });
  await featureSteps({
    page,
    focus: FOUND.focus ? keyOf(FOUND.focus) : null,
    narrow,
    caption: (words, seconds) => caption(page, r, words, seconds),
    go: (hash, ready) => goTo(page, hash, ready),
    step: (id, run) => step(page, r, steps, id, run),
    quiet: () => quietConsole(page),
  });
  return steps;
}

describe.skipIf(!LAYOUT || !OUT)("the webapp tour on a real project's drafts", () => {
  let scratch = "";
  let project = "";
  let server: ReturnType<typeof startServer>["server"] | undefined;
  let browser: Awaited<ReturnType<typeof puppeteer.launch>> | undefined;
  let page: Page;
  const problems: string[] = [];

  beforeAll(async () => {
    demand(BUILT_INDEX, "npm run build");
    scratch = mkdtempSync(join(tmpdir(), "webapp-private-"));
    project = join(scratch, "a-project");
    mkdirSync(join(project, "papers"), { recursive: true });
    mkdirSync(join(project, "content"), { recursive: true });
    cpSync(join(SRC, "papers", "bibliography.bib"), join(project, "papers", "bibliography.bib"));
    const topics = readdirSync(join(SRC, "content")).filter((name) => /\.toml$|^style$|^topics?[_.].*json$|^topics\.json$|^docling_cache\.json$/.test(name));
    for (const name of ["drafts", "dossiers", "specs", "ledger.sqlite", ...topics]) cpSync(join(SRC, "content", name), join(project, "content", name), { recursive: true });
    const started = startServer(project, { agent: "claude" });
    server = started.server;
    const url = await started.url;
    rmSync(join(project, "content", "drafts", "notes.md"), { force: true });
    rmSync(join(project, "content", "dossiers", "notes"), { recursive: true, force: true });
    browser = await puppeteer.launch({ executablePath: browserPath(), args: ["--no-sandbox"] });
    page = await watchedPage(browser, problems, []);
    await page.setViewport({ width: 1440, height: 900 });
    await page.goto(url);
    await goToStart(page, "");
    await page.evaluate((widths) => {
      for (const [key, px] of Object.entries(widths)) localStorage.setItem(key, px);
    }, WIDTHS);
    await page.setViewport(LAYOUT === "narrow" ? NARROW : DESKTOP);
    await page.reload();
    await page.waitForSelector(`body [data-tier="${LAYOUT === "narrow" ? "narrow" : "wide"}"]`);
  }, LONG_WAIT);

  afterAll(async () => {
    await browser?.close();
    await stop(server);
    rmSync(scratch, { recursive: true, force: true });
  });

  it(`records the ${LAYOUT} tour`, { timeout: 900_000 }, async () => {
    const viewport = LAYOUT === "narrow" ? NARROW : DESKTOP;
    const size = { width: viewport.width * viewport.deviceScaleFactor, height: viewport.height * viewport.deviceScaleFactor };
    const recorder = new Recorder(page, join(OUT, `frames-${LAYOUT}`), size);
    await recorder.start([project, scratch, homedir()]);
    let steps: Step[] = [];
    try {
      steps = await tour(page, recorder);
    } finally {
      await recorder.stop();
    }
    writeFileSync(join(OUT, `report-${LAYOUT}.json`), JSON.stringify({ steps, problems }, null, 2));
    expect(recorder.leaks.filter((seen) => seen.includes(homedir()))).toEqual([]);
  });
});
