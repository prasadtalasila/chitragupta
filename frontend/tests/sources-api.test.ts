import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as authored from "@/api/authored";
import * as client from "@/api/client";
import { acceptSources, getSources, recheckSources, runSupport, unacceptSources } from "@/api/sources";

import { answer } from "./corpus-data";
import { DRAFT, sources } from "./sources-data";

vi.mock("@/api/authored", () => ({
  askConfirm: vi.fn(async () => ({ expect: "e".repeat(64) })),
  postAuthored: vi.fn(async () => ({ payload: { verb: "review agenda" }, snapshot: null, gate: null })),
}));

function server() {
  const fetcher = vi.fn((path: string) => (path.startsWith("/api/review/sources?") ? answer(sources()) : answer({})));
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

const posted = (fetcher: ReturnType<typeof server>) => (fetcher.mock.calls as unknown as [string, RequestInit][]).map(([path, init]) => [path, init.body ? JSON.parse(String(init.body)) : null]);

describe("the Source cards' routes", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });

  it("reads the cards, checks the changed sentences and runs support, each by its route", async () => {
    const fetcher = server();
    expect((await getSources(DRAFT)).cards).toHaveLength(5);
    await recheckSources(DRAFT);
    await runSupport(DRAFT, ["md", "tex"]);
    expect(posted(fetcher)).toEqual([
      [`/api/review/sources?draft=${encodeURIComponent(DRAFT)}`, null],
      ["/api/review/provenance/recheck", { draft: DRAFT }],
      ["/api/review/support/write", { draft: DRAFT, formats: ["md", "tex"] }],
    ]);
  });

  it("accepts and un-accepts through the confirmation, posted back to back", async () => {
    expect(await acceptSources(DRAFT, ["u-sync", "s-sync"])).toEqual({ verb: "review agenda" });
    await unacceptSources(DRAFT, ["u-sync"]);
    expect(vi.mocked(authored.postAuthored).mock.calls).toEqual([
      ["/api/review/agenda/accept", { draft: DRAFT, accept: ["u-sync", "s-sync"] }, "e".repeat(64)],
      ["/api/review/agenda/unaccept", { draft: DRAFT, unaccept: ["u-sync"] }, "e".repeat(64)],
    ]);
  });
});
