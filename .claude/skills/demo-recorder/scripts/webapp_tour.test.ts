import { spawnSync } from "node:child_process";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import type { CDPSession, Page } from "puppeteer-core";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import {
  BOOK, CHAPTER, clearConsole, confirmWrite, DESKTOP, dismissToast, foldConsole, go, logged, LONG, MENU, NARROW, OVERVIEW,
  PANE, PAPERS, READ, SECOND, SURVEY, TOOLBAR, VIEW, WIDTHS,
} from "../../../../frontend/e2e/docs-shots";
import { type App, launch, sendSteps, textOf } from "../../../../frontend/e2e/harness";
import { featureSteps } from "./tour_features";

// The webapp half of the demo (SKILL.md, "The webapp tour"): run by webapp_tour.sh, never by the e2e suite.
const LAYOUT = process.env.WEBAPP_TOUR ?? "";
const OUT = process.env.TOUR_OUT ?? "";
const PACE = Number(process.env.TOUR_PACE ?? "1");
const LONG_WAIT = 240_000;
const REPO = fileURLToPath(new URL("../../../..", import.meta.url));
const CHAPTER_TITLE = "Staleness, and Why";
const OLD_LINE = "The promise breaks quietly: links drop,";
const NEW_LINE = "The promise breaks quietly: network links drop,";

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
  await page.waitForSelector(selector, { visible: true, timeout: LONG_WAIT });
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

// A constructed sheet, since a screen change can mount a new console in the old one's place.
async function maskLog(page: Page, hidden: boolean): Promise<void> {
  await page.evaluate((hide) => {
    const held = window as unknown as { tourMask?: CSSStyleSheet };
    if (!held.tourMask) {
      held.tourMask = new CSSStyleSheet();
      held.tourMask.replaceSync("[data-console-log] { visibility: hidden !important; }");
    }
    const others = document.adoptedStyleSheets.filter((sheet) => sheet !== held.tourMask);
    document.adoptedStyleSheets = hide ? [...others, held.tourMask] : others;
  }, hidden);
}

// A folded console shows only the last command's line, which names no path; an open one is cleared.
async function quietConsole(page: Page): Promise<void> {
  if (await consoleOpen(page)) await clearConsole(page);
}

// A command whose output names the temporary project's path runs with the console's log hidden, and is cleared.
async function masked(page: Page, run: () => Promise<void>): Promise<void> {
  await maskLog(page, true);
  try {
    await run();
    await quietConsole(page);
  } finally {
    await maskLog(page, false);
  }
}

async function confirmIfAsked(page: Page): Promise<void> {
  const go = "[data-confirm-write] [data-confirm-go]";
  if (await page.waitForSelector(go, { timeout: 4000 }).catch(() => null)) {
    await hold(0.8);
    await confirmWrite(page);
  }
}

async function chooseOverview(page: Page): Promise<void> {
  await typeSlowly(page, '[aria-label="Find a paper"]', OVERVIEW);
  await tap(page, `[data-choose-paper][data-citekey="${OVERVIEW}"]`);
  await page.waitForFunction((long) => [...document.querySelectorAll("article[data-passage]")].some((one) => one.textContent?.includes(long)), {}, LONG);
  await page.evaluate((long) => {
    const found = [...document.querySelectorAll<HTMLElement>("article[data-passage]")].find((one) => one.textContent?.includes(long))!;
    found.setAttribute("data-tour-long", "");
  }, LONG);
  await tap(page, "article[data-tour-long]");
  await page.waitForSelector("article[data-passage][aria-current] [data-pick]");
}

async function idle(page: Page): Promise<void> {
  await page.waitForFunction((pane) => ![...document.querySelectorAll(`${pane} button`)].some((b) => b.textContent?.trim() === "Stop"), { timeout: LONG_WAIT }, PANE);
}

async function desktopTour(page: Page, r: Recorder): Promise<void> {
  await caption(page, r, "chitragupta's webapp: drafts, the corpus and an agent, on one page", 3.5);
  await page.waitForSelector('[aria-label="Drafts"] [role="treeitem"]');
  await caption(page, r, "Home: every draft, the corpus's state and the Agent pane", 3);
  await tapText(page, '[aria-label="Drafts"]', CHAPTER_TITLE);
  await page.waitForSelector('[role="dialog"] button');
  await caption(page, r, "Opening a draft asks how: with the Agent, to Read, or to Edit", 3.5);
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));

  await go(page, `#/drafts/dt-overview/staleness-chapter`, `${READ} h1`);
  await page.waitForSelector(`${READ} [data-citekey]`);
  await caption(page, r, "Read: the draft rendered, each citation a chip", 2);
  await pointAt(page, `${READ} [data-citekey]`);
  await caption(page, r, "A chip names a paper in the ledger, never an invented one", 3);
  await tap(page, `${TOOLBAR} [data-mode="edit"]`);
  await page.waitForSelector("[data-edit-side] .cm-content");
  await caption(page, r, "Edit: the Markdown source, in an editor", 3);
  await tap(page, `${TOOLBAR} [data-mode="split"]`);
  await page.waitForFunction(() => document.querySelector("[data-document]")?.getAttribute("data-mode") === "split");
  await caption(page, r, "Side by side: the source and the rendered draft together", 3.5);
  await tap(page, `${TOOLBAR} [data-mode="read"]`);

  await tap(page, `${TOOLBAR} [data-gate]`);
  await logged(page, `$ chitragupta draft gate ${CHAPTER}`);
  await caption(page, r, "Gate: the citation gate runs, and the console shows the command", 3.5);
  await caption(page, r, "Stamp: record the corpus this draft was checked against", 1.5);
  await tap(page, `${TOOLBAR} [data-stamp]`);
  await confirmIfAsked(page);
  await logged(page, "chitragupta draft dossier stamp");
  await hold(2.5);
  await quietConsole(page);

  await caption(page, r, "Guided: the steps most drafts need, in order", 2.5);
  await tap(page, `${MENU} [data-menu-mode="advanced"]`);
  await caption(page, r, "Advanced: every step there is", 2.5);
  await tap(page, `${MENU} [data-add-step]`);
  await page.waitForSelector("[data-step-palette]");
  await caption(page, r, "+ Add a step: pick the steps you want in the menu", 2);
  await tap(page, '[data-step-palette] [data-tick="status"]');
  await page.waitForFunction((where) => [...document.querySelectorAll(`${where} [data-group] h3`)].some((found) => found.textContent === "Dossier"), {}, MENU);
  await caption(page, r, "Ticking a Dossier step adds a Dossier group", 3);
  await tap(page, "[data-step-palette] [data-reset-guided]");
  await tap(page, "[data-step-palette] [data-palette-done]");
  await page.waitForFunction(() => !document.querySelector("[data-step-palette]"));
  await tap(page, `${MENU} [data-menu-mode="guided"]`);

  await go(page, `#/drafts/dt-overview/survey?step=outline`, "[data-outline-absent] a");
  await caption(page, r, "Prepare › Outline: this survey has no outline yet", 2.5);
  await tap(page, "[data-outline-absent] a");
  await page.waitForSelector('[data-step-view][data-step="skeleton"] [data-run-form] button[type=submit]');
  await caption(page, r, "Its Skeleton step writes one from the draft's headings", 2.5);
  await tap(page, "[data-run-form] button[type=submit]");
  await confirmIfAsked(page);
  await logged(page, "chitragupta draft dossier skeleton");
  await quietConsole(page);
  await go(page, `#/drafts/dt-overview/survey?step=outline&section=${encodeURIComponent(SECOND)}`, "[data-section][aria-current]");
  await caption(page, r, "The outline beside a paper's paragraphs", 2.5);
  await chooseOverview(page);
  await caption(page, r, "Pick a paragraph into the section the cursor is in", 2);
  await tap(page, "article[data-passage][aria-current] [data-pick]");
  await page.waitForFunction(() => document.querySelector("[data-outline-section] [data-section][aria-current]")?.textContent?.includes("1 pick"));
  await caption(page, r, "The pick is recorded in the outline, with its citekey", 3);
  await quietConsole(page);

  await go(page, `#/drafts/dt-overview/survey?step=retrieval&section=${encodeURIComponent(SECOND)}`, "#retrieval-query");
  await caption(page, r, "Prepare › Retrieval: search the corpus by paragraph", 2.5);
  await page.$eval("#retrieval-query", (found) => ((found as HTMLInputElement).value = ""));
  await typeSlowly(page, "#retrieval-query", "digital twin simulation");
  await tap(page, "[data-retrieval-form] button[type=submit]");
  await logged(page, "chitragupta draft retrieve search");
  await page.waitForSelector(`[data-hit][data-citekey="${OVERVIEW}"] [data-pick]:not([aria-disabled])`);
  await dismissToast(page);
  await caption(page, r, "Paragraphs, best first, each with Pick", 3);
  await tap(page, `[data-hit][data-citekey="${OVERVIEW}"] [data-pick]:not([aria-disabled])`);
  await caption(page, r, "Picked from a search hit", 2.5);
  await tap(page, "[data-add-query]");
  await page.waitForSelector("[data-confirm-query] [data-confirm-add]");
  await caption(page, r, "Add to queries: keep this query with the section", 2.5);
  await tap(page, "[data-confirm-query] [data-confirm-add]");
  await page.waitForFunction(() => !document.querySelector("[data-confirm-query]"));
  await hold(1.5);
  await quietConsole(page);

  await go(page, `#/drafts/dt-overview/survey?step=outline&section=${encodeURIComponent(SECOND)}`, "[data-section][aria-current]");
  await tap(page, '[data-outline-view="edit"]');
  await page.waitForSelector("[data-outline] .cm-content");
  await caption(page, r, "Edit the outline by hand", 1.5);
  await pointAt(page, "[data-outline] .cm-content");
  await page.click("[data-outline] .cm-content");
  await page.keyboard.down("Control");
  await page.keyboard.press("End");
  await page.keyboard.up("Control");
  await page.keyboard.type("\nA note to come back to.", { delay: 90 * PACE });
  await page.waitForFunction(() => document.querySelector("[data-outline]")?.textContent?.includes("Unsaved changes"));
  await tap(page, '[data-outline-view="sections"]');
  await page.waitForSelector("[data-outline-body] [data-outline-unsaved] [data-discard]", { visible: true });
  await caption(page, r, "Unsaved outline changes: Pick waits until you save or discard them", 3.5);
  await tap(page, "[data-outline-body] [data-outline-unsaved] [data-discard]");
  await page.waitForSelector("[data-confirm-discard] [data-discard-confirm]");
  await caption(page, r, "Discard outline changes, after a confirmation", 2.5);
  await tap(page, "[data-confirm-discard] [data-discard-confirm]");
  await page.waitForFunction(() => !document.querySelector("[data-outline-unsaved]"));
  await hold(1);

  await quietConsole(page);
  await go(page, `#/drafts/dt-overview/survey?step=verbatim`, `${VIEW}[data-step="verbatim"] [data-run]`);
  await caption(page, r, "Review › Verbatim: near-copies of the corpus's own phrasing", 2.5);
  await masked(page, async () => {
    await tap(page, `${VIEW} [data-run="POST /api/review/verbatim/scan/write"]`);
    if (await page.$(`${VIEW} [data-run-form] button[type=submit]`)) await tap(page, `${VIEW} [data-run-form] button[type=submit]`);
    await fast(page, r, "The scan reads the draft against every parsed paper", async () => {
      await page.waitForSelector(`${VIEW} [data-run-file] pre, [data-confirm-write] [data-confirm-go]`, { timeout: LONG_WAIT });
      if (await page.$("[data-confirm-write] [data-confirm-go]")) await confirmWrite(page);
      await page.waitForSelector(`${VIEW} [data-run-file] pre`, { timeout: LONG_WAIT });
    });
  });
  await page.$eval(`${VIEW} [aria-label="Files written"]`, (found) => found.scrollIntoView({ block: "start", behavior: "smooth" }));
  await caption(page, r, "The scan's report is filed with the draft and shown here", 3.5);
  await go(page, `#/drafts/dt-overview/survey?step=report`, `${VIEW}[data-step="report"] button`);
  await page.waitForSelector(`${VIEW} [aria-label="Filed agenda"]`);
  await caption(page, r, "Review › Report: every review aid, merged into one agenda", 3.5);

  await go(page, `#/drafts/dt-overview/staleness-chapter?step=render`, `${VIEW}[data-step="render"] [data-rerender]`);
  await caption(page, r, "Draft › Render: Markdown, LaTeX and PDF outputs", 2);
  await tap(page, `${VIEW} [data-rerender]`);
  await masked(page, async () => {
    await tap(page, `${VIEW} [data-render-form] button[type=submit]`);
    await fast(page, r, "Rendering", async () => {
      await page.waitForFunction(
        () => [...document.querySelectorAll("[data-pill]")].filter((pill) => ["done", "failed"].includes(pill.getAttribute("data-state") ?? "")).length === 4,
        { timeout: LONG_WAIT },
      );
    });
  });
  await tap(page, `${VIEW} [aria-label="View staleness-chapter.pdf"]`);
  await page.waitForSelector(`${VIEW} [data-output-viewer] [data-page]`, { timeout: LONG_WAIT });
  await caption(page, r, "The rendered files, with the PDF open in the viewer", 3.5);
  await go(page, `#/drafts/dt-overview/staleness-chapter?step=snapshot`, "[data-run-form] #command-field-label");
  await caption(page, r, "Backup › Snapshot: a labelled copy of the draft and its dossier", 2);
  await typeSlowly(page, "[data-run-form] #command-field-label", "before the review");
  await tap(page, "[data-run-form] button[type=submit]");
  await confirmIfAsked(page);
  await logged(page, "chitragupta draft dossier snapshot");
  await caption(page, r, "Every button shows the command it ran in the console", 3.5);
  await quietConsole(page);

  await go(page, `#/drafts/dt-overview/staleness-chapter`, `${TOOLBAR} [data-hand]`);
  await caption(page, r, "The agent only reads until you hand it a draft", 2.5);
  await tap(page, "[data-hand]");
  await textOf(page, "[data-agent-grant]", "Writes:");
  await caption(page, r, "Hand to agent: it may now write this one draft, and nothing else", 3.5);
  await caption(page, r, "A stand-in agent replays a scripted turn (no model is called)", 1.5);
  await sendSteps(page, [
    { text: "Reading section 3.1 and the two papers it cites.", chunks: 10, delay: 0.12 },
    { tool: "Edit", input: { file_path: CHAPTER, old_string: OLD_LINE, new_string: NEW_LINE }, apply: true },
  ]);
  const card = await page.waitForSelector('[role="alertdialog"]', { timeout: 8000 }).catch(() => null);
  if (card) {
    await caption(page, r, "A write outside what you allowed would ask first", 2);
    await tapText(page, '[role="alertdialog"]', "Allow");
  }
  await idle(page);
  await caption(page, r, "The agent's edit lands in the draft, and the gate runs after it", 4);
  await tap(page, "[data-agent-menu]");
  await page.waitForSelector("[data-take-back]");
  await caption(page, r, "Agent writes ▾: Take back, or Roll back the agent's changes", 3);
  await tap(page, "[data-take-back]");
  await textOf(page, "[data-agent-grant]", "Reads only");
  await caption(page, r, "Taken back: the agent reads only again", 3);
  await quietConsole(page);

  await masked(page, async () => {
    await go(page, "#/corpus/ledger", '[data-results-grid] [role="row"][data-citekey]');
    await caption(page, r, "Corpus › Ledger: every paper the sync found in your .bib", 2.5);
    await tap(page, '[data-results-grid] [role="row"][data-citekey="sample_dt_sync_2023"]');
    await page.waitForSelector("[data-split-second] button");
    await caption(page, r, "One paper's record: its parse, its PDF, its drafts", 3);
    await go(page, "#/corpus/search", 'input[aria-label="Find papers"]');
    await caption(page, r, "Corpus › Search", 1.5);
    await typeSlowly(page, 'input[aria-label="Find papers"]', "digital twin");
    await page.keyboard.press("Enter");
    await page.waitForSelector(`[data-results-grid] [role="row"][data-citekey="${OVERVIEW}"]`);
    await tap(page, `[data-results-grid] [role="row"][data-citekey="${OVERVIEW}"]`);
    await page.waitForSelector("[data-split-second]");
    await caption(page, r, "Matches, with the details of the one you choose", 3);
    await go(page, `#/paper/${OVERVIEW}`, "[data-draft-chooser] option:nth-child(2)");
    await caption(page, r, "The reader: a paper's text, paragraph by paragraph", 2.5);
    await pointAt(page, "[data-draft-chooser]");
    await page.select("[data-draft-chooser]", SURVEY);
    await page.waitForSelector("[data-section]");
    await caption(page, r, "Its draft selector puts that draft's outline beside the paper", 3);
  });

  await go(page, "#/corpus/topics/table", "[data-topic-row]");
  await quietConsole(page);
  await caption(page, r, "Corpus › Topics › Table: each named topic and its papers", 3.5);
  await go(page, "#/corpus/topics/graph?pin=digital%20twin&sel=digital%20twin", "[data-topic-canvas] canvas");
  await quietConsole(page);
  await caption(page, r, "Topics › Graph: how the topics link, with the evidence for each edge", 4);
  await go(page, "#/corpus/topics/path?pin=digital%20twin&pin=interoperability%20standards&ask=path-semantic", "[data-split-first] [data-answer-card]");
  await caption(page, r, "Topics › Path: how one topic leads to another", 3.5);
  await go(page, "#/corpus/topics/disagreements", "[data-answer-card]");
  await caption(page, r, "Topics › Disagreements: where two signals about the topics differ", 3.5);
  await quietConsole(page);

  await go(page, "#/corpus/sync", "[data-sync-form]");
  await caption(page, r, "Maintain › Sync: re-read the .bib and parse the PDFs", 2.5);
  await masked(page, async () => {
    await tap(page, '[data-sync-form] input[name="reparse"]');
    await tapText(page, "[data-sync-form]", "Start");
    await page.waitForSelector('[role="dialog"][data-state="open"] [data-confirm-option="reparse"]');
    await caption(page, r, "A re-parse asks first", 2);
    await tapText(page, '[role="dialog"][data-state="open"]', "Confirm and start");
    await page.waitForFunction(() => /Syncing \d of 5/.test(document.querySelector("[data-status-bar] [data-job-line]")?.textContent ?? ""), { timeout: LONG_WAIT });
    await caption(page, r, "The sync runs in the background; the status bar follows it", 4);
    await go(page, `#/book/${BOOK}`, 'nav[aria-label="Book pipeline"] a');
    await caption(page, r, "The Book screen: a book's outline, units and sign-offs, as rows of commands", 4);
    await fast(page, r, "The Book screen, while the sync finishes", async () => {
      await page.waitForFunction(() => /Synced/.test(document.querySelector("[data-status-bar] [data-job-line]")?.textContent ?? ""), { timeout: LONG_WAIT });
    });
  });
  await caption(page, r, "Synced. chitragupta: every citation a real paper from your own library", 4);
}

async function onDraftTab(page: Page, selector: string): Promise<void> {
  const shown = await page.waitForSelector(selector, { visible: true, timeout: 3000 }).catch(() => null);
  if (shown) return;
  await tapText(page, '[role="tab"]', "Draft");
  await page.waitForSelector(selector, { visible: true, timeout: LONG_WAIT });
}

async function narrowTour(page: Page, r: Recorder): Promise<void> {
  await go(page, "#/", '[data-screen="landing"] [data-screen-heading]');
  await caption(page, r, "The webapp at a narrow width: one pane at a time, in tabs", 3.5);
  await tapText(page, '[aria-label="Drafts"]', "Textbook chapter");
  await hold(0.8);
  await tapText(page, '[aria-label="Drafts"]', CHAPTER_TITLE);
  await page.waitForSelector('[role="dialog"] button');
  await caption(page, r, "A tap offers the draft, its dossier and its reviews", 3);
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector('[role="dialog"]'));

  await go(page, `#/drafts/dt-overview/staleness-chapter`, '[role="tab"]::-p-text(Steps)');
  await tapText(page, '[role="tab"]', "Steps");
  await page.waitForSelector(MENU, { visible: true });
  await tapText(page, MENU, "Content");
  await onDraftTab(page, `${READ} h1`);
  await page.waitForFunction((where) => document.querySelector(where)?.textContent?.includes("Chapter 3"), { timeout: 10_000 }, `${READ} h1`);
  await caption(page, r, "The Draft tab: Read, with citation chips", 3);
  await tap(page, `${TOOLBAR} [data-mode="edit"]`);
  await page.waitForSelector("[data-edit-side] .cm-content", { visible: true });
  await caption(page, r, "Edit; Side by side needs a wider window", 3);
  await tap(page, `${TOOLBAR} [data-mode="read"]`);
  await tap(page, `${TOOLBAR} [data-gate]`);
  await logged(page, `$ chitragupta draft gate ${CHAPTER}`);
  await caption(page, r, "Gate runs; the console folds to one line", 2.5);
  await tap(page, "[data-console-toggle]");
  await page.waitForSelector('[data-console-toggle][aria-expanded="true"]');
  await caption(page, r, "Unfold it to read the command and its output", 3);
  await foldConsole(page);
  await quietConsole(page);

  await tapText(page, '[role="tab"]', "Steps");
  await page.waitForSelector(MENU, { visible: true });
  await caption(page, r, "The Steps tab: Guided by default", 2.5);
  await tap(page, `${MENU} [data-menu-mode="advanced"]`);
  await caption(page, r, "Advanced shows every step", 2.5);
  await tap(page, `${MENU} [data-menu-mode="guided"]`);

  await go(page, `#/drafts/dt-overview/survey?step=outline`, '[role="tab"]');
  await onDraftTab(page, '[role="tab"]::-p-text(Outline)');
  await tapText(page, '[role="tab"]', "Outline");
  await page.waitForSelector("[data-outline-absent] a", { visible: true });
  await caption(page, r, "Prepare › Outline: no outline yet, so write one from the headings", 2.5);
  await tap(page, "[data-outline-absent] a");
  await onDraftTab(page, '[data-step-view][data-step="skeleton"] [data-run-form] button[type=submit]');
  await caption(page, r, "Prepare › Skeleton writes outline.md from the draft's headings", 2.5);
  await tap(page, '[data-step-view][data-step="skeleton"] [data-run-form] button[type=submit]');
  await confirmIfAsked(page);
  await logged(page, "chitragupta draft dossier skeleton");
  await go(page, `#/drafts/dt-overview/survey?step=outline&section=${encodeURIComponent(SECOND)}`, "[data-section]");
  await onDraftTab(page, '[role="tab"]::-p-text(Paper)');
  await tapText(page, '[role="tab"]', "Paper");
  await chooseOverview(page);
  await caption(page, r, "The outline and a paper's paragraphs: one tab each", 2.5);
  await tap(page, "article[data-passage][aria-current] [data-pick]");
  await hold(1);
  await dismissToast(page);
  await tapText(page, '[role="tab"]', "Outline");
  await page.waitForFunction(() => /1 pick/.test(document.querySelector("[data-section][aria-current]")?.textContent ?? ""), { timeout: 10_000 }).catch(() => undefined);
  await caption(page, r, "Pick puts the paragraph in the section", 3);

  await go(page, `#/drafts/dt-overview/staleness-chapter`, '[role="tab"]');
  await tapText(page, '[role="tab"]', "Draft");
  await tap(page, `${TOOLBAR} [data-hand]`);
  await textOf(page, "[data-agent-grant]", "Writes:");
  await tapText(page, '[role="tab"]', "Agent");
  await page.waitForSelector("#agent-prompt", { visible: true });
  await caption(page, r, "The Agent tab: a stand-in agent replays a scripted turn", 2);
  await sendSteps(page, [
    { text: "Reading section 3.1 and the two papers it cites.", chunks: 10, delay: 0.12 },
    { tool: "Edit", input: { file_path: CHAPTER, old_string: OLD_LINE, new_string: NEW_LINE }, apply: true },
  ]);
  const card = await page.waitForSelector('[role="alertdialog"]', { timeout: 8000 }).catch(() => null);
  if (card) await tapText(page, '[role="alertdialog"]', "Allow");
  await idle(page);
  await caption(page, r, "The edit lands, and the gate runs after it", 3.5);
  await tapText(page, '[role="tab"]', "Draft");
  await tap(page, "[data-agent-menu]");
  await page.waitForSelector("[data-take-back]");
  await caption(page, r, "Agent writes ▾ › Take back", 2.5);
  await tap(page, "[data-take-back]");
  await textOf(page, "[data-agent-grant]", "Reads only");
  await quietConsole(page);

  await go(page, "#/corpus/search", 'input[aria-label="Find papers"]');
  await tapText(page, '[aria-label="Screens"]', "Corpus");
  await page.waitForSelector('[data-corpus-menu] [data-view-id="doctor"]', { visible: true });
  await caption(page, r, "The Corpus tab: every corpus view in one menu", 3);
  await go(page, "#/corpus/topics/table", "[data-topic-row]");
  await quietConsole(page);
  await caption(page, r, "Topics › Table", 3);
  await go(page, "#/corpus/topics/graph?pin=digital%20twin&sel=digital%20twin", "[data-topic-canvas] canvas");
  await quietConsole(page);
  await caption(page, r, "Topics › Graph", 3);
  await go(page, `#/book/${BOOK}`, 'nav[aria-label="Book pipeline"] a');
  await quietConsole(page);
  await caption(page, r, "The Book screen: a row's commands open in a sheet", 3.5);
}

interface Step {
  id: string;
  ok: boolean;
  reason: string;
  first: number;
  last: number;
}

async function resetPage(page: Page): Promise<void> {
  for (let again = 0; again < 2; again += 1) await page.keyboard.press("Escape").catch(() => undefined);
  await page.evaluate(() => (location.hash = "#/")).catch(() => undefined);
  await hold(0.5);
}

// Every screen the registries list, each tried on its own: a failing one is reported and the tour goes on.
async function everyScreen(page: Page, r: Recorder, focus: string): Promise<Step[]> {
  const steps: Step[] = [];
  await featureSteps({
    page,
    focus,
    narrow: LAYOUT === "narrow",
    caption: (words, seconds) => caption(page, r, words, seconds),
    go: async (hash, ready) => {
      await page.evaluate((to) => (location.hash = to), hash);
      await page.waitForSelector(ready, { timeout: 15_000 });
    },
    step: async (id, run) => {
      const first = r.frames.length;
      let reason = "";
      try {
        await run();
      } catch (error) {
        reason = (error instanceof Error ? error.message : String(error)).split("\n")[0]!.slice(0, 160);
        await caption(page, r, `This step failed: ${reason}`, 2);
        await resetPage(page);
      }
      steps.push({ id, ok: reason === "", reason, first, last: r.frames.length });
    },
    quiet: () => quietConsole(page),
  });
  return steps;
}

describe.skipIf(!LAYOUT || !OUT)("the webapp tour, recorded on a copy of the sample project", () => {
  let app: App;
  let page: Page;

  beforeAll(async () => {
    process.env.PARSER_WORKERS = "2";
    app = await launch({ sample: true, papers: ["--paragraphs", OVERVIEW, ...PAPERS], start: "", slow: 2 });
    page = app.page;
    // The embedding index, so a verbatim scan's report runs every tier instead of naming the missing index's path.
    const embedded = spawnSync(process.env.CHITRAGUPTA_PYTHON ?? "python3", ["-m", "chitragupta.enrich", "--stages", "embed"], {
      cwd: app.project,
      env: { ...process.env, PYTHONPATH: REPO, CHITRAGUPTA_PROJECT: app.project },
      stdio: "ignore",
      timeout: LONG_WAIT,
    });
    if (embedded.status !== 0) throw new Error(`enrich --stages embed failed (${embedded.status ?? embedded.signal})`);
    rmSync(join(app.project, "content", "drafts", "notes.md"), { force: true });
    rmSync(join(app.project, "content", "dossiers", "notes"), { recursive: true, force: true });
    await page.evaluate((widths) => {
      for (const [key, px] of Object.entries(widths)) localStorage.setItem(key, px);
    }, WIDTHS);
    const viewport = LAYOUT === "narrow" ? NARROW : DESKTOP;
    await page.setViewport(viewport);
    await page.reload();
    await page.waitForSelector(`body [data-tier="${LAYOUT === "narrow" ? "narrow" : "wide"}"]`);
    await page.waitForFunction(() => document.querySelector("[data-status-bar] [data-last-sync]")?.textContent?.startsWith("Last sync"), { timeout: LONG_WAIT });
  }, LONG_WAIT);

  afterAll(async () => {
    delete process.env.PARSER_WORKERS;
    await app?.close();
  });

  it(`records the ${LAYOUT} tour`, { timeout: 900_000 }, async () => {
    const viewport = LAYOUT === "narrow" ? NARROW : DESKTOP;
    const size = { width: viewport.width * viewport.deviceScaleFactor, height: viewport.height * viewport.deviceScaleFactor };
    const recorder = new Recorder(page, join(OUT, `frames-${LAYOUT}`), size);
    await recorder.start([app.project, dirname(app.project), homedir()]);
    let steps: Step[] = [];
    try {
      if (LAYOUT === "narrow") await narrowTour(page, recorder);
      else await desktopTour(page, recorder);
      steps = await everyScreen(page, recorder, "dt-overview/survey");
    } finally {
      await recorder.stop();
    }
    writeFileSync(join(OUT, `report-${LAYOUT}.json`), JSON.stringify({ steps, problems: app.problems }, null, 2));
    expect(recorder.leaks).toEqual([]);
    expect(app.problems).toEqual([]);
  });
});
