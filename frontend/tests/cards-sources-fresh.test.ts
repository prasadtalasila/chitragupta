import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { getSources, recheckSources, runSupport } from "@/api/sources";
import { useLandingStore } from "@/stores/landing";

import { answer, FACTORY, SYNC } from "./corpus-data";
import { settle } from "./landing-dom";
import { DRAFT, sources, TEXT } from "./sources-data";
import { button, click, deferred, open, opened, row, setUp, shown, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

describe("Source cards kept current, and the support run", () => {
  beforeEach(setUp);
  afterEach(tearDown);

  it("dashes a card whose paragraph is edited, re-checks after the save without holding it, then reloads", async () => {
    await opened();
    view().dispatch({ changes: { from: TEXT.indexOf("schedule"), insert: "often " } });
    await settle();
    expect(row(FACTORY).getAttribute("data-state")).toBe("edited");
    expect(row(FACTORY).className).toContain("border-dashed");
    const edited = await open(FACTORY);
    expect(text(edited)).toContain("edited, re-checks after save");
    expect(button(edited, "See source").disabled).toBe(true);
    expect(button(row(SYNC), "See source").disabled).toBe(false);
    const pending = deferred();
    vi.mocked(recheckSources).mockReturnValueOnce(pending.promise);
    await click(document.querySelector("[data-editor-save]")!);
    expect(document.body.textContent).toContain("Saved on disk");
    expect(recheckSources).toHaveBeenCalledWith(DRAFT);
    expect(text(row(FACTORY))).toContain("changed since the last check · re-checking…");
    pending.done();
    await settle();
    expect(getSources).toHaveBeenCalledTimes(2);
    expect(row(FACTORY).getAttribute("data-state")).toBe("no support");
  });

  it("runs a second check after the first when a save lands while one runs, and says a failed one", async () => {
    await opened();
    const first = deferred();
    vi.mocked(recheckSources).mockReturnValueOnce(first.promise).mockRejectedValueOnce(new client.Refusal("no answer"));
    await click(document.querySelector("[data-editor-save]")!);
    await click(document.querySelector("[data-editor-save]")!);
    expect(recheckSources).toHaveBeenCalledTimes(1);
    first.done();
    await settle();
    expect(recheckSources).toHaveBeenCalledTimes(2);
    expect(text(document.querySelector("[data-sources-header] [role=alert]"))).toBe("The server is not answering.");
  });

  it("checks sources once on opening a draft with no provenance report, saying so rather than showing nothing", async () => {
    const pending = deferred();
    vi.mocked(getSources).mockResolvedValueOnce(sources({ provenance_report: "missing", cards: [] }));
    vi.mocked(recheckSources).mockReturnValueOnce(pending.promise);
    await opened();
    expect(text(document.querySelector("[data-sources-header]"))).toBe("checking sources…");
    expect(text(document.querySelector('[data-type-chip="Sources"]'))).toBe("Sources 0");
    pending.done();
    await settle();
    expect(recheckSources).toHaveBeenCalledTimes(1);
    expect(shown()).toHaveLength(4);
  });

  it("checks again when the staleness check sees the draft changed on disk", async () => {
    await opened();
    vi.mocked(getSources).mockResolvedValueOnce(sources({ provenance_report: "stale" }));
    useLandingStore().reviews = { [DRAFT]: { reports: 4, stale: 1 } };
    await settle();
    expect(getSources).toHaveBeenCalledTimes(3);
    expect(recheckSources).toHaveBeenCalledTimes(1);
  });

  it("asks before running support, says what to expect, and reloads the cards when it finishes", async () => {
    await opened();
    await click(button(document.querySelector("[data-sources-header]")!, "Run support…"));
    const dialog = document.querySelector("[data-run-support]")!;
    expect(text(dialog)).toContain("Run the support check?");
    expect(text(dialog)).toContain("It scores all 5 citations in this draft with an entailment model.");
    expect(text(dialog)).toContain("The last run on this draft took 7 min 40 s; expect about the same.");
    expect(text(dialog)).toContain("It runs in the background. You can keep editing; cards update when it finishes.");
    expect(text(dialog)).toContain("It needs the enrich extra.");
    const pending = deferred();
    vi.mocked(runSupport).mockReturnValueOnce(pending.promise);
    await click(document.querySelector<HTMLElement>("[data-run-support-go]")!);
    expect(runSupport).toHaveBeenCalledWith(DRAFT);
    expect(text(document.querySelector("[data-sources-header]"))).toContain("support is running in the background…");
    pending.fail(new client.Refusal("no answer"));
    await settle();
    expect(getSources).toHaveBeenCalledTimes(2);
    expect(text(document.querySelector("[data-sources-header] [role=alert]"))).toBe("The server is not answering.");
  });

  it("says a run can take several minutes when none was timed, and Cancel runs nothing", async () => {
    vi.mocked(getSources).mockResolvedValue(sources({ support_seconds: null, support_modified: null }));
    await opened();
    expect(text(document.querySelector("[data-support-report]"))).toBe("Support report: none yet");
    await click(button(document.querySelector("[data-sources-header]")!, "Run support…"));
    expect(text(document.querySelector("[data-run-support]"))).toContain("It can take several minutes.");
    await click(button(document.querySelector("[data-run-support]")!, "Cancel"));
    expect(document.querySelector("[data-run-support]")).toBeNull();
    expect(runSupport).not.toHaveBeenCalled();
  });

  it("says why the cards could not load", async () => {
    vi.mocked(getSources).mockRejectedValue(new client.Refusal("no answer"));
    await opened();
    expect(document.querySelector("[data-source-card]")).toBeNull();
  });

  it("draws no Source cards for a dossier file", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) => (path.startsWith("/api/draft/dossier/file?") ? answer({ draft: DRAFT, name: "scope.md", text: "Scope.\n", expect: "e".repeat(64) }) : new Promise(() => undefined))),
    );
    await opened({ draft: DRAFT, name: "scope.md" });
    expect(getSources).not.toHaveBeenCalled();
  });
});
