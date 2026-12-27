import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getCandidates, rejectCandidate, runCoverage, unrejectCandidate } from "@/api/coverage";
import { forgetHidden } from "@/cards/hidden";

import { ANOMALY, INTEROP, OVERVIEW } from "./corpus-data";
import { candidates, heading, Q1 } from "./coverage-data";
import { settle } from "./landing-dom";
import { DRAFT } from "./sources-data";
import { button, buttons, chip, click, opened, section, setUp, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

vi.mock("@/api/coverage", () => ({
  getCandidates: vi.fn(),
  runCoverage: vi.fn(async () => undefined),
  rejectCandidate: vi.fn(async () => ({})),
  unrejectCandidate: vi.fn(async () => ({})),
}));

const cards = () => [...document.querySelectorAll<HTMLElement>("[data-coverage-card]")];
const coverageRow = (citekey: string) => cards().find((found) => found.textContent!.includes(citekey))!;
const group = (title: string) => [...document.querySelectorAll<HTMLElement>("[data-card-group]")].find((found) => text(found).startsWith(title))!;
const report = async () => (await section("Coverage")).querySelector<HTMLElement>("[data-coverage-report-line]")!;
const messages = () => document.querySelector("[data-coverage-messages]");
const overlay = () => document.querySelector<HTMLElement>("[data-source-overlay]");

describe("Coverage cards beside each section heading", () => {
  beforeEach(() => {
    setUp();
    vi.mocked(getCandidates).mockImplementation(async () => candidates());
  });
  afterEach(tearDown);

  it("lists each section's papers to judge, best rank first, with See source and Reject on every row", async () => {
    await opened();
    expect(getCandidates).toHaveBeenCalledWith(DRAFT);
    expect(text(document.querySelector('[data-type-chip="Coverage"]'))).toBe("Coverage");
    expect(text(document.querySelector('[data-status-dot="Coverage"]'))).toBe("Coverage current");
    expect([...(await section("Coverage")).querySelectorAll("[data-chip]")].map((found) => text(found))).toEqual(["Open 2", "Done 1"]);
    expect(text(group("Twins"))).toContain("Twins · 2 to judge");
    expect(text(coverageRow(ANOMALY))).toContain(`${ANOMALY} · rank 2 · 2 queries`);
    expect(buttons(coverageRow(ANOMALY))).toEqual(expect.arrayContaining(["See source", "Reject"]));
    expect(text(group("Factories"))).toContain("✓ Factories · nothing to judge");
  });

  it("can hide a paper to judge for now, and rejects nothing by it", async () => {
    await opened();
    expect(document.querySelectorAll('[data-coverage-card] [aria-label="Hide for now"]')).toHaveLength(2);
    await click(coverageRow(ANOMALY).querySelector<HTMLElement>('[aria-label="Hide for now"]')!);
    expect(coverageRow(ANOMALY)).toBeUndefined();
    expect(rejectCandidate).not.toHaveBeenCalled();
    forgetHidden();
  });

  it("rejects in one click, then offers Undo and Add reason", async () => {
    await opened();
    vi.mocked(getCandidates).mockImplementation(async () => candidates({ cards: [heading({ to_judge: heading().to_judge.slice(1) })] }));
    await click(button(coverageRow(ANOMALY), "Reject"));
    expect(rejectCandidate).toHaveBeenCalledWith(DRAFT, ANOMALY, null);
    const toast = document.querySelector<HTMLElement>("[data-rejected-toast]")!;
    expect(text(toast)).toContain(`Rejected ${ANOMALY} · written to rejected.md`);
    await click(button(toast, "Undo"));
    expect(unrejectCandidate).toHaveBeenCalledWith(DRAFT, ANOMALY);
  });

  it("shows what was rejected under Rejected, with Unreject only on the card's own rows", async () => {
    vi.mocked(getCandidates).mockImplementation(async () =>
      candidates({ cards: [heading({ rejected: [...heading().rejected, { citekey: OVERVIEW, reason: "dup", query: Q1, by_card: true, date: "2026-12-16" }] })] }),
    );
    await opened();
    await chip("rejected", "Coverage");
    expect(text(coverageRow(INTEROP))).toContain("off topic · written while drafting");
    expect(buttons(coverageRow(INTEROP))).not.toContain("Unreject");
    expect(text(coverageRow(OVERVIEW))).toContain("dup · from this card, 2026-12-16");
    await click(button(coverageRow(OVERVIEW), "Unreject"));
    expect(unrejectCandidate).toHaveBeenCalledWith(DRAFT, OVERVIEW);
  });

  it("opens the paper on the retrieved passage, and rejects with a reason from inside the overlay", async () => {
    await opened();
    await click(button(coverageRow(ANOMALY), "See source"));
    await vi.waitFor(() => expect(overlay()).not.toBeNull());
    expect(text(overlay())).toContain(`Found for § Twins by “${Q1}”, rank 2 · not cited in this draft`);
    await click(button(overlay()!.querySelector("[data-overlay-footer]")!, "Reject…"));
    const box = overlay()!.querySelector<HTMLTextAreaElement>("[data-reason] textarea")!;
    box.value = "already covered";
    box.dispatchEvent(new Event("input"));
    await settle();
    expect(text(overlay()!.querySelector("[data-reason]"))).toMatch(new RegExp(`\\| \`${ANOMALY}\` \\| state stream detectors \\| already covered <!-- coverage-card \\d{4}-\\d{2}-\\d{2} --> \\|`));
    await click(button(overlay()!.querySelector("[data-reason]")!, "Reject"));
    expect(rejectCandidate).toHaveBeenCalledWith(DRAFT, ANOMALY, "already covered");
    expect(overlay()).toBeNull();
  });

  it("asks before running coverage, giving the query count and the last run's time", async () => {
    vi.mocked(getCandidates).mockImplementation(async () => candidates({ report: "stale" }));
    await opened();
    expect(text(document.querySelector('[data-status-dot="Coverage"]'))).toBe("Coverage stale");
    await click(button(await report(), "Run coverage…"));
    expect(document.querySelector("[data-cards-menu]")).toBeNull();
    const asked = document.querySelector<HTMLElement>("[data-run-coverage]")!;
    expect(text(asked)).toContain("2 recorded queries");
    expect(text(asked)).toContain("29 s");
    await click(asked.querySelector<HTMLElement>("[data-run-coverage-go]")!);
    expect(runCoverage).toHaveBeenCalledWith(DRAFT);
    expect(document.activeElement).toBe(document.querySelector("[data-cards-filters-toggle]"));
  });

  it("says a draft with no recorded queries has none to show, and makes none up", async () => {
    vi.mocked(getCandidates).mockImplementation(async () => candidates({ report: "missing", recorded_queries: 0, queries_total: 0, cards: [] }));
    await opened();
    expect(text(await report())).toContain("no recorded queries");
    expect(document.querySelector('[data-status-dot="Coverage"]')).toBeNull();
  });

  it("opens a row on what found it and where its query was placed, with See source and Reject", async () => {
    await opened();
    await click(coverageRow(ANOMALY).querySelector<HTMLElement>("[data-row-toggle]")!);
    const found = text(coverageRow(ANOMALY).querySelector("[data-found-by]"));
    expect(found).toContain(`rank 2 · “${Q1}” · placed here by matching the query to this section's text`);
    expect(found).toContain("rank 1 · “state stream detectors”");
    await click(button(coverageRow(ANOMALY), "Reject"));
    expect(rejectCandidate).toHaveBeenCalledWith(DRAFT, ANOMALY, null);
  });

  it("opens the overlay from a row's details", async () => {
    await opened();
    await click(coverageRow(ANOMALY).querySelector<HTMLElement>("[data-row-toggle]")!);
    await click([...coverageRow(ANOMALY).querySelectorAll<HTMLButtonElement>("button")].filter((found) => found.textContent!.trim() === "See source").at(-1)!);
    await vi.waitFor(() => expect(overlay()).not.toBeNull());
  });

  it("says under which query a rejected paper was rejected", async () => {
    await opened();
    await chip("rejected", "Coverage");
    expect(text(coverageRow(INTEROP))).toContain(`Rejected under “${Q1}”.`);
  });

  it("puts a query that fits no section on a Whole draft card at the top", async () => {
    vi.mocked(getCandidates).mockImplementation(async () => candidates({ cards: [heading({ id: "whole", heading: null, line: 0 })] }));
    await opened();
    expect(text(group("Whole draft"))).toContain("Whole draft · 2 to judge");
  });

  it("offers Add reason after a one-click reject, opening the reason box in the overlay", async () => {
    await opened();
    await click(button(coverageRow(ANOMALY), "Reject"));
    await click(button(document.querySelector<HTMLElement>("[data-rejected-toast]")!, "Add reason"));
    await vi.waitFor(() => expect(overlay()?.querySelector("[data-reason]")).not.toBeNull());
    expect(button(overlay()!.querySelector("[data-reason]")!, "Reject").disabled).toBe(true);
    await click(button(overlay()!.querySelector("[data-reason]")!, "Cancel"));
    expect(overlay()).toBeNull();
  });

  it("folds the reason box away again on Cancel when it was opened from Reject…", async () => {
    await opened();
    await click(button(coverageRow(ANOMALY), "See source"));
    await vi.waitFor(() => expect(overlay()).not.toBeNull());
    await click(button(overlay()!.querySelector("[data-overlay-footer]")!, "Reject…"));
    await click(button(overlay()!.querySelector("[data-reason]")!, "Cancel"));
    expect(overlay()!.querySelector("[data-reason]")).toBeNull();
    expect(text(overlay()!.querySelector("[data-overlay-footer]"))).toBe("Reject…");
  });

  it("names the paper's own best query when none of the section's queries found it", async () => {
    const stray = { ...heading().to_judge[0]!, queries: [{ query: "elsewhere", rank: 3 }] };
    vi.mocked(getCandidates).mockImplementation(async () => candidates({ cards: [heading({ to_judge: [stray] })] }));
    await opened();
    await click(button(coverageRow(ANOMALY), "See source"));
    await vi.waitFor(() => expect(overlay()).not.toBeNull());
    expect(text(overlay())).toContain("by “elsewhere”, rank 3");
  });

  it("says when coverage is running, and hides Run coverage on a current report", async () => {
    vi.mocked(getCandidates).mockImplementation(async () => candidates({ coverage_running: true, report: "stale" }));
    await opened();
    expect(text(document.querySelector('[data-status-dot="Coverage"]'))).toBe("Coverage running…");
    expect(text(await report())).toContain("coverage is running in the background…");
    expect(buttons(await report())).not.toContain("Run coverage…");
  });

  it("warns that a first run can take a minute when no run was timed", async () => {
    vi.mocked(getCandidates).mockImplementation(async () => candidates({ report: "missing", last_seconds: null, cards: [] }));
    await opened();
    expect(text(document.querySelector('[data-status-dot="Coverage"]'))).toBe("Coverage none");
    await click(button(await report(), "Run coverage…"));
    expect(text(document.querySelector("[data-run-coverage]"))).toContain("It can take a minute on a large draft.");
  });

  it("says why the cards could not be read", async () => {
    vi.mocked(getCandidates).mockRejectedValue(new Error("offline"));
    await opened();
    expect(text(messages())).toContain("could not load (offline)");
  });

  it("keeps the row and says why when a reject is refused", async () => {
    await opened();
    vi.mocked(rejectCandidate).mockRejectedValueOnce(new Error("refused"));
    await click(button(coverageRow(ANOMALY), "Reject"));
    expect(document.querySelector("[data-rejected-toast]")).toBeNull();
    expect(text(messages())).toContain("could not load (refused)");
  });

  it("takes the toast away after a while", async () => {
    await opened();
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      await click(button(coverageRow(ANOMALY), "Reject"));
      expect(document.querySelector("[data-rejected-toast]")).not.toBeNull();
      await vi.advanceTimersByTimeAsync(8000);
      expect(document.querySelector("[data-rejected-toast]")).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("rejects with no reason when the box is left empty", async () => {
    await opened();
    await click(button(coverageRow(ANOMALY), "See source"));
    await vi.waitFor(() => expect(overlay()).not.toBeNull());
    await click(button(overlay()!.querySelector("[data-overlay-footer]")!, "Reject…"));
    expect(text(overlay()!.querySelector("[data-reason]"))).toContain("rejected from coverage card, no reason given");
    await click(button(overlay()!.querySelector("[data-reason]")!, "Reject"));
    expect(rejectCandidate).toHaveBeenCalledWith(DRAFT, ANOMALY, null);
  });

  it("closes the Run coverage question on Cancel without running", async () => {
    vi.mocked(getCandidates).mockImplementation(async () => candidates({ report: "stale" }));
    await opened();
    await click(button(await report(), "Run coverage…"));
    await click(button(document.querySelector<HTMLElement>("[data-run-coverage]")!, "Cancel"));
    expect(document.querySelector("[data-run-coverage]")).toBeNull();
    expect(document.activeElement).toBe(document.querySelector("[data-cards-filters-toggle]"));
    expect(runCoverage).not.toHaveBeenCalled();
  });

  it("names the section's best-ranked query when several of its queries found the paper", async () => {
    vi.mocked(getCandidates).mockImplementation(async () => candidates({ cards: [heading({ queries: [{ query: Q1, method: "text" }, { query: "state stream detectors", method: "exact" }] })] }));
    await opened();
    await click(button(coverageRow(ANOMALY), "See source"));
    await vi.waitFor(() => expect(overlay()).not.toBeNull());
    expect(text(overlay())).toContain("by “state stream detectors”, rank 1");
  });
});
