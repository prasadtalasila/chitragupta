import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations } from "./harness";
import { cliJson, projectState, smallTargets } from "./reads";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const SURVEY = "content/drafts/dt-overview/survey.md";
const RAIL = 'nav[aria-label="Draft steps"]';

interface Steps {
  current: string | null;
  stages: { id: string; label: string; state: string; tasks: { label: string; state: string }[] }[];
}

const WORDS: Readonly<Record<string, string>> = {
  done: "done",
  current: "current",
  pending: "pending",
  not_used: "not used",
  unrecorded: "not recorded by any file",
  unknown: "unknown",
};

async function drawn(page: Page): Promise<string[]> {
  return page.$$eval(`${RAIL} [data-stage]`, (buttons) => buttons.map((button) => (button.textContent ?? "").replace(/\s+/g, " ").trim().slice(1)));
}

async function goTo(page: Page, step: string): Promise<void> {
  await page.evaluate((hash) => (location.hash = hash), `#/draft/${SURVEY}?step=${step}`);
  await page.waitForFunction((name) => document.querySelector('[data-pane="step"] h3')?.textContent?.startsWith(name), {}, step[0]!.toUpperCase() + step.slice(1));
}

async function sheetSays(page: Page, button: string): Promise<string> {
  await page.locator(`[data-pane="step"] button::-p-text(${button})`).click();
  await page.waitForSelector('[role="dialog"][data-state="open"] li, [role="dialog"][data-state="open"] [role="alert"]');
  const said = await page.$eval('[role="dialog"][data-state="open"]', (dialog) => dialog.textContent ?? "");
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector('[role="dialog"][data-state="open"]'));
  return said;
}

describe("the draft steps, on a copy of the sample project", () => {
  let app: App;
  let page: Page;
  let before: string;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: `#/draft/${SURVEY}` });
    page = app.page;
    await page.waitForSelector(`${RAIL} [data-stage]`);
    before = projectState(app.project);
  });

  afterAll(() => app?.close());

  it.each([
    [1440, "wide"],
    [1024, "medium"],
    [375, "narrow"],
  ] as const)("draws the steps at %ipx with no horizontal scroll", async (width, tier) => {
    await atWidth(page, width, tier);
    if (tier === "medium") expect(await page.$('nav[aria-label="Draft steps, icons"]')).not.toBeNull();
    else expect(await page.$(RAIL)).not.toBeNull();
    expect(await hasHorizontalScroll(page)).toBe(false);
  });

  it("draws each stage and task as dossier status --steps reports it", async () => {
    await atWidth(page, 1440, "wide");
    const steps = cliJson<{ dossiers: Steps[] }>(app.project, ["chitragupta.draft", "dossier", "status", SURVEY, "--steps"]).dossiers[0]!;
    expect(await drawn(page)).toEqual(steps.stages.map((stage, index) => `${index + 1}. ${stage.label}, ${WORDS[stage.state]}`));
    const current = await page.$eval(`${RAIL} [aria-current="step"]`, (button) => button.textContent ?? "");
    expect(current).toContain(steps.stages.find((stage) => stage.id === steps.current)!.label);
    for (const stage of steps.stages) {
      await goTo(page, stage.id);
      const tasks = await page.$$eval("[data-task]", (found) => found.map((task) => (task.querySelector("p")?.textContent ?? "").replace(/\s+/g, " ").trim().slice(1)));
      expect(tasks).toEqual(stage.tasks.map((task) => `${task.label} (${WORDS[task.state]})`));
    }
  });

  it("answers Gate and Check outline with the CLI's verdicts", async () => {
    await goTo(page, "check");
    const gate = cliJson<{ files: { ok: boolean; citations: number }[] }>(app.project, ["chitragupta.draft", "gate", SURVEY]);
    expect(await sheetSays(page, "Gate")).toContain(gate.files[0]!.ok ? `OK, ${gate.files[0]!.citations} citations` : "FAIL");
    await goTo(page, "outline");
    expect(await sheetSays(page, "Check outline")).toContain("No outline.md");
  });

  it("draws every write focusable, named and described as not yet available", async () => {
    await goTo(page, "output");
    const writes = await page.$$eval('[data-pane="step"] [aria-disabled="true"]', (found) =>
      found.map((button) => ({ name: button.textContent?.trim(), why: document.getElementById(button.getAttribute("aria-describedby") ?? "")?.textContent, tab: (button as HTMLElement).tabIndex })),
    );
    expect(writes).toEqual(["Snapshot", "Render", "Redline"].map((name) => ({ name, why: "Not yet available in the webapp", tab: 0 })));
    await page.focus('[data-action="render"]');
    await page.waitForSelector('[data-slot="tooltip-content"]');
    const tip = await page.$eval('[data-slot="tooltip-content"]', (found) => found.textContent ?? "");
    expect(tip.replaceAll("Not yet available in the webapp", "").trim()).toBe("");
  });

  it("returns focus to the icon strip when the rail's sheet closes (Y5)", async () => {
    await atWidth(page, 1024, "medium");
    await page.locator('nav[aria-label="Draft steps, icons"] button[aria-label="Steps"]').click();
    await page.waitForSelector(`[role="dialog"] ${RAIL}`);
    await page.keyboard.press("Escape");
    await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));
    expect(await page.evaluate(() => document.activeElement?.getAttribute("aria-label"))).toBe("Steps");
  });

  it("gives every control a 44px target at 375px", async () => {
    await atWidth(page, 375, "narrow");
    expect(await smallTargets(page)).toEqual([]);
  });

  it.each(["light", "dark"])("has no serious or critical axe-core violation in the %s theme (Y3)", async (theme) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await page.waitForSelector(`${RAIL} [data-stage], nav[aria-label="Draft steps, icons"] button`);
    for (const [width, tier] of [[1440, "wide"], [1024, "medium"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      expect(await seriousViolations(page)).toEqual([]);
    }
    await atWidth(page, 1024, "medium");
    await page.locator('nav[aria-label="Draft steps, icons"] button[aria-label="Steps"]').click();
    await page.waitForSelector(`[role="dialog"] ${RAIL}`);
    expect(await seriousViolations(page)).toEqual([]);
    await page.keyboard.press("Escape");
    await atWidth(page, 1440, "wide");
  });

  it("wrote nothing in the project", () => {
    expect(projectState(app.project)).toBe(before);
  });
});
