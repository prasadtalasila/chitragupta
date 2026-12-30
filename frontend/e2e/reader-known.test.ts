import { spawnSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { SURVEY } from "./docs-shots";
import { type App, atWidth, hasHorizontalScroll, launch, pythonPath, sendSteps, seriousViolations, textOf } from "./harness";
import { cliJson, smallTargets } from "./reads";

const WAIT = { timeout: 30_000 };
const ROOT = join(import.meta.dirname, "..", "..");
const BOOK = "content/drafts/twin-basics";
const ONE = `${BOOK}/ch-vocabulary.md`;
const TWO = `${BOOK}/ch-staleness.md`;
const SCOPE = (draft: string) => draft.replace("/drafts/", "/dossiers/").replace(".md", "/scope.md");
const PAGE = (draft: string, rest = "mode=edit") => `#/${draft.replace("content/", "").replace(".md", "")}?${rest}`;
const CARD = "[data-edit-side] [data-reader-card]";
const OPEN = `${CARD}[data-state="open"]`;
const ONE_TEXT = "# Vocabulary\n\nEach reading goes into an event log.\n\n## Uses\n\nTrust is one use.\n";
const TWO_TEXT = "\nThe event log says how old a value is.\n\nA captain keeps an event log of the voyage.\n";
const FIRST = "Each reading goes into an event log.";
const wording = (quote: string, more: object = {}) => ({ kind: "wording", term: "event log", quote, rule: "Explain at first use: event log", why: "New to this reader.", fix: "an event log, a list of each change", ...more });

const readerItems = (page: Page, count: number) => page.waitForFunction((wanted) => document.querySelector("[data-agenda-item]") && [...document.querySelectorAll("[data-agenda-about]")].filter((each) => each.textContent!.trim().startsWith("reader-")).length === wanted, WAIT, count);

describe("words a draft's reader knows", () => {
  let app: App;
  let page: Page;

  const path = (name: string) => join(app.project, name);
  const scope = (draft: string) => readFileSync(path(SCOPE(draft)), "utf8");

  function cli(argv: readonly string[], input?: string): void {
    const env = { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: app.project };
    const done = spawnSync(pythonPath(), ["-m", ...argv], { cwd: app.project, env, encoding: "utf8", input });
    if (done.status !== 0) throw new Error(done.stderr);
  }

  function read(draft: string, card: string, findings: object[]): void {
    writeFileSync(path(SCOPE(draft).replace("scope.md", "reader.json")), JSON.stringify({ card, section: null, findings }));
    cli(["chitragupta.review", "reader", draft, "--card", card, "--formats", "md"]);
  }

  // The outline with its two chapters in the other order, through the command the Book page runs.
  function swap(): void {
    const outline = readFileSync(path("content/specs/twin-basics/spec.md"), "utf8");
    const [head, one, two] = outline.split(/(?=^### .*\{#ch-)/m) as [string, string, string];
    cli(["chitragupta.draft", "spec", "write", BOOK], `${head}${two.trimEnd()}\n\n${one.replace(/## Part[^\n]*\n+/, "").trimEnd()}\n`);
  }

  async function go(hash: string, ready: string): Promise<void> {
    await page.evaluate((to) => (location.hash = to), hash);
    await page.waitForSelector(ready, WAIT);
  }

  // Away and back: the cards read the report again each time a draft is opened.
  async function cards(draft: string, open: number, settled: number): Promise<void> {
    await page.evaluate(() => (location.hash = "#/"));
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, "[data-edit-side]");
    await go(PAGE(draft), '[data-edit-side] [data-status-dot="Reader"]');
    await counts(open, settled);
  }

  // What the Filters menu counts, which opens it.
  const counts = (open: number, settled: number) =>
    page.waitForFunction(
      (wanted, shut) => {
        const chip = (key: string) => document.querySelector(`[data-menu-section="Reader"] [data-chip="${key}"]`)?.textContent?.trim();
        if (!document.querySelector("[data-cards-menu]")) document.querySelector<HTMLElement>("[data-edit-side] [data-cards-filters-toggle]")?.click();
        return chip("all") === wanted && chip("settled") === shut;
      },
      { ...WAIT, polling: 200 },
      `All ${open}`,
      `Settled ${settled}`,
    );

  // On the elements and until it lands: cards still arriving move a row.
  const press = (about: string, name: string) =>
    page.waitForFunction(
      (where, text, label) => {
        const card = [...document.querySelectorAll<HTMLElement>(where)].find((each) => each.textContent!.includes(text));
        const found = [...(card?.querySelectorAll("button") ?? [])].find((each) => each.textContent!.trim() === label && !each.disabled);
        if (found) found.click();
        else if (card) card.querySelector<HTMLElement>('[data-row-toggle][aria-expanded="false"]')?.click();
        // The filter an earlier look left on.
        else document.querySelector<HTMLElement>('[data-menu-section="Reader"] [data-chip="all"][aria-pressed="false"]')?.click();
        return Boolean(found);
      },
      { ...WAIT, polling: 200 },
      CARD,
      about,
      name,
    );

  const settledShown = () =>
    page.waitForFunction(() => {
      const chip = document.querySelector<HTMLElement>('[data-menu-section="Reader"] [data-chip="settled"]');
      if (chip?.getAttribute("aria-pressed") !== "true") chip?.click();
      return Boolean(document.querySelector('[data-edit-side] [data-reader-card][data-state="known"]'));
    }, { ...WAIT, polling: 300 });

  const checks = async (draft: string) => {
    await go(PAGE(draft, "step=checks&check=reader"), '[data-check-detail="reader"]:not([aria-busy]) [data-check-said]');
    return page.$eval("[data-check-said]", (found) => found.textContent!.trim());
  };

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"], start: PAGE(SURVEY) });
    page = app.page;
    writeFileSync(path(ONE), ONE_TEXT);
    writeFileSync(path(TWO), readFileSync(path(TWO), "utf8") + TWO_TEXT);
    for (const draft of [ONE, TWO]) {
      cli(["chitragupta.draft", "dossier", "init", draft, "--genre", "textbook-chapter"]);
      writeFileSync(path(SCOPE(draft)), scope(draft).replace("## Covers", "A student of engineering.\n\n## Covers"));
    }
    read(ONE, "ece", [wording(FIRST)]);
    read(TWO, "ece", [wording("The event log says how old a value is."), wording("A captain keeps an event log of the voyage.", { sense: "other" })]);
    cli(["chitragupta.review", "agenda", TWO, "--formats", "md"]);
  });

  afterAll(() => app?.close());

  it("marks a word in one click on a sample card, and Undo gives scope.md back byte for byte", async () => {
    const before = scope(ONE);
    await cards(ONE, 1, 0);
    await press("event log", "Reader knows this");
    await textOf(page, "[data-reader-toast]", "“event log” is now known in this draft");
    expect(await page.$("[data-confirm-write]")).toBeNull();
    expect(scope(ONE)).toContain(`### ece\n\n- event log\n  > ${FIRST}\n`);
    await page.evaluate(() => [...document.querySelectorAll<HTMLElement>("[data-reader-toast] button")].at(-1)!.click());
    await counts(1, 0);
    expect(scope(ONE)).toBe(before);
    await press("event log", "Reader knows this");
    await counts(0, 1);
  });

  it("keeps the word and its Undo after a reading that does not find it again, and sees it taken off in a terminal", async () => {
    read(ONE, "ece", []);
    await cards(ONE, 0, 1);
    await settledShown();
    expect(await page.$eval('[data-reader-card][data-state="known"]', (card) => [...card.querySelectorAll("button")].map((each) => each.textContent!.trim()))).toContain("Undo");
    // The page looks once when it opens, and compares each later look with that.
    await new Promise((done) => setTimeout(done, 1500));
    cli(["chitragupta.review", "reader", ONE, "--card", "ece", "--forgets", "event log"]);
    await page.evaluate(() => window.dispatchEvent(new Event("focus")));
    await counts(1, 0);
    await press("event log", "Reader knows this");
    await counts(0, 1);
  });

  it("shows the word settled in the next chapter, but not where it means something else, on the cards, in Checks and on the agenda", async () => {
    await cards(TWO, 1, 1);
    expect(await page.$eval(OPEN, (found) => found.textContent)).toContain("event log");
    await settledShown();
    await page.evaluate(() => document.querySelector<HTMLElement>('[data-reader-card][data-state="known"] [data-row-toggle]')!.click());
    await textOf(page, "[data-settled-why]", "Known since Vocabulary and levels of integration.");
    expect(await checks(TWO)).toContain("1 wording, 0 corrections, 1 settled");
    await go(PAGE(TWO, "step=report"), "[data-agenda-item]");
    await readerItems(page, 1);
  });

  it("opens it again when the chapters change places, and settles it when they change back", async () => {
    const outline = readFileSync(path("content/specs/twin-basics/spec.md"), "utf8");
    swap();
    await cards(TWO, 2, 0);
    expect(await checks(TWO)).toContain("2 wording, 0 corrections.");
    await go(PAGE(TWO, "step=report"), "[data-agenda-item]");
    await readerItems(page, 2);
    cli(["chitragupta.draft", "spec", "write", BOOK], outline);
    await cards(TWO, 1, 1);
  });

  it.each(["light", "dark"])("has no serious axe-core violation on a settled finding in the %s theme, and fits a phone", async (theme) => {
    await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
    for (const [width, tier] of [[375, "narrow"], [1440, "wide"]] as const) {
      await atWidth(page, width, tier);
      await cards(TWO, 1, 1);
      await settledShown();
      expect(await seriousViolations(page), String(width)).toEqual([]);
      expect(await hasHorizontalScroll(page), String(width)).toBe(false);
      if (tier === "narrow") expect(await smallTargets(page, "[data-reader-card]")).toEqual([]);
    }
  });

  it("takes the word off in the chapter that marked it, after one question that names the chapter", async () => {
    await cards(TWO, 1, 1);
    await settledShown();
    await press("known since", "Remove it there");
    await textOf(page, "[data-confirm-write]", "Vocabulary and levels of integration");
    await page.locator("[data-confirm-go]:not(:disabled)").click();
    await counts(2, 0);
    expect(scope(ONE)).not.toContain("### ece");
  });

  it("keeps text not saved yet in the Scope editor when a word is marked, and offers both versions", async () => {
    const at = PAGE(ONE, "step=scope&mode=edit");
    await go(at, '[data-step="scope"] .cm-content');
    await page.click('[data-step="scope"] .cm-content');
    await page.keyboard.type("Mine, not saved. ");
    await cards(ONE, 1, 0);
    await press("event log", "Reader knows this");
    await counts(0, 1);
    await go(at, "[data-moved]");
    expect(await page.$eval('[data-step="scope"] .cm-content', (found) => found.textContent)).toContain("Mine, not saved.");
    expect(scope(ONE)).toContain("- event log\n");
    await page.locator("[data-moved] button::-p-text(Discard mine)").click();
    await page.waitForFunction(() => !document.querySelector("[data-moved]"), WAIT);
    const shown = await page.evaluate(async (draft) => ((await (await fetch(`/api/draft/dossier/file?draft=${draft}&name=scope.md`, { headers: { Authorization: `Bearer ${sessionStorage.getItem("chitragupta.token")}` } })).json()) as { text: string }).text, ONE);
    expect(shown).toBe(scope(ONE));
  });

  it("keeps a survey's own list, in no book", async () => {
    read(SURVEY, "ece", [wording("corruption that made the autoencoder miss the slowest drift entirely", { term: "autoencoder" })]);
    await cards(SURVEY, 1, 0);
    await press("autoencoder", "Reader knows this");
    await counts(0, 1);
    expect(scope(SURVEY)).toContain("### ece\n\n- autoencoder\n");
    expect(scope(TWO)).not.toContain("autoencoder");
  });

  it("reads a draft without a card as its own reader, and marks a word known", async () => {
    const draft = "content/drafts/dt-overview/staleness-tutorial.md";
    await go(PAGE(draft), "[data-read-as]:not(:disabled)");
    await page.locator("[data-read-as]").click();
    await page.waitForSelector("[data-read-as-add]:not(:disabled)", WAIT);
    const [chosen, first] = await page.$eval("[data-read-as-card]", (found) => [(found as HTMLSelectElement).value, (found as HTMLSelectElement).options[0]!.text]);
    expect([chosen, first]).toEqual(["draft-reader", expect.stringMatching(/^This draft's reader: \S/)]);
    await page.locator("[data-read-as-add]").click();
    const asked = await page.waitForFunction(() => (document.querySelector("#agent-prompt") as HTMLTextAreaElement).value, WAIT);
    expect(await asked.jsonValue()).toBe(`Read this draft as its own reader with the reader-read-through skill.\nDraft: ${draft}\nCard: draft-reader\nPart: the whole draft`);
    const content = JSON.stringify({ card: "draft-reader", section: null, findings: [wording("You will build a staleness monitor", { term: "staleness" })] });
    const command = { tool: "Bash", input: { command: `python -m chitragupta.review reader ${draft} --card draft-reader`, description: "d" }, run: 1, raw: true };
    const begins = { ...command, input: { ...command.input, command: `${command.input.command} --brief` } };
    const write = { tool: "Write", input: { file_path: path(SCOPE(draft).replace("scope.md", "reader.json")), content }, apply: true };
    await sendSteps(page, [begins, write, command].map((step) => ({ ...step, agent: "reader-1" })));
    await textOf(page, "[data-readings]", "Reading as this draft's reader: Saved: 1 wording, 0 corrections.");
    await counts(1, 0);
    await press("staleness", "Reader knows this");
    await counts(0, 1);
    expect(scope(draft)).toContain(`### draft-reader\n\n- staleness\n  > `);
    expect(await checks(draft)).toMatch(/^This draft's reader: 0 wording, 0 corrections, 1 settled/);
    expect(Object.values(cliJson<{ settled: Record<string, { by: string }> }>(app.project, ["chitragupta.review", "reader", draft]).settled)).toEqual([expect.objectContaining({ by: "draft" })]);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
