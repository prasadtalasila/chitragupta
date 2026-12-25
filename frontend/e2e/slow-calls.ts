import type { HTTPRequest, Page } from "puppeteer-core";
import { beforeEach } from "vitest";

const SLOW_MS = 2_000;
const started = new Map<HTTPRequest, number>();
let slow: string[] = [];

const isApi = (request: HTTPRequest) => new URL(request.url()).pathname.startsWith("/api/");
const named = (request: HTTPRequest) => `${request.method()} ${new URL(request.url()).pathname}`;

export function watchSlowCalls(page: Page): void {
  const ended = (request: HTTPRequest) => {
    const at = started.get(request);
    if (at === undefined) return;
    started.delete(request);
    if (Date.now() - at >= SLOW_MS) slow.push(`${named(request)} took ${Date.now() - at} ms`);
  };
  page.on("request", (request) => {
    if (isApi(request)) started.set(request, Date.now());
  });
  page.on("requestfinished", ended);
  page.on("requestfailed", ended);
}

beforeEach(({ task, onTestFailed }) => {
  slow = [];
  onTestFailed(() => {
    const open = [...started].filter(([, at]) => Date.now() - at >= SLOW_MS).map(([request, at]) => `${named(request)} unanswered after ${Date.now() - at} ms`);
    if (slow.length + open.length > 0) console.error(`API calls of "${task.name}" over ${SLOW_MS} ms:\n${[...slow, ...open].join("\n")}`);
  });
});
