import { beforeEach, expect, it, vi } from "vitest";

import { keepSkeleton, settlePoint } from "@/api/skeleton";

import { withToken } from "./agent-server";
import { answer } from "./corpus-data";
import { DRAFT, points } from "./skeleton-data";

const EXPECT = "e".repeat(64);

beforeEach(withToken);

it("keeps the author's version against the text the page shows", async () => {
  const fetcher = vi.fn<(path: string, init: RequestInit) => unknown>(() => answer({ draft: DRAFT, snapshot: "002-skeleton-edited" }));
  vi.stubGlobal("fetch", fetcher);
  expect((await keepSkeleton(DRAFT, EXPECT)).snapshot).toBe("002-skeleton-edited");
  expect([fetcher.mock.calls[0]![0], JSON.parse(String(fetcher.mock.calls[0]![1].body))]).toEqual(["/api/draft/dossier/skeleton/keep", { draft: DRAFT, expect: EXPECT }]);
});

it("confirms an answer and posts it back to back", async () => {
  const sent: unknown[] = [];
  vi.stubGlobal("fetch", vi.fn((path: string, init: RequestInit) => {
    sent.push([path, JSON.parse(String(init.body))]);
    if (path === "/api/confirm") return answer({ title: "t", text: "t", details: [], choices: null, expect: EXPECT, snapshot: false, action: null, blocked: false });
    return answer({ payload: points(), snapshot: null, gate: null });
  }));
  expect((await settlePoint(DRAFT, "0a1b2c3d", "cut")).uncertain).toHaveLength(1);
  const body = { draft: DRAFT, settle: [["0a1b2c3d", "cut"]] };
  const route = "/api/draft/dossier/points/settle";
  expect(sent).toEqual([["/api/confirm", { route, body }], [route, { ...body, expect: EXPECT }]]);
});
