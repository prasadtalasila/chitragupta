import type { ClickOptions, HTTPRequest, Locator, Page } from "puppeteer-core";

// The page's last requests, each with its answer or how long it has waited, since the page itself lists none that is still out.
const KEPT = 12;
type Asked = Map<HTTPRequest, { from: number; told: string | null }>;
const logs = new WeakMap<Page, Asked>();

function line(request: HTTPRequest, { from, told }: { from: number; told: string | null }): string {
  return `${request.method()} ${request.url().replace(/^\w+:\/\/[^/]+/, "").slice(0, 110)}: ${told ?? `no answer for ${Date.now() - from} ms`}`;
}

function requestsOf(page: Page): () => string[] {
  const asked: Asked = new Map();
  logs.set(page, asked);
  const end = (request: HTTPRequest, told: string) => {
    const one = asked.get(request);
    if (one) one.told = `${told} after ${Date.now() - one.from} ms`;
  };
  page.on("request", (request) => {
    // What a page asked before a reload may never be told of.
    if (request.isNavigationRequest() && request.frame() === page.mainFrame()) asked.clear();
    if (!request.url().includes("/api/")) return;
    asked.set(request, { from: Date.now(), told: null });
    const over = [...asked].filter(([, { told }]) => told !== null);
    for (const [old] of over.slice(0, Math.max(0, over.length - KEPT))) asked.delete(old);
  });
  page.on("response", (response) => end(response.request(), String(response.status())));
  page.on("requestfailed", (request) => end(request, request.failure()?.errorText ?? "failed"));
  return () => [...asked].map(([request, one]) => line(request, one));
}

// What the page last asked the server, and what it was told.
export const requestsSeen = (page: Page): string[] => [...logs.get(page)!].map(([request, asked]) => line(request, asked));

const OWED_MS = 30_000;

// Once the server owes the page no answer: what a test then does to the files is not read half way by an earlier ask.
export async function answered(page: Page): Promise<void> {
  const owed = () => [...logs.get(page)!].filter(([, { told }]) => told === null).map(([request]) => request.url());
  const until = Date.now() + OWED_MS;
  while (owed().length) {
    if (Date.now() > until) throw new Error(`The server has not answered ${owed().join(", ")}`);
    await new Promise((done) => setTimeout(done, 50));
  }
}

// What a press waited for: how many there are, whether each shows, is off and why, and moves.
function pressed(selector: string): unknown {
  const boxes = (all: Element[]) => all.map((found) => JSON.stringify(found.getBoundingClientRect()));
  const own = selector.includes("::-p-") ? [] : [...document.querySelectorAll(selector)].slice(0, 5);
  const before = boxes(own);
  return new Promise((done) =>
    setTimeout(() => {
      const after = boxes(own);
      done({
        count: selector.includes("::-p-") ? "not read" : document.querySelectorAll(selector).length,
        found: own.map((each, index) => ({
          shows: each.checkVisibility({ visibilityProperty: true }),
          disabled: each.matches(":disabled"),
          ariaDisabled: each.getAttribute("aria-disabled"),
          why: document.getElementById(each.getAttribute("aria-describedby") ?? "")?.textContent ?? null,
          box: before[index],
          moved: before[index] === after[index] ? false : after[index],
        })),
        at: location.hash,
        dialogs: [...document.querySelectorAll('[role="dialog"], [role="alertdialog"]')].map((each) => each.textContent?.trim().slice(0, 80)),
        alerts: [...document.querySelectorAll('[role="alert"], [role="status"]')].map((each) => each.textContent?.trim().slice(0, 160)).filter(Boolean),
        step: document.querySelector("[data-step-view]")?.textContent?.trim().slice(0, 300) ?? null,
      });
    }, 100),
  );
}

// How long a tool of the draft's toolbar that is there may stay hidden: a person would see it come late.
const TOOL_MS = 5_000;
const TOOL = /\[data-(tool|tool-id|mode|more|hand|gate|stamp|tint|carry|revise|agent-menu)\b/;

export async function shows(page: Page, selector: string, timeout: number): Promise<void> {
  if (TOOL.test(selector)) await (await page.waitForSelector(selector, { timeout }))?.dispose();
  await (await page.waitForSelector(selector, { visible: true, timeout: TOOL.test(selector) ? Math.min(TOOL_MS, timeout) : timeout }))?.dispose();
}

const ACTS = new Set(["click", "fill", "hover"]);

// Puppeteer presses a hidden element as readily as a shown one, so the press lands on what is behind it: here a press waits
// until a person could make it, and says what it saw when that never came. The wait looks the element up each time: a
// locator's own setVisibility holds on to the first it found, and never ends once the page has put another in its place.
export function pressWhatShows(page: Page): void {
  const requests = requestsOf(page);
  const find = page.locator.bind(page) as (selector: string) => Locator<Element>;
  const telling = (locator: Locator<Element>, selector: string): Locator<Element> =>
    new Proxy(locator, {
      get(target, name) {
        const own = Reflect.get(target, name, target) as unknown;
        if (typeof own !== "function") return own;
        if (!ACTS.has(String(name))) {
          return (...args: unknown[]) => {
            const result = own.apply(target, args) as unknown;
            return String(name).startsWith("set") ? telling(result as Locator<Element>, selector) : result;
          };
        }
        return async (...args: unknown[]) => {
          try {
            await shows(page, selector, target.timeout);
            await own.apply(target, args);
          } catch (error) {
            const seen = await page.evaluate(pressed, selector).catch((why: unknown) => `unreadable: ${String(why)}`);
            throw new Error(`${String(name)} on ${selector}: ${(error as Error).message}; the page showed ${JSON.stringify(seen)}; requests: ${JSON.stringify(requests())}`, { cause: error });
          }
        };
      },
    });
  const shown = (selector: string) => telling(find(selector), selector);
  Object.assign(page, { locator: shown, click: (selector: string, options?: ClickOptions) => shown(selector).click(options) });
}
