import type { Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { type App, FIREFOX, launch, seriousViolations, textOf, watchedPage } from "./harness";


describe("the built webapp, served by chitragupta webapp, in a headless browser", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    app = await launch({ start: "" });
    page = app.page;
  });

  afterAll(() => app?.close());

  it("shows the brand and the connection in the top bar, the project only in the home link's title", async () => {
    await page.waitForSelector('header a[title^="Home · a-project · "]');
    const text = await textOf(page, "header", "chitragupta");
    expect(text).not.toContain("a-project");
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

  it("presses the element a page puts in the place of the hidden one found first, and says what it saw of one that never shows", async () => {
    const page = await watchedPage(app.browser, []);
    await page.setContent('<main><button style="visibility: hidden">Old</button></main>');
    const press = page.locator("button").click();
    await new Promise((done) => setTimeout(done, 300));
    await page.evaluate(() => {
      document.querySelector("main")!.innerHTML = "<button>New</button>";
      document.querySelector("button")!.addEventListener("click", (event) => ((event.target as HTMLElement).textContent = "Pressed"));
    });
    await press;
    expect(await page.$eval("button", (found) => found.textContent)).toBe("Pressed");
    await page.$eval("button", (found) => (found.style.visibility = "hidden"));
    await expect(page.locator("button").setTimeout(500).click()).rejects.toThrow(/click on button: .*"count":1,"found":\[\{"shows":false/);
    await page.browserContext().close();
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
