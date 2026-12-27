import { appendFileSync } from "node:fs";
import { join } from "node:path";

import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch } from "./harness";
import { cliJson } from "./reads";

const BOOK = "content/drafts/twin-basics";
const CHAPTER = `${BOOK}/ch-staleness.md`;

describe("a chapter's changes since its last snapshot, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: [], start: "" });
    page = app.page;
    cliJson(app.project, ["chitragupta.draft", "dossier", "init", CHAPTER, "--genre", "textbook-chapter"]);
    for (const label of ["first", "before the edit"]) {
      cliJson(app.project, ["chitragupta.draft", "dossier", "snapshot", CHAPTER, "--label", label]);
      appendFileSync(join(app.project, CHAPTER), `\nWritten after ${label}.\n`);
    }
    await page.evaluate((hash) => (location.hash = hash), `#/book/${BOOK}?stop=chapters`);
    await page.reload();
    await page.waitForSelector("[data-chapters] [data-chapter]");
  });

  afterAll(() => app?.close());

  it("shows them from the chapter's menu, and does not run the diff again on a reload", async () => {
    const diffs: string[] = [];
    page.on("request", (request) => {
      if (request.url().endsWith("/api/draft/diff")) diffs.push(request.url());
    });
    await page.locator('[data-chapter="ch-staleness"] [data-chapter-more]').click();
    await page.locator('[data-item="changes"]').click();
    await page.waitForSelector("[data-change-report]");
    expect(await page.$eval("[data-change-report] h3", (found) => found.textContent)).toBe("Changes since 002 · before the edit");
    expect(page.url()).toMatch(/\?step=versions$/);
    await page.reload();
    await page.waitForSelector("[data-versions] [data-version]");
    expect(await page.$("[data-change-report]")).toBeNull();
    expect(diffs).toHaveLength(1);
  });
});
