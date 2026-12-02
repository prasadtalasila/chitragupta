import { type ChildProcess, spawn } from "node:child_process";
import { once } from "node:events";
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { Browser as BrowserName, computeExecutablePath } from "@puppeteer/browsers";
import puppeteer, { type Browser, type Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

const FRONTEND = fileURLToPath(new URL("..", import.meta.url));
const ROOT = resolve(FRONTEND, "..");
const BUILT_INDEX = join(ROOT, "assets", "webapp", "app", "index.html");
const CARD = "[data-slot=card]";
const AXE = join(FRONTEND, "node_modules", "axe-core", "axe.min.js");

interface AxeResult {
  violations: { id: string; impact?: string | null }[];
}

function chromePath(): string {
  if (process.env.CHROME_PATH) return process.env.CHROME_PATH;
  return computeExecutablePath({
    browser: BrowserName.CHROMEHEADLESSSHELL,
    buildId: readFileSync(join(FRONTEND, "e2e", "chrome-version"), "utf8").trim(),
    cacheDir: join(FRONTEND, ".cache", "puppeteer"),
  });
}

function demand(file: string, remedy: string): void {
  if (!existsSync(file)) throw new Error(`${file} does not exist: run '${remedy}' in frontend/`);
}

function startServer(project: string): { server: ChildProcess; url: Promise<string> } {
  copyFileSync(join(ROOT, "config.toml.example"), join(project, "config.toml"));
  // The server refuses to start without the agent's program on PATH; this page never runs it.
  const bin = join(dirname(project), "bin");
  mkdirSync(bin);
  writeFileSync(join(bin, "claude"), "#!/bin/sh\n", { mode: 0o755 });
  const python = process.env.CHITRAGUPTA_PYTHON ?? "python3";
  const argv = ["-m", "chitragupta", "webapp", "--no-browser", "--agent", "claude"];
  const server = spawn(python, argv, {
    cwd: project,
    env: {
      ...process.env,
      PATH: `${bin}${delimiter}${process.env.PATH ?? ""}`,
      PYTHONPATH: ROOT,
      CHITRAGUPTA_PROJECT: project,
    },
    stdio: ["ignore", "pipe", "inherit"],
  });
  const url = new Promise<string>((found, fail) => {
    let seen = "";
    server.stdout?.setEncoding("utf8");
    server.stdout?.on("data", (chunk: string) => {
      seen += chunk;
      const match = /http:\/\/127\.0\.0\.1:\d+\/#token=\S+/.exec(seen);
      if (match) found(match[0]);
    });
    server.on("exit", (code) => fail(new Error(`the server exited (${code})`)));
  });
  return { server, url };
}

async function watchedPage(browser: Browser, problems: string[]): Promise<Page> {
  const context = await browser.createBrowserContext();
  const page = await context.newPage();
  await page.evaluateOnNewDocument(() => {
    document.addEventListener("securitypolicyviolation", (event) => {
      console.error(`CSP refused ${event.blockedURI} (${event.violatedDirective})`);
    });
  });
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(`console: ${message.text()}`);
  });
  page.on("pageerror", (error) => problems.push(`exception: ${String(error)}`));
  page.on("requestfailed", (request) => problems.push(`failed: ${request.url()}`));
  page.on("response", (response) => {
    if (response.status() >= 400) problems.push(`${response.status()}: ${response.url()}`);
  });
  return page;
}

async function cardText(page: Page, expected: string): Promise<string> {
  await page.waitForFunction(
    (selector, text) => document.querySelector(selector)?.textContent?.includes(text),
    {},
    CARD,
    expected,
  );
  return page.$eval(CARD, (card) => card.textContent ?? "");
}

// Through page.evaluate, never addScriptTag, which script-src 'self' would refuse.
async function seriousViolations(page: Page): Promise<string[]> {
  await page.evaluate(readFileSync(AXE, "utf8"));
  const result = await page.evaluate(
    () => (window as unknown as { axe: { run(): Promise<AxeResult> } }).axe.run(),
  );
  return result.violations
    .filter((violation) => violation.impact === "serious" || violation.impact === "critical")
    .map((violation) => `${violation.id} (${violation.impact})`);
}

async function stop(server: ChildProcess | undefined): Promise<void> {
  if (!server || server.exitCode !== null) return;
  const exited = once(server, "exit");
  server.kill("SIGTERM");
  await exited;
}

describe("the built webapp, served by chitragupta webapp, in headless Chrome", () => {
  const problems: string[] = [];
  let scratch = "";
  let server: ChildProcess | undefined;
  let browser: Browser | undefined;
  let page: Page;
  let url = "";

  beforeAll(async () => {
    demand(BUILT_INDEX, "npm run build");
    const chrome = chromePath();
    demand(chrome, "npm run e2e:browser");
    scratch = mkdtempSync(join(tmpdir(), "webapp-e2e-"));
    const project = join(scratch, "a-project");
    mkdirSync(project);
    const started = startServer(project);
    server = started.server;
    url = await started.url;
    browser = await puppeteer.launch({ executablePath: chrome, args: ["--no-sandbox"] });
    page = await watchedPage(browser, problems);
    await page.goto(url);
  });

  afterAll(async () => {
    await browser?.close();
    await stop(server);
    if (scratch) rmSync(scratch, { recursive: true, force: true });
  });

  it("shows the project and version in the status card", async () => {
    const text = await cardText(page, "Project:");
    expect(text).toContain("Project: a-project");
    expect(text).toMatch(/Version: \S+/);
  });

  it("takes the token out of the URL and keeps it in sessionStorage", async () => {
    const token = new URL(url).hash.replace("#token=", "");
    expect(page.url()).toMatch(/#\/$/);
    expect(page.url()).not.toContain(token);
    expect(await page.evaluate(() => sessionStorage.getItem("chitragupta.token"))).toBe(token);
  });

  it("fetches the status again on Refresh", async () => {
    const refetched = page.waitForResponse((response) => response.url().endsWith("/api/status"));
    await page.locator("button::-p-text(Refresh)").click();
    expect((await refetched).status()).toBe(200);
    expect(await cardText(page, "Project:")).toContain("Project: a-project");
  });

  it("tells a browser without the token that it has none", async () => {
    const fresh = await watchedPage(browser as Browser, problems);
    await fresh.goto(new URL("/", url).href);
    expect(await cardText(fresh, "no token")).toContain("This page has no token.");
    expect(await fresh.evaluate(() => sessionStorage.getItem("chitragupta.token"))).toBeNull();
  });

  it("serves the third-party licence notices without the token", async () => {
    const response = await fetch(new URL("/THIRD-PARTY-LICENSES.txt", url));
    expect(response.status).toBe(200);
    const text = await response.text();
    expect(text).toContain("Name: @vue/runtime-core");
    expect(text).toContain("Name: tailwindcss");
  });

  it("finds a seeded critical violation with axe-core", async () => {
    const seeded = await (browser as Browser).newPage();
    await seeded.setContent('<!doctype html><html lang="en"><title>t</title><main><button></button></main>');
    expect(await seriousViolations(seeded)).toContain("button-name (critical)");
    await seeded.close();
  });

  it("has no serious or critical axe-core violation", async () => {
    await cardText(page, "Project:");
    expect(await seriousViolations(page)).toEqual([]);
  });

  it("reports nothing wrong: no CSP refusal, console error or failed request", () => {
    expect(problems).toEqual([]);
  });
});
