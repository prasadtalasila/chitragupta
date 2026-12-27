import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { saveDraftText } from "@/api/draftText";
import { getSections, placeFeedback } from "@/api/feedback";

import { answer } from "./corpus-data";
import { RUN } from "./feedback-data";
import { DRAFT, SAVED } from "./sources-data";
import { ENVELOPE, GATE } from "./style-cards-data";

const sent = () => JSON.parse(vi.mocked(fetch).mock.lastCall![1]!.body as string);

describe("the feedback routes", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
  });
  afterEach(() => vi.unstubAllGlobals());

  it("asks where each quote is", async () => {
    const span = { from_line: 1, from_col: 0, to_line: 1, to_col: 3 };
    const found = { fingerprint: SAVED, places: [{ id: "aaaa1111", line: 1, span, quote: "It." }] };
    vi.stubGlobal("fetch", vi.fn(() => answer(found)));
    expect(await placeFeedback(DRAFT, { aaaa1111: "It." })).toEqual(found);
    expect(vi.mocked(fetch).mock.lastCall![0]).toBe("/api/review/feedback/place");
    expect(sent()).toEqual({ draft: DRAFT, quotes: { aaaa1111: "It." } });
  });

  it("reads a draft's sections", async () => {
    const found = { ...ENVELOPE, verb: "draft dossier sections", draft: DRAFT, citekeys: false, sections: [{ title: "One", level: 2, start: 3, end: 5, lines: 3 }], table: null, written: null, unattributed: [], recorded: [] };
    vi.stubGlobal("fetch", vi.fn(() => answer(found)));
    expect((await getSections(DRAFT)).sections[0]!.title).toBe("One");
    expect(vi.mocked(fetch).mock.lastCall![0]).toBe(`/api/draft/dossier/sections?draft=${encodeURIComponent(DRAFT)}`);
  });

  it("sends the accepted rewrites with a Save, and no field without one", async () => {
    vi.stubGlobal("fetch", vi.fn(() => answer({ draft: DRAFT, expect: SAVED, snapshot: null, gate: GATE, agent_bound: false })));
    const accepted = [{ id: "aaaa1111", quote: "a", text: "b", run: RUN }];
    await saveDraftText(DRAFT, "b", SAVED, accepted);
    expect(sent().accepted).toEqual(accepted);
    await saveDraftText(DRAFT, "b", SAVED);
    expect(sent()).toEqual({ draft: DRAFT, text: "b", expect: SAVED });
  });
});
