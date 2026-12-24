import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import type { CitedSentence } from "@/api/generated/review/sources";
import { getSources, recheckSources } from "@/api/sources";
import { POLL } from "@/cards/sources/runs";

import { fire, opened, part, pass, preview } from "./cite-preview-dom";
import { answering, begin, chipAt, editor, end, held, saveNow, shownIn, SURVEY } from "./cite-views-dom";
import { mouse } from "./cited-grid";
import { SYNC } from "./corpus-data";
import { SAVED } from "./sources-data";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));

beforeEach(() => {
  vi.clearAllMocks();
  begin();
});
afterEach(end);

const HERE = "shadows [@sample_dt_overview_2024";
const INTO = HERE.length - 1;
const cards = (state: "unchecked" | "edited") => SURVEY.cards.map((card) => ({ ...card, state, band: state === "edited" ? card.band : null, passage: null }));
const MISSING = { provenance_report: "missing", cards: cards("unchecked") } as const;
const STALE = { provenance_report: "stale", cards: cards("edited") } as const;

async function rest(target = chipAt(14, 26)): Promise<void> {
  fire(document.querySelector("[data-read]")!, "pointerleave", { bubbles: false });
  await pass(200);
  fire(target, "pointerover");
  await pass(350);
}

describe("a re-check of a report that is not current", () => {
  it.each([
    ["stale", STALE],
    ["missing", MISSING],
  ])("is started once by Edit view opened after Read with its cards hidden, for a %s one", async (_report, fields) => {
    const mode = await shownIn("read", SURVEY, fields);
    expect(recheckSources).not.toHaveBeenCalled();
    mode.value = "edit";
    await vi.waitFor(() => expect(document.querySelector("[data-edit-side] .cm-editor")).not.toBeNull());
    await pass(0);
    await pass(0);
    expect(recheckSources).toHaveBeenCalledTimes(1);
  });

  it("is started by pointing at an unchecked citekey, whose open preview then shows the passage", async () => {
    const check = held();
    await shownIn("read", SURVEY, MISSING);
    vi.mocked(recheckSources).mockReturnValue(check.promise);
    await rest();
    expect(part("says")).toBe("Not checked yet.");
    expect(recheckSources).toHaveBeenCalledTimes(1);
    await rest(chipAt(10, 38));
    await rest();
    expect(recheckSources).toHaveBeenCalledTimes(1);
    answering(SURVEY);
    vi.mocked(recheckSources).mockReturnValue(check.promise);
    check.resolve();
    await pass(0);
    expect(part("says")).toBe("Evidence for citation 1.");
  });

  it.each([
    ["an edited card", STALE],
    ["no card", { provenance_report: "missing", sentences: [] as CitedSentence[] } as const],
  ])("is started by opening a citekey that has %s", async (_card, fields) => {
    await shownIn("read", SURVEY, fields);
    fire(chipAt(14, 26), "click", { shiftKey: true });
    await opened();
    expect(recheckSources).toHaveBeenCalledTimes(1);
  });

  it("is not asked for again by more hovers once it has failed", async () => {
    await shownIn("read", SURVEY, MISSING);
    vi.mocked(recheckSources).mockRejectedValue(new client.Refusal("no answer"));
    for (let hovers = 0; hovers < 3; hovers++) await rest();
    expect(part("says")).toBe("Not checked yet.");
    expect(recheckSources).toHaveBeenCalledTimes(1);
  });

  it("is not started while one runs in another tab, and is once that one has ended without covering the citekey", async () => {
    await shownIn("read", SURVEY, { ...STALE, recheck_running: true });
    const read = held();
    vi.mocked(getSources).mockClear();
    answering(SURVEY, STALE);
    const answer = vi.mocked(getSources).getMockImplementation()!;
    vi.mocked(getSources).mockImplementationOnce(answer).mockImplementationOnce((draft) => read.promise.then(() => answer(draft)));
    await pass(POLL);
    await vi.waitFor(() => expect(getSources).toHaveBeenCalledTimes(2));
    await rest();
    expect(preview()).not.toBeNull();
    expect(recheckSources).not.toHaveBeenCalled();
    read.resolve();
    await pass(0);
    await rest();
    expect(recheckSources).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["the report is current", { cards: cards("unchecked") }],
    ["the citekey's card is checked", { provenance_report: "stale" } as const],
  ])("is not started by a citekey when %s", async (_why, fields) => {
    await shownIn("read", SURVEY, fields);
    await rest();
    expect(preview()).not.toBeNull();
    expect(recheckSources).not.toHaveBeenCalled();
  });

  it("is started again from Edit view, once a check has failed, for a sentence as it is on disk, and not for one with unsaved words or a new citekey", async () => {
    await shownIn("edit");
    answering(SURVEY, { ...STALE, fingerprint: SAVED });
    vi.mocked(recheckSources).mockRejectedValue(new client.Refusal("no answer"));
    saveNow();
    await pass(0);
    await pass(0);
    vi.mocked(recheckSources).mockClear();
    const { view, on, insert } = editor();
    insert(view.state.doc.toString().indexOf(HERE), "new ");
    insert(0, `New [@${SYNC}].\n\n`);
    for (const [key, into] of [[HERE, INTO], [`@${SYNC}`, 1]] as const) {
      mouse(view, "mousedown", on(key, into), { shiftKey: true });
      await opened();
      document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      await pass(0);
    }
    expect(recheckSources).not.toHaveBeenCalled();
    mouse(view, "mousemove", on("both ways [@sample_dt_overview_2024", INTO));
    await pass(350);
    expect(preview()).not.toBeNull();
    expect(recheckSources).toHaveBeenCalledTimes(1);
  });
});
