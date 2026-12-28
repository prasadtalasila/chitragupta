import { existsSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { ANOMALY, chooseTab, confirm, DOSSIER, edit, FACTORY, FIGURES, INTEROP, kept, open, PAPERS, plantFigures, plantUpkeep, pressText, said, SURVEY, words } from "./notes-kit";
import { smallTargets } from "./reads";

const SIZES = [[1440, "wide"], [1024, "medium"], [390, "narrow"]] as const;
const FLOW = '[data-figure="figures/flow"]';
const LOOK = 60_000;

async function atEach(page: Page): Promise<void> {
  for (const [width, tier] of SIZES) {
    await atWidth(page, width, tier);
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
  }
  expect(await smallTargets(page)).toEqual([]);
  await atWidth(page, 1440, "wide");
}

describe("Figures, Working notes and Upkeep on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it("says a draft has no figures, and draws the first one from a scaffold", async () => {
    await open(page, "step=figures&pane=draft", "[data-no-figures]");
    await atEach(page);
    await pressText(page, "[data-figures]", "New figure…");
    await page.type("[data-new-figure] input", "first");
    await page.select("[data-new-figure] select", "pipeline");
    await pressText(page, "[data-new-figure]", "Draw it…");
    await confirm(page);
    await page.waitForSelector('[data-figure="figures/first"]');
    expect(existsSync(join(app.project, FIGURES, "first.tex"))).toBe(true);
    expect(await words(page, '[data-figure="figures/first"]')).toContain("Not in the draft. To place it, put this in the text: <!-- figure: figures/first -->");
    expect(app.problems).toEqual([]);
  });

  it("lists the draft's figures, draws one's picture, and files the check on them", { timeout: 3 * LOOK }, async () => {
    app.expected.push("503 /api/figure/look");
    plantFigures(app);
    edit(app, `${FIGURES}/flow.tex`, (text) => text.replace(/%% cg-figstyle:begin[\s\S]*?cg-figstyle:end[^\n]*\n/, ""));
    await page.reload();
    await page.waitForSelector(FLOW);
    expect(await words(page, "[data-missing-figure]")).toContain("figures/lost The draft names this figure, and it has no file.");
    await pressText(page, FLOW, "Look");
    await page.waitForSelector(`${FLOW} img, ${FLOW} [role=alert]`, { timeout: LOOK });
    // CI has no LaTeX to draw it with, and says so.
    expect(await page.$$eval(`${FLOW} [role=alert]`, (found) => found.filter((each) => !each.textContent!.includes("lualatex")).length)).toBe(0);
    await page.waitForSelector("[data-check-run]");
    await page.click("[data-check-run]");
    await page.waitForFunction(() => document.querySelector("[data-check-said]")?.textContent?.includes("checked"), { timeout: LOOK });
    expect(existsSync(join(app.project, "content/review/dt-overview/survey.figure.md"))).toBe(true);
    await atEach(page);
    expect(app.problems).toEqual([]);
  });

  it("takes a picture away once the figure is another", { timeout: 2 * LOOK }, async () => {
    if ((await page.$(`${FLOW} img`)) === null) return;
    edit(app, `${FIGURES}/flow.tex`, (text) => text.replace("Intake", "Take in"));
    await page.reload();
    await page.waitForFunction((where) => [...document.querySelectorAll(`${where} button`)].some((each) => each.textContent === "Look"), {}, FLOW);
    expect(await page.$(`${FLOW} img`)).toBeNull();
    await pressText(page, FLOW, "Look");
    await page.waitForSelector(`${FLOW} img`, { timeout: LOOK });
    expect(app.problems).toEqual([]);
  });

  it("switches the figure conventions on, and reads the file", async () => {
    await pressText(page, "[data-conventions]", "Use figure conventions…");
    await confirm(page);
    await pressText(page, "[data-conventions]", "Read them");
    await page.waitForSelector("[data-conventions] [data-read]");
    expect(kept(app, `${DOSSIER}/scope.md`)).toContain("- figure-conventions: on");
    expect(app.problems).toEqual([]);
  });

  it("shows the evidence of the paper section by section, and reaches it from Render", async () => {
    await open(page, "step=working-notes&pane=draft", "[data-working-notes] [data-read]");
    await atEach(page);
    await chooseTab(page, "Evidence");
    await page.waitForSelector("[data-evidence-section]");
    await page.waitForSelector("[data-read-text] .draft-field");
    await atEach(page);
    await page.waitForSelector("[data-evidence-section]");
    await page.select("[data-evidence-section]", "2. Keeping the twin true");
    await page.waitForSelector("[data-section-evidence] .draft-field");
    const found = await words(page, "[data-section-evidence]");
    expect(found).toContain(FACTORY);
    expect(found).not.toContain(INTEROP);
    await atEach(page);
    expect(app.problems).toEqual([]);
  });

  it("gives the evidence of every section it offers, though the draft's headings have changed", async () => {
    edit(app, SURVEY, (text) => `${text.replace("## 2. Keeping the twin true", "## 2. Renamed since")}\n## References\n`);
    await open(page, "step=working-notes&tab=steering&pane=draft", "[data-working-notes] [data-read]");
    await chooseTab(page, "Evidence");
    await page.waitForSelector("[data-evidence-section]");
    const offered = await page.$$eval("[data-evidence-section] option", (found) => found.map((each) => (each as HTMLOptionElement).value).filter(Boolean));
    expect(offered).toContain("2. Keeping the twin true");
    expect(offered).not.toContain("References");
    for (const title of offered) {
      await page.select("[data-evidence-section]", title);
      await page.waitForFunction((part) => new URLSearchParams(location.hash.split("?")[1]).get("part") === part, {}, title);
      await page.waitForSelector("[data-section-evidence], [data-evidence-none], [data-evidence-problem]");
      expect(await page.$("[data-evidence-problem]")).toBeNull();
    }
    expect(app.problems).toEqual([]);
  });

  it("keeps unsaved steering notes while the section map is written from the draft", async () => {
    await open(page, "step=working-notes&tab=steering&mode=edit&pane=draft", ".cm-content");
    await page.click(".cm-content");
    await page.keyboard.type("MINE ");
    await chooseTab(page, "Sections");
    await atEach(page);
    await pressText(page, "[data-working-notes]", "Write it from the draft…");
    await pressText(page, "[data-working-notes]", "Replace it");
    await page.waitForFunction(() => document.querySelector("[data-replace-sections]") === null);
    await chooseTab(page, "Steering");
    await page.waitForFunction(() => document.querySelector(".cm-content")?.textContent?.includes("MINE"));
    await pressText(page, "[data-working-notes]", "Save");
    await page.waitForFunction(() => !document.querySelector("[data-working-notes] > [role=tablist]")?.textContent?.includes("unsaved"));
    expect(kept(app, `${DOSSIER}/steering.md`)).toContain("MINE ");
    expect(app.problems).toEqual([]);
  });

  it("says when there is nothing to keep up", async () => {
    await open(page, "step=upkeep&pane=draft", '[data-job="acronyms"]');
    expect(await said(page, "renames")).toBe("No recorded rename applies to this draft.");
    expect(await said(page, "unused")).toBe("Nothing to prune.");
    await atEach(page);
    expect(app.problems).toEqual([]);
  });

  it("finds what there is to do, and does it once it is confirmed", async () => {
    plantUpkeep(app);
    await page.reload();
    await page.waitForSelector('[data-job="acronyms"]');
    expect(await said(page, "unused")).toBe("evidence.md has notes on 1 paper the draft does not cite.");
    for (const job of ["corpus", "wording", "acronyms"]) {
      await pressText(page, `[data-job="${job}"]`, "Check");
      await page.waitForFunction((where) => document.querySelector(`${where} button`)?.textContent === "Check", {}, `[data-job="${job}"]`);
    }
    expect(await words(page, '[data-job="acronyms"]')).toContain("OLR: Override Log Review");
    await pressText(page, '[data-job="renames"]', "Show");
    await page.waitForSelector('[data-job="renames"] [data-job-line]');
    await atEach(page);
    await pressText(page, '[data-job="unused"]', "Prune…");
    await confirm(page);
    await page.waitForSelector('[data-job="unused"] [data-job-done]');
    expect(kept(app, `${DOSSIER}/evidence.md`)).not.toContain(INTEROP);
    await pressText(page, '[data-job="renames"]', "Apply…");
    await confirm(page);
    await page.waitForSelector('[data-job="renames"] [data-job-done]');
    expect(kept(app, SURVEY)).not.toContain(ANOMALY);
    expect(app.problems).toEqual([]);
  });
});
