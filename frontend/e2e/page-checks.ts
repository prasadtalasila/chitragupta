import type { ConsoleMessage, Page } from "puppeteer-core";

// Whether a test said it expects this status from this path and query.
export function asked(expected: readonly string[], status: string | number | undefined, at: string | undefined): boolean {
  const url = at ? new URL(at) : null;
  return url !== null && expected.includes(`${status} ${url.pathname}${url.search}`);
}

// Firefox prints an Error argument as "JSHandle@error"; its message and stack say what went wrong.
export function recordConsole(message: ConsoleMessage, problems: string[]): void {
  const at = problems.push(`console: ${message.text()}`) - 1;
  void Promise.all(
    message.args().map((arg) => arg.evaluate((value) => (value instanceof Error ? `${value.message} ${value.stack}` : String(value)))),
  ).then(
    (texts) => (problems[at] = `console: ${texts.join(" ")} at ${message.location().url ?? ""}`),
    () => undefined,
  );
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
