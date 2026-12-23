import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, hasHorizontalScroll, launch, seriousViolations, textOf } from "./harness";
import { PANE } from "./paper-measure";

const OVERVIEW = "sample_dt_overview_2024";

describe("the Paper pane, on a paper with figures and equations", () => {
  let app: App;
  const NAME = `${OVERVIEW}_artifacts/picture_000000.png`;

  // Docling's four outputs for the paper, as the enrichment layer writes them.
  function plant(project: string): void {
    const docling = join(project, "content", "docling");
    const at = (suffix: string) => join(docling, `${OVERVIEW}${suffix}`);
    const passages = JSON.parse(readFileSync(at(".passages.json"), "utf8")) as { text: string; label: string; page: number }[];
    passages.splice(1, 0, { text: "a & = \\frac { d x } { d t } \\\\ b & = u", label: "formula", page: 1 });
    writeFileSync(at(".passages.json"), JSON.stringify(passages));
    writeFileSync(at(".md"), `![Image](${NAME})\n\n${passages[0]!.text}\n`);
    writeFileSync(at(".figures.json"), JSON.stringify([{ page: 1, caption: "Fig. 1: The loop.", cite: "c", image: NAME, bbox: [0, 900, 1600, 0] }]));
    mkdirSync(join(docling, `${OVERVIEW}_artifacts`));
    writeFileSync(join(docling, NAME), Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", "base64"));
  }

  beforeAll(async () => {
    app = await launch({ papers: [OVERVIEW] });
    await textOf(app.page, "header", "Connected");
    plant(app.project);
  });

  afterAll(() => app?.close());

  it("draws the figure above its passage and typesets the equation, within the page's policy", async () => {
    const page = app.page;
    await page.evaluate((hash) => (location.hash = hash), `#/paper/${OVERVIEW}`);
    await page.waitForFunction((pane) => (document.querySelector<HTMLImageElement>(`${pane} [data-figure] img`)?.naturalWidth ?? 0) > 0, {}, PANE);
    await page.waitForSelector(`${PANE} article[data-passage] math mfrac`);
    expect(await textOf(page, `${PANE} [data-figure]`, "Fig. 1: The loop.")).toContain("Page 1");
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("scales a wide figure to the pane at every width, with no passage over another", async () => {
    const page = app.page;
    for (const [width, tier] of [[1024, "medium"], [1440, "wide"]] as const) {
      await atWidth(page, width, tier);
      await page.waitForSelector(`${PANE} [data-figure] img`);
      const over = await page.$eval(`${PANE} [data-figure] img`, (img) => img.getBoundingClientRect().right - img.closest("article")!.getBoundingClientRect().right);
      expect(over).toBeLessThanOrEqual(0);
      expect(await hasHorizontalScroll(page)).toBe(false);
      await page.waitForFunction((pane) => {
        const boxes = [...document.querySelectorAll(`${pane} article[data-passage]`)].map((one) => one.getBoundingClientRect()).sort((a, b) => a.top - b.top);
        return boxes.slice(1).every((box, index) => box.top >= boxes[index]!.bottom - 0.5);
      }, {}, PANE);
    }
    expect(app.problems).toEqual([]);
  });
});
