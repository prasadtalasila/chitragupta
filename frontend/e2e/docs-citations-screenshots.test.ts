import { copyFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { DISCOVERY, foldConsole, launchSample, PAPERS, ROOT, shot, SHOTS, size, SLOW, TOPICS } from "./docs-shots";
import type { App } from "./harness";

const NETWORK = join(ROOT, "tests", "fixtures", "citations", "network.gexf");
const CARD = "[data-citation-details] h3";

describe.skipIf(!SHOTS)("the docs' Citations screenshots, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launchSample({ papers: PAPERS });
    page = app.page;
  }, SLOW);

  afterAll(() => app?.close());

  it("the Citations views at the size and density docs/web/EXPLORE.md names, the Agent and the console folded", { timeout: SLOW }, async () => {
    await page.evaluate(() => localStorage.setItem("chitragupta.layout.corpus.agent.collapsed", "true"));
    await size(page, TOPICS, "wide");
    const citations = async (hash: string, ready: string, name: string, open?: string) => {
      await page.evaluate((to) => (location.hash = to), hash);
      await page.reload();
      await page.waitForSelector(ready, { timeout: SLOW });
      await foldConsole(page);
      // The graph glides to its place, and a popup reads.
      await new Promise((done) => setTimeout(done, 1_500));
      if (open) {
        await page.click(open);
        await page.waitForSelector("[data-filter]");
      }
      await shot(page, DISCOVERY, name);
      if (open) await page.keyboard.press("Escape");
    };
    await citations("#/corpus/citations/table", "#no-network", "citations-no-file");
    copyFileSync(NETWORK, join(app.project, "papers", "citation-network.gexf"));
    await citations("#/corpus/citations/table?sel=W1000000001", CARD, "citations-table");
    await citations("#/corpus/citations/table?sel=sample_dt_overview_2024", CARD, "citations-corpus-paper");
    await citations("#/corpus/citations/table?filter=cited_by_count:10..", "[data-citation-row]", "citations-filters", "[data-filters]");
    await citations("#/corpus/citations/graph?around=sample_dt_overview_2024", "[data-citation-canvas] canvas", "citations-graph");
    expect(app.problems).toEqual([]);
  });
});
