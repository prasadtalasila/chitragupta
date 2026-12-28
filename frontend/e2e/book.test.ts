import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { type Built, type Chapter, PRIMARY, type Pipeline, VOCABULARY, WORDS } from "./book-kit";
import { cliJson, projectState, smallTargets } from "./reads";

const BOOK = "content/drafts/twin-basics";
const SUBWAY = 'nav[aria-label="Book pipeline"]';
const SCREENSHOTS = process.env.E2E_SCREENSHOTS;

async function drawn(page: Page): Promise<string[]> {
  return page.$$eval(`${SUBWAY} a`, (links) => links.map((link) => (link.textContent ?? "").replace(/\s+/g, " ").trim().slice(1)));
}

describe("the book, on a copy of the sample project", () => {
  let app: App;
  let page: Page;
  let before: string;

  beforeAll(async () => {
    app = await launch({ sample: true, start: `#/book/${BOOK}` });
    page = app.page;
    await page.waitForSelector(`${SUBWAY} a`);
    before = projectState(app.project);
  });

  afterAll(() => app?.close());

  it.each([
    [1440, "wide"],
    [1024, "medium"],
    [375, "narrow"],
  ] as const)("draws the book at %ipx with no horizontal scroll", async (width, tier) => {
    await atWidth(page, width, tier);
    if (SCREENSHOTS) await page.screenshot({ path: `${SCREENSHOTS}/book-${width}.png` });
    if (tier === "medium") expect(await page.$('nav[aria-label="Book pipeline, dots"]')).not.toBeNull();
    else expect(await page.$(SUBWAY)).not.toBeNull();
    expect(await hasHorizontalScroll(page)).toBe(false);
  });

  it("draws each stage as spec status --pipeline reports it, and the chapters as unit status does", async () => {
    await atWidth(page, 1440, "wide");
    const pipeline = cliJson<Pipeline>(app.project, ["chitragupta.draft", "spec", "status", BOOK, "--pipeline"]);
    const units = cliJson<{ chapters: Chapter[] }>(app.project, ["chitragupta.draft", "unit", "status", BOOK]);
    expect(units.chapters).toEqual(pipeline.units.chapters);
    const stop = (id: string) => pipeline.stops.find((found) => found.id === id)!;
    const outline = stop("spec").state === "problems" ? stop("spec") : stop("signoff_1");
    const expected = [
      `Outline, ${WORDS[outline.state]}`,
      `Chapters, ${WORDS[stop("chapters").state]}`,
      `Assemble, ${WORDS[stop("assemble").state]}`,
      `Read, ${WORDS[["assembled", "stale"].includes(stop("assemble").state) ? stop("assemble").state : "pending"]}`,
    ];
    expect(pipeline.stops.map((found) => found.id)).toEqual(["spec", "signoff_1", "chapters", "assemble", "signoff_2"]);
    expect(await drawn(page)).toEqual(expected);
    const current = await page.$eval(`${SUBWAY} [aria-current="step"]`, (link) => link.textContent ?? "");
    const stage = ["spec", "signoff_1"].includes(pipeline.current) ? "Outline" : pipeline.current === "chapters" ? "Chapters" : pipeline.current === "assemble" ? "Assemble" : "Read";
    expect(current).toContain(stage);
  });

  it("draws the chapters by part as unit status reports them, one button each, and no path", async () => {
    await page.locator(`${SUBWAY} a::-p-text(Chapters)`).click();
    await page.waitForSelector("[data-chapters] [data-chapter]");
    const units = cliJson<{ chapters: Chapter[] }>(app.project, ["chitragupta.draft", "unit", "status", BOOK]);
    const drawn = await page.$$eval("[data-chapter]", (rows) => rows.map((found) => ({ id: found.getAttribute("data-chapter"), primary: found.querySelector("[data-primary]")?.textContent?.trim(), part: found.closest("[data-part]")?.querySelector("th")?.textContent ?? "" })));
    expect(drawn.map(({ id, primary }) => ({ id, primary }))).toEqual(units.chapters.map((chapter) => ({ id: chapter.id, primary: PRIMARY[chapter.state] })));
    for (const [index, chapter] of units.chapters.entries()) expect(drawn[index]!.part).toContain(chapter.part_title);
    expect(await page.$eval("[data-chapters]", (found) => found.textContent ?? "")).not.toContain("content/drafts");
    expect(await page.$('[role="dialog"][data-state="open"]')).toBeNull();
  });

  it("gates every chapter and prints the lines in the paper, relative to the book", async () => {
    await page.click("[data-book-gate]");
    await page.waitForSelector("[data-book-result]");
    expect(await page.$eval("[data-book-result]", (found) => found.textContent ?? "")).toContain("Citations: all chapters");
    expect(await page.$('[role="dialog"][data-state="open"]')).toBeNull();
    await page.waitForFunction(() => document.querySelector('[role="log"]')?.textContent?.includes("draft gate"));
  });

  it("opens an accepted chapter's rendered file in an overlay that Esc closes, with no serious axe violation", async () => {
    const accepted = (await page.$$eval("[data-chapter]", (rows) => rows.filter((found) => found.querySelector("[data-primary]")?.textContent?.trim() === "Open").map((found) => found.getAttribute("data-chapter"))))[0];
    await page.click(`[data-chapter="${accepted}"] [data-primary]`);
    await page.waitForSelector("[data-chapter-overlay] [data-render-view]");
    await page.locator("[data-chapter-overlay] [data-rerender]").click();
    await page.locator('[data-choice="customize"]').click();
    await page.waitForFunction(() => document.activeElement?.matches("[data-chapter-overlay] [data-render-form] input"));
    await page.locator("[data-chapter-overlay] [data-render-cancel]").click();
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector("[data-chapter-overlay]"));
  });

  it("fills the agent's prompt from the unit contract when Write… is pressed, and sends nothing", async () => {
    await page.click('[data-chapter="ch-vocabulary"] [data-primary]');
    await page.waitForFunction(() => (document.querySelector("#agent-prompt") as HTMLTextAreaElement | null)?.value.includes("Write “Vocabulary and levels of integration” (unit ch-vocabulary)"));
  });

  it("offers Accept selected only for chapters that can be accepted, and asks before it writes", async () => {
    await page.click('[data-chapter="ch-vocabulary"] input[type="checkbox"]');
    await page.waitForSelector("[data-bulk]");
    expect(await page.$eval("[data-bulk-accept]", (button) => button.hasAttribute("disabled"))).toBe(true);
    await page.click('[data-chapter="ch-vocabulary"] input[type="checkbox"]');
  });

  it("says on Assemble what must hold, leads to the stage that comes first, and keeps Assemble off", async () => {
    await page.locator(`${SUBWAY} a::-p-text(Assemble)`).click();
    await page.waitForSelector("[data-assemble] [data-check]");
    const checks = await page.$$eval("[data-check]", (rows) => rows.map((row) => [row.getAttribute("data-check"), row.getAttribute("data-ok")]));
    expect(checks).toEqual([["outline", "true"], ["chapters", "false"], ["author", "false"]]);
    expect(await page.$("[data-before] a")).toBeNull();
    expect(await page.$eval("[data-assemble] [data-next]", (found) => found.textContent)).toContain("accept every chapter before assembling; 1 Vocabulary and levels of integration is not written yet.");
    expect(await page.$eval("[data-assemble] [data-next] a", (link) => link.getAttribute("href"))).toBe(`#/book/${BOOK}?stop=chapters`);
    expect(await page.$eval("[data-assemble-start]", (button) => button.hasAttribute("disabled"))).toBe(true);
    expect(await page.$eval("[data-assemble]", (found) => found.textContent ?? "")).not.toContain("content/rendered");
  });

  it("runs Assemble's registry check from its row, filling in the book, and prints it to the console", async () => {
    await page.click('[data-pane="stop"] details summary');
    expect(await page.$$eval('[data-pane="stop"] [data-run]', (buttons) => buttons.map((button) => button.textContent))).toEqual([
      "Build",
      "Build the back matter",
      "Build the index",
      "Check",
      "Excerpt",
    ]);
    await page.click('[data-pane="stop"] [data-run="GET /api/draft/registry/check"]');
    await page.waitForFunction(() => document.querySelector('[role="log"]')?.textContent?.includes(`draft registry check`), { timeout: 60_000 });
    expect(await page.$('[data-pane="stop"] [data-field="book"]')).toBeNull();
    expect(await page.$eval('[role="log"]', (log) => log.textContent ?? "")).not.toContain("--book");
  });

  it("reads spec.md and its diff from the core, and prints an align check in the paper", async () => {
    await page.locator(`${SUBWAY} a::-p-text(Outline)`).click();
    await page.waitForSelector('[data-paper] pre');
    const shown = cliJson<{ text: string; diff: string[] | null }>(app.project, ["chitragupta.draft", "spec", "show", BOOK, "--text"]);
    expect(await page.$eval("[data-paper] pre", (found) => found.textContent)).toBe(shown.text);
    expect(await page.$eval('[data-action="sign-outline"]', (button) => button.hasAttribute("disabled"))).toBe(false);
    await page.locator('[data-paper] [role="tab"]::-p-text(Diff since sign-off)').click();
    await page.waitForSelector("[data-paper] pre, [data-paper] [role=status]");
    await page.click('[data-action="align"]');
    await page.waitForSelector("[data-outline-result]");
    expect(await page.$eval("[data-outline-result]", (found) => found.textContent ?? "")).toContain("Align check");
    expect(await page.$('[role="dialog"][data-state="open"]')).toBeNull();
  });

  it("opens a stop's panel in a bottom sheet at 375px, with 44px targets", async () => {
    await atWidth(page, 375, "narrow");
    expect(await smallTargets(page)).toEqual([]);
    await page.locator(`${SUBWAY} a::-p-text(Chapters)`).click();
    await page.waitForSelector('[role="dialog"][data-state="open"] [data-chapter]');
    expect(await smallTargets(page)).toEqual([]);
    expect(await seriousViolations(page)).toEqual([]);
    expect(await hasHorizontalScroll(page)).toBe(false);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));
    await page.locator(`${SUBWAY} a::-p-text(Assemble)`).click();
    await page.waitForSelector('[role="dialog"][data-state="open"] [data-assemble]');
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));
    await atWidth(page, 1440, "wide");
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation in the %s theme", async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await page.waitForSelector(`${SUBWAY} a`);
    for (const [width, tier] of [[1440, "wide"], [1024, "medium"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      expect(await seriousViolations(page)).toEqual([]);
    }
    await atWidth(page, 1440, "wide");
  });

  it("wrote nothing in the project", () => {
    expect(projectState(app.project)).toBe(before);
  });
});

describe("assembling the book from the page", () => {
  let app: App;
  let page: Page;
  let outline: string;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: [], start: `#/book/${BOOK}?stop=assemble` });
    page = app.page;
    const drafts = join(app.project, BOOK);
    writeFileSync(join(drafts, "ch-vocabulary.md"), VOCABULARY);
    cliJson(app.project, ["chitragupta.draft", "spec", "sign", BOOK]);
    for (const unit of ["ch-vocabulary", "ch-staleness"]) cliJson(app.project, ["chitragupta.draft", "unit", "accept", BOOK, unit]);
    outline = readFileSync(join(app.project, "content", "specs", "twin-basics", "spec.md"), "utf8");
    await page.reload();
    await page.waitForSelector("[data-assemble] [data-check]");
  });

  afterAll(() => app?.close());

  it("holds Assemble back for want of nothing but the author, which only the dialog can name", async () => {
    const checks = await page.$$eval("[data-check]", (rows) => rows.map((row) => [row.getAttribute("data-check"), row.getAttribute("data-ok")]));
    expect(checks).toEqual([["outline", "true"], ["chapters", "true"], ["author", "false"]]);
    expect(await page.$eval("[data-assemble-start]", (button) => button.hasAttribute("disabled"))).toBe(false);
  });

  it("asks once, runs the assembly as a job, and shows what `draft book status` says of it", async () => {
    await page.click("[data-assemble-start]");
    await page.waitForSelector("[data-assemble-dialog]");
    expect(await page.$eval("[data-assemble-confirm]", (button) => button.hasAttribute("disabled"))).toBe(true);
    await page.type('[data-assemble-dialog] input[name="author"]', "E2E Author");
    await page.click('[data-assemble-dialog] input[name="pdf"]');
    await page.click("[data-assemble-confirm]");
    await page.waitForSelector("[data-running]");
    await page.waitForSelector("[data-done], [data-stopped]", { timeout: 120_000 });
    const status = cliJson<Built>(app.project, ["chitragupta.draft", "book", "status", BOOK]).assembly!;
    expect(status.options).toMatchObject({ author: "E2E Author", pdf: false });
    expect((await page.$("[data-done]")) !== null).toBe(status.state === "done");
    const found = await page.$eval("[data-book-result]", (result) => result.textContent ?? "");
    for (const step of status.steps.filter((each) => each.state !== "pending")) expect(found).toContain(step.title);
    expect(await page.$eval('[role="log"]', (log) => log.textContent ?? "")).toContain("draft book assemble");
  });

  it("lists the files it built by name, as the command does, and no path", async () => {
    const status = cliJson<Built>(app.project, ["chitragupta.draft", "book", "status", BOOK]).assembly!;
    if (await page.$("[data-done]")) {
      const listed = await page.$$eval("[data-files] dd span:first-child", (names) => names.map((name) => name.textContent ?? ""));
      expect(listed.sort()).toEqual(status.files.map((file) => file.path).sort());
      expect(await page.$eval("[data-files]", (files) => files.textContent ?? "")).not.toContain("content/");
    } else {
      const steps = await page.$$eval("[data-step]", (rows) => rows.map((row) => [row.getAttribute("data-step"), row.getAttribute("data-state")]));
      expect(steps).toEqual(status.steps.map((step) => [step.id, step.state]));
    }
  });

  it("asks of the assembled book whether every cited paper reached it", async () => {
    if (!(await page.$("[data-book-union]"))) return expect(await page.$("[data-done]")).toBeNull();
    await page.click("[data-book-union] summary");
    await page.locator("[data-book-union] ::-p-text(Check the book)").click();
    await page.waitForFunction(() => document.querySelector("[data-book-union] [data-run-file]")?.textContent?.includes("What was read"));
    expect([existsSync(join(app.project, "content/review/twin-basics/book.union.md")), await seriousViolations(page)]).toEqual([true, []]);
  });

  it("reads what it built on Read: the chapters and formats `draft book status` lists, named without a path, and no sign-off", async () => {
    const status = cliJson<Built>(app.project, ["chitragupta.draft", "book", "status", BOOK]).assembly!;
    await page.locator(`${SUBWAY} a::-p-text(Read)`).click();
    await page.waitForSelector("[data-read] :is([data-show], [data-unfinished], [data-empty])");
    if (status.chapters.length === 0) {
      expect(await page.$("[data-unfinished], [data-empty]")).not.toBeNull();
      return;
    }
    const options = await page.$$eval("[data-show] option", (found) => found.map((option) => (option as HTMLOptionElement).value));
    const book = status.files.some((file) => file.path === "book.pdf" || file.path === "book.tex") ? ["book"] : [];
    expect(options).toEqual([...book, ...status.chapters.map((chapter) => chapter.id)]);
    const offered = async () => page.$$eval("[data-format]", (tabs) => tabs.map((tab) => [tab.getAttribute("data-format"), !tab.hasAttribute("aria-disabled")]));
    expect(await offered()).toEqual(status.files.some((file) => file.path === "book.pdf") ? [["pdf", true], ["tex", true]] : [["tex", true]]);
    const first = status.chapters[0]!;
    await page.select("[data-show]", first.id);
    await page.waitForFunction((id) => (document.querySelector("[data-show]") as HTMLSelectElement).value === id, {}, first.id);
    expect(await offered()).toEqual([["pdf", first.pdf !== null], ["tex", first.tex !== null], ["md", first.md !== null], ["docx", first.docx !== null]]);
    if (first.tex) {
      await page.click('[data-format="tex"]');
      await page.waitForFunction((name) => document.querySelector("[data-output-viewer]")?.textContent?.includes(name), {}, `${first.id}.tex`);
    }
    const shown = await page.$eval("[data-read]", (found) => found.textContent ?? "");
    expect(shown).not.toContain("content/rendered");
    expect(shown).not.toMatch(/sign[- ]?off/i);
    expect(await seriousViolations(page)).toEqual([]);
    if (SCREENSHOTS) await page.screenshot({ path: `${SCREENSHOTS}/book-read.png` });
  });

  it("changed no outline and signed none: the author was for that build only", () => {
    expect(readFileSync(join(app.project, "content", "specs", "twin-basics", "spec.md"), "utf8")).toBe(outline);
    expect(cliJson<{ state: string }>(app.project, ["chitragupta.draft", "spec", "status", BOOK]).state).toBe("signed");
    expect(cliJson<Pipeline>(app.project, ["chitragupta.draft", "spec", "status", BOOK, "--pipeline"]).stops).toHaveLength(5);
  });
});
