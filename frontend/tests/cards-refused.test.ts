import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { getSources, recheckSources, runSupport, unacceptSources } from "@/api/sources";
import { getUncitedCards, refileUncited } from "@/api/uncited";
import { getVerbatimCards, runVerbatim } from "@/api/verbatim";
import { POLL, TRIES } from "@/cards/sources/runs";
import { useVerbatimRuns } from "@/cards/verbatim/runs";

import { SYNC } from "./corpus-data";
import { settle } from "./landing-dom";
import { DRAFT, SAVED, sources } from "./sources-data";
import { button, chip, click, FULL, open, opened, row, section, setUp, tearDown, text } from "./sources-dom";
import { BARE, uncited } from "./uncited-data";
import { openCard as openUncited, setUpUncited } from "./uncited-dom";
import { verbatim } from "./verbatim-data";
import { GONE, OFFLINE, openCard, save, setUpVerbatim, shownIds, toast } from "./verbatim-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/uncited", () => ({ getUncitedCards: vi.fn(), refileUncited: vi.fn(), searchPassages: vi.fn() }));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));

const alert = (type: "sources" | "uncited" | "verbatim") => document.querySelector(`[data-${type}-messages] [role=alert]`);

async function runSupportNow(): Promise<void> {
  await click(button((await section("Sources")).querySelector<HTMLElement>("[data-sources-report]")!, "Run support…"));
  await click(document.querySelector<HTMLElement>("[data-run-support-go]")!);
}

async function runVerbatimNow(): Promise<void> {
  await click(button(await section("Verbatim"), "Run verbatim…"));
  await click(document.querySelector<HTMLElement>("[data-run-verbatim-go]")!);
}

describe("a Sources request the server refused", () => {
  beforeEach(setUp);
  afterEach(tearDown);

  it("sends again a re-check the full queue refused, and gives the queue's own word if it stays full", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(recheckSources).mockRejectedValueOnce(FULL).mockResolvedValueOnce().mockRejectedValue(FULL);
    await opened();
    vi.mocked(getSources).mockImplementation(async () => sources({ provenance_report: "stale", fingerprint: SAVED }));
    await click(document.querySelector("[data-editor-save]")!);
    await vi.advanceTimersByTimeAsync(POLL);
    await settle();
    expect(recheckSources).toHaveBeenCalledTimes(2);
    expect(alert("sources")).toBeNull();
    await click(document.querySelector("[data-editor-save]")!);
    await vi.advanceTimersByTimeAsync(POLL * (TRIES + 1));
    await settle();
    expect(recheckSources).toHaveBeenCalledTimes(TRIES + 3);
    expect(text(alert("sources"))).toBe(FULL.refusal!.message);
  });

  it("lets go of a failed run's alert, and a failed check's, on Dismiss", async () => {
    vi.mocked(getSources).mockImplementation(async () => sources({ provenance_report: "stale", fingerprint: SAVED }));
    vi.mocked(recheckSources).mockResolvedValue();
    await opened();
    vi.mocked(runSupport).mockRejectedValueOnce(new client.Refusal("no answer"));
    await runSupportNow();
    expect(text(alert("sources"))).toBe("The server is not answering.");
    await click(button(document.querySelector("[data-sources-messages]")!, "Dismiss"));
    expect(alert("sources")).toBeNull();
    vi.mocked(recheckSources).mockRejectedValueOnce(new client.Refusal("no answer"));
    await click(document.querySelector("[data-editor-save]")!);
    expect(text(alert("sources"))).toBe("The server is not answering.");
    await click(button(document.querySelector("[data-sources-messages]")!, "Dismiss"));
    expect(alert("sources")).toBeNull();
  });

  it("keeps Undo when the server refuses it, for its whole time again", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    await click(button(await open(SYNC), "Accept"));
    const undo = () => button(document.querySelector("[data-accepted-toast]")!, "Undo");
    vi.mocked(unacceptSources).mockRejectedValueOnce(new client.Refusal("no answer"));
    vi.advanceTimersByTime(4000);
    await click(undo());
    vi.advanceTimersByTime(4000);
    await settle();
    expect(undo().disabled).toBe(false);
    await click(undo());
    expect(unacceptSources).toHaveBeenCalledTimes(2);
    expect(document.querySelector("[data-accepted-toast]")).toBeNull();
  });

  it("un-accepts another source from its row while the Accepted message stays", async () => {
    await opened();
    await click(button(await open(SYNC), "Accept"));
    await chip("accepted");
    await click(button(row("sample_ml_anomaly_2023"), "Un-accept"));
    expect(document.querySelector("[data-accepted-toast]")).not.toBeNull();
  });
});

describe("an Uncited request the server refused", () => {
  beforeEach(setUpUncited);
  afterEach(tearDown);

  it("sends again a re-file the full queue refused, and gives the queue's own word if it stays full", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ report: "stale" }));
    vi.mocked(refileUncited).mockRejectedValueOnce(FULL).mockResolvedValueOnce().mockRejectedValue(FULL);
    await save();
    await vi.advanceTimersByTimeAsync(POLL);
    await settle();
    expect(refileUncited).toHaveBeenCalledTimes(2);
    expect(alert("uncited")).toBeNull();
    await save();
    await vi.advanceTimersByTimeAsync(POLL * (TRIES + 1));
    await settle();
    expect(text(alert("uncited"))).toBe(FULL.refusal!.message);
  });

  it("keeps Undo when the server refuses it, for its whole time again", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    await click(button(await openUncited(BARE), "Accept"));
    const undo = () => button(document.querySelector("[data-uncited-toast]")!, "Undo");
    vi.mocked(unacceptSources).mockRejectedValueOnce(new client.Refusal("no answer"));
    vi.advanceTimersByTime(4000);
    await click(undo());
    vi.advanceTimersByTime(4000);
    await settle();
    expect(undo().disabled).toBe(false);
    await click(undo());
    expect(unacceptSources).toHaveBeenCalledTimes(2);
    expect(document.querySelector("[data-uncited-toast]")).toBeNull();
  });
});

describe("a Verbatim request the server refused", () => {
  beforeEach(setUpVerbatim);
  afterEach(tearDown);

  it("asks again for the cards the full queue refused after a save, and gives the queue's own word if it stays full", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    vi.mocked(getVerbatimCards).mockImplementation(async () => verbatim({ fingerprint: SAVED }));
    vi.mocked(getVerbatimCards).mockRejectedValueOnce(FULL);
    await save();
    await vi.advanceTimersByTimeAsync(POLL);
    await settle();
    expect(getVerbatimCards).toHaveBeenCalledTimes(3);
    expect(alert("verbatim")).toBeNull();
    expect(shownIds()).toHaveLength(5);
    vi.mocked(getVerbatimCards).mockRejectedValue(FULL);
    useVerbatimRuns().finished[DRAFT] = 1;
    await vi.advanceTimersByTimeAsync(POLL * (TRIES + 1));
    await settle();
    expect(text(alert("verbatim"))).toBe(FULL.refusal!.message);
  });

  it("lets go of a failed run's alert on Dismiss", async () => {
    await opened();
    vi.mocked(runVerbatim).mockRejectedValueOnce(GONE);
    await runVerbatimNow();
    expect(text(alert("verbatim"))).toBe(OFFLINE);
    await click(button(document.querySelector("[data-verbatim-messages]")!, "Dismiss"));
    expect(alert("verbatim")).toBeNull();
  });

  it("keeps Undo when the server refuses it, for its whole time again", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    await click(button(await openCard("copied"), "Accept"));
    vi.mocked(unacceptSources).mockRejectedValueOnce(new client.Refusal("writer_busy", "", { reason: "writer_busy", message: "Another command is writing this draft's record.", exit_code: 2 }));
    await click(button(toast()!, "Undo"));
    expect(text(alert("verbatim"))).toBe("Another command is writing this draft's record.");
    await vi.advanceTimersByTimeAsync(4900);
    expect(button(toast()!, "Undo").disabled).toBe(false);
    await click(button(toast()!, "Undo"));
    expect(unacceptSources).toHaveBeenCalledTimes(2);
    expect(toast()).toBeNull();
  });
});
