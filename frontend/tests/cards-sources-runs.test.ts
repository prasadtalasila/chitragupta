import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { getSources, recheckSources, runSupport } from "@/api/sources";
import { POLL, TRIES } from "@/cards/runs";
import { WAITED } from "@/cards/sources/runs";
import { EVERY } from "@/cards/outside";
import { useAgentStore } from "@/stores/agent";

import { answer } from "./corpus-data";
import { settle } from "./landing-dom";
import { DRAFT, SAVED, sources } from "./sources-data";
import { button, click, deferred, disk, opened, reopened, section, setUp, shown, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

const report = async () => (await section("Sources")).querySelector<HTMLElement>("[data-sources-report]")!;
const alert = () => document.querySelector("[data-sources-messages] [role=alert]");
const BUSY = new client.Refusal("busy", "", { reason: "busy", message: "This output is already being produced, so this request was dropped.", exit_code: 1 });

async function runSupportNow(): Promise<void> {
  await click(button(await report(), "Run support…"));
  await click(document.querySelector<HTMLElement>("[data-run-support-go]")!);
}

describe("the re-check and the support run, and changes made elsewhere", () => {
  beforeEach(setUp);
  afterEach(tearDown);

  it("runs a second check after the first when a save lands while one runs, and says a failed one", async () => {
    await opened();
    const first = deferred();
    vi.mocked(recheckSources).mockReturnValueOnce(first.promise).mockRejectedValueOnce(new client.Refusal("no answer"));
    vi.mocked(getSources).mockImplementation(async () => sources({ provenance_report: "stale", fingerprint: SAVED }));
    await click(document.querySelector("[data-editor-save]")!);
    await click(document.querySelector("[data-editor-save]")!);
    expect(recheckSources).toHaveBeenCalledTimes(1);
    first.done();
    await settle();
    expect(recheckSources).toHaveBeenCalledTimes(2);
    expect(text(alert())).toBe("The server is not answering.");
  });

  it("checks sources once on opening a draft with no provenance report, saying so rather than showing nothing", async () => {
    const pending = deferred();
    vi.mocked(getSources).mockResolvedValueOnce(sources({ provenance_report: "missing", cards: [] }));
    vi.mocked(recheckSources).mockReturnValueOnce(pending.promise);
    await opened();
    expect(text(await report())).toBe("checking sources…");
    expect(text(document.querySelector('[data-status-dot="Sources"]'))).toBe("Support checking…");
    pending.done();
    await settle();
    expect(recheckSources).toHaveBeenCalledTimes(1);
    expect(shown()).toHaveLength(4);
  });

  it("keeps only the latest answer when two reads cross", async () => {
    const late = deferred();
    vi.mocked(getSources).mockImplementationOnce(async () => (await late.promise, sources({ cards: [] })));
    await opened();
    window.dispatchEvent(new Event("focus"));
    Object.assign(disk, { stale: true });
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(shown()).toHaveLength(4);
    late.done();
    await settle();
    expect(shown()).toHaveLength(4);
    const failing = deferred();
    vi.mocked(getSources).mockImplementationOnce(async () => (await failing.promise, sources()));
    Object.assign(disk, { stale: false });
    window.dispatchEvent(new Event("focus"));
    await settle();
    Object.assign(disk, { stale: true });
    window.dispatchEvent(new Event("focus"));
    await settle();
    failing.fail(new client.Refusal("no answer"));
    await settle();
    expect(alert()).toBeNull();
  });

  it("looks for a change on disk every 30 s while shown and at each agent turn's end", async () => {
    const every = vi.spyOn(window, "setInterval");
    await opened();
    const tick = every.mock.calls.find(([, wait]) => wait === EVERY)![0] as () => void;
    Object.assign(disk, { stale: true });
    tick();
    await settle();
    expect(getSources).toHaveBeenCalledTimes(2);
    Object.assign(disk, { modified: "2026-12-16T00:00:00Z" });
    useAgentStore().items.push({ kind: "end", stop: "end_turn", seq: 1 } as never);
    await settle();
    expect(getSources).toHaveBeenCalledTimes(3);
    Object.assign(disk, { modified: "2026-12-17T00:00:00Z" });
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    tick();
    await settle();
    vi.stubGlobal("fetch", vi.fn(() => answer({}, 500)));
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(getSources).toHaveBeenCalledTimes(3);
  });

  it("asks before running support, says what to expect, and reloads the cards when it finishes", async () => {
    await opened();
    await click(button(await report(), "Run support…"));
    const dialog = document.querySelector("[data-run-support]")!;
    expect(text(dialog)).toContain("Run the support check?");
    expect(text(dialog)).toContain("It scores all 5 citations in this draft with an entailment model.");
    expect(text(dialog)).toContain("The last run on this draft took 7 min 40 s; expect about the same.");
    expect(text(dialog)).toContain("It runs in the background. You can keep editing; cards update when it finishes.");
    expect(text(dialog)).toContain("It needs the enrich extra.");
    const pending = deferred();
    vi.mocked(runSupport).mockReturnValueOnce(pending.promise);
    await click(document.querySelector<HTMLElement>("[data-run-support-go]")!);
    expect(runSupport).toHaveBeenCalledWith(DRAFT, ["md", "tex"]);
    expect(text(await report())).toContain("support is running in the background…");
    pending.fail(new client.Refusal("no answer"));
    await settle();
    expect(getSources).toHaveBeenCalledTimes(2);
    expect(text(alert())).toBe("The server is not answering.");
  });

  it("keeps a support run going when the editor closes, and shows it running when it opens again", async () => {
    const pending = deferred();
    vi.mocked(runSupport).mockReturnValueOnce(pending.promise);
    const { wrapper, pinia, router } = await opened();
    await runSupportNow();
    wrapper.unmount();
    const again = await reopened(pinia, router);
    expect(text(await report())).toContain("support is running in the background…");
    pending.done();
    await settle();
    expect(text(await report())).not.toContain("running");
    expect(getSources).toHaveBeenCalledTimes(3);
    again.unmount();
  });

  it("waits for a run already going elsewhere instead of calling it a failure, then reloads", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(runSupport).mockRejectedValueOnce(BUSY);
    await opened();
    await runSupportNow();
    expect(text(await report())).toContain("support is running in the background…");
    expect(alert()).toBeNull();
    vi.mocked(getSources).mockRejectedValueOnce(new client.Refusal("no answer")).mockResolvedValueOnce(sources()).mockResolvedValue(sources({ support_modified: "2026-12-16T00:00:00Z" }));
    for (let polls = 0; polls < 3; polls++) {
      vi.advanceTimersByTime(POLL);
      await settle();
    }
    expect(text(await report())).not.toContain("running");
    expect(alert()).toBeNull();
  });

  it("retries a re-check already going elsewhere, then sends the one a save asked for meanwhile", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(recheckSources).mockRejectedValueOnce(BUSY).mockRejectedValueOnce(BUSY).mockResolvedValue();
    vi.mocked(getSources).mockResolvedValueOnce(sources({ provenance_report: "stale" })).mockResolvedValue(sources({ fingerprint: SAVED }));
    await opened();
    expect(recheckSources).toHaveBeenCalledTimes(1);
    await click(document.querySelector("[data-editor-save]")!);
    for (let polls = 0; polls < 2; polls++) {
      vi.advanceTimersByTime(POLL);
      await settle();
    }
    expect(recheckSources).toHaveBeenCalledTimes(4);
    expect(alert()).toBeNull();
    expect(shown()).toHaveLength(4);
  });

  it("re-checks a stale report once and stops when it stays stale", async () => {
    vi.mocked(getSources).mockImplementation(async () => sources({ provenance_report: "stale" }));
    await opened();
    await settle();
    await settle();
    expect(recheckSources).toHaveBeenCalledTimes(1);
  });

  it("stops waiting on a re-check that stays busy, and says so", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(recheckSources).mockRejectedValue(BUSY);
    vi.mocked(getSources).mockResolvedValue(sources({ provenance_report: "stale" }));
    await opened();
    for (let polls = 0; polls < TRIES; polls++) {
      vi.advanceTimersByTime(POLL);
      await settle();
    }
    expect(recheckSources).toHaveBeenCalledTimes(TRIES + 1);
    expect(text(alert())).toBe(WAITED);
    await click(document.querySelector("[data-editor-save]")!);
    expect(recheckSources).toHaveBeenCalledTimes(TRIES + 2);
  });

  it("lets go of the still-running alert once the report reads current", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(recheckSources).mockRejectedValue(BUSY);
    vi.mocked(getSources).mockResolvedValue(sources({ provenance_report: "stale" }));
    await opened();
    for (let polls = 0; polls < TRIES; polls++) {
      vi.advanceTimersByTime(POLL);
      await settle();
    }
    expect(text(alert())).toBe(WAITED);
    vi.mocked(getSources).mockResolvedValue(sources());
    Object.assign(disk, { modified: "2026-12-16T00:00:00Z" });
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(alert()).toBeNull();
  });

  it("asks support to file the formats the cards name", async () => {
    await opened();
    await runSupportNow();
    expect(runSupport).toHaveBeenCalledWith(DRAFT, ["md", "tex"]);
    expect(document.activeElement).toBe(document.querySelector("[data-cards-filters-toggle]"));
  });

  it("says a run can take several minutes when none was timed, and Cancel runs nothing", async () => {
    vi.mocked(getSources).mockResolvedValue(sources({ support_seconds: null, support_modified: null }));
    await opened();
    expect(text(document.querySelector('[data-status-dot="Sources"]'))).toBe("Support none");
    expect(document.querySelector('[data-status-dot="Sources"]')!.getAttribute("data-state")).toBe("none");
    expect(text((await report()).querySelector("[data-support-report]"))).toBe("Support report: none yet");
    await click(button(await report(), "Run support…"));
    expect(text(document.querySelector("[data-run-support]"))).toContain("It can take several minutes.");
    await click(button(document.querySelector("[data-run-support]")!, "Cancel"));
    expect(document.querySelector("[data-run-support]")).toBeNull();
    expect(document.activeElement).toBe(document.querySelector("[data-cards-filters-toggle]"));
    expect(runSupport).not.toHaveBeenCalled();
  });

  it("draws no cards when they could not load", async () => {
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
