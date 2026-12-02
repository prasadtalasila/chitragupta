import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch, seriousViolations, shortcut, textOf } from "./harness";

const PANE = '[data-pane="agent"]';
const BOX = "#agent-prompt";
const CARD = '[role="alertdialog"]';
const SIGN = 'python -m chitragupta.draft spec sign content/drafts/x --by "A Person"';

function bash(command: string, run?: number): object {
  return { tool: "Bash", input: { command }, ...(run ? { run } : {}) };
}

async function send(page: Page, steps: object[]): Promise<void> {
  await page.waitForFunction((box) => !(document.querySelector(box) as HTMLTextAreaElement).closest("[inert]"), {}, BOX);
  await page.focus(BOX);
  await page.$eval(BOX, (box, value) => {
    const area = box as HTMLTextAreaElement;
    area.value = value;
    area.dispatchEvent(new Event("input"));
  }, JSON.stringify(steps));
  await page.keyboard.down("Control");
  await page.keyboard.press("Enter");
  await page.keyboard.up("Control");
  await page.waitForFunction((box) => (document.querySelector(box) as HTMLTextAreaElement).value === "", {}, BOX);
}

function active(page: Page): Promise<string> {
  return page.evaluate(() => {
    const element = document.activeElement as HTMLElement;
    return element.getAttribute("role") ?? element.id ?? element.textContent?.trim() ?? "";
  });
}

function focusedText(page: Page): Promise<string> {
  return page.evaluate(() => document.activeElement?.textContent?.trim() ?? "");
}

function buttons(page: Page): Promise<string[]> {
  return page.$$eval(`${CARD} button`, (found) => found.map((button) => button.textContent?.trim() ?? ""));
}

async function answer(page: Page, name: string): Promise<void> {
  await page.locator(`${CARD} button::-p-text(${name})`).click();
  await page.waitForFunction((card) => !document.querySelector(card), {}, CARD);
}

async function idle(page: Page): Promise<void> {
  await page.waitForFunction((pane) => ![...document.querySelectorAll(`${pane} button`)].some((b) => b.textContent?.trim() === "Stop"), {}, PANE);
}

describe("the approval card, asked by a stand-in Claude Code through the server", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch();
    page = app.page;
    await textOf(page, PANE, "asks you before");
  });

  afterAll(() => app?.close());

  it("appears with focus on itself, blocks the pane behind it, and keeps Tab inside", async () => {
    await send(page, [bash("ls", 1)]);
    await page.waitForSelector(CARD);
    expect(await textOf(page, CARD, "ls")).toContain("Allow this command?");
    expect(await active(page)).toBe("alertdialog");
    expect(await buttons(page)).toEqual(["Once", "For this conversation", "Deny"]);
    const blocked = await page.evaluate((box) => ({
      conversation: Boolean(document.querySelector('[aria-label="Conversation"]')?.closest("[inert]")),
      prompt: Boolean(document.querySelector(box)?.closest("[inert]")),
    }), BOX);
    expect(blocked).toEqual({ conversation: true, prompt: true });
    await page.click(BOX);
    expect(await active(page)).not.toBe("agent-prompt");
    await page.focus(CARD);
    const order: string[] = [];
    for (let press = 0; press < 4; press += 1) {
      await page.keyboard.press("Tab");
      order.push(await focusedText(page));
    }
    expect(order).toEqual(["Once", "For this conversation", "Deny", "Once"]);
  });

  it("answers nothing on Esc or Enter on the card, and is still there after a reload", async () => {
    await page.focus(CARD);
    await page.keyboard.press("Escape");
    await page.keyboard.press("Enter");
    await page.reload();
    await page.waitForSelector(CARD);
    expect(await buttons(page)).toEqual(["Once", "For this conversation", "Deny"]);
  });

  it.each([
    ["light", 1440, "wide"],
    ["dark", 375, "narrow"],
  ])("has no serious or critical axe-core violation with the card open, %s at %ipx", async (theme, width, tier) => {
    await page.evaluate((mode) => localStorage.setItem("chitragupta.theme", mode), theme);
    await page.reload();
    await atWidth(page, width, tier);
    await page.waitForSelector(CARD);
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("runs the command on Once, says so, and gives focus back to the prompt box", async () => {
    await atWidth(page, 1440, "wide");
    await page.waitForSelector(CARD);
    await page.focus(CARD);
    await page.keyboard.press("Tab");
    await page.keyboard.press("Enter");
    await textOf(page, PANE, "You allowed this once.");
    await textOf(page, `${PANE} [data-item="command"]`, '"code": 0');
    await idle(page);
    expect(await active(page)).toBe("agent-prompt");
  });

  it("covers the same command again after For this conversation", async () => {
    await send(page, [bash("pwd", 1), bash("pwd", 1)]);
    await page.waitForSelector(CARD);
    await answer(page, "For this conversation");
    await idle(page);
    const results = await page.$$eval(`${PANE} [data-item="command"]`, (items) => items.slice(-2).map((item) => item.textContent ?? ""));
    expect(results.every((text) => text.includes('"code": 0'))).toBe(true);
    expect(await page.$(CARD)).toBeNull();
  });

  it("offers only Once and Deny for a sign-off, with its own text, and Deny refuses it", async () => {
    await send(page, [bash(SIGN)]);
    await page.waitForSelector(CARD);
    expect(await textOf(page, CARD, "Sign-off")).toContain("This records that YOU");
    expect(await buttons(page)).toEqual(["Once", "Deny"]);
    await answer(page, "Deny");
    await textOf(page, PANE, "You denied this.");
    await idle(page);
  });

  it("shows 1 of 2 while two requests wait at once, and answers each in turn", async () => {
    await send(page, [{ together: [bash("ls", 1), bash("uname", 1)] }]);
    await textOf(page, CARD, "1 of 2");
    expect(await textOf(page, `${CARD} #approval-subject`, "ls")).toBe("ls");
    await page.locator(`${CARD} button::-p-text(Once)`).click();
    await textOf(page, `${CARD} #approval-subject`, "uname");
    expect(await page.$eval(CARD, (card) => card.textContent)).not.toContain("of 2");
    await answer(page, "Deny");
    await textOf(page, PANE, "You denied this.");
    await idle(page);
    const results = await page.$$eval(`${PANE} [data-item="command"]`, (items) => items.slice(-2).map((item) => item.textContent ?? ""));
    expect(results[0]).toContain('"code": 0');
    expect(results[1]).not.toContain('"code": 0');
  });

  it("leaves focus in another pane and announces the card, which Ctrl+Shift+3 then reaches", async () => {
    await send(page, [{ text: "Thinking it over first.", chunks: 6, delay: 0.25 }, bash("ls")]);
    await shortcut(page, "2");
    await page.waitForSelector(CARD);
    expect(await page.evaluate(() => document.activeElement?.closest("[data-pane]")?.getAttribute("data-pane"))).toBe("paper");
    expect(await textOf(page, `${PANE} [aria-live="assertive"]`, "waiting")).toBe(
      "The agent is waiting for your answer: Allow this command? Press Ctrl+Shift+3 to answer.",
    );
    await shortcut(page, "3");
    await page.waitForFunction(() => document.activeElement?.getAttribute("role") === "alertdialog");
  });

  it("is settled by Stop, which stays usable while the card waits", async () => {
    await page.locator(`${PANE} button::-p-text(Stop)`).click();
    await page.waitForFunction((card) => !document.querySelector(card), {}, CARD);
    await textOf(page, PANE, "Stopped");
    await idle(page);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
