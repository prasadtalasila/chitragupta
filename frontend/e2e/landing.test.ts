import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, OUTLINE, seriousViolations, textOf, violationsUnderThePointer } from "./harness";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const BAR = "[data-status-bar]";
const BOX = "#agent-prompt";
const TOPIC = "Twin state at the edge";
const FILE = "content/drafts/twin-state-at-the-edge.md";

async function api(app: App, path: string): Promise<{ [key: string]: unknown }> {
  const token = new URL(app.url).hash.replace("#token=", "");
  const response = await fetch(new URL(path, app.url), { headers: { Authorization: `Bearer ${token}` } });
  return (await response.json()) as { [key: string]: unknown };
}

async function visit(page: Page, hash: string, screen: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(`[data-screen="${screen}"] [data-screen-heading]`);
}

async function barSays(page: Page, drifted: number): Promise<{ sync: string; drifted: string | null }> {
  await page.waitForFunction((bar) => document.querySelector(`${bar} [data-last-sync]`)?.textContent?.startsWith("Last sync"), {}, BAR);
  if (drifted) await page.waitForSelector(`${BAR} [data-drifted]`);
  return page.$eval(BAR, (bar) => ({
    sync: bar.querySelector("[data-last-sync]")?.textContent ?? "",
    drifted: bar.querySelector("[data-drifted]")?.textContent ?? null,
  }));
}

describe("the landing, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
    await textOf(page, '[data-pane="agent"]', "asks you before");
  });

  afterAll(() => app?.close());

  it.each([
    [1440, "wide", true],
    [1024, "medium", false],
    [375, "narrow", false],
  ] as const)("lays the landing out at %ipx", async (width, tier, cards) => {
    await atWidth(page, width, tier);
    expect(Boolean(await page.$('[data-genre="survey"]'))).toBe(cards);
    expect(Boolean(await page.$("[data-new-draft]"))).toBe(!cards);
    expect(await page.$('[aria-label="Continue"][role="tablist"]')).toBeNull();
    await page.waitForSelector('[role="tree"][aria-label="Drafts"] [data-kind="draft"]');
    expect(Boolean(await page.$("[data-draft-actions] button"))).toBe(tier !== "narrow");
    expect(await hasHorizontalScroll(page)).toBe(false);
  });

  it.each([
    [320, "narrow"],
    [390, "narrow"],
    [900, "medium"],
    [1024, "medium"],
    [1200, "wide"],
    [1366, "wide"],
    [1340, "wide"],
    [1341, "wide"],
    [1920, "wide"],
  ] as const)("shows at least 45 characters of each draft's name at %ipx, or all of it", async (width, tier) => {
    await atWidth(page, width, tier);
    await visit(page, "#/", "landing");
    await page.waitForFunction(() => {
      document.querySelector<HTMLElement>('[role="treeitem"][aria-expanded="false"]')?.click();
      return document.querySelectorAll('[role="treeitem"][data-kind="draft"]').length === 5;
    });
    const names = await page.$$eval('[data-kind="draft"] [data-part="label"]', (all) =>
      all.map((found) => {
        const box = found.getBoundingClientRect();
        const text = found.firstChild as Text;
        const range = document.createRange();
        const shown = [...Array(text.length).keys()].filter((at) => {
          range.setStart(text, at);
          range.setEnd(text, at + 1);
          const letter = range.getBoundingClientRect();
          return letter.right <= box.right + 0.5 && letter.bottom <= box.bottom + 2;
        });
        return { name: text.data, shown: shown.length };
      }),
    );
    expect(names).toHaveLength(5);
    expect(names.filter(({ name, shown }) => shown < Math.min(45, name.length))).toEqual([]);
    expect(await hasHorizontalScroll(page)).toBe(false);
  });

  it("shows the ledger's last sync and the drift count on every screen, above the tabs at 375px", async () => {
    const drift = (await api(app, "/api/draft/dossier/status?all=true")).dossiers as { corpus_available: boolean; clean: boolean }[];
    const drifted = drift.filter((entry) => entry.corpus_available && !entry.clean).length;
    for (const [width, tier] of [[1440, "wide"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      for (const [hash, screen] of [["#/", "landing"], ["#/corpus/search", "corpus"], [`#/paper/${PAPERS[0]}`, "reader"], [OUTLINE, "draft"], ["#/book/content/drafts/twin-basics", "book"]] as const) {
        await visit(page, hash, screen);
        const said = await barSays(page, drifted);
        expect(said.drifted).toBe(drifted ? `${drifted} dossier${drifted === 1 ? "" : "s"} drifted` : null);
        const place = await page.$eval(BAR, (bar) => {
          const below = bar.nextElementSibling;
          return { bottom: Math.round(bar.getBoundingClientRect().bottom), tabs: below?.getAttribute("role") ?? null, height: innerHeight };
        });
        if (tier === "narrow") expect(place.tabs).toBe("tablist");
        else expect(place.bottom).toBe(place.height);
      }
    }
    await atWidth(page, 1440, "wide");
    await visit(page, "#/", "landing");
  });

  it("opens Health with the ledger's totals", async () => {
    const summary = await api(app, "/api/corpus/ledger");
    await page.locator(`${BAR} button::-p-text(Health)`).click();
    expect(await textOf(page, '[role="dialog"]', "Corpus health")).toContain(`${summary.total} papers`);
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));
  });

  it("keeps a genre card's small text readable under the pointer", async () => {
    for (const genre of ["survey", "book"]) expect(await violationsUnderThePointer(page, `[data-genre="${genre}"]`)).toEqual([]);
  });

  it("offers Book behind its confirmation, sending nothing on Cancel, and Sync enabled", async () => {
    await page.click('[data-genre="book"]');
    await page.waitForSelector("[data-confirm-write]");
    expect(await page.$eval('[data-confirm-write] input[name="book"]', (input) => (input as HTMLInputElement).value)).toBe("content/drafts/");
    await page.click("[data-confirm-cancel]");
    await page.waitForFunction(() => !document.querySelector("[data-confirm-write]"));
    expect(await page.$eval(`${BAR} [data-action="sync"]`, (button) => button.getAttribute("aria-disabled"))).toBeNull();
  });

  it("creates a new survey from its card, opens its page unbound, and fills the prompt only on Hand to agent", async () => {
    await page.click('[data-genre="survey"]');
    await page.waitForSelector('[role="dialog"] textarea');
    await page.type('[role="dialog"] input', "Twin state at the edge");
    await page.type('[role="dialog"] textarea', TOPIC);
    await page.waitForFunction((file) => (document.querySelectorAll('[role="dialog"] input')[1] as HTMLInputElement).value === file, {}, FILE);
    await page.locator('[role="dialog"] button::-p-text(Create draft)').click();
    await page.waitForSelector("[data-confirm-write] [data-confirm-go]:not([disabled])");
    await page.click("[data-confirm-write] [data-confirm-go]");
    await page.waitForSelector("[data-prep-strip]");
    expect(await textOf(page, "[data-agent-grant]", "Reads only")).toBe("Reads only");
    expect(await page.$eval(BOX, (area) => (area as HTMLTextAreaElement).value)).toBe("");
    await page.locator("[data-prep-hand]").click();
    await textOf(page, "[data-agent-grant]", FILE.split("/").pop()!.replace(/\.md$/, ""));
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLTextAreaElement).value !== "", {}, BOX);
    const prompt = await page.$eval(BOX, (area) => (area as HTMLTextAreaElement).value);
    expect(prompt).toBe(`Start a Survey in ${FILE} with the survey-writer skill. Topic: ${TOPIC}.`);
    expect(await page.$$eval('[data-pane="agent"] [data-item="prompt"]', (found) => found.length)).toBe(0);
    await visit(page, "#/", "landing");
  });

  it("sends a document with no dossier from the draft screen to the landing, saying why", async () => {
    await page.evaluate(() => (location.hash = "#/draft/content/drafts/no-dossier.md"));
    await page.waitForFunction(() => location.hash === "#/");
    expect(await textOf(page, '[role="alert"]', "no-dossier.md")).toBe("no-dossier.md is not a draft: it has no dossier. Start it from a card to create one.");
    await page.locator("button::-p-text(Dismiss)").click();
    await page.waitForFunction(() => !document.querySelector('[role="alert"]'));
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation in the %s theme", async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await visit(page, "#/", "landing");
    await page.waitForSelector('[aria-label="Drafts"] [role="treeitem"]');
    await barSays(page, 0);
    expect(await seriousViolations(page)).toEqual([]);
    await atWidth(page, 375, "narrow");
    expect(await seriousViolations(page)).toEqual([]);
    await atWidth(page, 1440, "wide");
  });
});
