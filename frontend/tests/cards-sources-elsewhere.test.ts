import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getSources, recheckSources, runSupport } from "@/api/sources";
import { POLL } from "@/cards/sources/runs";

import { settle } from "./landing-dom";
import { sources } from "./sources-data";
import { buttons, disk, opened, section, setUp, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

const report = async () => (await section("Sources")).querySelector<HTMLElement>("[data-sources-report]")!;

describe("a re-check or support run an earlier page started", () => {
  beforeEach(setUp);
  afterEach(() => {
    tearDown();
    vi.mocked(getSources).mockReset();
  });

  it("sends no re-check while an earlier page's runs, waits for it, then re-checks only a report still stale", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    const running = sources({ provenance_report: "stale", recheck_running: true });
    vi.mocked(getSources).mockResolvedValueOnce(running).mockResolvedValueOnce(running).mockResolvedValue(sources({ provenance_report: "stale" }));
    await opened();
    expect(recheckSources).not.toHaveBeenCalled();
    for (let polls = 0; polls < 2; polls++) {
      vi.advanceTimersByTime(POLL);
      await settle();
    }
    await settle();
    expect(recheckSources).toHaveBeenCalledTimes(1);
  });

  it("sends no re-check at all when the one an earlier page ran leaves the report current", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(getSources).mockResolvedValueOnce(sources({ provenance_report: "stale", recheck_running: true })).mockResolvedValue(sources());
    await opened();
    vi.advanceTimersByTime(POLL);
    await settle();
    await settle();
    expect(getSources).toHaveBeenCalledTimes(3);
    expect(recheckSources).not.toHaveBeenCalled();
  });

  it("shows a support run an earlier page started as running, offers no second one, and reloads when it ends", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(getSources).mockResolvedValueOnce(sources({ support_running: true })).mockResolvedValueOnce(sources({ support_running: true })).mockResolvedValue(sources({ support_modified: "2026-12-16T00:00:00Z" }));
    await opened();
    expect(text(await report())).toContain("support is running in the background…");
    expect(buttons(await report())).not.toContain("Run support…");
    for (let polls = 0; polls < 2; polls++) {
      vi.advanceTimersByTime(POLL);
      await settle();
    }
    await settle();
    expect(buttons(await report())).toContain("Run support…");
    expect(runSupport).not.toHaveBeenCalled();
    expect(getSources).toHaveBeenCalledTimes(4);
  });

  it("waits out an earlier page's re-check once, however often the cards are read meanwhile", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(getSources).mockResolvedValue(sources({ provenance_report: "stale", recheck_running: true }));
    await opened();
    Object.assign(disk, { stale: true });
    window.dispatchEvent(new Event("focus"));
    await settle();
    const asked = vi.mocked(getSources).mock.calls.length;
    vi.advanceTimersByTime(POLL);
    await settle();
    expect(vi.mocked(getSources).mock.calls.length).toBe(asked + 1);
    expect(recheckSources).not.toHaveBeenCalled();
  });
});
