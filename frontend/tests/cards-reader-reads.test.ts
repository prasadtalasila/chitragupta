import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, ref } from "vue";

import { getReading } from "@/api/reader";
import { acceptSources } from "@/api/sources";
import { useAgentStore } from "@/stores/agent";
import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";
import type { Mode } from "@/workspace/modes";

import { answer } from "./corpus-data";
import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { FINDINGS, hoursAgo, part, readAs, reading, state, TERM } from "./reader-data";
import { alert, card, change, dot, NONE_YET, openCard, prompt, refused, report, runs, setUpReader, shownIds } from "./reader-dom";
import { DRAFT } from "./sources-data";
import { button, click, FULL, opened, tearDown, text } from "./sources-dom";
import { BUSY } from "./verbatim-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(async () => ({ verb: "review agenda" })), unacceptSources: vi.fn() }));
vi.mock("@/api/reader", () => ({ getReading: vi.fn(), getTaught: vi.fn(), markKnown: vi.fn(), forgetKnown: vi.fn(), fileAgenda: vi.fn() }));
vi.mock("@/api/profile", () => ({ COPY: "/api/profile/card/copy", listCards: vi.fn(), getCard: vi.fn(), saveCard: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(() => new Promise(() => undefined)), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));

const COMMAND = `python -m chitragupta.review reader ${DRAFT} --card mine`;
const asked = () => vi.mocked(getReading).mock.calls.length;

describe("when the reader's report is read", () => {
  beforeEach(setUpReader);
  afterEach(tearDown);

  it("takes the cards away when the report they came from is gone", async () => {
    await opened();
    expect(shownIds()).not.toEqual([]);
    vi.mocked(getReading).mockResolvedValue(null);
    await runs(`python -m chitragupta.review reader ${DRAFT} --card mine`);
    expect(shownIds()).toEqual([]);
  });

  it("is on mount and after a Save", async () => {
    await opened();
    expect(asked()).toBe(1);
    expect(getReading).toHaveBeenCalledWith(DRAFT);
    await click(document.querySelector<HTMLElement>("[data-editor-save]")!);
    expect(asked()).toBe(2);
  });

  it("is not for one of the dossier's own files", async () => {
    await opened({ draft: DRAFT, name: "scope.md" });
    expect(asked()).toBe(0);
    expect(document.querySelector("[data-read-as]")).toBeNull();
  });

  it("is when an agent's command naming it ends well, a subagent's included", async () => {
    vi.mocked(getReading).mockRejectedValueOnce(NONE_YET);
    await opened();
    expect(shownIds()).toEqual([]);
    await runs(COMMAND);
    expect([asked(), shownIds().length]).toEqual([2, 3]);
    await runs(COMMAND, true, "sub-1");
    expect(asked()).toBe(3);
    await runs(COMMAND, false);
    await runs(`${COMMAND} --brief`);
    await runs(`${COMMAND} \\\n  --brief`);
    await runs("python -m chitragupta.review readers");
    await runs("ls");
    expect(asked()).toBe(3);
    useAgentStore().items = [];
    await settle();
    expect(asked()).toBe(3);
  });

  it.each([";", " && ", " | tail; ", "\n"])("is when a brief only follows it after %j", async (between) => {
    await opened();
    await runs(`${COMMAND} --json${between}${COMMAND} --brief`);
    expect(asked()).toBe(2);
    await runs(`${COMMAND} --brief${between}${COMMAND} --json`);
    expect(asked()).toBe(3);
  });

  it("goes to the newest reading once one is newer than those there when a card was picked", async () => {
    const both = (fields: object) => reading({ parts: [part("mine"), part("ece")], findings: [...FINDINGS, ...readAs("ece").findings], ...fields });
    vi.mocked(getReading).mockResolvedValue(both({ states: [state("mine"), state("ece", { read: hoursAgo(9) })] }));
    await opened();
    await change((await report()).querySelector<HTMLSelectElement>("[data-reader-pick]")!, "ece");
    await runs(COMMAND);
    expect(text(dot())).toBe("Reader: ECE, 9 h ago");
    vi.mocked(getReading).mockResolvedValue(both({ states: [state("mine", { read: hoursAgo(0) }), state("ece", { read: hoursAgo(9) })] }));
    await runs(COMMAND);
    expect(text(dot())).toBe("Reader: ECE + ME, 0 min ago");
    expect(shownIds().every((id) => id!.startsWith("mine:"))).toBe(true);
  });

  it("goes to a card that read one section again, though its oldest part is older than the card picked", async () => {
    const both = (ece: object) => reading({ parts: [part("mine"), part("ece")], findings: [...FINDINGS, ...readAs("ece").findings], states: [state("mine"), state("ece", ece)] });
    const old = hoursAgo(30);
    vi.mocked(getReading).mockResolvedValue(both({ read: old, latest: old }));
    await opened();
    await change((await report()).querySelector<HTMLSelectElement>("[data-reader-pick]")!, "mine");
    vi.mocked(getReading).mockResolvedValue(both({ read: old, latest: hoursAgo(0) }));
    await runs(COMMAND);
    expect(text(dot())).toBe("Reader: ECE, 1 d ago");
    expect(shownIds().every((id) => id!.startsWith("ece:"))).toBe(true);
    const names = [...(await report()).querySelectorAll("[data-reader-pick] option")].map((one) => one.textContent!.trim());
    expect(names).toEqual(["ECE, 1 d ago", "ECE + ME, 2 h ago"]);
  });

  it("is when the review index says that the filed report changed", async () => {
    let [modified, answers] = ["2026-12-30T00:00:00Z", "a"];
    const rest = vi.mocked(fetch).getMockImplementation()!;
    vi.mocked(fetch).mockImplementation(((path: string, init: RequestInit) =>
      path.startsWith("/api/review/files?")
        ? answer({ draft: DRAFT, folder: "f", reports: [{ kind: "reader", md: null, json: "r.json", modified, read: "2026-12-29T00:00:00Z", answers, stale: false }] })
        : rest(path, init)) as never);
    await opened();
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(asked()).toBe(1);
    modified = "2026-12-30T01:00:00Z";
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(asked()).toBe(2);
    // A word marked as known in a terminal, here or in an earlier chapter, leaves the report's file as it was.
    answers = "b";
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(asked()).toBe(3);
  });

  it.each([
    ["found", (done: (found: ReturnType<typeof reading>) => void) => done(reading())],
    ["failed", (_: unknown, fail: (error: unknown) => void) => fail(refused("late", "usage"))],
  ])("never shows a read that an answer has overtaken: it %s", async (_, end) => {
    await opened();
    let late!: () => void;
    vi.mocked(getReading).mockImplementationOnce(() => new Promise((done, fail) => (late = () => end(done, fail))));
    await runs(COMMAND);
    await click(button(await openCard("aaaa"), "Dismiss"));
    expect(acceptSources).toHaveBeenCalled();
    vi.mocked(getReading).mockResolvedValue(reading({ findings: FINDINGS.slice(1) }));
    late();
    await vi.waitFor(() => expect(shownIds()).toHaveLength(2));
    expect([asked(), alert()]).toEqual([3, null]);
  });

  it("waits out the same read elsewhere, and a full queue", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(getReading).mockRejectedValueOnce(BUSY).mockRejectedValueOnce(FULL);
    await opened();
    expect([shownIds(), alert()]).toEqual([[], null]);
    await vi.advanceTimersByTimeAsync(3000);
    await vi.advanceTimersByTimeAsync(3000);
    await settle();
    expect([asked(), shownIds().length]).toEqual([3, 3]);
  });

  it("keeps the cards last read when a later read fails", async () => {
    await opened();
    vi.mocked(getReading).mockRejectedValueOnce(refused("The ledger cannot be read.", "usage"));
    await runs(COMMAND);
    expect(alert()!.textContent).toBe("The ledger cannot be read.");
    expect(shownIds()).toHaveLength(3);
  });

  it("takes nothing in once the editor is closed", async () => {
    let done!: () => void;
    vi.mocked(getReading).mockImplementationOnce(() => new Promise((found) => (done = () => found(reading()))));
    const { wrapper } = await opened();
    wrapper.unmount();
    done();
    await settle();
    expect(shownIds()).toEqual([]);
  });
});

describe("the reader's cards in Read view", () => {
  let observer: ReturnType<typeof stubResizeObserver>;
  beforeEach(() => {
    setUpReader();
    observer = stubResizeObserver();
  });
  afterEach(tearDown);

  async function inRead(start: Mode = "read") {
    const mode = ref<Mode>(start);
    await mountWithApp({ setup: () => () => h(DraftDocument, { draft: DRAFT, mode: mode.value, onMode: (next: Mode) => (mode.value = next) }) });
    useLayoutStore().setScreen("draft");
    useLayoutStore().setWidth(1440);
    observer.resize(document.querySelector("[data-document]")!.parentElement!, 1200);
    await settle();
    await vi.waitFor(() => expect(document.querySelector("[data-read] p")).not.toBeNull());
    await settle();
    await click(document.querySelector<HTMLElement>("[data-read-side] [data-cards-hide]")!);
    return mode;
  }

  it("shows them with every button at work", async () => {
    await inRead();
    expect(shownIds()).toHaveLength(3);
    const found = await openCard("aaaa");
    await click(button(found, "Ask agent to fix"));
    expect(prompt()).toContain(TERM.quote);
    await click(button(found, "Dismiss"));
    expect(acceptSources).toHaveBeenCalledWith(DRAFT, ["aaaa"]);
  });

  it("reads them as re-checking when the report is on a newer text than it shows", async () => {
    vi.mocked(getReading).mockResolvedValue(readAs("mine", { fingerprint: "a".repeat(64) }));
    await inRead();
    expect(card("aaaa").dataset.edited).toBe("true");
    expect(card("aaaa").textContent).toContain("re-checking…");
  });

  it("shares one read between Edit and Read side by side", async () => {
    await inRead("split");
    expect(asked()).toBe(1);
    expect(document.querySelectorAll('[data-reader-card="mine:aaaa"]')).toHaveLength(2);
    expect(document.querySelectorAll('[data-reader-card="mine:aaaa"][data-edited]')).toHaveLength(0);
  });
});
