import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, atWidth, FIREFOX, hasHorizontalScroll, launch, seriousViolations, textOf, watchedPage } from "./harness";
import { smallTargets } from "./reads";

const PAPERS = ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"];
const SURVEY = "content/drafts/dt-overview/survey.md";
const HOST = "[data-command-host]";

describe("the built webapp, served by chitragupta webapp, in a headless browser", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ start: "" });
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

  it("refuses a <style> that does not carry this page load's nonce", async () => {
    const planted = await app.browser.newPage();
    await planted.goto(new URL("/", app.url).href);
    const earlier = await planted.$eval('meta[name="csp-nonce"]', (meta) => (meta as HTMLMetaElement).content);
    await planted.reload();
    const refused: string[] = [];
    for (const nonce of ["", earlier]) {
      refused.push(
        await planted.evaluate(
          (label) =>
            new Promise<string>((done) => {
              document.addEventListener("securitypolicyviolation", (event) => done(event.violatedDirective), { once: true });
              const style = document.createElement("style");
              if (label) style.nonce = label;
              style.textContent = "body { background-color: rgb(255, 0, 0) !important; }";
              document.head.append(style);
            }),
          nonce,
        ),
      );
    }
    expect(refused).toEqual(["style-src-elem", "style-src-elem"]);
    expect(await planted.evaluate(() => getComputedStyle(document.body).backgroundColor)).not.toBe("rgb(255, 0, 0)");
    await planted.close();
  });

  it("finds a seeded critical violation with axe-core", async () => {
    const seeded = await (app.browser).newPage();
    await seeded.setContent('<!doctype html><html lang="en"><title>t</title><main><button></button></main>');
    expect(await seriousViolations(seeded)).toEqual(["button-name (critical): button"]);
    await seeded.close();
  });

  it("counts a request a reload abandons as nothing wrong, and one the page itself aborts as a failure", async () => {
    const seen: string[] = [];
    const watched = await watchedPage(app.browser, seen);
    await watched.goto(app.url);
    await textOf(watched, "header", "Connected");
    const notices = new URL("/THIRD-PARTY-LICENSES.txt", app.url).href;
    const send = async (abortable: boolean) => {
      const sent = watched.waitForRequest(notices);
      await watched.evaluate(
        (url, own) => {
          const held = window as unknown as { held?: AbortController };
          held.held = own ? new AbortController() : undefined;
          void fetch(url, { cache: "no-store", signal: held.held?.signal }).catch(() => undefined);
        },
        notices,
        abortable,
      );
      await sent;
    };
    app.server.kill("SIGSTOP");
    try {
      await send(false);
      const navigating = watched.waitForRequest((request) => request.isNavigationRequest());
      const reloaded = watched.reload();
      await navigating;
      app.server.kill("SIGCONT");
      await reloaded;
      await textOf(watched, "header", "Connected");
      expect(seen).toEqual([]);
      app.server.kill("SIGSTOP");
      await send(true);
      const failed = new Promise((done) => watched.once("requestfailed", done));
      await watched.evaluate(() => (window as unknown as { held: AbortController }).held.abort());
      await failed;
    } finally {
      app.server.kill("SIGCONT");
    }
    expect(seen).toEqual([`failed (${FIREFOX ? "NS_BINDING_ABORTED" : "net::ERR_ABORTED"}): ${notices}`]);
    await watched.close();
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});

async function openView(page: Page, hash: string, leaf: string, field?: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForFunction((name) => document.querySelector("[data-command-host] h2")?.textContent === name, {}, leaf);
  await page.waitForSelector(`${HOST} button[type="submit"]`);
  if (field) await page.waitForSelector(`${HOST} [data-field="${field}"] input`);
}

async function ran(page: Page, leaf: string): Promise<string> {
  return textOf(page, `${HOST} details code`, leaf);
}

describe("the Commands screen, on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ sample: true, papers: PAPERS, start: "#/commands" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it.each([
    [1440, "wide"],
    [1024, "medium"],
    [768, "narrow"],
    [375, "narrow"],
  ] as const)("runs doctor and review coverage at %ipx, with no horizontal scroll and no serious finding", async (width, tier) => {
    await atWidth(page, width, tier);
    await openView(page, "#/commands/doctor", "doctor");
    await page.focus(`${HOST} button[type="submit"]`);
    await page.keyboard.down("Control");
    await page.keyboard.press("Enter");
    await page.keyboard.up("Control");
    expect(await ran(page, "doctor")).toContain("chitragupta");
    await openView(page, `#/commands/review/coverage?draft=${SURVEY}&queries=digital%20twin`, "review coverage", "draft");
    expect(await page.$eval(`${HOST} [data-field="draft"] input`, (input) => (input as HTMLInputElement).value)).toBe(SURVEY);
    expect(await page.$(`${HOST} details`)).toBeNull();
    await page.click(`${HOST} button[type="submit"]`);
    expect(await ran(page, "review coverage")).toContain(SURVEY);
    expect(await hasHorizontalScroll(page)).toBe(false);
    expect(await seriousViolations(page)).toEqual([]);
    if (width === 375) expect(await smallTargets(page)).toEqual([]);
  });

  it("opens the list in a sheet at 1024px, and a choice there opens its view", async () => {
    await atWidth(page, 1024, "medium");
    await openView(page, "#/commands/doctor", "doctor");
    await page.locator('[data-pane="view"] button::-p-text(All commands)').click();
    await page.waitForSelector('[role="dialog"][data-state="open"] [data-command-list]');
    expect(await seriousViolations(page)).toEqual([]);
    await page.locator('[role="dialog"] a::-p-text(review agenda)').click();
    await page.waitForFunction(() => !document.querySelector('[role="dialog"][data-state="open"]'));
    expect(page.url()).toContain("#/commands/review/agenda");
  });

  it("has no serious or critical axe-core violation on a report in the dark theme", async () => {
    await page.evaluate(() => localStorage.setItem("chitragupta.theme", "dark"));
    await page.reload();
    for (const [width, tier] of [[1440, "wide"], [375, "narrow"]] as const) {
      await atWidth(page, width, tier);
      await openView(page, "#/commands/doctor", "doctor");
      await page.click(`${HOST} button[type="submit"]`);
      await ran(page, "doctor");
      expect(await seriousViolations(page)).toEqual([]);
    }
    await page.evaluate(() => localStorage.setItem("chitragupta.theme", "light"));
  });

  it("is the Commands tab beside the Agent below 900px", async () => {
    await atWidth(page, 375, "narrow");
    await page.evaluate(() => (location.hash = "#/commands"));
    await page.waitForSelector("[data-command-list]");
    const tabs = await page.$$eval('[aria-label="Screens"] [role="tab"]', (found) => found.map((tab) => tab.textContent?.trim()));
    expect(tabs).toEqual(["Commands", "Agent"]);
    await page.locator('[aria-label="Screens"] [role="tab"]::-p-text(Agent)').click();
    await page.waitForFunction(() => location.hash.includes("pane=agent"));
    expect(await hasHorizontalScroll(page)).toBe(false);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(app.problems).toEqual([]);
  });
});
