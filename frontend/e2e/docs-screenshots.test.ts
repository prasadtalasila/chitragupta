import { utimesSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, it } from "vitest";

import { waitUntilTheTextIsDrawnAndNoCheckIsRunning, waitUntilUnpushedCardsAreLevel } from "./cards-level";
import {
  BOOK, CHAPTER, chooseOverview, clearConsole, clickIn, confirmWrite, dismissToast, go, launchSample, logged, MENU, NARROW,
  openWide, OVERVIEW, PAPERS, READ, scrollToTop, SECOND, selectLong, shot, SHOTS, size, SLOW, SURVEY, TOOLBAR, VIEW, WEB,
} from "./docs-shots";
import { type App, textOf } from "./harness";
import { clickTool } from "./page-checks";
import { plantCopiedSentencesAndAFiledRestatement } from "./verbatim-plant";

describe.skipIf(!SHOTS)("the docs' webapp screenshots, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launchSample({ papers: ["--paragraphs", OVERVIEW, ...PAPERS] });
    page = app.page;
    await openWide(app);
  }, SLOW);

  afterAll(() => app?.close());

  it("home, with the drafts and whether their reviews are current", { timeout: SLOW }, async () => {
    await page.waitForSelector('[aria-label="Drafts"] [role="treeitem"] [data-stale-mark]');
    await page.waitForSelector('[aria-label="Drafts"] [role="treeitem"] [data-drift-mark]');
    await page.waitForFunction(() => document.querySelector("[data-status-bar] [data-last-sync]")?.textContent?.startsWith("Last sync"));
    await shot(page, WEB, "home-desktop");
  });

  it("the draft workspace in Read, with a citation check on the result line", { timeout: SLOW }, async () => {
    await go(page, `#/drafts/dt-overview/staleness-chapter`, `${READ} h1`);
    await page.waitForSelector(`${READ} [data-citekey]`);
    await clickTool(page, "gate");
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
    await scrollToTop(page, "[data-step-palette]");
    await shot(page, WEB, "steps-palette-desktop");
    await page.click("[data-step-palette] [data-reset-guided]");
    await page.click("[data-step-palette] [data-palette-done]");
    await page.waitForFunction(() => !document.querySelector("[data-step-palette]"));
    await page.click(`${MENU} [data-menu-mode="guided"]`);
  });

  it("Prepare › Outline, a passage picked into the outline's cursor section", { timeout: SLOW }, async () => {
    await clearConsole(page);
    await go(page, `#/drafts/dt-overview/survey?step=outline`, "[data-from-headings]:not([disabled])");
    await clickIn(page, "[data-from-headings]");
    await confirmWrite(page);
    await logged(page, "chitragupta draft dossier skeleton");
    await clearConsole(page);
    await go(page, `#/drafts/dt-overview/survey?step=outline&section=${encodeURIComponent(SECOND)}`, "[data-section][aria-current]");
    await chooseOverview(page);
    await page.click("article[data-passage][aria-current] [data-pick]");
    await page.waitForFunction(() => document.querySelector("[data-outline-section]:has([data-section][aria-current])")?.textContent?.includes("1 pick"));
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
    await scrollToTop(page, VIEW);
    await shot(page, WEB, "report-desktop");
  });

  it("Draft › Render's files with the PDF in the viewer", { timeout: 4 * SLOW }, async () => {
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
  });

  it("Backup › Versions asking for a snapshot's label", { timeout: SLOW }, async () => {
    await go(page, `#/drafts/dt-overview/staleness-chapter?step=versions`, "[data-versions-snapshot]");
    await page.click("[data-versions-snapshot]");
    await page.waitForSelector('[data-confirm-write] input[name="label"]');
    await page.type('[data-confirm-write] input[name="label"]', "before the review");
    await page.waitForSelector("[data-confirm-write] [data-confirm-go]:not([disabled])");
    await shot(page, WEB, "snapshot-desktop");
    await confirmWrite(page);
    await logged(page, "chitragupta draft dossier snapshot");
  });

  it("the toolbar after Hand to agent, its Agent writes menu open", { timeout: SLOW }, async () => {
    await clearConsole(page);
    await go(page, `#/drafts/dt-overview/staleness-chapter`, `${TOOLBAR} :is([data-hand], [data-more])`);
    await clickTool(page, "hand");
    await textOf(page, "[data-agent-grant]", "Writes:");
    await page.waitForSelector("[data-agent-grant] [data-gate]");
    await page.locator("[data-agent-menu]").click();
    await page.waitForSelector("[data-take-back]");
    await shot(page, WEB, "agent-desktop");
    await page.keyboard.press("Escape");
  });

  it("Corpus › Ledger, Corpus › Find with details, and the reader with its draft selector", { timeout: SLOW }, async () => {
    await go(page, "#/corpus/ledger", '[data-results-grid] [role="row"][data-citekey]');
    await page.click('[data-results-grid] [role="row"][data-citekey="sample_dt_sync_2023"]');
    await page.waitForSelector("[data-split-second] button");
    await clearConsole(page);
    await shot(page, WEB, "corpus-ledger-desktop");
    await go(page, "#/corpus/search", 'input[aria-label="Find papers"]');
    await page.type('input[aria-label="Find papers"]', "digital twin");
    await page.keyboard.press("Enter");
    await logged(page, "Find: digital twin");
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

  it("the book's pipeline and command rows", { timeout: SLOW }, async () => {
    await go(page, `#/book/${BOOK}`, 'nav[aria-label="Book pipeline"] a');
    await clearConsole(page);
    await shot(page, WEB, "book-desktop");
  });

  it("the narrow layout, its console open on a gate run", { timeout: SLOW }, async () => {
    await size(page, NARROW, "narrow");
    await go(page, `#/drafts/dt-overview/staleness-chapter`, '[role="tab"]');
    await page.locator('[role="tab"]::-p-text(Draft)').click();
    await page.waitForSelector(`${READ} h1`, { visible: true });
    await clickTool(page, "gate");
    await logged(page, `$ chitragupta draft gate ${CHAPTER}`);
    if (await page.$('[data-console-toggle][aria-expanded="false"]')) await page.click("[data-console-toggle]");
    await page.waitForSelector('[data-console-toggle][aria-expanded="true"]');
    await shot(page, WEB, "console-narrow");
  });
});

describe.skipIf(!SHOTS)("the docs' Verbatim cards screenshot, on a copy of the sample project with copied sentences planted", () => {
  let app: App;

  beforeAll(async () => {
    app = await launchSample({ papers: PAPERS });
    plantCopiedSentencesAndAFiledRestatement(app.project);
    await openWide(app);
  }, SLOW);

  afterAll(() => app?.close());

  it("Edit view with copied and near-copied passages beside their lines", { timeout: SLOW }, async () => {
    const { page } = app;
    const edit = "[data-edit-side]";
    await go(page, "#/drafts/dt-overview/survey?mode=edit", `${edit} [data-verbatim-card]`);
    for (const type of ["Sources", "Style", "Coverage", "Uncited"]) await page.click(`${edit} [data-cards-head] [data-type-chip="${type}"]`);
    await waitUntilTheTextIsDrawnAndNoCheckIsRunning(page, edit);
    await page.$eval(`${edit} .cm-scroller`, (scroller) => (scroller.scrollTop = 535));
    await waitUntilUnpushedCardsAreLevel(page, edit);
    await shot(page, WEB, "verbatim-cards-desktop");
  });
});
