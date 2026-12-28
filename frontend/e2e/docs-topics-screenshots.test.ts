import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, it } from "vitest";

import { clickText, CORPUS_VIEW, DESKTOP, DISCOVERY, foldConsole, go, launchSample, PAPERS, PHONE, shot, SHOTS, size, SLOW, TOPICS, WEB } from "./docs-shots";
import type { App } from "./harness";

describe.skipIf(!SHOTS)("the docs' Topics screenshots, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launchSample({ papers: PAPERS });
    page = app.page;
  }, SLOW);

  afterAll(() => app?.close());

  it("the Topics views at the size and density docs/web/EXPLORE.md names, the Agent and the console folded", { timeout: SLOW }, async () => {
    await page.evaluate(() => localStorage.setItem("chitragupta.layout.corpus.agent.collapsed", "true"));
    await size(page, TOPICS, "wide");
    const topics = async (hash: string, ready: string, name: string, open?: string) => {
      await go(page, hash, ready);
      await page.reload();
      await page.waitForSelector(ready, { timeout: SLOW });
      await foldConsole(page);
      if (open) {
        await page.click(open);
        await page.waitForSelector("[data-choice], [data-cut]");
      } else {
        // The graph glides to its place, and its popup reads.
        await new Promise((done) => setTimeout(done, 1_000));
      }
      await shot(page, DISCOVERY, name);
      if (open) await page.keyboard.press("Escape");
    };
    await topics("#/corpus/topics/graph?groups=2&grouped=1", "[data-topic-canvas] canvas", "grouped");
    await topics("#/corpus/topics/table?groups=3", "[data-topic-row]", "resolution", '[data-picker="Groups"]');
    await topics("#/corpus/topics/graph?pin=digital%20twin", "[data-topic-canvas] canvas", "topic-circles");
    await topics("#/corpus/topics/disagreements", "[data-answer-card] [data-semantic-only]", "disagreement");
    await topics("#/corpus/topics/graph?pin=digital%20twin&pin=interoperability%20standards&ask=path-semantic", "[data-topic-canvas] canvas", "path");
    await topics("#/corpus/topics/path?pin=digital%20twin&pin=anomaly%20detection&ask=why", "[data-answer-card] [data-says]", "absence");
    await topics("#/corpus/topics/graph?pin=digital%20twin&sel=digital%20twin", "[data-papers-table]", "topic-papers");
    await topics("#/corpus/topics/graph?pin=digital%20twin&link=digital%20twin&link=anomaly%20detection", "[data-link-card]", "link-papers");
    await topics("#/corpus/topics/table?origins=seed,keyword,corroborated", "[data-topic-row]", "topic-filters", "[data-filters]");
    await go(page, "#/corpus/discover?ask=share&a=digital%20twin&b=anomaly%20detection&origins=seed,keyword,corroborated", "[data-answer] li");
    await shot(page, DISCOVERY, "ask", '[data-pane="view"]', -140);
    await size(page, PHONE, "narrow");
    await topics("#/corpus/topics/table?groups=2", "[data-topic-row]", "phone");
  });
});

describe.skipIf(!SHOTS)("the docs' sync screenshot, on a copy of the sample project with a slow stand-in pdftotext", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    process.env.PARSER_WORKERS = "2";
    app = await launchSample({ papers: PAPERS, start: "#/corpus/sync", slow: 8 });
    page = app.page;
    await size(page, DESKTOP, "wide");
    await page.reload();
  }, SLOW);

  afterAll(async () => {
    delete process.env.PARSER_WORKERS;
    await app?.close();
  });

  it("Maintain › Sync and enrich while a sync runs", { timeout: SLOW }, async () => {
    await page.waitForSelector(`${CORPUS_VIEW} [data-sync-form]`);
    await page.locator(`${CORPUS_VIEW} [data-sync-form] input[name="reparse"]`).click();
    await clickText(page, `${CORPUS_VIEW} [data-sync-form]`, "Start sync");
    await page.waitForSelector('[role="dialog"] [data-confirm-option="reparse"]');
    await clickText(page, '[role="dialog"]', "Confirm and start");
    await page.waitForFunction(() => /Syncing [2-4] of 5/.test(document.querySelector("[data-status-bar] [data-job-line]")?.textContent ?? ""), { timeout: SLOW });
    await shot(page, WEB, "sync-desktop");
  });
});
