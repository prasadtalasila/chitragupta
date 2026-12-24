import { cpSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { dirname, join } from "node:path";

import puppeteer, { type CDPSession, type Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { clearConsole, DESKTOP, go, LOG, NARROW, READ, TOOLBAR, WIDTHS } from "../../../../frontend/e2e/docs-shots";
import { BUILT_INDEX, browserPath, demand, startServer, stop, watchedPage } from "../../../../frontend/e2e/harness";
import { goToStart } from "../../../../frontend/e2e/page-checks";
import { featureSteps } from "./tour_features";

// The webapp tour on a real project's own drafts (private; never published): run by webapp_private_tour.sh.
// The server runs on a throwaway copy of SRC's config-free content, so nothing in the real project changes.
const LAYOUT = process.env.WEBAPP_TOUR ?? "";
const OUT = process.env.TOUR_OUT ?? "";
const SRC = process.env.TOUR_SRC ?? "/workspace";
const PACE = Number(process.env.TOUR_PACE ?? "1");
const FOUND = JSON.parse(readFileSync(process.env.TOUR_DISCOVERY ?? "/dev/null", "utf8") || "{}") as {
  focus?: string | null;
  book?: string | null;
  carry?: { source: string; section: string; target: string } | null;
};
const STEP_WAIT = 15_000;
const LONG_WAIT = 240_000;
const DIALOG = "[data-carry-dialog]";
const keyOf = (path: string) => path.replace(/^content\/drafts\//, "").replace(/\.(md|tex)$/, "");

interface Step {
  id: string;
  ok: boolean;
  reason: string;
  first: number;
  last: number;
}

interface Frame {
  file: string;
  at: number;
  speed: number;
}

class Recorder {
  frames: Frame[] = [];
  leaks: string[] = [];
  label = "";
  speed = 1;
  private session?: CDPSession;
  private watching?: ReturnType<typeof setInterval>;

  constructor(private page: Page, private dir: string, private size: { width: number; height: number }) {}

  async start(hidden: string[]): Promise<void> {
    rmSync(this.dir, { recursive: true, force: true });
    mkdirSync(this.dir, { recursive: true });
    this.session = await this.page.createCDPSession();
    this.session.on("Page.screencastFrame", (event) => {
      const file = join(this.dir, `${String(this.frames.length).padStart(6, "0")}.jpg`);
      writeFileSync(file, Buffer.from(event.data, "base64"));
      this.frames.push({ file, at: event.metadata.timestamp ?? Date.now() / 1000, speed: this.speed });
      void this.session?.send("Page.screencastFrameAck", { sessionId: event.sessionId }).catch(() => undefined);
    });
    await this.session.send("Page.startScreencast", { format: "jpeg", quality: 88, maxWidth: this.size.width, maxHeight: this.size.height });
    this.watching = setInterval(() => {
      void this.page
        .evaluate((paths) => {
          const seen: string[] = [];
          const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
          for (let node = walker.nextNode(); node; node = walker.nextNode()) {
            const holder = node.parentElement;
            if (!holder?.checkVisibility({ visibilityProperty: true, opacityProperty: true }) || !paths.some((path) => node.nodeValue?.includes(path))) continue;
            const named = holder.closest("[aria-label], [data-pane], [role]");
            seen.push(`${named?.getAttribute("aria-label") ?? named?.getAttribute("data-pane") ?? named?.getAttribute("role") ?? holder.tagName}: ${(() => { const text = node.nodeValue ?? ""; const at = Math.max(0, Math.min(...paths.map((path) => text.indexOf(path)).filter((i) => i >= 0))); return text.slice(Math.max(0, at - 120), at + 60).replaceAll("\n", " / "); })()}`);
          }
          return seen;
        }, hidden)
        .then((seen) => {
          for (const path of seen) this.leaks.push(`${this.label}: ${path}`);
        })
        .catch(() => undefined);
    }, 100);
  }

  async stop(): Promise<void> {
    clearInterval(this.watching);
    await this.session?.send("Page.stopScreencast");
    await this.session?.detach();
    const lines = this.frames.map((frame, at) => {
      const next = this.frames[at + 1]?.at ?? frame.at + 2;
      return `file '${frame.file}'\nduration ${Math.max(0.001, (next - frame.at) / frame.speed).toFixed(3)}`;
    });
    const last = this.frames.at(-1);
    if (last) lines.push(`file '${last.file}'`);
    writeFileSync(join(this.dir, "frames.txt"), `${lines.join("\n")}\n`);
    writeFileSync(join(this.dir, "frames.json"), JSON.stringify(this.frames.map(({ file, at, speed }) => ({ file, at, speed }))));
    writeFileSync(join(this.dir, "leaks.txt"), [...new Set(this.leaks)].join("\n"));
  }
}

// A wait on the server plays `speed` times faster in the video.
async function fast(page: Page, r: Recorder, words: string, wait: () => Promise<void>, speed = 4): Promise<void> {
  await caption(page, r, `${words} (sped up ×${speed})`, 0);
  r.speed = speed;
  try {
    await wait();
  } finally {
    r.speed = 1;
  }
}

function hold(seconds: number): Promise<void> {
  return new Promise((done) => setTimeout(done, seconds * 1000 * PACE));
}

// A caption and a pointer drawn by the tour, styled through the CSSOM: the CSP forbids a style attribute.
async function caption(page: Page, recorder: Recorder, words: string, seconds = 2.5): Promise<void> {
  recorder.label = words;
  await page.evaluate((text, narrow) => {
    let found = document.getElementById("tour-caption");
    if (!found) {
      found = document.createElement("div");
      found.id = "tour-caption";
      found.setAttribute("aria-hidden", "true");
      Object.assign(found.style, {
        position: "fixed",
        left: "50%",
        bottom: narrow ? "132px" : "36px",
        transform: "translateX(-50%)",
        zIndex: "2147483647",
        pointerEvents: "none",
        maxWidth: "86vw",
        padding: narrow ? "6px 12px" : "10px 18px",
        borderRadius: "10px",
        background: "rgba(17, 24, 39, 0.88)",
        color: "#fff",
        font: `600 ${narrow ? 14 : 20}px/1.35 system-ui, sans-serif`,
        textAlign: "center",
        boxShadow: "0 4px 18px rgba(0,0,0,0.35)",
      });
      document.body.append(found);
    }
    found.textContent = text;
  }, words, LAYOUT === "narrow");
  await hold(seconds);
}

async function pointAt(page: Page, selector: string): Promise<void> {
  const box = await page.$eval(selector, (found) => {
    found.scrollIntoView({ block: "nearest" });
    const rect = found.getBoundingClientRect();
    return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
  });
  await pointTo(page, box);
}

async function pointTo(page: Page, box: { x: number; y: number }): Promise<void> {
  await page.evaluate(({ x, y }) => {
    let dot = document.getElementById("tour-pointer");
    if (!dot) {
      dot = document.createElement("div");
      dot.id = "tour-pointer";
      dot.setAttribute("aria-hidden", "true");
      Object.assign(dot.style, {
        position: "fixed",
        width: "22px",
        height: "22px",
        margin: "-11px 0 0 -11px",
        borderRadius: "50%",
        background: "rgba(234, 88, 12, 0.45)",
        border: "2px solid rgba(234, 88, 12, 0.95)",
        zIndex: "2147483646",
        pointerEvents: "none",
        transition: "left 0.45s ease, top 0.45s ease",
        left: `${innerWidth / 2}px`,
        top: `${innerHeight / 2}px`,
      });
      document.body.append(dot);
    }
    dot.style.left = `${x}px`;
    dot.style.top = `${y}px`;
  }, box);
  await hold(0.6);
}

async function tap(page: Page, selector: string): Promise<void> {
  await page.waitForSelector(selector, { visible: true, timeout: STEP_WAIT });
  await pointAt(page, selector);
  await page.$eval(selector, (found) => (found as HTMLElement).click());
}

// The smallest visible button, tab, tree item or link in `scope` whose text includes `words`.
function findText(scope: string, words: string): { x: number; y: number } | null {
  const found = [...document.querySelectorAll<HTMLElement>(`${scope}, ${scope} button, ${scope} [role="tab"], ${scope} [role="treeitem"], ${scope} a`)];
  const hits = found.filter((one) => one.textContent?.trim().includes(words) && one.checkVisibility());
  const hit = hits.find((one) => one.textContent?.trim() === words) ?? hits.sort((a, b) => (a.textContent ?? "").length - (b.textContent ?? "").length)[0];
  if (!hit) return null;
  hit.scrollIntoView({ block: "nearest" });
  const rect = hit.getBoundingClientRect();
  return { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 };
}

async function tapText(page: Page, scope: string, words: string): Promise<void> {
  const box = await page.evaluate(findText, scope, words);
  if (!box) throw new Error(`nothing in ${scope} says ${words}`);
  await pointTo(page, box);
  await page.mouse.click(box.x, box.y);
}

async function typeSlowly(page: Page, selector: string, text: string): Promise<void> {
  await pointAt(page, selector);
  await page.focus(selector);
  await page.type(selector, text, { delay: 75 * PACE });
}


function consoleOpen(page: Page): Promise<boolean> {
  return page.$eval("[data-console-toggle]", (found) => found.getAttribute("aria-expanded") === "true");
}

async function quietConsole(page: Page): Promise<void> {
  if (await consoleOpen(page)) await clearConsole(page);
}

async function onDraftTab(page: Page, selector: string): Promise<void> {
  const shown = await page.waitForSelector(selector, { visible: true, timeout: 3000 }).catch(() => null);
  if (shown) return;
  await tapText(page, '[role="tab"]', "Draft");
  await page.waitForSelector(selector, { visible: true, timeout: STEP_WAIT });
}

async function openDraft(page: Page, path: string): Promise<void> {
  await go(page, `#/drafts/${keyOf(path)}${LAYOUT === "narrow" ? "?pane=draft" : ""}`, `${TOOLBAR} [data-carry]`);
  await onDraftTab(page, `${READ} h1`);
}

async function goTo(page: Page, hash: string, ready: string): Promise<void> {
  await page.evaluate((to) => (location.hash = to), hash);
  await page.waitForSelector(ready, { timeout: STEP_WAIT });
}

function sawLog(page: Page, words: string): Promise<unknown> {
  return page.waitForFunction((where, said) => document.querySelector(where)?.textContent?.includes(said), { timeout: STEP_WAIT }, LOG, words);
}

async function reset(page: Page): Promise<void> {
  for (let again = 0; again < 2; again += 1) await page.keyboard.press("Escape").catch(() => undefined);
  await page.evaluate(() => (location.hash = "#/")).catch(() => undefined);
  await hold(0.5);
}

async function step(page: Page, r: Recorder, steps: Step[], id: string, run: () => Promise<void>): Promise<void> {
  const first = r.frames.length;
  const seen = r.leaks.length;
  let reason = "";
  try {
    await run();
    if (r.leaks.length > seen) reason = "a host path was on screen";
  } catch (error) {
    reason = (error instanceof Error ? error.message : String(error)).split("\n")[0]!.slice(0, 160);
    await caption(page, r, `This step failed: ${reason}`, 2);
    await reset(page);
  }
  steps.push({ id, ok: reason === "", reason, first, last: r.frames.length });
}

async function carryStep(page: Page, r: Recorder): Promise<void> {
  const found = FOUND.carry;
  if (!found) throw new Error("no carry pair discovered in the drafts");
  await openDraft(page, found.source);
  const heading = await page.waitForFunction((where, text) => [...document.querySelectorAll(`${where} > h2`)].find((one) => one.textContent === text), { timeout: STEP_WAIT }, READ, found.section);
  await heading.asElement()!.evaluate((one) => (one as HTMLElement).focus());
  await page.waitForSelector("[data-heading-carry] button");
  await caption(page, r, "Carry: copy or move this section into another draft", 3);
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await page.waitForSelector("[data-heading-menu] [data-carry-copy]");
  await tap(page, "[data-heading-menu] [data-carry-copy]");
  await page.waitForSelector(`${DIALOG} [data-target-row]`, { timeout: STEP_WAIT });
  await caption(page, r, "Drafts it can go into; a book's chapters are grouped, each with its state", 4);
  await tap(page, `${DIALOG} input[value="${found.target}"]`);
  await tap(page, `${DIALOG} [data-carry-next]`);
  await page.waitForSelector(`${DIALOG}[data-step="review"], ${DIALOG}[data-step="choices"]`, { timeout: STEP_WAIT });
  if (await page.$(`${DIALOG}[data-step="choices"]`)) await tap(page, `${DIALOG} [data-carry-next]`);
  await page.waitForSelector(`${DIALOG}[data-step="review"] [data-where]`, { timeout: STEP_WAIT });
  await caption(page, r, "Review: what travels, and the checks, before any write", 3.5);
  if (await page.$(`${DIALOG} [data-review="book"]`)) {
    await page.$eval(`${DIALOG} [data-review="book"]`, (one) => one.scrollIntoView({ block: "center" }));
    await caption(page, r, "The Book panel: the chapter's state, new registry and outline findings, and what is left for you", 5);
  }
  await tap(page, `${DIALOG} [data-carry-apply]`);
  await page.waitForSelector("[data-carry-banner] [data-carry-undo]", { timeout: STEP_WAIT });
  await caption(page, r, "Carried, with Undo; every write was snapshotted first", 3.5);
}

async function tour(page: Page, r: Recorder): Promise<Step[]> {
  const steps: Step[] = [];
  const narrow = LAYOUT === "narrow";
  await step(page, r, steps, "home", async () => {
    await go(page, "#/", '[data-screen="landing"] [data-screen-heading]');
    await caption(page, r, narrow ? "The webapp on real drafts, at a narrow width" : "The webapp on a real project's own drafts", 3);
    await page.waitForSelector('[aria-label="Drafts"] [role="treeitem"]', { timeout: STEP_WAIT });
    await caption(page, r, "Home: every draft, grouped by kind", 3);
  });
  await step(page, r, steps, "read", async () => {
    if (!FOUND.focus) throw new Error("no draft that passes the gate was discovered");
    await openDraft(page, FOUND.focus);
    await caption(page, r, "A real draft, rendered: each citation a chip on a paper in the ledger", 3.5);
  });
  await step(page, r, steps, "gate", async () => {
    await tap(page, `${TOOLBAR} [data-gate]`);
    await sawLog(page, "chitragupta draft gate");
    await caption(page, r, "Gate: every citekey is checked against the ledger", 3.5);
    await quietConsole(page);
  });
  await step(page, r, steps, "carry", () => carryStep(page, r));
  await step(page, r, steps, "book", async () => {
    if (!FOUND.book) throw new Error("no book discovered");
    await go(page, `#/book/${FOUND.book}`, 'nav[aria-label="Book pipeline"] a');
    await quietConsole(page);
    await caption(page, r, "The Book screen: the outline, the chapters and the assembly", 4);
  });
  await featureSteps({
    page,
    focus: FOUND.focus ? keyOf(FOUND.focus) : null,
    narrow,
    caption: (words, seconds) => caption(page, r, words, seconds),
    go: (hash, ready) => goTo(page, hash, ready),
    step: (id, run) => step(page, r, steps, id, run),
    quiet: () => quietConsole(page),
  });
  return steps;
}

describe.skipIf(!LAYOUT || !OUT)("the webapp tour on a real project's drafts", () => {
  let scratch = "";
  let project = "";
  let server: ReturnType<typeof startServer>["server"] | undefined;
  let browser: Awaited<ReturnType<typeof puppeteer.launch>> | undefined;
  let page: Page;
  const problems: string[] = [];

  beforeAll(async () => {
    demand(BUILT_INDEX, "npm run build");
    scratch = mkdtempSync(join(tmpdir(), "webapp-private-"));
    project = join(scratch, "a-project");
    mkdirSync(join(project, "papers"), { recursive: true });
    mkdirSync(join(project, "content"), { recursive: true });
    cpSync(join(SRC, "papers", "bibliography.bib"), join(project, "papers", "bibliography.bib"));
    const topics = readdirSync(join(SRC, "content")).filter((name) => /\.toml$|^style$|^topics?[_.].*json$|^topics\.json$|^docling_cache\.json$/.test(name));
    for (const name of ["drafts", "dossiers", "specs", "ledger.sqlite", ...topics]) cpSync(join(SRC, "content", name), join(project, "content", name), { recursive: true });
    const started = startServer(project, { agent: "claude" });
    server = started.server;
    const url = await started.url;
    rmSync(join(project, "content", "drafts", "notes.md"), { force: true });
    rmSync(join(project, "content", "dossiers", "notes"), { recursive: true, force: true });
    browser = await puppeteer.launch({ executablePath: browserPath(), args: ["--no-sandbox"] });
    page = await watchedPage(browser, problems, []);
    await page.setViewport({ width: 1440, height: 900 });
    await page.goto(url);
    await goToStart(page, "");
    await page.evaluate((widths) => {
      for (const [key, px] of Object.entries(widths)) localStorage.setItem(key, px);
    }, WIDTHS);
    await page.setViewport(LAYOUT === "narrow" ? NARROW : DESKTOP);
    await page.reload();
    await page.waitForSelector(`body [data-tier="${LAYOUT === "narrow" ? "narrow" : "wide"}"]`);
  }, LONG_WAIT);

  afterAll(async () => {
    await browser?.close();
    await stop(server);
    rmSync(scratch, { recursive: true, force: true });
  });

  it(`records the ${LAYOUT} tour`, { timeout: 900_000 }, async () => {
    const viewport = LAYOUT === "narrow" ? NARROW : DESKTOP;
    const size = { width: viewport.width * viewport.deviceScaleFactor, height: viewport.height * viewport.deviceScaleFactor };
    const recorder = new Recorder(page, join(OUT, `frames-${LAYOUT}`), size);
    await recorder.start([project, scratch, homedir()]);
    let steps: Step[] = [];
    try {
      steps = await tour(page, recorder);
    } finally {
      await recorder.stop();
    }
    writeFileSync(join(OUT, `report-${LAYOUT}.json`), JSON.stringify({ steps, problems }, null, 2));
    expect(recorder.leaks.filter((seen) => seen.includes(homedir()))).toEqual([]);
  });
});
