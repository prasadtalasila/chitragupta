import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { acceptSources, getSources, recheckSources, unacceptSources } from "@/api/sources";
import { usePaperStore } from "@/stores/paper";

import { FACTORY, INTEROP, OVERVIEW, SYNC } from "./corpus-data";
import { by, DRAFT, sources } from "./sources-data";
import { button, buttons, chips, click, open, opened, row, setUp, shown, tearDown, text, view } from "./sources-dom";
import { settle } from "./landing-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

describe("Source cards beside the draft", () => {
  beforeEach(setUp);
  afterEach(tearDown);

  it("draws a row per citation, worst first on each card, with multi-select filters and the support report's line", async () => {
    await opened();
    expect(getSources).toHaveBeenCalledWith(DRAFT);
    expect(recheckSources).not.toHaveBeenCalled();
    expect(text(document.querySelector('[data-type-chip="Sources"]'))).toBe("Sources 4");
    expect(chips()).toEqual(["All 4", "Weak 1", "No support 1", "Check 1", "Edited 0", "Accepted 1"]);
    expect(shown()).toEqual([`${SYNC} · p. 2`, `${OVERVIEW} · p. 2`, FACTORY, `${INTEROP} · p. 4`]);
    expect(text(document.querySelector("[data-support-report]"))).toMatch(/^Support report: \d+ days old, 3 sentences changed since$/);
    await click(document.querySelector('[data-chip="weak"]')!);
    await click(document.querySelector('[data-chip="no-support"]')!);
    expect(shown()).toEqual([`${SYNC} · p. 2`, FACTORY]);
    await click(document.querySelector('[data-chip="accepted"]')!);
    await click(document.querySelector('[data-chip="all"]')!);
    expect(shown()).toHaveLength(4);
    await click(button(row(OVERVIEW), "See source"));
    await vi.waitFor(() => expect(text(document.querySelector("[data-source-overlay] h2"))).toBe(`${OVERVIEW} · p. 2`));
  });

  it("opens a weak row to its passage, scores and three actions, and its link opens the passage support scored", async () => {
    const { router } = await opened();
    const weak = await open(SYNC);
    expect(text(weak.querySelector("[data-passage]"))).toBe("p. 2 · “the virtual entity can only observe the physical entity”");
    expect(text(weak)).toContain("wording: weak");
    expect(text(weak.querySelector("[data-entailment]"))).toBe("entailment 0.88 · p. 6");
    expect(text(weak.querySelector("[data-support-says]"))).toBe("The 0.88 is for a different passage, on p. 6, which the entailment model chose. Open p. 6");
    expect(buttons(weak).slice(1)).toEqual(["Open p. 6", "See source", "Accept", "Rephrase"]);
    await click(button(weak, "Open p. 6"));
    await vi.waitFor(() => expect(text(document.querySelector("[data-source-overlay] h2"))).toBe(`${SYNC} · p. 6`));
    expect(router.currentRoute.value.path).not.toBe(`/paper/${SYNC}`);
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(document.querySelector("[data-source-overlay]")).toBeNull();
  });

  it("offers See source alone on a supported row, and says check on a low score", async () => {
    await opened();
    const supported = await open(OVERVIEW);
    expect(buttons(supported).slice(1)).toEqual(["See source"]);
    expect(text(supported.querySelector("[data-entailment]"))).toBe("entailment 0.91");
    const check = await open(INTEROP);
    expect(text(check.querySelector("[data-check]"))).toBe("Same words, different claim: read the passage before trusting this citation.");
    expect(buttons(check).slice(1)).toEqual(["See source", "Accept", "Rephrase"]);
    const none = await open(FACTORY);
    expect(text(none.querySelector("[data-passage-says]"))).toContain("No passage in this paper shares the sentence's key words");
    await click(button(none, "See source"));
    await vi.waitFor(() => expect(text(document.querySelector("[data-source-overlay] h2"))).toBe(FACTORY));
    expect(usePaperStore().selected[FACTORY]).toBeUndefined();
  });

  it("accepts with one click, shows Accepted with Undo, and Undo un-accepts what that click accepted", async () => {
    await opened();
    vi.mocked(getSources).mockResolvedValue(sources({ cards: by(SYNC, { state: "accepted", accepted_ids: ["u-sync", "s-sync"] }) }));
    await click(button(await open(SYNC), "Accept"));
    expect(acceptSources).toHaveBeenCalledWith(DRAFT, ["u-sync", "s-sync"]);
    expect(text(document.querySelector("[data-accepted-toast]"))).toBe(`Accepted ${SYNC} · line 4 · Undo`);
    expect(shown()).not.toContain(`${SYNC} · p. 2`);
    vi.mocked(getSources).mockResolvedValue(sources());
    await click(button(document.querySelector("[data-accepted-toast]")!, "Undo"));
    expect(unacceptSources).toHaveBeenCalledWith(DRAFT, ["u-sync", "s-sync"]);
    expect(document.querySelector("[data-accepted-toast]")).toBeNull();
    expect(shown()).toContain(`${SYNC} · p. 2`);
  });

  it("lets the Accepted message go after a few seconds, and Undo leaves an earlier acceptance alone", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(getSources).mockResolvedValue(sources({ cards: by(SYNC, { state: "check", accepted_ids: ["u-sync"] }) }));
    await opened();
    await click(button(await open(SYNC), "Accept"));
    expect(document.querySelector("[data-accepted-toast]")).not.toBeNull();
    vi.advanceTimersByTime(5000);
    await settle();
    expect(document.querySelector("[data-accepted-toast]")).toBeNull();
    await click(button(row(SYNC), "Accept"));
    await click(button(document.querySelector("[data-accepted-toast]")!, "Undo"));
    expect(unacceptSources).toHaveBeenCalledWith(DRAFT, ["s-sync"]);
  });

  it("lists accepted sources under Accepted, each with Un-accept", async () => {
    await opened();
    await click(document.querySelector('[data-chip="accepted"]')!);
    await click(document.querySelector('[data-chip="all"]')!);
    await click(document.querySelector('[data-chip="accepted"]')!);
    expect(shown()).toEqual(["sample_ml_anomaly_2023 · p. 1"]);
    await click(row("sample_ml_anomaly_2023").querySelector("[data-row-toggle]")!);
    expect(buttons(row("sample_ml_anomaly_2023")).slice(1)).toEqual(["Un-accept"]);
    await click(button(row("sample_ml_anomaly_2023"), "Un-accept"));
    expect(unacceptSources).toHaveBeenCalledWith(DRAFT, ["u-ano"]);
    const accepted = await open("sample_ml_anomaly_2023");
    expect(buttons(accepted).slice(1)).toEqual(["See source", "Un-accept"]);
    await click(button(accepted, "Un-accept"));
    expect(unacceptSources).toHaveBeenCalledTimes(2);
  });

  it("says what a refused accept or un-accept said, and does not read the cards again", async () => {
    vi.mocked(acceptSources).mockRejectedValueOnce(new client.Refusal("no answer"));
    vi.mocked(unacceptSources).mockRejectedValueOnce(new client.Refusal("no answer"));
    await opened();
    await click(button(await open(FACTORY), "Accept"));
    expect(text(document.querySelector("[data-sources-header] [role=alert]"))).toBe("The server is not answering.");
    expect(document.querySelector("[data-accepted-toast]")).toBeNull();
    await click(document.querySelector('[data-chip="accepted"]')!);
    await click(button(row("sample_ml_anomaly_2023"), "Un-accept"));
    expect(getSources).toHaveBeenCalledTimes(1);
  });

  it("selects the sentence to retype on Rephrase", async () => {
    await opened();
    await click(button(await open(FACTORY), "Rephrase"));
    const { from, to } = view().state.selection.main;
    expect(view().state.sliceDoc(from, to)).toBe(`Factories schedule maintenance\nwith quantum annealers [@${FACTORY}].`);
  });
});
