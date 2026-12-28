import type { ClickOptions, HTTPRequest, Locator, Page } from "puppeteer-core";

// The server still runs what the page before a reload asked for, refuses the new page's beside it, and the page asks
// again; Versions left and opened again does the same with its list of backups. `saved()` in cards/sources/shared.ts is the one sender that does not first ask whether a re-check runs.
const ASKED_AGAIN = ["/api/review/verbatim-cards", "/api/review/provenance/recheck", "/api/draft/dossier/backups"];
const LEAVING = "chitragupta-e2e: leaving";
// How long before a navigation's own request Firefox may report the aborts it causes.
const LEAVING_MS = 1_000;

// Whether a test said it expects this status from this path and query.
export function asked(expected: readonly string[], status: string | number | undefined, at: string | undefined): boolean {
  const url = at ? new URL(at) : null;
  if (url === null) return false;
  if (ASKED_AGAIN.includes(url.pathname) && String(status) === "503") return true;
  // The core's answer for a paper no dossier or draft mentions, which the details and Usage panes draw as "none".
  if (String(status) === "404" && url.pathname === "/api/draft/dossier/discover" && url.searchParams.has("paper")) return true;
  return expected.includes(`${status} ${url.pathname}${url.search}`);
}

// A CSP refusal becomes a console error. Firefox reports an Error argument as "JSHandle@error", and a reload can
// end the page before the argument is read, so each error is turned into its text in the page as it is logged.
export async function reportInText(page: Page): Promise<void> {
  await page.evaluateOnNewDocument(() => {
    document.addEventListener("securitypolicyviolation", (event) => {
      console.error(`CSP refused ${event.blockedURI} (${event.violatedDirective})`);
    });
    const logged = console.error.bind(console);
    let leaving = false;
    addEventListener("beforeunload", () => {
      leaving = true;
      console.debug("chitragupta-e2e: leaving");
    });
    console.error = (...args: unknown[]) => {
      // A module a reload abandons fails to load in Firefox: like an abandoned request, it is nothing wrong.
      if (leaving && args.some((arg) => arg instanceof TypeError && arg.message.includes("dynamically imported module"))) return;
      logged(...args.map((arg) => (arg instanceof Error ? `${arg.name}: ${arg.message}\n${arg.stack ?? ""}` : arg)));
    };
  });
}

// Puppeteer presses a hidden element as readily as a shown one, so the press lands on what is behind it: here a press waits
// until a person could make it.
export function pressWhatShows(page: Page): void {
  const find = page.locator.bind(page) as (selector: string) => Locator<Element>;
  const shown = (selector: string) => find(selector).setVisibility("visible");
  Object.assign(page, { locator: shown, click: (selector: string, options?: ClickOptions) => shown(selector).click(options) });
}

// The router listens for a changed fragment only once its first navigation has finished, and the new screen's
// heading takes focus a tick after the route changes: a test must not race it for focus.
export async function goToStart(page: Page, start: string): Promise<void> {
  await page.waitForSelector("[data-screen-heading]");
  if (start === "") return;
  await page.evaluate((hash) => (location.hash = hash), start);
  await page.waitForFunction(() => document.activeElement?.matches("[data-screen-heading]"));
}

// The panes shown once exactly `count` of them are, so a test does not read a layout Reka is still drawing.
export async function panesShown(page: Page, count: number): Promise<string[]> {
  await page.waitForFunction(
    (wanted) => [...document.querySelectorAll("[data-pane]")].filter((pane) => pane.checkVisibility()).length === wanted,
    {},
    count,
  );
  return page.$$eval("[data-pane]", (panes) => panes.filter((pane) => pane.checkVisibility()).map((pane) => pane.getAttribute("data-pane") ?? ""));
}

// Console errors, exceptions, failed requests and error statuses, each a problem unless `expected` names it.
// An abort a page reports once it has begun to unload is its navigation's, as Firefox does for a reload.
const leaves = new WeakMap<Page, number>();

// How often the page asked before it unloaded, as a browser does while draft text is unsaved.
export function leavePrompts(page: Page): number {
  return leaves.get(page) ?? 0;
}

function isNavigation(page: Page, request: HTTPRequest): boolean {
  return request.isNavigationRequest() && request.frame() === page.mainFrame();
}

export function watchProblems(page: Page, problems: string[], expected: readonly string[]): void {
  // A test leaves as a person who confirms would, and counts the asking.
  page.on("dialog", (dialog) => {
    if (dialog.type() !== "beforeunload") return;
    leaves.set(page, leavePrompts(page) + 1);
    void dialog.accept();
  });
  let documents = 0;
  // Until a navigation's own request is answered, the new document can have asked for nothing.
  let answered = true;
  let leftFrom = -1;
  const startedIn = new WeakMap<HTTPRequest, number>();
  let leaving: { problem: string; at: number }[] = [];
  page.on("console", (message) => {
    if (message.text() === LEAVING) {
      leftFrom = documents;
      return;
    }
    // Chrome also logs an error status as a console error, naming the URL as its location.
    const status = /status of (\d+)/.exec(message.text())?.[1];
    if (message.type() === "error" && !asked(expected, status, message.location().url)) problems.push(`console: ${message.text()}`);
  });
  page.on("pageerror", (error) => problems.push(`exception: ${String(error)}`));
  // Firefox aborts what a document still has in flight as a navigation leaves it, and reports those aborts
  // either side of the navigation's own request. One reported after it is the navigation's when its request
  // began in the document left behind; one reported just before it is withdrawn, whatever else arrives
  // between them: a loaded runner delivers other answers in the gap.
  page.on("request", (request) => {
    const navigation = isNavigation(page, request);
    if (navigation) {
      documents += 1;
      answered = false;
      for (const { problem } of leaving.filter(({ at }) => Date.now() - at < LEAVING_MS)) {
        const at = problems.lastIndexOf(problem);
        if (at >= 0) problems.splice(at, 1);
      }
      leaving = [];
    }
    // Firefox can announce a request the left document sent after the navigation's own request.
    startedIn.set(request, navigation || answered ? documents : documents - 1);
  });
  page.on("requestfailed", (request) => {
    // A reload or a closed page ends the agent's stream on purpose; Chrome and Firefox name it differently.
    const reason = request.failure()?.errorText ?? "";
    const aborted = ["net::ERR_ABORTED", "NS_BINDING_ABORTED"].includes(reason);
    if (aborted && request.url().endsWith("/api/agent/session")) return;
    if (aborted && ((startedIn.get(request) ?? documents) < documents || leftFrom === documents)) return;
    const problem = `failed (${reason}): ${request.url()}`;
    problems.push(problem);
    if (aborted) leaving.push({ problem, at: Date.now() });
  });
  page.on("response", (response) => {
    if (isNavigation(page, response.request())) answered = true;
    const status = response.status();
    if (status >= 400 && !asked(expected, status, response.url())) problems.push(`${status}: ${response.url()}`);
  });
}

// Each pair of the top bar's controls whose boxes cross, and each control that leaves the bar.
export function topBarOverlaps(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const header = document.querySelector("header")!;
    const bar = header.getBoundingClientRect();
    const name = (found: Element) => found.getAttribute("aria-label") || found.textContent?.trim() || found.tagName;
    // Find and Query are drawn over the search box's own end on purpose.
    const inBox = (one: Element, other: Element) => one.matches("[role=search] input") && other.matches("[role=radio]");
    const controls = [...header.querySelectorAll("a, button, input, :scope > span, [role=status], nav[aria-label=Breadcrumb] [aria-current=page]")]
      .filter((found) => found.checkVisibility() && found.getBoundingClientRect().width > 0)
      .map((found) => ({ found, name: name(found), box: found.getBoundingClientRect() }));
    const crossed = controls.flatMap((one, index) =>
      controls
        .slice(index + 1)
        .filter(({ found }) => !inBox(one.found, found))
        .filter(({ box }) => box.left < one.box.right - 0.5 && box.right > one.box.left + 0.5 && box.top < one.box.bottom && box.bottom > one.box.top)
        .map((other) => `${one.name} / ${other.name}`),
    );
    return [...crossed, ...controls.filter(({ box }) => box.left < bar.left || box.right > bar.right).map(({ name: left }) => `${left} leaves the bar`)];
  });
}

// How much room the search box's placeholder has left, in px: below zero, its end is cut.
export function placeholderRoom(page: Page): Promise<number> {
  return page.$eval("header [role=search] input", (found) => {
    const box = found as HTMLInputElement;
    const style = getComputedStyle(box);
    const pen = document.createElement("canvas").getContext("2d")!;
    pen.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    // Not clientWidth: Chrome leaves a search input's padding out of it, and Firefox does not.
    const sides = [style.paddingLeft, style.paddingRight, style.borderLeftWidth, style.borderRightWidth].reduce((sum, side) => sum + parseFloat(side), 0);
    return box.getBoundingClientRect().width - sides - pen.measureText(box.placeholder).width;
  });
}

// Every history change and hash change of each page load, with its caller, for a failure message to show.
export async function logRoutes(page: Page): Promise<void> {
  await page.evaluateOnNewDocument(() => {
    const seen: string[] = [];
    (window as unknown as { routeLog: string[] }).routeLog = seen;
    const note = (kind: string) => seen.push(`${Math.round(performance.now())} ${kind} ${location.hash} ${(new Error().stack ?? "").split("\n").slice(2, 5).join(" < ")}`);
    for (const name of ["pushState", "replaceState"] as const) {
      const real = history[name].bind(history);
      history[name] = (...args: Parameters<History["pushState"]>) => {
        real(...args);
        note(name);
      };
    }
    addEventListener("hashchange", () => note("hashchange"));
    addEventListener("click", (event) => note(`click ${(event.target as Element).outerHTML.slice(0, 60)} prevented=${event.defaultPrevented}`));
  });
}

export function routesSeen(page: Page): Promise<string> {
  return page.evaluate(() => `screen=${document.querySelector("[data-screen]")?.getAttribute("data-screen")} :: ${(window as unknown as { routeLog?: string[] }).routeLog?.join(" || ")}`);
}

export interface Hold {
  held: string[];
  release(): Promise<void>;
}

// Pauses the responses whose URL matches until release, which a test's teardown calls too, so a failed test
// never leaves later reloads waiting on a paused response.
export async function holdResponses(page: Page, urlPattern: string): Promise<Hold> {
  const cdp = await page.createCDPSession();
  const held: string[] = [];
  let open = true;
  cdp.on("Fetch.requestPaused", (event: { requestId: string }) => held.push(event.requestId));
  await cdp.send("Fetch.enable", { patterns: [{ urlPattern, requestStage: "Response" }] });
  return {
    held,
    async release() {
      if (!open) return;
      open = false;
      await Promise.all(held.splice(0).map((requestId) => cdp.send("Fetch.continueRequest", { requestId }).catch(() => undefined)));
      await cdp.send("Fetch.disable");
      await cdp.detach();
    },
  };
}

// Edit view's editor at its height beside the cards: tall enough, and clear of the open console below it.
export async function editorRoom(page: Page): Promise<{ height: boolean; above: boolean; open: string | null }> {
  await Promise.all([page.waitForSelector("[data-edit-side] .cm-content"), page.waitForSelector("[data-edit-side] [data-cards-head]")]);
  return page.evaluate(() => {
    const editor = document.querySelector("[data-edit-side] [data-editor]")!.getBoundingClientRect();
    const open = document.querySelector("[data-console-toggle]")!.getAttribute("aria-expanded");
    return { height: editor.height >= 400, above: editor.bottom <= document.querySelector("[data-console]")!.getBoundingClientRect().top, open };
  });
}

// Waits for a filter's capsule in the cards' Filters menu to read `want`, then closes the menu with Esc onto Filters.
export async function filterReads(page: Page, side: string, type: string, key: string, want: string): Promise<void> {
  await page.click(`${side} [data-cards-filters-toggle]`);
  await page.waitForFunction((at, text) => document.querySelector(at)?.textContent?.trim() === text, {}, `[data-cards-menu] [aria-label="${type}"] [data-chip="${key}"]`, want);
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector("[data-cards-menu]") && document.activeElement?.hasAttribute("data-cards-filters-toggle"));
}

export async function tooltip(page: Page, said: string): Promise<void> {
  await page.waitForFunction(
    (pick, words) => {
      if ([...document.querySelectorAll('[role="tooltip"]')].some((found) => found.textContent === words)) return true;
      const button = document.querySelector<HTMLElement>(pick);
      button?.blur();
      button?.focus();
      return false;
    },
    { polling: 200 },
    "article[data-passage][aria-current] [data-pick]",
    said,
  );
}

// Clicks a draft tool where the one row has room for it, else in the More actions menu.
export async function clickTool(page: Page, id: string): Promise<void> {
  const bar = '[role="toolbar"][aria-label="Draft"]';
  const [inRow, more, item] = [`${bar} [data-tool-id="${id}"] [data-tool]`, `${bar} [data-more]`, `[data-more-item="${id}"]`];
  const press = async () => {
    await page.waitForSelector(`${inRow}, ${more}`, { visible: true });
    if (await page.$(inRow)) return page.locator(inRow).click();
    await page.locator(more).click();
    await page.locator(item).click();
  };
  await saying(page, press(), draftTools);
}

// What a press on a draft's toolbar met: each tool, the open menus, who the agent writes, the draft shown and the last requests.
export function draftTools(): unknown {
  const shows = (found: Element) => found.checkVisibility({ visibilityProperty: true });
  const words = (selector: string) => document.querySelector(selector)?.textContent?.trim() ?? null;
  return {
    tools: [...document.querySelectorAll<HTMLButtonElement>("[data-tool]")].map((tool) => `${tool.textContent?.trim() || tool.ariaLabel}: ${shows(tool) ? "shown" : "hidden"}${tool.disabled ? ", disabled" : ""}${tool.ariaExpanded === "true" ? ", open" : ""}`),
    menus: [...document.querySelectorAll('[role="dialog"], [data-more-menu]')].map((menu) => menu.textContent?.trim().slice(0, 120)),
    agent: words("[data-agent-grant]"),
    held: words("[data-held]"),
    at: location.hash,
    // No text means that no dossier lists the draft yet.
    listed: document.querySelector("[data-document]") !== null,
    focus: document.activeElement?.textContent?.trim().slice(0, 40),
    asked: performance.getEntriesByType("resource").slice(-6).map((entry) => `${new URL(entry.name).pathname} ${Math.round(performance.now() - entry.startTime)} ms ago`),
  };
}

// A wait that runs out says what the page showed then, so the next failure names its cause. It adds no listener.
export async function saying<T>(page: Page, wait: Promise<T>, shown: () => unknown): Promise<T> {
  try {
    return await wait;
  } catch (error) {
    const seen = await page.evaluate(shown).catch((why: unknown) => `unreadable: ${String(why)}`);
    throw new Error(`${(error as Error).message}; the page showed ${JSON.stringify(seen)}`, { cause: error });
  }
}
