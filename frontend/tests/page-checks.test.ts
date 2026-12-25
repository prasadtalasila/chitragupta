import { EventEmitter } from "node:events";

import type { Page } from "puppeteer-core";
import { describe, expect, it } from "vitest";

import { watchProblems } from "../e2e/page-checks";

const ABORTED = "NS_BINDING_ABORTED";

function fakePage() {
  const page = new EventEmitter() as EventEmitter & { mainFrame: () => string };
  page.mainFrame = () => "main";
  const problems: string[] = [];
  watchProblems(page as unknown as Page, problems, []);
  const request = (url: string, navigation = false) => ({ url: () => url, isNavigationRequest: () => navigation, frame: () => "main", failure: () => null as { errorText: string } | null });
  const emit = {
    asked: (found: ReturnType<typeof request>) => page.emit("request", found),
    answered: (found: ReturnType<typeof request>) => page.emit("response", { status: () => 200, url: found.url, request: () => found }),
    failed: (found: ReturnType<typeof request>, errorText = ABORTED) => {
      found.failure = () => ({ errorText });
      page.emit("requestfailed", found);
    },
  };
  return { problems, request, emit };
}

describe("a request a reload abandons", () => {
  it("is the left page's when Firefox announces it after the reload's own request, its abort before or after the answer", () => {
    for (const abortFirst of [true, false]) {
      const { problems, request, emit } = fakePage();
      const [first, again, late] = [request("/", true), request("/", true), request("/api/draft/style")];
      emit.asked(first);
      emit.answered(first);
      emit.asked(again);
      emit.asked(late);
      if (abortFirst) emit.failed(late);
      emit.answered(again);
      if (!abortFirst) emit.failed(late);
      expect(problems).toEqual([]);
    }
  });

  it("still counts a request the new page makes and aborts itself, and any other failure of a late one", () => {
    const { problems, request, emit } = fakePage();
    const [first, again, late, own] = [request("/", true), request("/", true), request("/api/late"), request("/api/own")];
    emit.asked(first);
    emit.answered(first);
    emit.asked(again);
    emit.asked(late);
    emit.answered(again);
    emit.asked(own);
    emit.failed(own);
    emit.failed(late, "NS_ERROR_CONNECTION_REFUSED");
    expect(problems).toEqual([`failed (${ABORTED}): /api/own`, "failed (NS_ERROR_CONNECTION_REFUSED): /api/late"]);
  });
});
