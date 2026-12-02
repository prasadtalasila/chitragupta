import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, launch, seriousViolations, textOf, watchedPage } from "./harness";

describe("the built webapp, served by chitragupta webapp, in headless Chrome", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch();
    page = app.page;
  });

  afterAll(() => app?.close());

  it("shows the brand, the project and the connection in the top bar", async () => {
    const text = await textOf(page, "header", "a-project");
    expect(text).toContain("chitragupta");
    expect(await textOf(page, "header", "Connected")).toContain("Connected");
  });

  it("takes the token out of the URL and keeps it in sessionStorage", async () => {
    const token = new URL(app.url).hash.replace("#token=", "");
    expect(page.url()).toMatch(/#\/$/);
    expect(page.url()).not.toContain(token);
    expect(await page.evaluate(() => sessionStorage.getItem("chitragupta.token"))).toBe(token);
  });

  it("tells a browser without the token that it has none", async () => {
    const fresh = await watchedPage(app.browser, app.problems);
    await fresh.goto(new URL("/", app.url).href);
    expect(await textOf(fresh, '[data-pane="agent"]', "no token")).toContain("This page has no token.");
    expect(await fresh.evaluate(() => sessionStorage.getItem("chitragupta.token"))).toBeNull();
    await fresh.close();
  });

  it("serves the third-party licence notices without the token", async () => {
    const response = await fetch(new URL("/THIRD-PARTY-LICENSES.txt", app.url));
    expect(response.status).toBe(200);
    const text = await response.text();
    expect(text).toContain("Name: @vue/runtime-core");
    expect(text).toContain("Name: pinia");
    expect(text).toContain("Name: tailwindcss");
  });

  it("finds a seeded critical violation with axe-core", async () => {
    const seeded = await (app.browser).newPage();
    await seeded.setContent('<!doctype html><html lang="en"><title>t</title><main><button></button></main>');
    expect(await seriousViolations(seeded)).toContain("button-name (critical)");
    await seeded.close();
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
