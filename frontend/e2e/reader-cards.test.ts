import { spawnSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { SURVEY } from "./docs-shots";
import { type App, atWidth, hasHorizontalScroll, launch, pythonPath, sendSteps, seriousViolations, textOf } from "./harness";
import { cliJson, smallTargets } from "./reads";

const WAIT = { timeout: 30_000 };
const ROOT = join(import.meta.dirname, "..", "..");
const HANDOFF = "content/dossiers/dt-overview/survey/reader.json";
const AT = "#/drafts/dt-overview/survey";
const DETAIL = '[data-check-detail="reader"]:not([aria-busy])';
const EDIT = `${AT}?mode=edit`;
const CARD = "[data-edit-side] [data-reader-card]";
const FINDINGS = [
  { kind: "wording", term: "autoencoder", quote: "corruption that made the autoencoder miss the slowest drift entirely", rule: "Explain at first use: autoencoder", why: "New to this reader.", fix: "the autoencoder, a network trained to copy its input," },
  { kind: "wording", quote: "Trust is behavioural as much as technical.", why: "Whose trust is not said.", fix: "An operator's trust is behavioural as much as technical." },
  { kind: "correction", quote: "of forty deployments, twenty-eight systems described as twins were, by", why: "Twenty-eight of forty is 70 %, and the text says most.", fix: "of forty deployments, twenty-eight" },
  { kind: "wording", quote: "Three gaps stand out.", why: "See [@not_in_ledger_2020].", fix: "Three gaps remain." },
];

const PROMPTS = '[data-pane="agent"] [data-item="prompt"]';
const sent = (page: Page) => page.$$eval(PROMPTS, (found) => found.length);

// Where the line about the last answer stands, and what holds the focus. Nothing here scrolls.
const answeredLine = (page: Page) =>
  page.$eval("[data-agenda-answered]", (line) => {
    const [own, pane] = [line.getBoundingClientRect(), line.closest("[data-pane-body]")!.getBoundingClientRect()];
    return { inView: own.top >= pane.top - 1 && own.bottom <= pane.bottom + 1 && own.bottom <= innerHeight, focus: document.activeElement!.textContent!.trim(), within: line.contains(document.activeElement) };
  });
const IN_SIGHT = { inView: true, focus: "Undo", within: true };

interface Agenda {
  items: { class: string }[];
}

function cli(app: App, ...argv: string[]): void {
  const env = { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: app.project };
  const done = spawnSync(pythonPath(), ["-m", ...argv], { cwd: app.project, env, encoding: "utf8" });
  if (done.status !== 0) throw new Error(done.stderr);
}

async function go(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready, WAIT);
}

const words = (page: Page, selector: string) => page.$eval(selector, (found) => found.textContent!.replace(/\s+/g, " ").trim());
const onAgenda = (page: Page) => page.$$eval("[data-agenda-about]", (found) => found.map((each) => each.textContent!.trim()).filter((each) => each.startsWith("reader-")).sort());
// The file itself: the command would file it again, and hide whether the page had it filed.
const filedItems = (app: App) => (JSON.parse(readFileSync(join(app.project, "content/review/dt-overview/survey.agenda.json"), "utf8")) as Agenda).items.filter((item) => item.class.startsWith("reader-"));
const agendaShows = (page: Page, count: number) => page.waitForFunction((wanted) => [...document.querySelectorAll("[data-agenda-about]")].filter((each) => each.textContent!.trim().startsWith("reader-")).length === wanted, WAIT, count);

// On the elements and until it lands: cards still arriving move a row.
const press = (page: Page, text: string, name: string, within = CARD) =>
  page.waitForFunction(
    (where, about, label) => {
      const card = [...document.querySelectorAll<HTMLElement>(where)].find((each) => each.textContent!.includes(about));
      const found = [...(card?.querySelectorAll("button") ?? [])].find((each) => each.textContent!.trim() === label && !each.disabled);
      if (found) found.click();
      else card?.querySelector<HTMLElement>('[data-row-toggle][aria-expanded="false"]')?.click();
      return Boolean(found);
    },
    { ...WAIT, polling: 200 },
    within,
    text,
    name,
  );

const cardsAre = (page: Page, count: number) => page.waitForFunction((where, wanted) => document.querySelectorAll(where).length === wanted, WAIT, `${CARD}[data-state="open"]`, count);

describe("a draft read as a card's reader, by a stand-in agent that runs the real command", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022", "sample_ml_anomaly_2023", "sample_std_interop_2021"], start: `${AT}?step=checks&check=reader` });
    page = app.page;
    cli(app, "chitragupta.profile", "card", "copy", "ece", "my-ece");
    await page.waitForSelector(DETAIL, WAIT);
  });

  afterAll(() => app?.close());

  it("asks for a reading from the Checks page, hands the draft over, and sends nothing", async () => {
    expect(await words(page, "[data-check-said]")).toBe("Not run yet.");
    await page.locator(`${DETAIL} [data-read-as]`).click();
    await page.waitForFunction(() => document.querySelectorAll("[data-read-as-part] option").length > 1 && document.querySelector('[data-read-as-card] option[value="my-ece"]'), WAIT);
    await page.select("[data-read-as-card]", "my-ece");
    expect(await words(page, "[data-read-as-hand]")).toContain("you cannot edit the draft until you take it back, with the Take back button under the toolbar of Draft › Content");
    expect(await words(page, "[data-read-as-add]")).toBe("Hand over and add to prompt");
    await page.waitForSelector("[data-read-as-add]:not(:disabled)", WAIT);
    // Both presses before the server answers.
    await page.$eval("[data-read-as-add]", (found) => ((found as HTMLElement).click(), (found as HTMLElement).click()));
    const asked = await page.waitForFunction(() => (document.querySelector("#agent-prompt") as HTMLTextAreaElement).value, WAIT);
    expect(await asked.jsonValue()).toBe(`Read this draft as the reader on a card with the reader-read-through skill.\nDraft: ${SURVEY}\nCard: my-ece\nPart: the whole draft`);
    await page.waitForSelector("[data-agent-grant]", WAIT);
    await textOf(page, "[data-agent-grant]", "Digital Twins");
    expect(await sent(page)).toBe(0);
  });

  it("shows what the agent filed there, with no reload, and leaves out a finding that names an unknown citekey", async () => {
    const write = { tool: "Write", input: { file_path: join(app.project, HANDOFF), content: JSON.stringify({ card: "my-ece", section: null, findings: FINDINGS }) }, apply: true };
    const command = { tool: "Bash", input: { command: `python -m chitragupta.review reader ${SURVEY} --card my-ece`, description: "d" }, run: 1, raw: true };
    await sendSteps(page, [write, command]);
    await page.waitForFunction((where) => document.querySelectorAll(where).length === 1, WAIT, PROMPTS);
    await page.waitForFunction(() => document.querySelectorAll("[data-finding]").length === 3, WAIT);
    expect(existsSync(join(app.project, HANDOFF))).toBe(false);
    const checks = cliJson<{ checks: { aid: string; said: string }[] }>(app.project, ["chitragupta.review", "results", SURVEY]).checks;
    expect(await words(page, "[data-check-said]")).toBe(checks.find((each) => each.aid === "reader")!.said);
    expect(await words(page, "[data-check-detail]")).not.toContain("not_in_ledger_2020");
    expect(await page.$("[data-check-old]")).toBeNull();
    await page.locator("[data-read-report]").click();
    await textOf(page, "[data-whole-report]", "New to this reader.");
  });

  it("lists them on the agenda once it is filed again, with Dismiss and the card's name", async () => {
    await go(page, `${AT}?step=report`, "[data-agenda-item]");
    await page.locator('[data-run="POST /api/review/agenda"]').click();
    await agendaShows(page, 3);
    expect(await onAgenda(page)).toHaveLength(filedItems(app).length);
    expect(await page.$$eval("[data-agenda-item]", (rows) => rows.filter((row) => row.textContent!.includes("reader-")).map((row) => row.querySelector("button")!.textContent!.trim()))).toEqual(["Dismiss", "Dismiss", "Dismiss"]);
    expect((await onAgenda(page))[0]).toContain("found by ECE (my-ece)");
  });

  it("settles a term the reader knows and a finding dismissed beside the draft, and both leave the agenda", async () => {
    await go(page, `${AT}?step=content`, "[data-take-back-here]");
    await page.locator("[data-take-back-here]").click();
    await page.waitForFunction(() => !document.querySelector("[data-held]"), WAIT);
    await go(page, EDIT, CARD);
    await cardsAre(page, 3);
    await press(page, "autoencoder", "Reader knows this");
    await cardsAre(page, 2);
    await press(page, "Looks wrong", "Dismiss");
    await cardsAre(page, 1);
    const card = cliJson<{ text: string }>(app.project, ["chitragupta.profile", "card", "show", "my-ece"]).text;
    expect(card.slice(card.indexOf("## Use freely"), card.indexOf("## Remind"))).toContain("- autoencoder\n");
    await go(page, `${AT}?step=report`, "[data-agenda-item]");
    await agendaShows(page, 1);
    expect(filedItems(app)).toHaveLength(1);
  });

  it("settles beside the draft what is dismissed on the agenda", async () => {
    await press(page, "Whose trust", "Dismiss", "[data-agenda-item]");
    await agendaShows(page, 0);
    expect(await words(page, "[data-agenda-answered]")).toMatch(/^Dismissed: .* Undo$/);
    await go(page, EDIT, '[data-edit-side] [data-status-dot="Reader"]');
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, CARD);
    expect(filedItems(app)).toEqual([]);
    const report = cliJson<{ settled: Record<string, string> }>(app.project, ["chitragupta.review", "reader", SURVEY]);
    expect(Object.values(report.settled).sort()).toEqual(["dismissed", "dismissed", "known"]);
  });

  it("brings a finding dismissed on the agenda back with its Undo", async () => {
    // Another tab's or the command line's Undo.
    const { settled, findings } = cliJson<{ settled: Record<string, string>; findings: { id: string; quote: string }[] }>(app.project, ["chitragupta.review", "reader", SURVEY]);
    cli(app, "chitragupta.review", "agenda", SURVEY, "--unaccept", findings.find((found) => settled[found.id] === "dismissed" && found.quote.startsWith("Trust"))!.id);
    await go(page, `${AT}?step=report`, "[data-agenda-item]");
    await page.reload();
    await agendaShows(page, 1);
    await press(page, "Whose trust", "Dismiss", "[data-agenda-item]");
    await agendaShows(page, 0);
    await page.locator("[data-agenda-answered] button").click();
    await agendaShows(page, 1);
    await go(page, EDIT, CARD);
    await cardsAre(page, 1);
  });

  it.each([[1440, "wide"], [375, "narrow"]] as const)("keeps the line and its Undo in sight at %i px, for the last finding of a long list", async (width, tier) => {
    await atWidth(page, width, tier);
    await go(page, `${AT}?step=report`, "[data-agenda-item]");
    await agendaShows(page, 1);
    const last = await page.$$eval("[data-agenda-item]", (rows) => [rows.length, rows.at(-1)!.textContent!.includes("reader-wording")] as const);
    expect([last[0] > 20, last[1]]).toEqual([true, true]);
    await page.locator("[data-agenda-item]:last-child button").click();
    await agendaShows(page, 0);
    expect(await answeredLine(page)).toEqual(IN_SIGHT);
    if (tier === "narrow") expect(await smallTargets(page, "[data-agenda-answered]")).toEqual([]);
    await page.keyboard.press("Enter");
    await agendaShows(page, 1);
    await page.waitForFunction(() => document.activeElement?.closest("[data-agenda-item]:last-child")?.textContent?.includes("reader-wording"), WAIT);
    await atWidth(page, 1440, "wide");
  });

  it("does the same after Accept finding, whose dialog closes first", async () => {
    const accepts = "[data-agenda-item]:nth-last-child(2) button";
    expect(await words(page, accepts)).toBe("Accept finding");
    await page.locator(accepts).click();
    await page.locator("[data-confirm-go]:not(:disabled)").click();
    await page.waitForFunction(() => document.querySelector("[data-agenda-answered]") && !document.querySelector("[data-confirm-write]"), WAIT);
    await page.waitForFunction(() => document.activeElement?.textContent?.trim() === "Undo", WAIT);
    expect(await answeredLine(page)).toEqual(IN_SIGHT);
    await page.locator("[data-agenda-answered] button").click();
    await page.waitForFunction(() => !document.querySelector("[data-agenda-answered]"), WAIT);
  });

  it.each(["light", "dark"])("has no serious axe-core violation in the %s theme, and on a phone 44px controls and no sideways scroll", async (theme) => {
    await page.evaluate((mode) => (document.documentElement.dataset.theme = mode), theme);
    for (const [width, tier] of [[1440, "wide"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      for (const [hash, ready, part] of [
        [`${AT}?step=checks&check=reader`, `${DETAIL} [data-finding]`, "[data-check-detail]"],
        [`${AT}?step=report`, "[data-agenda-item]", "[data-agenda-item]"],
        [EDIT, CARD, "[data-reader-card]"],
      ] as const) {
        await go(page, hash, ready);
        if (part === "[data-reader-card]") {
          await page.waitForFunction((where) => {
            const toggle = document.querySelector<HTMLElement>(`${where} [data-row-toggle]`);
            if (toggle?.getAttribute("aria-expanded") === "false") toggle.click();
            return Boolean(document.querySelector(`${where} blockquote`));
          }, { ...WAIT, polling: 200 }, CARD);
        }
        expect(await seriousViolations(page), `${hash}, ${width}`).toEqual([]);
        expect(await hasHorizontalScroll(page), `${hash}, ${width}`).toBe(false);
        if (tier === "narrow") expect(await smallTargets(page, part), `${hash}, ${width}`).toEqual([]);
      }
    }
    for (const [width, tier] of [[1440, "wide"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      await go(page, `${AT}?step=checks&check=reader`, DETAIL);
      await page.locator(`${DETAIL} [data-read-as]`).click();
      await page.waitForSelector("[data-read-as-add]:not(:disabled)", WAIT);
      expect(await seriousViolations(page), `Read as…, ${width}`).toEqual([]);
      expect(await hasHorizontalScroll(page), `Read as…, ${width}`).toBe(false);
      if (tier === "narrow") expect(await smallTargets(page, "[data-read-as-form]")).toEqual([]);
      await page.locator("[data-read-as-form] button::-p-text(Cancel)").click();
      await page.waitForFunction(() => !document.querySelector("[data-read-as-form]"), WAIT);
    }
    await atWidth(page, 1440, "wide");
  });

  it("says that the card changed, and never that the report is older than the draft", async () => {
    const card = join(app.project, "content/profiles/readers/cards/my-ece.md");
    writeFileSync(card, readFileSync(card, "utf8").replace("- fatigue\n", "- fatigue\n- creep\n"));
    await go(page, `${AT}?step=scope`, '[data-step="scope"]');
    await go(page, `${AT}?step=checks&check=reader`, "[data-check-old]");
    await textOf(page, "[data-check-old]", "Out of date for ECE (my-ece): the card changed since.");
    expect(await words(page, "[data-checks]")).not.toContain("older than the draft");
    expect(await words(page, '[data-check="reader"]')).toContain("old");
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
