import { type ChildProcess, spawn, spawnSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

import { Browser as BrowserName, computeExecutablePath } from "@puppeteer/browsers";
import puppeteer, { type Browser, type Page } from "puppeteer-core";
import { copySample, installedAs, type SampleOptions } from "./sample-copy";
import { serverUrl, stop } from "./server-life";
import { scratchXdg } from "./xdg";

import { goToStart, pressWhatShows, reportInText, watchProblems } from "./page-checks";

export { stop } from "./server-life";

const FRONTEND = fileURLToPath(new URL("..", import.meta.url));
const ROOT = resolve(FRONTEND, "..");
export const BUILT_INDEX = join(ROOT, "assets", "webapp", "app", "index.html");
const AXE = join(FRONTEND, "node_modules", "axe-core", "axe.min.js");

interface AxeResult {
  violations: { id: string; impact?: string | null; nodes: { target: unknown[] }[] }[];
}

// A colour caught mid-transition (a button's `transition-all`) fails color-contrast on a loaded runner (#1413).
const STILL = "*, *::before, *::after { transition: none !important; animation: none !important; }";

export const FIREFOX = process.env.E2E_BROWSER === "firefox";
// Puppeteer holds a waitForFunction open as one protocol call, failed at this timeout whatever the wait's own: above
// the longest wait any test makes (four renders at 180 s each).
const PROTOCOL_MS = 15 * 60_000;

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

function standInPdftotext(bin: string, slow = 0): void {
  const page = "Page %d of the stand-in PDF, read by the last rung of the ladder.\\nIts second line.\\nIts third line.\\f";
  const loop = `i=1\nwhile [ $i -le ${PAGES} ]; do printf '${page}' $i; i=$((i+1)); done\n`;
  writeFileSync(join(bin, "pdftotext"), `#!/bin/sh\nsleep ${slow}\n${loop}`, { mode: 0o755 });
}

// The sample project's papers, one per rung of the passage ladder, written before the server starts.
function seedPapers(python: string, env: NodeJS.ProcessEnv, keys: readonly string[]): void {
  const argv = ["-m", "tests.webapp.seed_reader_project", ...keys];
  const seeded = spawnSync(python, argv, { cwd: ROOT, env, stdio: ["ignore", "inherit", "inherit"], timeout: 60_000 });
  if (seeded.status !== 0) throw new Error(`seeding the papers failed (${seeded.status ?? seeded.signal})`);
}

// The seed script run again on a running server's project, e.g. `--collection-name SLUG NAME`.
export function reseed(project: string, argv: readonly string[]): void {
  seedPapers(pythonPath(), { ...process.env, PYTHONPATH: ROOT, CHITRAGUPTA_PROJECT: project }, argv);
}

export function pythonPath(): string {
  const named = process.env.CHITRAGUPTA_PYTHON ?? "python3";
  return named.includes(sep) ? resolve(FRONTEND, named) : named;
}

export const SAMPLE = join(ROOT, "docs", "examples", "sample-project");

// A draft's Outline step: its steps, the step and the Agent pane side by side.
export const OUTLINE = "#/drafts/notes?step=outline";

// The draft screen opens only a draft with a dossier, so OUTLINE's draft is given one, recording no genre
// so that its steps are not known, and a file for Read to show.
function outlineDossier(project: string): void {
  const dossier = join(project, "content", "dossiers", "notes");
  mkdirSync(dossier, { recursive: true });
  writeFileSync(join(dossier, "scope.md"), "# Scope\n");
  const drafts = join(project, "content", "drafts");
  mkdirSync(drafts, { recursive: true });
  if (!existsSync(join(drafts, "notes.md"))) writeFileSync(join(drafts, "notes.md"), "# Notes\n");
}

// `agent`: the stand-in harness the server runs, Claude Code by default. `papers`: the sample keys to seed,
// one per rung of the passage ladder, after `--paragraphs KEY` to give KEY paragraphs the passage search ranks;
// none are seeded without it. `sample`: start from a copy of the sample
// project, its drafts, dossiers and config included. `start`: the route the first page goes to once the token
// has left the URL, a draft's Outline step by default; empty stays on the landing. `slow`: seconds the stand-in
// `pdftotext` takes per paper, so a sync the page starts is still running when a test looks. `refiled`: the copy's
// filed reports are older than its drafts, so a card's re-check runs; else the copy order decides. `version`: the version the page shows, as an install of it would.
export interface ServerOptions extends SampleOptions {
  agent?: Agent;
  papers?: readonly string[];
  sample?: boolean;
  start?: string;
  slow?: number;
}

export function startServer(
  project: string,
  { agent = "claude", papers, sample, slow, refiled, version }: ServerOptions = {},
): { server: ChildProcess; url: Promise<string> } {
  if (sample) copySample(SAMPLE, project, refiled);
  else copyFileSync(join(ROOT, "config.toml.example"), join(project, "config.toml"));
  outlineDossier(project);
  const scratch = dirname(project);
  const bin = join(scratch, "bin");
  // The webapp builds its Codex home under CODEX_HOME: never the person's own ~/.codex.
  const codexHome = join(scratch, "codex-home");
  mkdirSync(codexHome, { mode: 0o700 });
  const python = pythonPath();
  standInAgent(bin, python, agent);
  const fakeState = join(scratch, "fake-state");
  mkdirSync(fakeState);
  const env = {
    ...process.env,
    PATH: `${bin}${delimiter}${process.env.PATH ?? ""}`,
    PYTHONPATH: version ? [ROOT, installedAs(version, scratch)].join(delimiter) : ROOT,
    CHITRAGUPTA_PROJECT: project,
    CODEX_HOME: codexHome,
    // Every XDG directory in the scratch one: the webapp's runtime files go under XDG_STATE_HOME,
    // never the person's own ~/.local/state, and OpenCode's data and config never reach theirs.
    ...scratchXdg(scratch),
    FAKE_OPENCODE_STATE: fakeState,
  };
  if (papers) {
    standInPdftotext(bin, slow);
    seedPapers(python, env, papers);
  }
  const argv = ["-m", "chitragupta", "webapp", "--no-browser", "--agent", agent];
  const server = spawn(python, argv, { cwd: project, env, stdio: ["ignore", "pipe", "inherit"] });
  return { server, url: serverUrl(server) };
}

// `expected` holds "<status> <path and query>" for an error status a test asks for on purpose.
export async function watchedPage(browser: Browser, problems: string[], expected: readonly string[] = [], downloads?: string): Promise<Page> {
  const context = await browser.createBrowserContext(downloads ? { downloadBehavior: { policy: "allow", downloadPath: downloads } } : {});
  const page = await context.newPage();
  await reportInText(page);
  pressWhatShows(page);
  watchProblems(page, problems, expected);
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

// What scrolls sideways that should not, or false: the document, which the shell keeps at the window's size, a dialog, or
// a part that scrolls down, whose content then gets a sideways scroll too. A table's own `overflow-x-auto` box is meant to.
export function hasHorizontalScroll(page: Page): Promise<string | false> {
  return page.evaluate(() => {
    const meant = (found: Element) => found.matches(".overflow-x-auto, .overflow-auto, pre, .help-table");
    const scrolls = (found: Element) => found.matches("html, [role=dialog]") || ["auto", "scroll"].includes(getComputedStyle(found).overflowX);
    const wide = [document.documentElement, ...document.querySelectorAll("body *")].filter((found) => found.scrollWidth > found.clientWidth && found.clientWidth > 0 && !meant(found) && scrolls(found) && found.checkVisibility());
    return wide.map((found) => `${(found.cloneNode() as Element).outerHTML.slice(0, 200)} ${found.scrollWidth} > ${found.clientWidth}`).join("\n") || false;
  });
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
  try {
    await page.waitForFunction((name) => document.activeElement?.closest("[data-pane]")?.getAttribute("data-pane") === name, {}, pane);
  } catch (error) {
    const active = await page.evaluate(() => {
      const found = document.activeElement;
      return found ? `${found.tagName.toLowerCase()} in ${found.closest("[data-pane]")?.getAttribute("data-pane") ?? "no pane"}` : "nothing";
    });
    throw new Error(`Focus never reached the ${pane} pane: it is on ${active}`, { cause: error });
  }
}

// Through page.evaluate, never addScriptTag, which script-src 'self' would refuse.
export async function seriousViolations(page: Page, within = "html"): Promise<string[]> {
  await page.evaluate(readFileSync(AXE, "utf8"));
  const result = await page.evaluate(async (still, part) => {
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(still);
    document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
    try {
      return await (window as unknown as { axe: { run(part: string): Promise<AxeResult> } }).axe.run(part);
    } finally {
      document.adoptedStyleSheets = document.adoptedStyleSheets.filter((kept) => kept !== sheet);
    }
  }, STILL, within);
  return result.violations
    .filter((violation) => violation.impact === "serious" || violation.impact === "critical")
    .map((violation) => `${violation.id} (${violation.impact}): ${violation.nodes.map((node) => node.target.join(" ")).join(", ")}`);
}

// With the pointer on it: a hovered row is on another background. Only Firefox draws the hover here; headless Chrome
// reports a device that has none.
export async function violationsUnderThePointer(page: Page, selector: string): Promise<string[]> {
  await page.hover(selector);
  return seriousViolations(page);
}

export interface App {
  server: ChildProcess;
  project: string;
  browser: Browser;
  page: Page;
  url: string;
  problems: string[];
  expected: string[];
  // Where its page saves a download.
  downloads: string;
  close(): Promise<void>;
}

export async function launch(options: ServerOptions = {}): Promise<App> {
  demand(BUILT_INDEX, "npm run build");
  const executable = browserPath();
  demand(executable, FIREFOX ? "npm run e2e:firefox:browser" : "npm run e2e:browser");
  const scratch = mkdtempSync(join(tmpdir(), "webapp-e2e-"));
  const project = join(scratch, "a-project");
  const downloads = join(scratch, "downloads");
  for (const directory of [project, downloads]) mkdirSync(directory);
  let started: ReturnType<typeof startServer> | undefined;
  let browser: Browser | undefined;
  const close = async () => {
    try {
      await browser?.close();
    } finally {
      await stop(started?.server).finally(() => rmSync(scratch, { recursive: true, force: true }));
    }
  };
  try {
    started = startServer(project, options);
    const url = await started.url;
    browser = await puppeteer.launch(
      FIREFOX ? { browser: "firefox", executablePath: executable, protocolTimeout: PROTOCOL_MS } : { executablePath: executable, args: ["--no-sandbox"], protocolTimeout: PROTOCOL_MS },
    );
    const problems: string[] = [];
    const expected: string[] = [];
    const page = await watchedPage(browser, problems, expected, downloads);
    await page.setViewport({ width: 1440, height: 900 });
    await page.goto(url);
    await goToStart(page, options.start ?? OUTLINE);
    return { server: started.server, project, browser, page, url, problems, expected, downloads, close };
  } catch (error) {
    await close();
    throw error;
  }
}
