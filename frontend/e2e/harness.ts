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

const FRONTEND = fileURLToPath(new URL("..", import.meta.url));
const ROOT = resolve(FRONTEND, "..");
export const BUILT_INDEX = join(ROOT, "assets", "webapp", "app", "index.html");
const AXE = join(FRONTEND, "node_modules", "axe-core", "axe.min.js");

interface AxeResult {
  violations: { id: string; impact?: string | null }[];
}

export function chromePath(): string {
  if (process.env.CHROME_PATH) return process.env.CHROME_PATH;
  return computeExecutablePath({
    browser: BrowserName.CHROMEHEADLESSSHELL,
    buildId: readFileSync(join(FRONTEND, "e2e", "chrome-version"), "utf8").trim(),
    cacheDir: join(FRONTEND, ".cache", "puppeteer"),
  });
}

export function demand(file: string, remedy: string): void {
  if (!existsSync(file)) throw new Error(`${file} does not exist: run '${remedy}' in frontend/`);
}

export function startServer(project: string): { server: ChildProcess; url: Promise<string> } {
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

export async function watchedPage(browser: Browser, problems: string[]): Promise<Page> {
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

export async function textOf(page: Page, selector: string, expected: string): Promise<string> {
  await page.waitForFunction(
    (where, text) => document.querySelector(where)?.textContent?.includes(text),
    {},
    selector,
    expected,
  );
  return page.$eval(selector, (element) => element.textContent ?? "");
}

export async function atWidth(page: Page, width: number, tier: string): Promise<void> {
  await page.setViewport({ width, height: 900 });
  await page.waitForSelector(`body [data-tier="${tier}"]`);
}

export function visiblePanes(page: Page): Promise<string[]> {
  return page.$$eval("[data-pane]", (panes) =>
    panes.filter((pane) => pane.checkVisibility()).map((pane) => pane.getAttribute("data-pane") ?? ""),
  );
}

export function widthOf(page: Page, selector: string): Promise<number> {
  return page.$eval(selector, (element) => element.getBoundingClientRect().width);
}

export function hasHorizontalScroll(page: Page): Promise<boolean> {
  return page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
}

export async function shortcut(page: Page, digit: string): Promise<void> {
  await page.keyboard.down("Control");
  await page.keyboard.down("Shift");
  await page.keyboard.press(`Digit${digit}` as never);
  await page.keyboard.up("Shift");
  await page.keyboard.up("Control");
}

export function focusedPane(page: Page): Promise<string | null> {
  return page.evaluate(() => document.activeElement?.getAttribute("data-pane") ?? null);
}

export async function paneFocused(page: Page, pane: string): Promise<void> {
  await page.waitForFunction((name) => document.activeElement?.getAttribute("data-pane") === name, {}, pane);
}

// Through page.evaluate, never addScriptTag, which script-src 'self' would refuse.
export async function seriousViolations(page: Page): Promise<string[]> {
  await page.evaluate(readFileSync(AXE, "utf8"));
  const result = await page.evaluate(
    () => (window as unknown as { axe: { run(): Promise<AxeResult> } }).axe.run(),
  );
  return result.violations
    .filter((violation) => violation.impact === "serious" || violation.impact === "critical")
    .map((violation) => `${violation.id} (${violation.impact})`);
}

export async function stop(server: ChildProcess | undefined): Promise<void> {
  if (!server || server.exitCode !== null) return;
  const exited = once(server, "exit");
  server.kill("SIGTERM");
  await exited;
}

export interface App {
  browser: Browser;
  page: Page;
  url: string;
  problems: string[];
  close(): Promise<void>;
}

// One server and one browser per test file, on a scratch project of its own.
export async function launch(): Promise<App> {
  demand(BUILT_INDEX, "npm run build");
  const chrome = chromePath();
  demand(chrome, "npm run e2e:browser");
  const scratch = mkdtempSync(join(tmpdir(), "webapp-e2e-"));
  const project = join(scratch, "a-project");
  mkdirSync(project);
  const started = startServer(project);
  const url = await started.url;
  const browser = await puppeteer.launch({ executablePath: chrome, args: ["--no-sandbox"] });
  const problems: string[] = [];
  const page = await watchedPage(browser, problems);
  await page.setViewport({ width: 1440, height: 900 });
  await page.goto(url);
  const close = async () => {
    await browser.close();
    await stop(started.server);
    rmSync(scratch, { recursive: true, force: true });
  };
  return { browser, page, url, problems, close };
}
