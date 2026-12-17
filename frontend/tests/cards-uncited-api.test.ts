import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { getUncitedCards, refileUncited, searchPassages } from "@/api/uncited";

import { answer, searchAnswer } from "./corpus-data";
import { DRAFT } from "./sources-data";
import { CARDS, uncited } from "./uncited-data";

function server() {
  const fetcher = vi.fn((path: string) => {
    if (path.startsWith("/api/review/uncited-cards?")) return answer(uncited());
    if (path.startsWith("/api/draft/retrieve/search?")) return answer(searchAnswer("q", [], { unit: "passage" }));
    return answer({});
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

const posted = (fetcher: ReturnType<typeof server>) => (fetcher.mock.calls as unknown as [string, RequestInit][]).map(([path, init]) => [path, init.body ? JSON.parse(String(init.body)) : null]);

describe("the Uncited cards' routes", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });

  it("reads the cards, re-files the report and searches by passage, each by its route", async () => {
    const fetcher = server();
    expect((await getUncitedCards(DRAFT)).cards).toEqual(CARDS);
    await refileUncited(DRAFT);
    expect((await searchPassages("A twin is only as trustworthy as its last synchronisation.")).unit).toBe("passage");
    expect(posted(fetcher)).toEqual([
      [`/api/review/uncited-cards?draft=${encodeURIComponent(DRAFT)}`, null],
      ["/api/review/uncited/refile", { draft: DRAFT }],
      ["/api/draft/retrieve/search?q=A+twin+is+only+as+trustworthy+as+its+last+synchronisation.&unit=passage", null],
    ]);
  });
});
