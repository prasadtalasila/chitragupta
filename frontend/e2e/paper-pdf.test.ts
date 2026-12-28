import { readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { check, openedIn, OVERLAY, shiftClick, SURVEY } from "./citekey-kit";
import { OVERVIEW, PAPERS, SECOND } from "./docs-shots";
import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { drag, linesOf, openPdf, PARAGRAPHS, pdfOf, plantThePdf, saysOfChoice } from "./pdf-kit";
import { PHONE } from "./popup-kit";

const READER = '[data-pane="paper"]';
const POPUP = "[data-detail-popup]";
const STEP = "[data-step-view]";
const OUTLINE = `#/drafts/dt-overview/survey?step=outline&retrieval=open&section=${encodeURIComponent(SECOND)}`;
const MD = ["# Survey", "", `## ${SECOND}`, "", "brief: keep it true", ""].join("\n");

async function go(page: Page, hash: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
}

function buttons(page: Page, scope: string): Promise<[string, boolean][]> {
  return page.$$eval(`${scope} button`, (found) =>
    found
      .map((button) => [button.textContent!.trim(), button.getAttribute("aria-disabled") !== "true"] as [string, boolean])
      .filter(([name]) => name === "Ask agent" || name.startsWith("Pick")),
  );
}

async function starting(page: Page, scope: string, words: string) {
  await linesOf(page, scope, 4);
  await page.evaluate((where, start) => [...document.querySelectorAll(`${where} [data-text-layer] span`)].find((span) => span.textContent!.trim().startsWith(start))!.scrollIntoView({ block: "center" }), scope, words);
  const lines = await linesOf(page, scope, 4);
  return lines.find((line) => line.words.startsWith(words))!;
}

async function choosePaper(page: Page): Promise<void> {
  await go(page, OUTLINE);
  await page.locator('[data-retrieval-tab="paper"]').click();
  await page.type('[aria-label="Find a paper"]', OVERVIEW);
  await page.locator(`[data-choose-paper][data-citekey="${OVERVIEW}"]`).click();
}

describe("a paper's actual PDF, on a copy of the sample project", () => {
  let app: App;
  let page: Page;
  let outline: string;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    plantThePdf(app.project);
    outline = join(app.project, "content", "dossiers", "dt-overview", "survey", "outline.md");
    writeFileSync(outline, MD);
    check(app, SURVEY);
    await atWidth(page, 1440, "wide");
  });

  afterAll(() => app?.close());

  it("shows on the paper's page, and its text can be selected and asked about", async () => {
    await go(page, `#/paper/${OVERVIEW}`);
    await openPdf(page, READER);
    expect(await buttons(page, READER)).toEqual([["Pick", false], ["Ask agent", false]]);
    await saysOfChoice(page, READER, "Select text in the PDF first");
    const line = await starting(page, READER, "A digital twin is a virtual");
    expect(await drag(page, line)).toContain("virtual representation of a physical");
    await saysOfChoice(page, READER, "Matches passage 2 of 5, page 1");
    await page.locator(`${READER} ::-p-text(Ask agent)`).click();
    await page.waitForFunction(() => (document.querySelector("#agent-prompt") as HTMLTextAreaElement).value.includes("> A digital twin is a virtual representation"));
    expect(await seriousViolations(page, READER)).toEqual([]);
    expect(app.problems).toEqual([]);
  });

  it("picks the whole paragraph into the outline's section, the selection kept while Pick is pressed", async () => {
    await choosePaper(page);
    await openPdf(page, STEP);
    const line = await starting(page, STEP, "A digital twin is a virtual");
    await drag(page, line);
    await saysOfChoice(page, STEP, "Matches passage 2 of 5, page 1");
    expect(await buttons(page, STEP)).toEqual([[`Pick → ${SECOND}`, true], ["Ask agent", true]]);
    await page.locator(`${STEP} ::-p-text(Pick → ${SECOND})`).click();
    await page.waitForSelector(`${STEP} [data-picked]`);
    expect(readFileSync(outline, "utf8")).toContain(PARAGRAPHS[1]![2]);
  });

  it("greys out Pick and Ask agent for text of two paragraphs, and for text no paragraph holds", async () => {
    await starting(page, STEP, "A digital twin is a virtual");
    const lines = await linesOf(page, STEP, 4);
    const from = (words: string) => lines.find((line) => line.words.startsWith(words))!;
    await drag(page, from("A digital twin is a virtual"), from("We distinguish three"));
    await saysOfChoice(page, STEP, "Select text inside one paragraph");
    expect(await buttons(page, STEP)).toEqual([[`Pick → ${SECOND}`, false], ["Ask agent", false]]);
    const title = await starting(page, STEP, "Digital Twins: Definitions");
    await drag(page, title);
    await saysOfChoice(page, STEP, "This text is not in the parsed paper: copy only");
    expect(await buttons(page, STEP)).toEqual([[`Pick → ${SECOND}`, false], ["Ask agent", false]]);
  });

  it("finds the same paragraph at another zoom, and on another page", async () => {
    await page.locator(`${STEP} [aria-label="Zoom in"]`).click();
    await page.waitForSelector(`${STEP} [data-text-layer] span`);
    await drag(page, await starting(page, STEP, "A digital twin is a virtual"));
    await saysOfChoice(page, STEP, "Matches passage 2 of 5, page 1");
    await page.locator(`${STEP} [aria-label="Next page"]`).click();
    await saysOfChoice(page, STEP, "Select text in the PDF first");
    await page.locator(`${STEP} ::-p-text(Fit width)`).click();
    await drag(page, await starting(page, STEP, "Fidelity is not free"));
    await saysOfChoice(page, STEP, "Matches passage 5 of 5, page 2");
  });

  it("opens a card's paper with the cited passage outlined around its own words", async () => {
    await openedIn(page, SURVEY, "read");
    await shiftClick(page, { line: 14 });
    await page.waitForSelector(`${OVERLAY} [data-matched]`);
    await openPdf(page, OVERLAY);
    await page.waitForSelector(`${OVERLAY} [data-cited]`);
    const line = await starting(page, OVERLAY, "The distinction matters");
    const box = await page.$eval(`${OVERLAY} [data-cited]`, (found) => found.getBoundingClientRect().toJSON() as DOMRect);
    expect([line.middle > box.top, line.middle < box.bottom, line.left > box.left - 3, line.right < box.right + 3]).toEqual([true, true, true, true]);
    expect(await seriousViolations(page, OVERLAY)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction((overlay) => !document.querySelector(overlay), {}, OVERLAY);
  });

  it("fits a phone in the papers popup, with no sideways scroll", async () => {
    await atWidth(page, PHONE.width, "narrow");
    await go(page, `#/corpus/ledger?sel=${OVERVIEW}&view=detail&read=${OVERVIEW}`);
    await openPdf(page, POPUP);
    expect(await hasHorizontalScroll(page)).toBe(false);
    await drag(page, await starting(page, POPUP, "A digital twin is a virtual"));
    await saysOfChoice(page, POPUP, "Matches passage 2 of 5, page 1");
    expect(await seriousViolations(page, POPUP)).toEqual([]);
    await atWidth(page, 1440, "wide");
  });

  it("is greyed out, with the reason, once the file is moved away", async () => {
    renameSync(pdfOf(app.project), `${pdfOf(app.project)}.moved`);
    await go(page, `#/paper/${OVERVIEW}`);
    await page.reload();
    await page.waitForFunction((where) => document.querySelector(`${where} [data-no-pdf]`)?.textContent === "The PDF is no longer where it was at the last sync.", {}, READER);
    expect(await page.$eval(`${READER} [data-view-switch] [role="tab"]:last-child`, (tab) => tab.getAttribute("aria-disabled"))).toBe("true");
    expect(app.problems).toEqual([]);
  });
});
