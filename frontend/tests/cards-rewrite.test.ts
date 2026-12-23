import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { interrupt } from "@/api/agent";
import { getDraftText } from "@/api/draftText";
import { searchPassages } from "@/api/uncited";
import { useAgentStore } from "@/stores/agent";

import { SYNC } from "./corpus-data";
import { STEP } from "./feedback-data";
import { begins, box, card, done, event, failed, FIRST, ID, ids, LINES, names, NONE, press, quotes, ready, reply, SELECTED, setUpRewrites, SUPPORT, tell } from "./rewrite-cards-data";
import { TEXT } from "./sources-data";
import { disk, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/rewrite", () => ({ askRewrite: vi.fn(), refineRewrite: vi.fn(), rewriteState: vi.fn(), forgetRewrites: vi.fn() }));
vi.mock("@/api/agent", async (original) => ({ ...(await original<typeof import("@/api/agent")>()), interrupt: vi.fn(async () => undefined), openSession: vi.fn(() => new Promise(() => undefined)) }));
vi.mock("@/api/uncited", () => ({ searchPassages: vi.fn(), getUncitedCards: vi.fn(() => new Promise(() => undefined)), refileUncited: vi.fn() }));
vi.mock("@/api/draftText", async (original) => {
  const real = await original<typeof import("@/api/draftText")>();
  return { ...real, saveDraftText: vi.fn(), getDraftText: vi.fn(real.getDraftText) };
});

const doc = () => view().state.doc.toString();

describe("the Rewrite cards", () => {
  beforeEach(setUpRewrites);
  afterEach(tearDown);

  it("shows a request at once with the words selected, and only Stop and Reject", async () => {
    await ready();
    begins();
    await tell(event());
    expect(quotes()).toEqual([SELECTED]);
    expect(text(card())).toContain("Tighten Working…");
    expect(names()).toEqual(["Stop", "Reject"]);
    expect(box()).toBeNull();
    expect(text()).toContain("Rewrites are not saved; a reload clears them.");
    await press("Stop");
    expect(interrupt).toHaveBeenCalledWith(useAgentStore().tab);
    expect(ids()).toEqual([ID]);
  });

  it("shows the reply's own words, the counts and the warnings, and keeps the draft as it was", async () => {
    await ready();
    const warned = reply(FIRST);
    warned.comment.warnings = ["Adds the number 7"];
    await tell(event(), done(FIRST, { reply: warned }));
    expect(quotes()).toEqual([SELECTED, FIRST]);
    expect(text(card())).toContain("Suggested · 8 → 5 words");
    expect(text(card()!.querySelector("[data-warning]"))).toBe("⚠ Adds the number 7");
    expect(names()).toEqual(["Accept", "Again", "Reject", "Send"]);
    expect(doc()).toBe(TEXT);
  });

  it("offers Again and Reject alone for a first request that failed", async () => {
    await ready();
    await tell(event(), failed("The agent wrote no rewrite."));
    expect(names()).toEqual(["Again", "Reject", "Send"]);
  });

  it("shows the kept evidence of a paper Ground it added, a claim as a summary, and how much was read", async () => {
    await ready();
    await tell(event({ label: "Ground it", action: "ground" }), done(FIRST, { reply: { ...reply(FIRST), support: SUPPORT }, kept: [12, 40] }));
    expect([...card()!.querySelectorAll("[data-support]")].map(text)).toEqual([`Kept evidence · ${SYNC} “a stale twin must say so”`, "Kept evidence · sample_dt_factory_2022 · summary It scheduled two shifts."]);
    expect(text(card()!.querySelector("[data-kept]"))).toBe("12 of 40 kept papers were read");
  });

  it("says when no kept evidence supports the words, and finds a source for the sentence", async () => {
    vi.mocked(searchPassages).mockResolvedValue({ results: [{ citekey: SYNC, title: null, page: 2, text: "It drifts." }] } as never);
    await ready();
    await tell(event({ label: "Ground it", action: "ground" }), failed(NONE, { kept: [5, 5] }));
    expect(text(card()!.querySelector("[data-why]"))).toBe(NONE);
    expect(card()!.querySelector("[data-kept]")).toBeNull();
    expect(names()).toEqual(["Find a source", "Again", "Close", "Send"]);
    await press("Find a source");
    expect(searchPassages).toHaveBeenCalledWith(STEP);
    expect(text(card()!.querySelector("[data-find-source]"))).toContain(`Copy citation copies [@${SYNC}]`);
    await press("Close");
    expect(ids()).toEqual([]);
  });

  it("offers no search for sentences too long for it", async () => {
    await ready();
    const quote = LINES + "\u{1F600}".repeat(500);
    disk.text = `${TEXT}${quote}\n`;
    await tell(event({ place: { ...event().place, quote } }), failed(NONE, { place: { ...event().place, quote } }));
    expect(names()).toEqual(["Again", "Close", "Send"]);
    expect(text(card()!.querySelector("[data-too-long]"))).toBe("This sentence is too long to search");
  });

  it("names an own instruction shortly on the row and in full in the thread", async () => {
    await ready();
    const label = 'Own instruction, "lead with the delay"';
    await tell(event({ action: "own", label }));
    expect(text(card()!.querySelector("[data-action]"))).toBe("Own instruction");
    expect(text(card()!.querySelector("[data-asked]"))).toBe(label);
  });

  it("copies a LaTeX citation in a LaTeX draft", async () => {
    const chapter = "content/drafts/ch.tex";
    vi.mocked(getDraftText).mockResolvedValue({ draft: chapter, text: disk.text, expect: disk.expect });
    vi.mocked(searchPassages).mockResolvedValue({ results: [{ citekey: SYNC, title: null, page: 2, text: "It drifts." }] } as never);
    await ready({ draft: chapter });
    await tell(event({ draft: chapter }), failed(NONE, { draft: chapter }));
    await press("Find a source");
    expect(text(card()!.querySelector("[data-find-source]"))).toContain(`Copy citation copies \\citep{${SYNC}}`);
  });
});
