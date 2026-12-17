import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { acceptSources } from "@/api/sources";
import { getUncitedCards, refileUncited } from "@/api/uncited";
import { POLL, TRIES } from "@/cards/sources/runs";
import { WAITED } from "@/cards/uncited/runs";

import { settle } from "./landing-dom";
import { DRAFT, SAVED } from "./sources-data";
import { button, click, deferred, disk, opened, reopened, section, tearDown, text } from "./sources-dom";
import { BARE, uncited } from "./uncited-data";
import { alert, card, openCard, setUpUncited, status } from "./uncited-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/uncited", () => ({ getUncitedCards: vi.fn(), refileUncited: vi.fn(), searchPassages: vi.fn() }));

const BUSY = new client.Refusal("conflict", "", { reason: "conflict", message: "This output is already being produced, so this request was dropped.", exit_code: 1 });
const accept = () => button(card(BARE), "Accept") ?? button(card(BARE), "re-checking…");
const save = () => click(document.querySelector<HTMLElement>("[data-editor-save]")!);

describe("the uncited report's re-file", () => {
  beforeEach(setUpUncited);
  afterEach(tearDown);

  it("re-files once after a save, and holds Accept at re-checking until the filed report is current", async () => {
    await opened();
    await openCard(BARE);
    const pending = deferred();
    vi.mocked(refileUncited).mockReturnValueOnce(pending.promise);
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ report: "stale", fingerprint: SAVED, refile_running: true }));
    await save();
    expect(refileUncited).toHaveBeenCalledTimes(1);
    expect(refileUncited).toHaveBeenCalledWith(DRAFT);
    expect(getUncitedCards).toHaveBeenCalledTimes(2);
    expect(text(accept())).toBe("re-checking…");
    expect(accept().disabled).toBe(true);
    expect(status()).toBe("Uncited checking…");
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ fingerprint: SAVED }));
    pending.done();
    await settle();
    expect(refileUncited).toHaveBeenCalledTimes(1);
    expect(text(accept())).toBe("Accept");
    expect(accept().disabled).toBe(false);
    expect(status()).toBe("Uncited current");
  });

  it("re-files on opening a draft whose report is missing, and not again from the answer after it", async () => {
    vi.mocked(getUncitedCards).mockResolvedValueOnce(uncited({ report: "missing" })).mockResolvedValue(uncited({ report: "missing" }));
    await opened();
    expect(refileUncited).toHaveBeenCalledTimes(1);
    expect(getUncitedCards).toHaveBeenCalledTimes(2);
    expect(status()).toBe("Uncited none yet");
  });

  it("re-files a second time after the first when a save lands while one runs, and says a refused one", async () => {
    await opened();
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ report: "stale" }));
    const first = deferred();
    vi.mocked(refileUncited).mockReturnValueOnce(first.promise).mockRejectedValueOnce(new client.Refusal("no answer"));
    await save();
    await save();
    expect(refileUncited).toHaveBeenCalledTimes(1);
    first.done();
    await settle();
    expect(refileUncited).toHaveBeenCalledTimes(2);
    expect(text(alert())).toBe("The server is not answering.");
  });

  it("waits out a re-file another page is running, never showing the refusal", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    vi.mocked(refileUncited).mockRejectedValueOnce(BUSY);
    await save();
    expect(status()).toBe("Uncited checking…");
    await vi.advanceTimersByTimeAsync(POLL);
    await settle();
    expect(refileUncited).toHaveBeenCalledTimes(2);
    expect(alert()).toBeNull();
    expect(status()).toBe("Uncited current");
  });

  it("says the server is not answering when a re-file fails without a refusal", async () => {
    await opened();
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ report: "stale" }));
    vi.mocked(refileUncited).mockRejectedValueOnce(new Error("network"));
    await save();
    expect(text(alert())).toBe("The server is not answering.");
  });

  it("shows a failed re-file on the header and the button after a refused accept, and Retry re-files", async () => {
    await opened();
    vi.mocked(acceptSources).mockRejectedValueOnce(new client.Refusal("usage", "", { reason: "usage", message: "NotAcceptable: unknown id", exit_code: 2 }));
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ report: "stale" }));
    vi.mocked(refileUncited).mockRejectedValueOnce(new Error("network"));
    await click(button(await openCard(BARE), "Accept"));
    await settle();
    expect(text(alert())).toBe("The server is not answering.");
    expect(text(await section("Uncited"))).toContain("re-check failed");
    expect(button(card(BARE), "Accept")).toBeUndefined();
    expect(refileUncited).toHaveBeenCalledTimes(1);
    await click(button(card(BARE), "Retry"));
    await settle();
    expect(refileUncited).toHaveBeenCalledTimes(2);
    expect(text(await section("Uncited"))).not.toContain("re-check failed");
  });

  it("forgets a failed re-file once the report is current, so a later refusal gives its own reason", async () => {
    await opened();
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ report: "stale" }));
    vi.mocked(refileUncited).mockRejectedValueOnce(new Error("network"));
    await save();
    expect(text(alert())).toBe("The server is not answering.");
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ fingerprint: SAVED }));
    Object.assign(disk, { modified: "2026-12-16T00:00:00Z", stale: true });
    window.dispatchEvent(new Event("focus"));
    await settle();
    await settle();
    expect(alert()).toBeNull();
    expect(text(await section("Uncited"))).not.toContain("re-check failed");
    const refused = "The acceptance record is unreadable (bad JSON), so this run will not rewrite it.";
    vi.mocked(acceptSources).mockRejectedValueOnce(new client.Refusal("record_unreadable", "", { reason: "record_unreadable", message: refused, exit_code: 2 }));
    await click(button(await openCard(BARE), "Accept"));
    expect(text(alert())).toBe(refused);
  });

  it("reads the cards again when the draft or its report changes without this page, re-filing a stale report", async () => {
    await opened();
    expect(getUncitedCards).toHaveBeenCalledTimes(1);
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ report: "stale" }));
    Object.assign(disk, { modified: "2026-12-16T00:00:00Z", stale: true });
    window.dispatchEvent(new Event("focus"));
    await settle();
    await settle();
    expect(getUncitedCards).toHaveBeenCalledTimes(3);
    expect(refileUncited).toHaveBeenCalledTimes(1);
  });

  it("gives up waiting after a while and says another re-file is still running", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ report: "stale" }));
    vi.mocked(refileUncited).mockRejectedValue(BUSY);
    await save();
    await vi.advanceTimersByTimeAsync(POLL * (TRIES + 1));
    await settle();
    expect(text(alert())).toBe(WAITED);
  });

  it("follows a re-file an earlier page started instead of sending another", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(getUncitedCards)
      .mockResolvedValueOnce(uncited({ report: "stale", refile_running: true }))
      .mockRejectedValueOnce(new client.Refusal("no answer"))
      .mockResolvedValueOnce(uncited({ report: "stale", refile_running: true }))
      .mockResolvedValue(uncited());
    await opened();
    await openCard(BARE);
    expect(text(accept())).toBe("re-checking…");
    expect(status()).toBe("Uncited checking…");
    await vi.advanceTimersByTimeAsync(POLL * 3);
    await settle();
    expect(refileUncited).not.toHaveBeenCalled();
    expect(text(accept())).toBe("Accept");
  });

  it("stops following a re-file that never ends after its last poll", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ refile_running: true }));
    await opened();
    await vi.advanceTimersByTimeAsync(POLL * 1200);
    await settle();
    expect(getUncitedCards).toHaveBeenCalledTimes(1202);
    expect(refileUncited).not.toHaveBeenCalled();
  });

  it("says when the cards cannot be read, and keeps only the latest answer", async () => {
    const late = deferred();
    vi.mocked(getUncitedCards).mockImplementationOnce(async () => {
      await late.promise;
      return uncited({ report: "missing" });
    });
    await opened();
    vi.mocked(getUncitedCards).mockRejectedValue(new client.Refusal("no answer"));
    await save();
    late.done();
    await settle();
    expect(text(alert())).toBe("The server is not answering.");
    expect(document.querySelector("[data-uncited-card]")).toBeNull();
  });

  it("drops a failed read that an answer asked for later has overtaken", async () => {
    const late = deferred();
    vi.mocked(getUncitedCards).mockImplementationOnce(async () => {
      await late.promise;
      throw new client.Refusal("no answer");
    });
    await opened();
    await save();
    late.fail(new Error("late"));
    await settle();
    expect(alert()).toBeNull();
    expect(card(BARE)).not.toBeNull();
  });

  it("shares one set of cards between an editor closed and opened again, read again for newer text", async () => {
    const { pinia, router, wrapper } = await opened();
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ fingerprint: SAVED }));
    await save();
    expect(getUncitedCards).toHaveBeenCalledTimes(3);
    disk.expect = SAVED;
    const again = await reopened(pinia, router);
    expect(getUncitedCards).toHaveBeenCalledTimes(3);
    expect(card(BARE)).not.toBeNull();
    again.unmount();
    disk.expect = "a".repeat(64);
    const third = await reopened(pinia, router);
    expect(getUncitedCards).toHaveBeenCalledTimes(4);
    third.unmount();
    wrapper.unmount();
  });

  it("never reads the cards for a dossier file", async () => {
    await opened({ draft: DRAFT, name: "scope.md" });
    expect(getUncitedCards).not.toHaveBeenCalled();
    expect(document.querySelector('[data-type-chip="Uncited"]')).toBeNull();
  });
});
