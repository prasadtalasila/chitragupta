import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { writeAsAnaAndBen } from "./authors-kit";
import { go, READ, SLOW, TOOLBAR } from "./docs-shots";
import { type App, launch, seriousViolations } from "./harness";

const TINT = `${TOOLBAR} [data-tint]`;

function washes(page: Page, title: string): Promise<string[]> {
  return page.$$eval(`${READ} mark.agent-tint`, (marks, named) => [...new Set(marks.filter((mark) => (mark as HTMLElement).title === named).map((mark) => getComputedStyle(mark).backgroundColor))], title);
}

function filled(page: Page): Promise<(string | undefined)[]> {
  return page.$$eval("[data-author]", (found) => found.filter((each) => getComputedStyle(each.querySelector("[data-swatch]")!).backgroundColor !== "rgba(0, 0, 0, 0)").map((each) => (each as HTMLElement).dataset.author));
}

describe("Read view, on a draft by two people and an agent", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, start: "" });
    page = app.page;
    writeAsAnaAndBen(app);
    await page.setViewport({ width: 1920, height: 1080 });
    await go(page, "#/drafts/dt-overview/survey?step=content", `${READ} h1`);
  }, SLOW);

  afterAll(() => app?.close());

  it("shows each author's text in a colour of its own, and takes it off again", { timeout: SLOW }, async () => {
    await page.locator(TINT).click();
    await page.waitForSelector("[data-authors]");
    expect(await page.$eval(TINT, (button) => button.textContent)).toBe("Contributors");
    expect(await page.$$eval("[data-author]", (found) => found.map((each) => (each as HTMLElement).dataset.author))).toEqual(["person", "ana", "ben", "agents"]);
    expect(await washes(page, "Written by ana")).toEqual([]);
    expect(await filled(page)).toEqual(["agents"]);
    await page.locator('[data-author="ana"]').click();
    await page.locator('[data-author="ben"]').click();
    await page.waitForSelector(`${READ} mark[title="Written by ben"]`);
    expect(await filled(page)).toEqual(["ana", "ben", "agents"]);
    const seen = [...(await washes(page, "Written by ana")), ...(await washes(page, "Written by ben")), ...(await washes(page, "Untouched since draft-reviser wrote it"))];
    expect(new Set(seen).size).toBe(3);
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator('[data-author="ana"]').click();
    await page.waitForFunction((read) => !document.querySelector(`${read} mark[title="Written by ana"]`), {}, READ);
    expect(await washes(page, "Written by ben")).toHaveLength(1);
  });
});
