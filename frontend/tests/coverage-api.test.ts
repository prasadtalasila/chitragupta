import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as authored from "@/api/authored";
import * as client from "@/api/client";
import { getCandidates, rejectCandidate, runCoverage, unrejectCandidate } from "@/api/coverage";

import { ANOMALY, answer } from "./corpus-data";
import { candidates } from "./coverage-data";
import { DRAFT } from "./sources-data";

vi.mock("@/api/authored", () => ({
  askConfirm: vi.fn(async () => ({ expect: "e".repeat(64) })),
  postAuthored: vi.fn(async () => ({ payload: { verb: "review coverage" }, snapshot: null, gate: null })),
}));

describe("the Coverage cards' routes", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });

  it("reads the cards and runs coverage with the recorded queries, each by its route", async () => {
    const fetcher = vi.fn((path: string) => (path.startsWith("/api/review/candidates?") ? answer(candidates()) : answer({})));
    vi.stubGlobal("fetch", fetcher);
    expect((await getCandidates(DRAFT)).cards).toHaveLength(2);
    await runCoverage(DRAFT);
    const sent = (fetcher.mock.calls as unknown as [string, RequestInit][]).map(([path, init]) => [path, init.body ? JSON.parse(String(init.body)) : null]);
    expect(sent).toEqual([
      [`/api/review/candidates?draft=${encodeURIComponent(DRAFT)}`, null],
      ["/api/review/coverage/write", { draft: DRAFT, formats: ["md"] }],
    ]);
  });

  it("rejects, with or without a reason, and unrejects through the confirmation", async () => {
    await rejectCandidate(DRAFT, ANOMALY, null);
    await rejectCandidate(DRAFT, ANOMALY, "dup");
    expect(await unrejectCandidate(DRAFT, ANOMALY)).toEqual({ verb: "review coverage" });
    expect(vi.mocked(authored.postAuthored).mock.calls).toEqual([
      ["/api/review/coverage/reject", { draft: DRAFT, reject: ANOMALY }, "e".repeat(64)],
      ["/api/review/coverage/reject", { draft: DRAFT, reject: ANOMALY, reason: "dup" }, "e".repeat(64)],
      ["/api/review/coverage/unreject", { draft: DRAFT, unreject: ANOMALY }, "e".repeat(64)],
    ]);
  });
});
