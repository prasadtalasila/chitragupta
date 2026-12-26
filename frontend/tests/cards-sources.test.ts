import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { acceptSources, getSources, recheckSources, unacceptSources } from "@/api/sources";
import { usePaperStore } from "@/stores/paper";

import { ANOMALY, FACTORY, INTEROP, OVERVIEW, SYNC } from "./corpus-data";
import { by, CARDS, DRAFT, sources, spanOf, TEXT } from "./sources-data";
import { button, buttons, chip, chips, click, deferred, disk, menu, open, opened, row, setUp, shown, tearDown, text, view } from "./sources-dom";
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
    expect(text(document.querySelector('[data-type-chip="Sources"]'))).toBe("Sources");
    expect(text(document.querySelector('[data-status-dot="Sources"]'))).toBe("Support: 3 changed");
    expect(document.querySelector('[data-status-dot="Sources"]')!.getAttribute("data-state")).toBe("stale");
    await menu();
    expect(chips()).toEqual(["All 4", "Weak 1", "Absent 1", "Check 1", "Edited 0", "Done 1"]);
    expect(shown()).toEqual([`${SYNC} · p. 2`, `${OVERVIEW} · p. 2`, FACTORY, `${INTEROP} · p. 4`]);
    expect(text(document.querySelector("[data-support-report]"))).toMatch(/^Support report: \d+ days old, 3 sentences changed since$/);
    expect(buttons(document.querySelector("[data-sources-report]")!)).toEqual(["Run support…"]);
    await chip("weak");
    await chip("no-support");
    expect(shown()).toEqual([`${SYNC} · p. 2`, FACTORY]);
    await chip("accepted");
    await chip("all");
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

  it("keeps the Accepted message its full time after a slow read has taken the card away", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    const read = deferred();
    vi.mocked(getSources).mockImplementation(async () => {
      await read.promise;
      return sources({ cards: by(SYNC, { state: "accepted", accepted_ids: ["u-sync", "s-sync"] }) });
    });
    await click(button(await open(SYNC), "Accept"));
    vi.advanceTimersByTime(6000);
    await settle();
    expect(document.querySelector("[data-accepted-toast]")).not.toBeNull();
    read.done();
    await settle();
    expect(shown()).not.toContain(`${SYNC} · p. 2`);
    vi.advanceTimersByTime(4999);
    await settle();
    expect(document.querySelector("[data-accepted-toast]")).not.toBeNull();
    vi.advanceTimersByTime(1);
    await settle();
    expect(document.querySelector("[data-accepted-toast]")).toBeNull();
  });

  it("dots the support report green with its age once no sentence changed since it ran", async () => {
    vi.mocked(getSources).mockImplementation(async () => sources({ changed_since_support: 0 }));
    await opened();
    const dot = document.querySelector('[data-status-dot="Sources"]')!;
    expect([text(dot), dot.getAttribute("data-state"), dot.querySelector("span")!.className]).toEqual([expect.stringMatching(/^Support \d+ d$/), "ok", expect.stringContaining("bg-status-ok")]);
  });

  it("lists accepted sources under Accepted, each with Un-accept", async () => {
    await opened();
    await chip("accepted");
    await chip("all");
    await chip("accepted");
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
    expect(text(document.querySelector("[data-sources-messages] [role=alert]"))).toBe("The server is not answering.");
    expect(document.querySelector("[data-accepted-toast]")).toBeNull();
    await chip("accepted");
    await click(button(row("sample_ml_anomaly_2023"), "Un-accept"));
    expect(getSources).toHaveBeenCalledTimes(1);
  });

  it("selects the sentence to retype on Rephrase", async () => {
    await opened();
    await click(button(await open(FACTORY), "Rephrase"));
    const { from, to } = view().state.selection.main;
    expect(view().state.sliceDoc(from, to)).toBe(`Factories schedule maintenance\nwith quantum annealers [@${FACTORY}].`);
  });

  it("draws two rows for two sentences citing one paper on one line", async () => {
    const first = `Anomalies are rare [@${ANOMALY}].`;
    const second = `Anomalies stay rare [@${ANOMALY}].`;
    const draft = TEXT.replace(first, `${first} ${second}`);
    const base = CARDS.find((one) => one.citekey === ANOMALY)!;
    const card = (sentence: string, claim: string) => {
      const span = spanOf(sentence, draft);
      return { ...base, claim, span, key: `${base.id}:${span.from_line}:${span.from_col}`, state: "weak" as const, accepted_ids: [] };
    };
    const cards = [...CARDS.filter((one) => one.citekey !== ANOMALY), card(first, "Anomalies are rare."), card(second, "Anomalies stay rare.")];
    Object.assign(disk, { text: draft });
    vi.mocked(getSources).mockImplementation(async () => sources({ cards }));
    await opened();
    const rows = [...document.querySelectorAll<HTMLElement>("[data-source-card]")].filter((found) => found.textContent!.includes(ANOMALY));
    expect(rows).toHaveLength(2);
    await click(rows[1]!.querySelector<HTMLElement>("[data-row-toggle]")!);
    await click(button(rows[1]!, "Rephrase"));
    const { from, to } = view().state.selection.main;
    expect(view().state.sliceDoc(from, to)).toBe(second);
  });
});
