import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { go, PAPERS } from "./docs-shots";
import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, watchedPage } from "./harness";
import { clickTool, saying } from "./page-checks";
import * as kit from "./skeleton-kit";

const WAIT = { timeout: 30_000 };
const LEFT = "The budget comes from the decision, not from the network.";

describe("a skeleton, from the new draft to the request to expand it", () => {
  let app: App;
  let page: Page;
  const says = (selector: string, words: string) => page.waitForFunction((where, text) => document.querySelector(where)?.textContent?.includes(text), WAIT, selector, words);
  const prompt = () => page.$eval(kit.PROMPT, (box) => (box as HTMLTextAreaElement).value);
  const snapshots = () => (JSON.parse(kit.cli(app.project, "versions", kit.DRAFT, "--json")).dossier_versions as { label: string }[]).map(({ label }) => label).filter((label) => label.startsWith("skeleton"));

  async function opened(tab: Page): Promise<void> {
    await tab.goto(app.url);
    await tab.waitForSelector('[data-screen="landing"] [data-screen-heading]', WAIT);
  }

  async function confirmed(): Promise<void> {
    await page.waitForSelector("[data-confirm-go]:not([disabled])", WAIT);
    await page.click("[data-confirm-go]");
    await page.waitForFunction(() => !document.querySelector("[data-confirm-write]"), WAIT);
  }

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "" });
    page = app.page;
  });
  afterAll(async () => {
    await app?.close();
  });

  it("creates a textbook chapter that is to be a skeleton first, and asks skeleton-writer for it", async () => {
    await page.waitForSelector('[data-genre="tutorial"]', WAIT);
    await page.click('[data-genre="tutorial"]');
    await page.waitForSelector('[role="dialog"] input[type=text]', WAIT);
    expect(await page.$("[data-write-first]")).toBeNull();
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[role="dialog"]'), WAIT);
    await page.click('[data-genre="textbook-chapter"]');
    await page.waitForSelector("[data-write-first]", WAIT);
    await page.type('[role="dialog"] input[type=text]', "Staleness");
    await page.click('[data-write-first] input[value="true"]');
    expect(await seriousViolations(page)).toEqual([]);
    await kit.press(page, '[role="dialog"]', "Create draft");
    await confirmed();
    await says("[data-no-skeleton]", "The skeleton is not written yet");
    expect(kit.read(app.project, `${kit.DOSSIER}/scope.md`)).toContain("- stage: skeleton-planned");
    await page.locator("[data-prep-hand]").click();
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLTextAreaElement).value !== "", WAIT, kit.PROMPT);
    expect(await prompt()).toBe(`Write the skeleton of a Textbook chapter in ${kit.DRAFT} with the skeleton-writer skill.`);
  });

  it("shows no points as prose, and reads what the author cut and reworded", async () => {
    kit.agentWritesTheSkeleton(app.project);
    await page.goto("about:blank");
    await opened(page);
    await go(page, kit.PAGE, "[data-not-written]");
    expect(await page.$("[data-read]")).toBeNull();
    await page.click("[data-go-skeleton]");
    await says("[data-held]", "The agent is writing this draft. Take it back to edit it.");
    expect(await page.$(kit.EDITOR)).toBeNull();
    await page.locator("[data-agent-menu]").click();
    await page.locator("[data-take-back]").click();
    await page.waitForFunction(() => !document.querySelector("[data-held]"), WAIT);
    await page.click("[data-mode=edit]");
    await page.waitForSelector(kit.EDITOR, WAIT);
    await kit.typeOver(page, "The network sets the budget.", LEFT);
    await page.waitForSelector(`${kit.STRIP} [data-expand][disabled]`, WAIT);
    await kit.cutPoint(page, "**Point:** Dashboards should show the network's delay.");
    await kit.save(page);
    await says(kit.STRIP, "3 points");
    await says(kit.STRIP, "1 cut");
    await says('nav[aria-label="Draft steps"] [data-step-id="skeleton"]', "5 to settle");
    await page.waitForSelector(kit.card("reworded"), WAIT);
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("brings the last card's buttons whole into view with the wheel, though the text has no more to scroll", async () => {
    // Read in one go: a redraw between finding the cards and reading them leaves cards that are in no list.
    const seen = () => page.evaluate(() => {
      const last = [...document.querySelectorAll("[data-edit-side] [data-card-group]")].at(-1)!;
      return last.getBoundingClientRect().bottom <= last.closest("ul")!.parentElement!.getBoundingClientRect().bottom;
    });
    expect(await seen()).toBe(false);
    await page.hover("[data-edit-side] [data-cards] > :last-child");
    await page.mouse.wheel({ deltaY: 5000 });
    await page.waitForFunction(() => {
      const last = [...document.querySelectorAll("[data-edit-side] [data-card-group]")].at(-1)!;
      return last.getBoundingClientRect().bottom <= last.closest("ul")!.parentElement!.getBoundingClientRect().bottom;
    }, WAIT);
    await page.mouse.wheel({ deltaY: -5000 });
    expect(await page.$eval("[data-skeleton-more]", (more) => more.closest("[data-skeleton-strip]") !== null)).toBe(true);
  });

  it("settles the rewording in the dossier", async () => {
    await kit.press(page, kit.card("reworded"), "Same point");
    await page.waitForFunction((where) => !document.querySelector(where), WAIT, kit.card("reworded"));
    expect(Object.values(JSON.parse(kit.read(app.project, `${kit.DOSSIER}/skeleton-settled.json`)))).toEqual(["same"]);
  });

  it("expands twice and in a second tab: one snapshot, and the request in each prompt box, unsent", async () => {
    await page.$eval(kit.PROMPT, (box) => {
      (box as HTMLTextAreaElement).value = "";
      box.dispatchEvent(new Event("input"));
    });
    for (let click = 0; click < 2; click++) {
      await page.waitForSelector(`${kit.STRIP} [data-expand]:not([disabled])`, WAIT);
      await page.click(`${kit.STRIP} [data-expand]`);
      await page.waitForFunction((box, words) => (document.querySelector(box) as HTMLTextAreaElement).value === words, WAIT, kit.PROMPT, kit.REQUEST);
    }
    const other = await watchedPage(app.browser, app.problems, app.expected);
    await other.setViewport({ width: 1440, height: 900 });
    await opened(other);
    await go(other, `${kit.PAGE}?step=skeleton`, `${kit.STRIP} [data-expand]:not([disabled])`);
    await other.click(`${kit.STRIP} [data-expand]`);
    await other.waitForFunction((box, words) => (document.querySelector(box) as HTMLTextAreaElement).value === words, WAIT, kit.PROMPT, kit.REQUEST);
    await other.browserContext().close();
    expect(snapshots()).toEqual(["skeleton", "skeleton-edited"]);
    expect(kit.read(app.project, `${kit.DOSSIER}/scope.md`)).toContain("- stage: skeleton\n");
  });

  it("drops a pick from both files only once confirmed, the skeleton's line with the save", async () => {
    await kit.press(page, kit.card("pick"), "Drop here and in outline…");
    await says("[data-outline-line]", `- \`${kit.OVERVIEW}\`, p. 1: ${kit.LOOP}`);
    expect(await seriousViolations(page)).toEqual([]);
    expect(kit.read(app.project, `${kit.DOSSIER}/outline.md`)).toContain(kit.LOOP);
    await kit.press(page, "[data-drop-pick]", "Drop from both");
    await page.waitForFunction(() => !document.querySelector("[data-drop-pick]"), WAIT);
    expect(kit.read(app.project, `${kit.DOSSIER}/outline.md`)).not.toContain(kit.LOOP);
    expect(kit.read(app.project, kit.DRAFT)).toContain("**Unused pick:**");
    await kit.save(page);
    expect(kit.read(app.project, kit.DRAFT)).not.toContain("**Unused pick:**");
  });

  it("gives the outline the draft's heading from the Outline step", async () => {
    await go(page, `${kit.PAGE}?step=outline`, "[data-heading-differs]");
    expect(await seriousViolations(page)).toEqual([]);
    await page.click("[data-heading-differs] [data-use-drafts]");
    await confirmed();
    await page.waitForFunction(() => !document.querySelector("[data-heading-differs]"), WAIT);
    const outline = kit.read(app.project, `${kit.DOSSIER}/outline.md`);
    expect(outline).toContain("## Choosing a freshness budget\n\nqueries:\n- digital twin state synchronisation");
    expect(outline).not.toContain("Staleness budgets");
  });

  it("gives the draft the outline's heading in its open text, saved by the author", async () => {
    kit.write(app.project, `${kit.DOSSIER}/outline.md`, kit.read(app.project, `${kit.DOSSIER}/outline.md`).replace("## Choosing a freshness budget", "## Freshness budgets"));
    await go(page, `${kit.PAGE}?step=content`, "[data-not-written]");
    await go(page, `${kit.PAGE}?step=outline`, "[data-heading-differs]");
    await page.click("[data-heading-differs] [data-use-outlines]");
    await says("[data-edit-side]", "Unsaved changes");
    expect(kit.read(app.project, kit.DRAFT)).toContain("## Choosing a freshness budget");
    await kit.save(page);
    expect(kit.read(app.project, kit.DRAFT)).toContain("## Freshness budgets");
  });

  it("keeps the approved points as a record once the prose is written, and revises the prose", async () => {
    kit.cli(app.project, "stage", kit.DRAFT, "expanding");
    await page.goto("about:blank");
    await opened(page);
    await go(page, `${kit.PAGE}?step=skeleton`, "[data-ask-again]");
    expect(await seriousViolations(page)).toEqual([]);
    kit.write(app.project, kit.DRAFT, "# Staleness\n\n## How old is a reading?\n\nA value has an age.\n");
    kit.cli(app.project, "stamp", kit.DRAFT);
    await page.goto("about:blank");
    await opened(page);
    await go(page, `${kit.PAGE}?step=skeleton`, "[data-beside]");
    await says("[data-skeleton-record]", LEFT);
    await says("[data-cut-point]", "Dashboards should show the network's delay.");
    expect(await page.$("[data-skeleton-record] [data-editor]")).toBeNull();
    await go(page, kit.PAGE, "[data-revise], [data-more]");
    await says("[data-stage-chip]", "Draft");
    await clickTool(page, "revise");
    await saying(page, page.waitForSelector("[data-revise-words]", WAIT), () => ({
      revise: [...document.querySelectorAll("[data-revise]")].map((button) => ({ disabled: (button as HTMLButtonElement).disabled, expanded: button.getAttribute("aria-expanded") })),
      row: [...document.querySelectorAll("[data-tool-id]")].map((tool) => tool.getAttribute("data-tool-id")),
      menu: [...document.querySelectorAll("[data-more-item]")].map((item) => item.getAttribute("data-more-item")),
      dialogs: [...document.querySelectorAll('[role="dialog"]')].map((dialog) => dialog.getAttribute("aria-label")),
      stage: document.querySelector("[data-stage-chip]")?.textContent,
    }));
    await page.type("[data-revise-words]", "Shorten section 2.");
    expect(await seriousViolations(page)).toEqual([]);
    await page.click("[data-revise-add]");
    await page.waitForFunction((box) => (document.querySelector(box) as HTMLTextAreaElement).value.includes("Shorten"), WAIT, kit.PROMPT);
    expect(await prompt()).toBe(`Revise ${kit.DRAFT} with the draft-reviser skill.\nChange: Shorten section 2.`);
  });

  it("rolls back to the skeleton, and reads on a narrow screen in both themes", async () => {
    await go(page, `${kit.PAGE}?step=skeleton`, "[data-record-rollback]:not([disabled])");
    await page.click("[data-record-rollback]");
    await confirmed();
    await page.waitForSelector(kit.STRIP, WAIT);
    expect(kit.read(app.project, kit.DRAFT)).toContain("**Point:**");
    for (const theme of ["dark", "light"]) {
      await page.evaluate((name) => (document.documentElement.dataset.theme = name), theme);
      for (const [step, shown] of [["skeleton", kit.STRIP], ["content", "[data-not-written]"]] as const) {
        await atWidth(page, 375, "narrow");
        await go(page, `${kit.PAGE}?step=${step}&pane=draft`, shown);
        expect(await hasHorizontalScroll(page)).toBe(false);
        expect(await seriousViolations(page)).toEqual([]);
        await atWidth(page, 1440, "wide");
        await page.waitForSelector(shown, WAIT);
        expect(await seriousViolations(page)).toEqual([]);
      }
    }
    expect(app.problems).toEqual([]);
  });
});
