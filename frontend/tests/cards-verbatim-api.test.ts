import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { getVerbatimCards, refileVerbatim, runVerbatim } from "@/api/verbatim";

import { answer } from "./corpus-data";
import { DRAFT } from "./sources-data";
import { CARDS, verbatim } from "./verbatim-data";

describe("the Verbatim cards' routes", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("reads the cards, re-files the report and runs the full scan, each by its route", async () => {
    const fetcher = vi.fn((path: string) => answer(path.startsWith("/api/review/verbatim-cards?") ? verbatim() : {}));
    vi.stubGlobal("fetch", fetcher);
    expect((await getVerbatimCards(DRAFT)).cards).toEqual(CARDS);
    await refileVerbatim(DRAFT);
    await runVerbatim(DRAFT, ["md", "pdf"]);
    expect((fetcher.mock.calls as unknown as [string, RequestInit][]).map(([path, init]) => [path, init.body ? JSON.parse(String(init.body)) : null])).toEqual([
      [`/api/review/verbatim-cards?draft=${encodeURIComponent(DRAFT)}`, null],
      ["/api/review/verbatim/refile", { draft: DRAFT }],
      ["/api/review/verbatim/scan/write", { draft: DRAFT, formats: ["md", "pdf"] }],
    ]);
  });
});
