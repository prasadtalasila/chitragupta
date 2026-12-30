import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, launch, shortcut, stop, textOf } from "./harness";

const PANE = '[data-pane="agent"]';
const BOX = "#agent-prompt";

function slowly(text: string, chunks: number, delay: number): string {
  return JSON.stringify([{ text, chunks, delay }]);
}

async function typeInto(page: Page, text: string): Promise<void> {
  await page.$eval(BOX, (box, value) => {
    const area = box as HTMLTextAreaElement;
    area.value = value;
    area.dispatchEvent(new Event("input"));
  }, text);
}

async function primary(page: Page, key: "Enter" | "Period"): Promise<void> {
  await page.keyboard.down("Control");
  await page.keyboard.press(key);
  await page.keyboard.up("Control");
}

async function idle(page: Page): Promise<void> {
  await page.waitForFunction((pane) => ![...document.querySelectorAll(`${pane} button`)].some((b) => b.textContent?.trim() === "Stop"), {}, PANE);
}

async function running(page: Page): Promise<void> {
  await page.waitForFunction((pane) => [...document.querySelectorAll(`${pane} button`)].some((b) => b.textContent?.trim() === "Stop"), { timeout: 20_000 }, PANE);
}

async function send(page: Page, text: string): Promise<void> {
  await idle(page);
  await page.focus(BOX);
  await typeInto(page, text);
  await primary(page, "Enter");
  await page.waitForFunction((box) => (document.querySelector(box) as HTMLTextAreaElement).value === "", {}, BOX);
}

function conversation(page: Page): Promise<string> {
  return page.$eval(PANE, (pane) => pane.querySelector('[aria-label="Conversation"]')?.textContent ?? "");
}

function replies(page: Page): Promise<string> {
  return page.$$eval(`${PANE} [data-item="text"]`, (items) => items.map((item) => item.textContent ?? "").join("\n"));
}

async function replyLength(page: Page, text: string): Promise<number> {
  const shown = await replies(page);
  let length = 0;
  while (length < text.length && shown.includes(text.slice(0, length + 1))) length += 1;
  return length;
}

async function growing(page: Page, text: string, after: number): Promise<number> {
  await page.waitForFunction(
    (pane, whole, before) => {
      const shown = [...document.querySelectorAll(`${pane} [data-item="text"]`)].map((item) => item.textContent ?? "").join("\n");
      let length = 0;
      while (length < whole.length && shown.includes(whole.slice(0, length + 1))) length += 1;
      return length > before;
    },
    {},
    PANE,
    text,
    after,
  );
  return replyLength(page, text);
}

function cuttableStreams(): void {
  const real = window.fetch.bind(window);
  const state = window as unknown as { cuts: (() => void)[]; sent: string[] };
  state.cuts = [];
  state.sent = [];
  window.fetch = async (input, init) => {
    const response = await real(input, init);
    if (!String(input).endsWith("/api/agent/session") || !response.body) return response;
    state.sent.push(String(init?.body));
    const reader = response.body.getReader();
    let stream!: ReadableStreamDefaultController<Uint8Array>;
    const body = new ReadableStream<Uint8Array>({
      start: (controller) => void (stream = controller),
      pull: async (controller) => {
        const chunk = await reader.read();
        if (chunk.done) controller.close();
        else controller.enqueue(chunk.value);
      },
    });
    state.cuts.push(() => {
      void reader.cancel();
      stream.error(new TypeError("network"));
    });
    return new Response(body, { status: response.status, headers: response.headers });
  };
}

async function cut(page: Page): Promise<number> {
  return page.evaluate(() => {
    const state = window as unknown as { cuts: (() => void)[] };
    state.cuts.at(-1)?.();
    return state.cuts.length;
  });
}

async function reattached(page: Page, streams: number): Promise<void> {
  await page.waitForFunction((count) => (window as unknown as { cuts: unknown[] }).cuts.length > count, {}, streams);
}

async function finished(page: Page, text: string): Promise<void> {
  await growing(page, text, text.length - 1);
}

describe("the Agent pane, talking to a stand-in Claude Code through the server", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch();
    page = app.page;
  });

  afterAll(() => app?.close());

  it("connects through the stream and shows the empty state and the stream's scope", async () => {
    await textOf(page, "header", "Connected");
    expect(await textOf(page, "[data-agent-grant]", "Reads only")).toContain("Reads only");
    expect(await textOf(page, PANE, "asks you before")).toContain("It asks you before it writes anything but a reader report.");
  });

  it("lands Ctrl+Shift+3 in the prompt box", async () => {
    await page.focus("body");
    await shortcut(page, "3");
    await page.waitForFunction((box) => document.activeElement === document.querySelector(box), {}, BOX);
  });

  it("streams a reply in place under its prompt, then shows the session id", async () => {
    const reply = "The stand-in agent answers in twelve slow pieces.";
    const prompt = slowly(reply, 12, 0.15);
    await send(page, prompt);
    const first = await growing(page, reply, 0);
    expect(first).toBeLessThan(reply.length);
    await finished(page, reply);
    expect(await conversation(page)).toContain(prompt);
    const copy = await page.waitForSelector('[aria-label^="Copy resume command for session "]');
    expect(await copy?.evaluate((button) => button.textContent?.trim().length)).toBe(8);
  });

  it("keeps streaming across the four widths with the text box's content kept, and Esc does not end it", async () => {
    const reply = "A long reply that keeps arriving while the window changes its width four times over.";
    await send(page, slowly(reply, 40, 0.12));
    await page.focus(BOX);
    await page.keyboard.type("kept words");
    let shown = await growing(page, reply, 0);
    for (const [width, tier] of [[1024, "medium"], [768, "narrow"], [375, "narrow"], [1440, "wide"]] as const) {
      await atWidth(page, width, tier);
      expect(await page.$eval(BOX, (box) => (box as HTMLTextAreaElement).value)).toBe("kept words");
      shown = await growing(page, reply, shown);
    }
    await page.focus(BOX);
    await page.keyboard.press("Escape");
    await finished(page, reply);
    await typeInto(page, "");
  });

  it("recalls the last prompt with the up arrow in an empty box", async () => {
    await page.focus(BOX);
    await page.keyboard.press("ArrowUp");
    expect(await page.$eval(BOX, (box) => (box as HTMLTextAreaElement).value)).toContain("A long reply");
    await typeInto(page, "");
  });

  it("stops a running turn with Stop, and with Ctrl+.", async () => {
    const reply = "This reply would take far too long to finish, so it is stopped.";
    await send(page, slowly(reply, 60, 0.2));
    await growing(page, reply, 0);
    await page.locator(`${PANE} button::-p-text(Stop)`).click();
    await textOf(page, PANE, "Stopped");
    await idle(page);
    await send(page, slowly(reply, 60, 0.2));
    await running(page);
    await primary(page, "Period");
    await page.waitForFunction((pane) => (document.querySelector(pane)?.textContent?.split("Stopped").length ?? 0) === 3, { timeout: 20_000 }, PANE);
  });

  it("replays the current turn with its prompt after a reload", async () => {
    const reply = "Still arriving after the page reloads, under the prompt it answers.";
    const prompt = slowly(reply, 20, 0.15);
    await send(page, prompt);
    await growing(page, reply, 0);
    await page.reload();
    await finished(page, reply);
    expect(await conversation(page)).toContain(prompt);
    expect(await textOf(page, PANE, "Earlier turns")).toContain("the agent still has them");
  });

  it("shows a reply whole and once after its stream breaks twice mid-turn", async () => {
    await page.evaluateOnNewDocument(cuttableStreams);
    await page.reload();
    await page.waitForSelector(BOX);
    await textOf(page, "header", "Connected");
    const reply = "Every word of this reply arrives exactly once, though the stream breaks twice before its end.";
    await send(page, slowly(reply, 45, 0.12));
    let shown = await growing(page, reply, 0);
    for (let round = 0; round < 2; round += 1) {
      await reattached(page, await cut(page));
      shown = await growing(page, reply, shown);
    }
    await finished(page, reply);
    await idle(page);
    const items = await page.$$eval(`${PANE} [data-item="text"]`, (found) => found.map((item) => item.textContent ?? ""));
    expect(items.filter((item) => item.includes("Every word"))).toEqual([expect.stringContaining(reply)]);
    expect(items.join("").split("Every word").length).toBe(2);
    const sent = await page.evaluate(() => (window as unknown as { sent: string[] }).sent.map((body) => JSON.parse(body) as { after?: number }));
    expect(sent.slice(-2).every((body) => (body.after ?? 0) > 0)).toBe(true);
    const cuts = app.problems.filter((problem) => problem.startsWith("failed (NS_BASE_STREAM_CLOSED)") && problem.endsWith("/api/agent/session"));
    expect(cuts.length).toBeLessThanOrEqual(2);
    for (const each of cuts) app.problems.splice(app.problems.indexOf(each), 1);
  });

  it("asks before a new conversation, then starts afresh", async () => {
    await page.locator('[aria-label="New conversation"]').click();
    const dialog = await page.waitForSelector('[role="dialog"]');
    expect(await dialog?.evaluate((found) => found.textContent)).toContain("any card waiting is denied");
    await page.locator('[role="dialog"] button::-p-text(Start a new conversation)').click();
    await textOf(page, PANE, "It asks you before it writes anything but a reader report.");
    expect(await page.$('[aria-label^="Copy resume command"], [aria-label^="Copy session id"]')).toBeNull();
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });

  it("goes offline when the server stops, and says it is trying again", async () => {
    await stop(app.server);
    await textOf(page, "header", "Offline");
    expect(await textOf(page, PANE, "not answering")).toContain("The server is not answering. Trying again…");
  });
});

describe("the control beside Send, with a stand-in Claude Code that lists models", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    process.env.FAKE_CLAUDE_MODELS = "1";
    app = await launch();
    page = app.page;
  });

  afterAll(async () => {
    delete process.env.FAKE_CLAUDE_MODELS;
    await app?.close();
  });

  it("chooses a model and effort, fixes them at the first message, and keeps them over a reload", async () => {
    await (await page.waitForSelector("[data-model-control]"))?.click();
    await page.waitForSelector("select[data-model]");
    await page.select("select[data-model]", "model-a");
    await page.waitForSelector("select[data-effort]");
    await page.select("select[data-effort]", "high");
    await textOf(page, "[data-model-control]", "Model A · high");
    await page.keyboard.press("Escape");
    await send(page, "hello");
    await finished(page, "hello");
    await page.waitForSelector("[data-model-control][data-fixed]");
    await page.reload();
    await page.waitForSelector("[data-model-control][data-fixed]");
    expect(await textOf(page, "[data-model-control]", "Model A · high")).toContain("Model A · high");
  });
});
