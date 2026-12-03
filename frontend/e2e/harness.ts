import { type ChildProcess, spawn, spawnSync } from "node:child_process";
import { once } from "node:events";
import { copyFileSync, cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

import { Browser as BrowserName, computeExecutablePath } from "@puppeteer/browsers";
import puppeteer, { type Browser, type HTTPRequest, type Page } from "puppeteer-core";
import { scratchXdg } from "./xdg";

const FRONTEND = fileURLToPath(new URL("..", import.meta.url));
const ROOT = resolve(FRONTEND, "..");
export const BUILT_INDEX = join(ROOT, "assets", "webapp", "app", "index.html");
const AXE = join(FRONTEND, "node_modules", "axe-core", "axe.min.js");

interface AxeResult {
  violations: { id: string; impact?: string | null }[];
}

export const FIREFOX = process.env.E2E_BROWSER === "firefox";

function pinned(browser: BrowserName, file: string): string {
  return computeExecutablePath({
    browser,
    buildId: readFileSync(join(FRONTEND, "e2e", file), "utf8").trim(),
    cacheDir: join(FRONTEND, ".cache", "puppeteer"),
  });
}

export function browserPath(): string {
  if (FIREFOX) return process.env.FIREFOX_PATH || pinned(BrowserName.FIREFOX, "firefox-version");
  return process.env.CHROME_PATH || pinned(BrowserName.CHROMEHEADLESSSHELL, "chrome-version");
}

export function demand(file: string, remedy: string): void {
  if (!existsSync(file)) throw new Error(`${file} does not exist: run '${remedy}' in frontend/`);
}

function quoted(word: string): string {
  return `'${word.replaceAll("'", "'\\''")}'`;
}

export type Agent = "claude" | "codex" | "opencode";

// A stand-in agent first on PATH: the fake the Python tests use, which replies to a prompt that
// is a JSON list of steps (text in timed chunks, tool calls) and echoes any other text.
function standInAgent(bin: string, python: string, agent: Agent): void {
  mkdirSync(bin);
  const fake = join(ROOT, "tests", "webapp", "agent", `fake_${agent}.py`);
  writeFileSync(join(bin, agent), `#!/bin/sh\nexec ${quoted(python)} ${quoted(fake)} "$@"\n`, { mode: 0o755 });
}

// A stand-in `pdftotext` first on PATH, so a paper on the ladder's last rung reads the same on every host:
// PAGES form-feed-separated pages of three lines each.
export const PAGES = 800;

function standInPdftotext(bin: string): void {
  const page = "Page %d of the stand-in PDF, read by the last rung of the ladder.\\nIts second line.\\nIts third line.\\f";
  const loop = `i=1\nwhile [ $i -le ${PAGES} ]; do printf '${page}' $i; i=$((i+1)); done\n`;
  writeFileSync(join(bin, "pdftotext"), `#!/bin/sh\n${loop}`, { mode: 0o755 });
}

// The sample project's papers, one per rung of the passage ladder, written before the server starts.
function seedPapers(python: string, env: NodeJS.ProcessEnv, keys: readonly string[]): void {
  const argv = ["-m", "tests.webapp.seed_reader_project", ...keys];
  const seeded = spawnSync(python, argv, { cwd: ROOT, env, stdio: ["ignore", "inherit", "inherit"], timeout: 60_000 });
  if (seeded.status !== 0) throw new Error(`seeding the papers failed (${seeded.status ?? seeded.signal})`);
}

export const SAMPLE = join(ROOT, "docs", "examples", "sample-project");

// The three-pane screen of the Corpus, Paper and Agent panes, which the earlier tests drive.
export const WORKSPACE = "#/workspace";

// `agent`: the stand-in harness the server runs, Claude Code by default. `papers`: the sample keys to seed,
// one per rung of the passage ladder; none are seeded without it. `sample`: start from a copy of the sample
// project, its drafts, dossiers and config included. `start`: the route the first page goes to once the token
// has left the URL, the workspace by default; empty stays on the landing.
export interface ServerOptions {
  agent?: Agent;
  papers?: readonly string[];
  sample?: boolean;
  start?: string;
}

export function startServer(
  project: string,
  { agent = "claude", papers, sample }: ServerOptions = {},
): { server: ChildProcess; url: Promise<string> } {
  if (sample) cpSync(SAMPLE, project, { recursive: true });
  else copyFileSync(join(ROOT, "config.toml.example"), join(project, "config.toml"));
  const scratch = dirname(project);
  const bin = join(scratch, "bin");
  // The webapp builds its Codex home under CODEX_HOME: never the person's own ~/.codex.
  const codexHome = join(scratch, "codex-home");
  mkdirSync(codexHome, { mode: 0o700 });
  const named = process.env.CHITRAGUPTA_PYTHON ?? "python3";
  const python = named.includes(sep) ? resolve(FRONTEND, named) : named;
  standInAgent(bin, python, agent);
  const fakeState = join(scratch, "fake-state");
  mkdirSync(fakeState);
  const env = {
    ...process.env,
    PATH: `${bin}${delimiter}${process.env.PATH ?? ""}`,
    PYTHONPATH: ROOT,
    CHITRAGUPTA_PROJECT: project,
    CODEX_HOME: codexHome,
    // Every XDG directory in the scratch one: the webapp's runtime files go under XDG_STATE_HOME,
    // never the person's own ~/.local/state, and OpenCode's data and config never reach theirs.
    ...scratchXdg(scratch),
    FAKE_OPENCODE_STATE: fakeState,
  };
  if (papers) {
    standInPdftotext(bin);
    seedPapers(python, env, papers);
  }
  const argv = ["-m", "chitragupta", "webapp", "--no-browser", "--agent", agent];
  const server = spawn(python, argv, { cwd: project, env, stdio: ["ignore", "pipe", "inherit"] });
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

// `expected` holds "<status> <path and query>" for an error status a test asks for on purpose.
export async function watchedPage(browser: Browser, problems: string[], expected: readonly string[] = []): Promise<Page> {
  const context = await browser.createBrowserContext();
  const page = await context.newPage();
  await page.evaluateOnNewDocument(() => {
    document.addEventListener("securitypolicyviolation", (event) => {
      console.error(`CSP refused ${event.blockedURI} (${event.violatedDirective})`);
    });
  });
  const asked = (status: string | number | undefined, at: string | undefined) => {
    const url = at ? new URL(at) : null;
    return url !== null && expected.includes(`${status} ${url.pathname}${url.search}`);
  };
  page.on("console", (message) => {
    // Chrome also logs an error status as a console error, naming the URL as its location.
    const status = /status of (\d+)/.exec(message.text())?.[1];
    if (message.type() === "error" && !asked(status, message.location().url)) problems.push(`console: ${message.text()}`);
  });
  page.on("pageerror", (error) => problems.push(`exception: ${String(error)}`));
  // Firefox aborts what a document still has in flight as a navigation leaves it, and reports those aborts
  // either side of the navigation's own request. One reported after it is the navigation's when its request
  // began in the document left behind; one reported before it is withdrawn only when nothing but other
  // aborts comes between them.
  let documents = 0;
  const startedIn = new WeakMap<HTTPRequest, number>();
  let leaving: string[] = [];
  page.on("request", (request) => {
    if (request.isNavigationRequest() && request.frame() === page.mainFrame()) {
      documents += 1;
      for (const problem of leaving) {
        const at = problems.lastIndexOf(problem);
        if (at >= 0) problems.splice(at, 1);
      }
    }
    startedIn.set(request, documents);
    leaving = [];
  });
  page.on("requestfinished", () => (leaving = []));
  page.on("requestfailed", (request) => {
    // A reload or a closed page ends the agent's stream on purpose; Chrome and Firefox name it differently.
    const reason = request.failure()?.errorText ?? "";
    const aborted = ["net::ERR_ABORTED", "NS_BINDING_ABORTED"].includes(reason);
    if (aborted && request.url().endsWith("/api/agent/session")) return;
    if (aborted && (startedIn.get(request) ?? documents) < documents) return;
    const problem = `failed (${reason}): ${request.url()}`;
    problems.push(problem);
    leaving = aborted ? [...leaving, problem] : [];
  });
  page.on("response", (response) => {
    leaving = [];
    const status = response.status();
    if (status >= 400 && !asked(status, response.url())) problems.push(`${status}: ${response.url()}`);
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

// A prompt that is a JSON list of steps, sent with Ctrl+Enter once no card blocks the prompt box.
export async function sendSteps(page: Page, steps: object[]): Promise<void> {
  const box = "#agent-prompt";
  await page.waitForFunction((where) => !(document.querySelector(where) as HTMLTextAreaElement).closest("[inert]"), {}, box);
  await page.focus(box);
  await page.$eval(box, (area, value) => {
    (area as HTMLTextAreaElement).value = value;
    area.dispatchEvent(new Event("input"));
  }, JSON.stringify(steps));
  await page.keyboard.down("Control");
  await page.keyboard.press("Enter");
  await page.keyboard.up("Control");
  await page.waitForFunction((where) => (document.querySelector(where) as HTMLTextAreaElement).value === "", {}, box);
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
  return page.evaluate(() => document.activeElement?.closest("[data-pane]")?.getAttribute("data-pane") ?? null);
}

export async function paneFocused(page: Page, pane: string): Promise<void> {
  await page.waitForFunction(
    (name) => document.activeElement?.closest("[data-pane]")?.getAttribute("data-pane") === name,
    {},
    pane,
  );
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
  server: ChildProcess;
  project: string;
  browser: Browser;
  page: Page;
  url: string;
  problems: string[];
  expected: string[];
  close(): Promise<void>;
}

export async function launch(options: ServerOptions = {}): Promise<App> {
  demand(BUILT_INDEX, "npm run build");
  const executable = browserPath();
  demand(executable, FIREFOX ? "npm run e2e:firefox:browser" : "npm run e2e:browser");
  const scratch = mkdtempSync(join(tmpdir(), "webapp-e2e-"));
  const project = join(scratch, "a-project");
  mkdirSync(project);
  const started = startServer(project, options);
  const url = await started.url;
  const browser = await puppeteer.launch(
    FIREFOX ? { browser: "firefox", executablePath: executable } : { executablePath: executable, args: ["--no-sandbox"] },
  );
  const problems: string[] = [];
  const expected: string[] = [];
  const page = await watchedPage(browser, problems, expected);
  await page.setViewport({ width: 1440, height: 900 });
  await page.goto(url);
  // The router listens for a changed fragment only once its first navigation has finished.
  await page.waitForSelector("[data-screen-heading]");
  // The new screen's heading takes focus a tick after the route changes; a test must not race it for focus.
  if (options.start !== "") await page.evaluate((hash) => (location.hash = hash), options.start ?? WORKSPACE).then(() => page.waitForFunction(() => document.activeElement?.matches("[data-screen-heading]")));
  const close = async () => {
    await browser.close();
    await stop(started.server);
    rmSync(scratch, { recursive: true, force: true });
  };
  return { server: started.server, project, browser, page, url, problems, expected, close };
}
