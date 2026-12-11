import { rmSync, utimesSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, it } from "vitest";

import {
  BOOK, CHAPTER, chooseOverview, clearConsole, clickIn, confirmWrite, DESKTOP, dismissToast, foldConsole, go, logged, MENU, NARROW,
  OVERVIEW, PANE, PAPERS, READ, SECOND, selectLong, shot, SHOTS, size, SLOW, SURVEY, TOOLBAR, VIEW, WEB, WIDTHS,
} from "./docs-shots";
import { type App, launch, textOf } from "./harness";

describe.skipIf(!SHOTS)("the docs' webapp screenshots, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["--paragraphs", OVERVIEW, ...PAPERS], start: "" });
    page = app.page;
    rmSync(join(app.project, "content", "drafts", "notes.md"), { force: true });
    rmSync(join(app.project, "content", "dossiers", "notes"), { recursive: true, force: true });
    await page.evaluate((widths) => {
      for (const [key, px] of Object.entries(widths)) localStorage.setItem(key, px);
    }, WIDTHS);
    await size(page, DESKTOP, "wide");
    await page.reload();
    await textOf(page, PANE, "asks you before");
  }, SLOW);

  afterAll(() => app?.close());

  it("home, with a draft's Agent | Read | Edit dialog open", { timeout: SLOW }, async () => {
    await page.waitForSelector('[aria-label="Drafts"] [role="treeitem"]');
    await page.waitForFunction(() => document.querySelector("[data-status-bar] [data-last-sync]")?.textContent?.startsWith("Last sync"));
    await page.evaluate(() => [...document.querySelectorAll<HTMLElement>('[aria-label="Drafts"] [role="treeitem"]')].find((item) => item.textContent?.includes("Staleness, and Why"))!.click());
    await page.waitForSelector('[role="dialog"] button');
    await shot(page, WEB, "home-desktop");
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));
  });

  it("the draft workspace in Read, with a Gate run in the console", { timeout: SLOW }, async () => {
    await go(page, `#/drafts/dt-overview/staleness-chapter`, `${READ} h1`);
    await page.waitForSelector(`${READ} [data-citekey]`);
    await page.locator(`${TOOLBAR} [data-gate]`).click();
    await logged(page, `$ chitragupta draft gate ${CHAPTER}`);
    await shot(page, WEB, "draft-read-desktop");
  });

  it("the draft in Edit, and side by side", { timeout: SLOW }, async () => {
    await page.locator(`${TOOLBAR} [data-mode="edit"]`).click();
    await page.waitForSelector("[data-edit-side] .cm-content");
    await shot(page, WEB, "draft-edit-desktop");
    await page.locator(`${TOOLBAR} [data-mode="split"]`).click();
    await page.waitForFunction(() => document.querySelector("[data-document]")?.getAttribute("data-mode") === "split");
    await page.waitForSelector(`${READ} h1`);
    await shot(page, WEB, "draft-split-desktop");
    await page.locator(`${TOOLBAR} [data-mode="read"]`).click();
    await page.waitForFunction(() => document.querySelector("[data-document]")?.getAttribute("data-mode") === "read");
  });

  it("Advanced, with the + Add a step palette open and a Dossier step ticked", { timeout: SLOW }, async () => {
    await page.click(`${MENU} [data-menu-mode="advanced"]`);
    await page.click(`${MENU} [data-add-step]`);
    await page.waitForSelector("[data-step-palette]");
    await page.click('[data-step-palette] [data-tick="status"]');
    await page.waitForFunction((where) => [...document.querySelectorAll(`${where} [data-group] h3`)].some((found) => found.textContent === "Dossier"), {}, MENU);
    await shot(page, WEB, "steps-palette-desktop");
    await page.click("[data-step-palette] [data-reset-guided]");
    await page.click("[data-step-palette] [data-palette-done]");
    await page.waitForFunction(() => !document.querySelector("[data-step-palette]"));
    await page.click(`${MENU} [data-menu-mode="guided"]`);
  });

  it("Prepare › Outline, a passage picked into the outline's cursor section", { timeout: SLOW }, async () => {
    await clearConsole(page);
    await go(page, `#/drafts/dt-overview/survey?step=outline`, "[data-outline-absent] a");
    await clickIn(page, "[data-outline-absent] a");
    await page.waitForSelector('[data-step-view][data-step="skeleton"] [data-run-form] button[type=submit]');
    await page.click("[data-run-form] button[type=submit]");
    await confirmWrite(page);
    await logged(page, "chitragupta draft dossier skeleton");
    await clearConsole(page);
    await go(page, `#/drafts/dt-overview/survey?step=outline&section=${encodeURIComponent(SECOND)}`, "[data-section][aria-current]");
    await chooseOverview(page);
    await page.click("article[data-passage][aria-current] [data-pick]");
    await page.waitForFunction(() => document.querySelector("[data-outline-section] [data-section][aria-current]")?.textContent?.includes("1 pick"));
    await logged(page, `chitragupta draft dossier pick ${SURVEY}`);
    await shot(page, WEB, "outline-desktop");
  });

  it("Prepare › Retrieval, paragraph hits with Pick and Add to queries", { timeout: SLOW }, async () => {
    await clearConsole(page);
    await go(page, `#/drafts/dt-overview/survey?step=retrieval&section=${encodeURIComponent(SECOND)}`, "#retrieval-query");
    await page.$eval("#retrieval-query", (found) => ((found as HTMLInputElement).value = ""));
    await page.type("#retrieval-query", "digital twin simulation");
    await page.click("[data-retrieval-form] button[type=submit]");
    await logged(page, "chitragupta draft retrieve search");
    await page.waitForSelector(`[data-hit][data-citekey="${OVERVIEW}"] [data-pick]:not([aria-disabled])`);
    await page.waitForSelector("[data-add-query]");
    await dismissToast(page);
    await shot(page, WEB, "retrieval-desktop");
  });

  it("the outline's Save or discard state, with Discard outline changes", { timeout: SLOW }, async () => {
    await clearConsole(page);
    await go(page, `#/drafts/dt-overview/survey?step=outline&section=${encodeURIComponent(SECOND)}`, "[data-section][aria-current]");
    await clickIn(page, '[data-outline-view="edit"]');
    await page.waitForSelector("[data-outline] .cm-content");
    await page.click("[data-outline] .cm-content");
    await page.keyboard.type("Unsaved. ");
    await page.waitForFunction(() => document.querySelector("[data-outline]")?.textContent?.includes("Unsaved changes"));
    await go(page, `#/drafts/dt-overview/survey?step=skeleton`, '[data-step-view][data-step="skeleton"]');
    await go(page, `#/drafts/dt-overview/survey?step=outline&section=${encodeURIComponent(SECOND)}`, "[data-outline-body] [data-outline-unsaved]");
    await chooseOverview(page);
    await page.focus("article[data-passage][aria-current] [data-pick]");
    await page.waitForFunction(() => [...document.querySelectorAll('[role="tooltip"]')].some((found) => found.textContent === "Save or discard the outline first"));
    await shot(page, WEB, "outline-discard-desktop");
    await page.click("[data-outline-body] [data-outline-unsaved] [data-discard]");
    await page.waitForSelector("[data-confirm-discard] [data-discard-confirm]");
    await page.click("[data-confirm-discard] [data-discard-confirm]");
    await page.waitForFunction(() => !document.querySelector("[data-outline-unsaved]"));
  });

  it("Review › Verbatim with a filed scan report, and Review › Report's agenda", { timeout: SLOW }, async () => {
    await clearConsole(page);
    await go(page, `#/drafts/dt-overview/survey?step=verbatim`, `${VIEW}[data-step="verbatim"] [data-run]`);
    await page.click(`${VIEW} [data-run="POST /api/review/verbatim/scan/write"]`);
    if (await page.$(`${VIEW} [data-run-form] button[type=submit]`)) await page.click(`${VIEW} [data-run-form] button[type=submit]`);
    await page.waitForSelector(`${VIEW} [data-run-file] pre, [data-confirm-write] [data-confirm-go]`, { timeout: SLOW });
    if (await page.$("[data-confirm-write] [data-confirm-go]")) await confirmWrite(page);
    await page.waitForSelector(`${VIEW} [data-run-file] pre`, { timeout: SLOW });
    await clearConsole(page);
    await page.$eval(`${VIEW} [aria-label="Files written"]`, (found) => found.scrollIntoView({ block: "start" }));
    await shot(page, WEB, "verbatim-desktop");
    await clearConsole(page);
    await go(page, `#/drafts/dt-overview/survey?step=report`, `${VIEW}[data-step="report"] button`);
    await page.waitForSelector(`${VIEW} [aria-label="Filed agenda"]`);
    await shot(page, WEB, "report-desktop");
  });

  it("Draft › Render's files with the PDF in the viewer, and Backup › Snapshot with its console output", { timeout: 4 * SLOW }, async () => {
    await go(page, `#/drafts/dt-overview/staleness-chapter?step=render`, `${VIEW}[data-step="render"] [data-rerender]`);
    await page.locator(`${VIEW} [data-rerender]`).click();
    await page.locator(`${VIEW} [data-render-form] button[type=submit]`).click();
    await page.waitForFunction(() => [...document.querySelectorAll("[data-pill]")].filter((pill) => ["done", "failed"].includes(pill.getAttribute("data-state") ?? "")).length === 4, { timeout: 4 * SLOW });
    const chapter = join(app.project, "content", "drafts", "dt-overview", "staleness-chapter.md");
    const later = new Date(Date.now() + 60_000);
    utimesSync(chapter, later, later);
    await page.reload();
    await go(page, `#/drafts/dt-overview/staleness-chapter?step=render`, `${VIEW}[data-step="render"] [data-rerender]`);
    await page.waitForFunction(() => document.querySelector("[data-render-status]")?.textContent?.includes("Draft changed since last render."));
    await page.locator(`${VIEW} [aria-label="View staleness-chapter.pdf"]`).click();
    await page.waitForSelector(`${VIEW} [data-output-viewer] [data-page]`, { timeout: SLOW });
    await clearConsole(page);
    await shot(page, WEB, "render-desktop");
    const earlier = new Date(Date.now() - 3_600_000);
    utimesSync(chapter, earlier, earlier);
    await page.reload();
    await clearConsole(page);
    await go(page, `#/drafts/dt-overview/staleness-chapter?step=snapshot`, "[data-run-form] #command-field-label");
    await page.type("[data-run-form] #command-field-label", "before the review");
    await page.click("[data-run-form] button[type=submit]");
    await confirmWrite(page);
    await logged(page, "chitragupta draft dossier snapshot");
    await shot(page, WEB, "snapshot-desktop");
  });

  it("the toolbar after Hand to agent, its Agent writes menu open", { timeout: SLOW }, async () => {
    await clearConsole(page);
    await go(page, `#/drafts/dt-overview/staleness-chapter`, `${TOOLBAR} [data-hand]`);
    await page.locator("[data-hand]").click();
    await textOf(page, "[data-agent-grant]", "Writes:");
    await page.waitForSelector("[data-agent-grant] [data-gate]");
    await page.locator("[data-agent-menu]").click();
    await page.waitForSelector("[data-take-back]");
    await shot(page, WEB, "agent-desktop");
    await page.keyboard.press("Escape");
  });

  it("Corpus › Ledger, Corpus › Search with details, and the reader with its draft selector", { timeout: SLOW }, async () => {
    await go(page, "#/corpus/ledger", '[data-results-grid] [role="row"][data-citekey]');
    await page.click('[data-results-grid] [role="row"][data-citekey="sample_dt_sync_2023"]');
    await page.waitForSelector("[data-split-second] button");
    await clearConsole(page);
    await shot(page, WEB, "corpus-ledger-desktop");
    await go(page, "#/corpus/search", 'input[aria-label="Find papers"]');
    await page.type('input[aria-label="Find papers"]', "digital twin");
    await page.keyboard.press("Enter");
    await page.waitForSelector(`[data-results-grid] [role="row"][data-citekey="${OVERVIEW}"]`);
    await page.click(`[data-results-grid] [role="row"][data-citekey="${OVERVIEW}"]`);
    await page.waitForSelector("[data-split-second]");
    await clearConsole(page);
    await shot(page, WEB, "corpus-search-desktop");
    await go(page, `#/paper/${OVERVIEW}`, "[data-draft-chooser] option:nth-child(2)");
    await page.select("[data-draft-chooser]", SURVEY);
    await page.waitForSelector("[data-section]");
    await page.evaluate((heading) => [...document.querySelectorAll<HTMLElement>("[data-section]")].find((found) => found.textContent?.includes(heading))!.click(), SECOND);
    await page.waitForSelector("[data-section][aria-current]");
    await selectLong(page);
    await page.waitForFunction(() => document.querySelector("article[data-passage][aria-current] [data-pick]")?.getAttribute("aria-disabled") === null);
    await clearConsole(page);
    await shot(page, WEB, "reader-desktop");
  });

  it("Corpus › Topics: Table, Graph, Path with an answer, and Disagreements", { timeout: SLOW }, async () => {
    await go(page, "#/corpus/topics/table", "[data-topic-row]");
    await clearConsole(page);
    await shot(page, WEB, "topics-table-desktop");
    await go(page, "#/corpus/topics/graph?pin=digital%20twin&sel=digital%20twin", "[data-topic-canvas] canvas");
    await clearConsole(page);
    await shot(page, WEB, "topics-graph-desktop");
    await go(page, "#/corpus/topics/path?pin=digital%20twin&pin=interoperability%20standards&ask=path-semantic", "[data-split-first] [data-answer-card]");
    await shot(page, WEB, "topics-path-desktop");
    await go(page, "#/corpus/topics/disagreements", "[data-answer-card] [data-semantic-only]");
    await shot(page, WEB, "topics-disagreements-desktop");
  });

  it("Health › Doctor", { timeout: SLOW }, async () => {
    await go(page, "#/corpus/doctor", '[data-run-form][data-for="GET /api/doctor"]');
    await clearConsole(page);
    await shot(page, WEB, "doctor-desktop");
  });

  it("the book's pipeline and command rows", { timeout: SLOW }, async () => {
    await go(page, `#/book/${BOOK}`, 'nav[aria-label="Book pipeline"] a');
    await clearConsole(page);
    await shot(page, WEB, "book-desktop");
  });

  it("the narrow layout: home, the draft's Steps and Draft tabs, the console, the Corpus menu", { timeout: SLOW }, async () => {
    await size(page, NARROW, "narrow");
    await go(page, "#/", '[data-screen="landing"] [data-screen-heading]');
    await shot(page, WEB, "home-narrow");
    await go(page, `#/drafts/dt-overview/staleness-chapter`, '[role="tab"]');
    await page.locator('[role="tab"]::-p-text(Steps)').click();
    await page.waitForSelector(MENU, { visible: true });
    await shot(page, WEB, "draft-steps-narrow");
    await page.locator('[role="tab"]::-p-text(Draft)').click();
    await page.waitForSelector(`${READ} h1`, { visible: true });
    await page.locator(`${TOOLBAR} [data-gate]`).click();
    await logged(page, `$ chitragupta draft gate ${CHAPTER}`);
    await foldConsole(page);
    await shot(page, WEB, "draft-read-narrow");
    await page.click("[data-console-toggle]");
    await page.waitForSelector('[data-console-toggle][aria-expanded="true"]');
    await shot(page, WEB, "console-narrow");
    await foldConsole(page);
    await go(page, "#/corpus/search", 'input[aria-label="Find papers"]');
    await page.locator('[aria-label="Screens"] [role="tab"]::-p-text(Corpus)').click();
    await page.waitForSelector('[data-corpus-menu] [data-view-id="doctor"]', { visible: true });
    await shot(page, WEB, "corpus-narrow");
    await size(page, DESKTOP, "wide");
  });
});
