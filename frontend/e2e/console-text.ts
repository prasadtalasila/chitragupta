import type { ConsoleMessage } from "puppeteer-core";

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
