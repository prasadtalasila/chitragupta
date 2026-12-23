import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { getSources, recheckSources } from "@/api/sources";
import { EVERY } from "@/cards/sources/outside";

import { settle } from "./landing-dom";
import { OPENED, SAVED, sources } from "./sources-data";
import { click, deferred, disk, opened, reopened, setUp, tearDown } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

describe("a report that stays stale however often it is re-checked", () => {
  let fingerprint: string;
  let checks: number;
  const look = async () => {
    window.dispatchEvent(new Event("focus"));
    await settle();
  };

  beforeEach(() => {
    setUp();
    fingerprint = OPENED;
    checks = 0;
    vi.mocked(getSources).mockImplementation(async () => sources({ provenance_report: "stale", fingerprint }));
    vi.mocked(recheckSources).mockImplementation(async () => {
      Object.assign(disk, { modified: `check ${++checks}` });
    });
  });

  afterEach(tearDown);

  it("is re-checked once for each text on disk, by the 30 s look and when opened again", async () => {
    const every = vi.spyOn(window, "setInterval");
    const { wrapper, pinia, router } = await opened();
    const tick = every.mock.calls.find(([, wait]) => wait === EVERY)![0] as () => void;
    const looks = async () => {
      for (let look = 0; look < 4; look++) {
        tick();
        await settle();
      }
    };
    await looks();
    expect(vi.mocked(getSources).mock.calls.length).toBeGreaterThan(2);
    expect(recheckSources).toHaveBeenCalledTimes(1);
    fingerprint = "a".repeat(64);
    Object.assign(disk, { modified: "changed elsewhere" });
    await looks();
    expect(recheckSources).toHaveBeenCalledTimes(2);
    wrapper.unmount();
    const again = await reopened(pinia, router);
    await look();
    expect(recheckSources).toHaveBeenCalledTimes(2);
    again.unmount();
  });

  it("is re-checked by each save, and not again by a look at the text saved", async () => {
    await opened();
    fingerprint = SAVED;
    for (const sent of [2, 3]) {
      await click(document.querySelector("[data-editor-save]")!);
      await look();
      await look();
      expect(recheckSources).toHaveBeenCalledTimes(sent);
    }
  });

  it("counts the text a save during a re-check asked for", async () => {
    const first = deferred();
    vi.mocked(recheckSources).mockReturnValueOnce(first.promise);
    await opened();
    fingerprint = SAVED;
    await click(document.querySelector("[data-editor-save]")!);
    first.done();
    await settle();
    await look();
    await look();
    expect(recheckSources).toHaveBeenCalledTimes(2);
  });

  it("is re-checked for a text that came back after another was read", async () => {
    await opened();
    vi.mocked(getSources).mockResolvedValueOnce(sources({ fingerprint: SAVED }));
    Object.assign(disk, { modified: "changed and checked elsewhere" });
    await look();
    expect(recheckSources).toHaveBeenCalledTimes(1);
    Object.assign(disk, { modified: "changed back" });
    await look();
    expect(recheckSources).toHaveBeenCalledTimes(2);
  });

  it("is re-checked once more when it is deleted", async () => {
    await opened();
    expect(recheckSources).toHaveBeenCalledTimes(1);
    vi.mocked(getSources).mockResolvedValueOnce(sources({ provenance_report: "missing", fingerprint, cards: [] }));
    Object.assign(disk, { modified: "deleted" });
    for (let looks = 0; looks < 4; looks++) await look();
    expect(recheckSources).toHaveBeenCalledTimes(2);
  });

  it("is re-checked again after a re-check that failed", async () => {
    vi.mocked(recheckSources).mockRejectedValueOnce(new client.Refusal("no answer"));
    await opened();
    await look();
    expect(recheckSources).toHaveBeenCalledTimes(1);
    Object.assign(disk, { modified: "changed elsewhere" });
    await look();
    await look();
    expect(recheckSources).toHaveBeenCalledTimes(2);
  });
});
