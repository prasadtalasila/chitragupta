import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";

import type { CDPSession, Page } from "puppeteer-core";

import { clearConsole } from "../../../../frontend/e2e/docs-shots";

// What both webapp tours record and draw with: webapp_tour.test.ts and webapp_private_tour.test.ts.
export const LAYOUT = process.env.WEBAPP_TOUR ?? "";
export const PACE = Number(process.env.TOUR_PACE ?? "1");

interface Frame {
  file: string;
  at: number;
  speed: number;
}

export class Recorder {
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
export async function fast(page: Page, r: Recorder, words: string, wait: () => Promise<void>, speed = 4): Promise<void> {
  await caption(page, r, `${words} (sped up ×${speed})`, 0);
  r.speed = speed;
  try {
    await wait();
  } finally {
    r.speed = 1;
  }
}

export function hold(seconds: number): Promise<void> {
  return new Promise((done) => setTimeout(done, seconds * 1000 * PACE));
}

// A caption and a pointer drawn by the tour, styled through the CSSOM: the CSP forbids a style attribute.
export async function caption(page: Page, recorder: Recorder, words: string, seconds = 2.5): Promise<void> {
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

export async function pointAt(page: Page, selector: string): Promise<void> {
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

// A tool of the draft's toolbar, wherever this width keeps it: in the row, or in the … menu.
export async function tapTool(page: Page, id: string, wait: number): Promise<void> {
  const bar = '[role="toolbar"][aria-label="Draft"]';
  const inRow = `${bar} [data-tool-id="${id}"] [data-tool]`;
  await page.waitForSelector(`${inRow}, ${bar} [data-more]`, { visible: true, timeout: wait });
  if (await page.$(inRow)) return tapWithin(page, inRow, wait);
  await pointAt(page, `${bar} [data-more]`);
  await page.click(`${bar} [data-more]`);
  await tapWithin(page, `[data-more-item="${id}"]`, wait);
}

export async function tapWithin(page: Page, selector: string, wait: number): Promise<void> {
  await page.waitForSelector(selector, { visible: true, timeout: wait });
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

export async function tapText(page: Page, scope: string, words: string): Promise<void> {
  const box = await page.evaluate(findText, scope, words);
  if (!box) throw new Error(`nothing in ${scope} says ${words}`);
  await pointTo(page, box);
  await page.mouse.click(box.x, box.y);
}

export async function typeSlowly(page: Page, selector: string, text: string): Promise<void> {
  await pointAt(page, selector);
  await page.focus(selector);
  await page.type(selector, text, { delay: 75 * PACE });
}

function consoleOpen(page: Page): Promise<boolean> {
  return page.$eval("[data-console-toggle]", (found) => found.getAttribute("aria-expanded") === "true");
}

// A folded console shows only the last command's line, which names no path; an open one is cleared.
export async function quietConsole(page: Page): Promise<void> {
  if (await consoleOpen(page)) await clearConsole(page);
}

export interface Step {
  id: string;
  ok: boolean;
  reason: string;
  first: number;
  last: number;
}

export async function resetPage(page: Page): Promise<void> {
  for (let again = 0; again < 2; again += 1) await page.keyboard.press("Escape").catch(() => undefined);
  await page.evaluate(() => (location.hash = "#/")).catch(() => undefined);
  await hold(0.5);
}
