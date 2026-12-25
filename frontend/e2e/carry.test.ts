import { appendFileSync, cpSync, existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { ElementHandle, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch, seriousViolations, textOf } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"];
const SURVEY = "content/drafts/dt-overview/survey.md";
const CHAPTER = "content/drafts/dt-overview/staleness-chapter.md";
const CARRIES = "content/dossiers/dt-overview/staleness-chapter/carries";
const ONE = "1. Introduction";
const OVERVIEW = "sample_dt_overview_2024";
const FIGURE = "<!-- figure: figures/sync-loop -->\nThe synchronisation loop of a twin.\n";
const READ = "[data-read]";
const DIALOG = "[data-carry-dialog]";

function extend(project: string): void {
  const survey = join(project, SURVEY);
  writeFileSync(survey, readFileSync(survey, "utf8").replace("## 2. Keeping the twin true", `${FIGURE}\n## 2. Keeping the twin true`));
  const chapter = join(project, CHAPTER);
  writeFileSync(chapter, readFileSync(chapter, "utf8").replace("## 3.2 Definitions", `${FIGURE}\n## 3.2 Definitions`));
  const figures = join(project, "content", "drafts", "dt-overview", "figures");
  mkdirSync(figures, { recursive: true });
  writeFileSync(join(figures, "sync-loop.tex"), "\\begin{tikzpicture}\\end{tikzpicture}\n");
  writeFileSync(join(figures, "sync-loop.txt"), "[asset] <-> [twin]\n");
  appendFileSync(join(project, "content", "dossiers", "dt-overview", "staleness-chapter", "rejected.md"), `| \`${OVERVIEW}\` | staleness budgets | a survey of the field, not about staleness |\n`);
}

async function open(page: Page, key: string, query = ""): Promise<void> {
  await page.evaluate((hash) => (location.hash = hash), `#/drafts/${key}${query}`);
  await page.waitForSelector('[role="toolbar"][aria-label="Draft"] :is([data-carry], [data-more])');
}

function headingNamed(page: Page, title: string) {
  return page.waitForFunction((where, text) => [...document.querySelectorAll(`${where} > h2`)].find((found) => found.textContent === text), {}, READ, title);
}

function editLine(page: Page, start: string) {
  return page.waitForFunction((text) => [...document.querySelectorAll("[data-edit-side] .cm-content .cm-line")].find((found) => found.textContent!.startsWith(text)), {}, start);
}

describe("carrying a section between drafts, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    extend(app.project);
  });

  afterAll(() => app?.close());

  it("keeps a section's carry at the text's right edge with the Source cards shown and hidden", async () => {
    await open(page, "dt-overview/survey");
    for (const shown of [true, false]) {
      if (shown) await (await page.waitForSelector("[data-read-side] [data-cards-strip]", { timeout: 60_000 }))!.click();
      else await page.click("[data-read-side] [data-cards-hide]");
      await page.waitForFunction((want) => Boolean(document.querySelector("[data-read-side] [data-cards]")) === want, {}, shown);
      const heading = await headingNamed(page, ONE);
      await heading.asElement()!.evaluate((found) => (found as HTMLElement).focus());
      await page.waitForSelector("[data-heading-carry] button");
      const { carry, text } = await page.$eval("[data-heading-carry]", (found) => ({ carry: found.getBoundingClientRect().right, text: document.querySelector("[data-read]")!.getBoundingClientRect().right }));
      expect(carry).toBeLessThanOrEqual(text);
      expect(text - carry).toBeLessThan(40);
    }
  });

  it("offers a section's carry beside its focused heading, outside the Read pane's own blocks", async () => {
    await open(page, "dt-overview/survey");
    const heading = await headingNamed(page, ONE);
    await heading.asElement()!.evaluate((found) => (found as HTMLElement).focus());
    await page.waitForSelector("[data-heading-carry] button");
    expect(await page.$eval("[data-heading-carry]", (found) => found.closest("[data-read]") === null)).toBe(true);
    await page.keyboard.press("Tab");
    expect(await page.evaluate(() => document.activeElement?.getAttribute("aria-label"))).toBe(`Carry the section “${ONE}”`);
    await page.keyboard.press("Enter");
    await page.waitForSelector("[data-heading-menu] [data-carry-copy]");
    expect(await page.$$eval("[data-heading-menu] button", (found) => found.map((button) => button.textContent))).toEqual(["Copy section to another draft…", "Move section to another draft…"]);
  });

  it("chooses the target and a gap between its headings, with the drafts a carry cannot reach disabled and saying why", async () => {
    await page.click("[data-heading-menu] [data-carry-copy]");
    await page.waitForSelector(`${DIALOG} [data-target-row]`);
    const rows = await page.$$eval(`${DIALOG} [data-target-row]`, (found) => found.map((row) => [row.textContent!.replace(/\s+/g, " ").trim(), (row.querySelector("input") as HTMLInputElement).disabled]));
    expect(rows[0]).toEqual([expect.stringMatching(/^dt-overview\/staleness-chapter\.md\s*textbook-chapter/), false]);
    expect(await page.$eval(`${DIALOG} [data-ineligible-group]`, (found) => [found.hasAttribute("open"), found.textContent])).toEqual([false, expect.stringContaining("is not a Markdown draft")]);
    await page.click(`${DIALOG} input[value="before:3.2 Definitions"]`);
    await page.click(`${DIALOG} [data-carry-next]`);
  });

  it("asks only the choice that arises, with its safe default already taken", async () => {
    await page.waitForSelector(`${DIALOG}[data-step="choices"] [data-choice]`);
    expect(await page.$$eval(`${DIALOG} [data-choice]`, (found) => found.map((choice) => choice.getAttribute("data-flag")))).toEqual(["on_duplicate_figure"]);
    expect(await page.$eval(`${DIALOG} [data-choice] input[value="drop"]`, (found) => (found as HTMLInputElement).checked)).toBe(true);
    await page.click(`${DIALOG} [data-carry-next]`);
  });

  it("reviews what travels: the text, the figure's .txt twin, the reopened paper, the dossier writes and the gate", async () => {
    await page.waitForSelector(`${DIALOG}[data-step="review"] [data-twin]`);
    expect(await textOf(page, `${DIALOG} [data-twin]`, "[asset]")).toContain("[asset] <-> [twin]");
    expect(await page.$eval(`${DIALOG} [data-review="text"]`, (found) => found.textContent)).toContain(`## ${ONE}`);
    expect(await page.$eval(`${DIALOG} [data-review="citations"]`, (found) => found.textContent)).toMatch(new RegExp(`${OVERVIEW}\\s*rejected in the target`));
    expect(await page.$eval(`${DIALOG} [data-review="writes"]`, (found) => found.textContent)).toContain("The target is snapshotted first");
    expect(await page.$eval(`${DIALOG} [data-review="checks"]`, (found) => found.textContent)).toContain("The citation check passes");
    expect(await page.$eval(`${DIALOG} [data-where]`, (found) => found.textContent)).toBe("Copy to staleness-chapter.md, before “3.2 Definitions”");
    expect(await seriousViolations(page)).toEqual([]);
    await page.click(`${DIALOG} [data-carry-apply]`);
  });

  it("opens the target on the carried section with Undo, the carried chip and the command in the console", async () => {
    await page.waitForSelector("[data-carry-banner] [data-carry-undo]");
    expect(await page.evaluate(() => decodeURIComponent(location.hash))).toContain("#/drafts/dt-overview/staleness-chapter");
    expect(await page.$eval("[data-carry-banner]", (found) => found.textContent)).toContain(`Copied “${ONE}” from survey.md.`);
    await page.waitForSelector("[data-carried-chip]");
    await textOf(page, "[data-console-log]", `$ chitragupta draft carry ${SURVEY} ${CHAPTER} --section '${ONE}' --before '3.2 Definitions' --apply`);
    expect(readFileSync(join(app.project, CHAPTER), "utf8")).toMatch(new RegExp(`## ${ONE}[^]*## 3\\.2 Definitions`));
    expect(readdirSync(join(app.project, CARRIES))).toHaveLength(1);
  });

  it("lists the carry on the Carries step with its files and audit, and undoes it there", async () => {
    await page.click("[data-carry-banner] [data-carry-changes]");
    await page.waitForSelector("[data-carries-panel] [data-row-undo]");
    expect(await page.$eval("[data-carry-audit]", (found) => found.textContent)).toContain(OVERVIEW);
    expect(await page.$eval("[data-carry-files]", (found) => found.textContent)).toContain("✓ unchanged since");
    await page.click("[data-carries-panel] [data-row-undo]");
    await page.waitForSelector("[data-carries-empty]");
    await textOf(page, "[data-console-log]", "webapp: undo carry");
    expect(readFileSync(join(app.project, CHAPTER), "utf8")).not.toContain(ONE);
    expect(existsSync(join(app.project, CARRIES)) && readdirSync(join(app.project, CARRIES))).toEqual([]);
  });

  it("carries the whole blocks an Edit-mode selection touches, leaving the selection as it was", async () => {
    await page.setViewport({ width: 1440, height: 1800 });
    await open(page, "dt-overview/survey", "?mode=edit");
    const first = await editLine(page, "A twin is only");
    await (first.asElement() as ElementHandle<Element>).click();
    await editLine(page, "Trust is behavioural");
    const selected = await page.$eval("[data-edit-side] .cm-content", (content) => {
      const lines = [...content.querySelectorAll(".cm-line")];
      const start = lines.find((line) => line.textContent!.startsWith("A twin is only"))!.firstChild!;
      const end = lines.find((line) => line.textContent!.startsWith("Trust is behavioural"))!.firstChild!;
      document.getSelection()!.setBaseAndExtent(start, 10, end, 9);
      return document.getSelection()!.toString();
    });
    await textOf(page, "[data-selection-bar] [data-selection-count]", "selected");
    expect(await page.$eval("[data-selection-count]", (found) => found.textContent)).toBe("2 blocks selected");
    await page.click("[data-selection-bar] [data-carry-copy]");
    expect(await page.evaluate(() => document.getSelection()!.toString())).toBe(selected);
    await page.waitForSelector(`${DIALOG} [data-carry-next]:not([disabled])`);
    expect(await page.$eval(DIALOG, (found) => found.textContent)).toContain("From survey.md: lines 25–34.");
    await page.click(`${DIALOG} [data-carry-next]`);
    await page.waitForSelector(`${DIALOG}[data-step="review"] [data-snapped]`);
    const text = await page.$eval(`${DIALOG} [data-review="text"] pre`, (found) => found.textContent!);
    expect([text.startsWith("A twin is only"), text.trimEnd().endsWith("[@sample_dt_factory_2022].")]).toEqual([true, true]);
    await page.keyboard.press("Escape");
    await page.waitForFunction((where) => !document.querySelector(where), {}, DIALOG);
    await page.setViewport({ width: 1440, height: 900 });
  });

  it("lists a book's chapters with their state and shows the Book panel on the review step", async () => {
    cpSync(join(app.project, "content", "dossiers", "dt-overview", "staleness-chapter"), join(app.project, "content", "dossiers", "twin-basics", "ch-staleness"), { recursive: true });
    await open(page, "dt-overview/survey");
    const heading = await headingNamed(page, ONE);
    await heading.asElement()!.evaluate((found) => (found as HTMLElement).focus());
    await page.waitForSelector("[data-heading-carry] button");
    await page.keyboard.press("Tab");
    await page.keyboard.press("Enter");
    await page.click("[data-heading-menu] [data-carry-copy]");
    await page.waitForSelector(`${DIALOG} [data-book-group]`);
    expect(await page.$eval(`${DIALOG} [data-book-group]`, (found) => found.textContent)).toContain("twin-basics");
    const row = await page.$eval(`${DIALOG} input[value="content/drafts/twin-basics/ch-staleness.md"]`, (found) => found.closest("[data-target-row]")!.textContent!);
    expect(row).toMatch(/ch-staleness\.md[^]*(accepted|drafted|unwritten|stale)/);
    await page.click(`${DIALOG} input[value="content/drafts/twin-basics/ch-staleness.md"]`);
    await page.click(`${DIALOG} [data-carry-next]`);
    await page.waitForSelector(`${DIALOG}[data-step="review"] [data-review="book"]`);
    expect(await page.$eval(`${DIALOG} [data-review="book"]`, (found) => found.textContent)).toContain("Chapter state");
    expect(await seriousViolations(page)).toEqual([]);
    await page.click(`${DIALOG} [data-add-to-spec]`);
    await page.waitForFunction((where) => (document.querySelector(`${where} [data-add-to-spec]`) as HTMLInputElement | null)?.checked === true, {}, DIALOG);
    await page.click(`${DIALOG} [data-book-stage][data-stage="chapters"]`);
    await page.waitForFunction(() => location.hash.startsWith("#/book/content/drafts/twin-basics?stop=chapters&unit=ch-staleness"));
    await page.waitForFunction((where) => !document.querySelector(where), {}, DIALOG);
  });

  it("keeps a heading's carry button in view without a hover on the narrow tier, and pins the selection bar to the bottom", async () => {
    await atWidth(page, 375, "narrow");
    await open(page, "dt-overview/survey", "?pane=draft");
    await page.waitForSelector("[data-heading-carry] button");
    await page.$eval(READ, (root) => {
      const paragraphs = root.querySelectorAll(":scope > p");
      document.getSelection()!.setBaseAndExtent(paragraphs[0]!.firstChild!, 3, paragraphs[1]!.firstChild!, 3);
    });
    await page.waitForSelector("[data-selection-bar]");
    const [bar, panel] = await page.$eval("[data-selection-bar]", (found) => [found.getBoundingClientRect().bottom, found.closest("[data-document]")!.getBoundingClientRect().bottom]);
    expect(panel! - bar!).toBeLessThan(16);
    expect(await page.$eval("[data-selection-count]", (found) => found.textContent)).toBe("2 blocks selected");
    expect(app.problems).toEqual([]);
  });
});
