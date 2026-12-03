import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, sendSteps, textOf } from "./harness";

const PANE = '[data-pane="agent"]';
const CARD = '[role="alertdialog"]';

describe("the Agent pane with a stand-in OpenCode behind the server", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ agent: "opencode" });
    page = app.page;
    await textOf(page, PANE, "asks you before");
  });

  afterAll(() => app?.close());

  it("asks with the card, runs the command once allowed, and shows its result", async () => {
    await sendSteps(page, [{ tool: "bash", input: { command: "ls", description: "List" } }, { whole: "Listed the project." }]);
    await page.waitForSelector(CARD);
    expect(await textOf(page, CARD, "ls")).toContain("Allow this command?");
    await page.locator(`${CARD} button::-p-text(Once)`).click();
    await page.waitForFunction((card) => !document.querySelector(card), {}, CARD);
    const shown = await textOf(page, PANE, 'ran {"command": "ls"');
    expect(shown).toContain("You allowed this once.");
    await page.waitForFunction(
      (where, text) => (document.querySelector(where)?.textContent ?? "").split(text).length > 2,
      {},
      PANE,
      "Listed the project.",
    );
    await page.waitForSelector('[aria-label^="Copy resume command for session "]');
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
