import type { Page } from "puppeteer-core";

// Whether a test said it expects this status from this path and query.
export function asked(expected: readonly string[], status: string | number | undefined, at: string | undefined): boolean {
  const url = at ? new URL(at) : null;
  return url !== null && expected.includes(`${status} ${url.pathname}${url.search}`);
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
    addEventListener("beforeunload", () => (leaving = true));
    console.error = (...args: unknown[]) => {
      // A module a reload abandons fails to load in Firefox: like an abandoned request, it is nothing wrong.
      if (leaving && args.some((arg) => arg instanceof TypeError && arg.message.includes("dynamically imported module"))) return;
      logged(...args.map((arg) => (arg instanceof Error ? `${arg.name}: ${arg.message}\n${arg.stack ?? ""}` : arg)));
    };
  });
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
