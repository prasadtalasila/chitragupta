import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, textOf } from "./harness";
import { leavePrompts } from "./page-checks";

const START = "#/drafts/dt-overview/survey";
const READ = "[data-read-side] [data-read]";
const TOOLBAR = '[role="toolbar"][aria-label="Draft"]';

async function reloaded(page: Page): Promise<void> {
  await page.reload();
  await page.waitForSelector(`${READ} h1`);
}

async function typedInEdit(page: Page, text: string): Promise<void> {
  await page.locator(`${TOOLBAR} [data-mode="edit"]`).click();
  await page.waitForSelector("[data-edit-side] .cm-content");
  await page.click("[data-edit-side] .cm-content");
  await page.keyboard.type(text);
  await textOf(page, "[data-edit-side]", "Unsaved changes");
}

describe("leaving the page with draft text unsaved, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: ["sample_dt_overview_2024"], start: START });
    page = app.page;
    await page.waitForSelector(`${READ} h1`);
  });

  afterAll(() => app?.close());

  it("asks before a reload while the editor holds unsaved text, and not once it is saved or there is none", async () => {
    await reloaded(page);
    expect(leavePrompts(page)).toBe(0);
    await typedInEdit(page, "x");
    await reloaded(page);
    expect(leavePrompts(page)).toBe(1);
    await typedInEdit(page, "y");
    app.expected.push("503 /api/review/uncited/refile");
    await page.locator("[data-editor-save]").click();
    await textOf(page, "[data-edit-side]", "Saved on disk");
    await reloaded(page);
    expect(leavePrompts(page)).toBe(1);
  });

  it("asks while unsaved text waits behind Read, after a switch from Edit", async () => {
    await typedInEdit(page, "z");
    await page.locator(`${TOOLBAR} [data-mode="read"]`).click();
    await page.waitForFunction(() => document.querySelector("[data-document]")?.getAttribute("data-mode") === "read");
    await reloaded(page);
    expect(leavePrompts(page)).toBe(2);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
