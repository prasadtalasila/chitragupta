import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { getSources, recheckSources } from "@/api/sources";

import { FACTORY, OVERVIEW } from "./corpus-data";
import { settle } from "./landing-dom";
import { CARDS, sources } from "./sources-data";
import { button, buttons, click, deferred, open, opened, row, setUp, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

const UNCHECKED = CARDS.map((card) => ({ ...card, band: null, state: "unchecked" as const, passage: null, support: null, agenda_ids: [], accepted_ids: [] }));
const state = (citekey: string) => row(citekey).getAttribute("data-state");

describe("citations before the first check", () => {
  beforeEach(setUp);
  afterEach(tearDown);

  it("shows unchecked rows, then fills them in when the check ends", async () => {
    const pending = deferred();
    vi.mocked(getSources).mockResolvedValueOnce(sources({ provenance_report: "missing", cards: UNCHECKED }));
    vi.mocked(recheckSources).mockReturnValueOnce(pending.promise);
    await opened();
    expect(state(OVERVIEW)).toBe("unchecked");
    expect(text(row(OVERVIEW))).toContain("not checked yet");
    const detail = await open(OVERVIEW);
    expect(text(detail)).toContain("Checking sources…");
    expect(buttons(detail)).toContain("See source");
    expect(buttons(detail)).not.toContain("Accept");
    expect(buttons(detail)).not.toContain("Rephrase");
    await click(button(detail, "See source"));
    await vi.waitFor(() => expect(text(document.querySelector("[data-source-overlay] h2"))).toBe(OVERVIEW));
    vi.mocked(getSources).mockResolvedValue(sources());
    pending.done();
    await settle();
    expect(state(OVERVIEW)).toBe("supported");
  });

  it("says it is not checked yet when no check runs, and reads an unsaved edit as edited", async () => {
    vi.mocked(getSources).mockResolvedValue(sources({ provenance_report: "missing", cards: UNCHECKED }));
    vi.mocked(recheckSources).mockRejectedValueOnce(new client.Refusal("no answer"));
    await opened();
    await settle();
    const detail = await open(OVERVIEW);
    expect(text(detail)).toContain("Not checked yet: no passage until provenance runs.");
    view().dispatch({ changes: { from: view().state.doc.toString().indexOf("schedule"), insert: "often " } });
    await settle();
    expect(state(FACTORY)).toBe("edited");
    expect(state(OVERVIEW)).toBe("unchecked");
  });
});
