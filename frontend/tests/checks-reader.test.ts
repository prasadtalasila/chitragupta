import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";

import { SESSION } from "./agent-dom";
import { all, check, checksAt, checksOf, find, finding, NOT_RUN, open, press, row, shown, unfold, words } from "./checks-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { CARD_ROWS, FINDINGS, part, reading, state } from "./reader-data";
import { runs, TAUGHT } from "./reader-dom";
import { reasonOf } from "./reasons-dom";
import { DRAFT } from "./steps-data";

const SAID = "ECE: 1 wording and 1 correction. ECE + ME: 2 wording and 1 correction.";
const FILES = { md: "content/review/dt-overview/survey.reader.md", json: "content/review/dt-overview/survey.reader.json" };
const READER = check("reader", { said: SAID, slow: true, read: "2026-12-19T10:00:00+00:00", files: FILES });
const at = (title: string, level: number, start: number) => ({ title, level, start, end: start, lines: 1 });
const SECTIONS = { verb: "draft dossier sections", command: "c", version: "1", notes: [], draft: DRAFT, citekeys: false, sections: [at("Method", 2, 3)], table: null, written: null, unattributed: [], recorded: [] };
const FILED = { draft: DRAFT, folder: "content/review/dt-overview", reports: [{ kind: "reader", ...FILES, modified: null, read: null, answers: null, stale: false }] };
const READS = {
  "/api/review/files?": FILED,
  "/api/review/reader?": reading({ parts: [part("mine"), part("ece")], states: [state("mine", { read: "2026-12-20T10:00:00+00:00" }), state("ece", { read: "2026-12-19T10:00:00+00:00" })] }),
  "/api/review/reader/brief?": { verb: "review reader", command: "c", version: "1", view: "brief", card: "mine", text: "t", taught: TAUGHT, notes: [] },
  "/api/profile/card/list": { verb: "profile card list", command: "c", version: "1", cards: CARD_ROWS, notes: [] },
  "/api/draft/dossier/sections?": SECTIONS,
};
const stale = (...states: ReturnType<typeof state>[]) => ({ checks: [...checksOf(), { ...READER, stale: true }], reads: { ...READS, "/api/review/reader?": reading({ states }) } });

let observer: ReturnType<typeof stubResizeObserver>;
const readerAt = (given = {}, query = "&check=reader", width = 1440) => checksAt(observer, { checks: [...checksOf(), READER], reads: READS, ...given }, query, width);
const old = () => all("[data-check-old]").map(words);
const RUN = "[data-check-detail] [data-read-as]";
const form = () => find("[data-read-as-form]");
const prompt = () => useAgentStore().draftText;

beforeEach(() => {
  observer = stubLanding();
  vi.useFakeTimers({ toFake: ["Date"], now: new Date("2026-12-22T10:00:00Z") });
});

afterEach(() => {
  unmountAll();
  buffers.clear();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("Reader on the Checks page", () => {
  it("does not say that it never ran above the line of its first reading", async () => {
    await readerAt({ checks: [...checksOf(), check("reader", NOT_RUN)], reads: { "/api/profile/card/list": READS["/api/profile/card/list"] } });
    expect(words(find("[data-check-said]"))).toBe("Not run yet.");
    const agent = useAgentStore();
    useConnectionStore().link = "connected";
    agent.session = { ...SESSION } as never;
    agent.receive({ kind: "reading", seq: 9, agent: null, id: "r1", draft: DRAFT, card: "ece", started: "2026-12-22T09:59:00+00:00", state: "reading", says: null, open: null });
    await vi.waitFor(() => expect(find("[data-reading]")).not.toBeNull());
    expect(find("[data-check-said]")).toBeNull();
  });

  it("is listed under its own question", async () => {
    await readerAt({}, "");
    const group = all("[data-checks-group]").find((each) => each.querySelector('[data-check="reader"]'))!;
    expect([words(group.querySelector("h2")), words(row("reader"))]).toEqual(["Can this reader follow it?", "Reader slow"]);
  });

  it("shows the counts for each card, the findings, the report and the time of the oldest reading", async () => {
    const [term] = FINDINGS;
    await readerAt({ findings: { reader: [finding(term!.id, { text: term!.quote, note: term!.why })] } });
    expect([open(), words(find("[data-check-said]")), words(find("[data-check-age]"))]).toEqual(["reader", SAID, "3d ago"]);
    expect(all("[data-check-detail] th").map(words)).toEqual(["Section", "Quote", "Show"]);
    expect(words(find("[data-read-report]"))).toBe("Read the report");
    await press("[data-check-download]");
    expect(all("[data-download]").map(words)).toEqual(["Markdown", "JSON"]);
    expect(old()).toEqual([]);
  });

  it("shows a model's words as text", async () => {
    const markup = "<img src=x onerror=alert(1)>";
    await readerAt({ findings: { reader: [finding("a", { text: markup, note: markup })] } });
    expect(find("[data-finding]").textContent!.split(markup)).toHaveLength(3);
    expect(document.querySelector("img")).toBeNull();
  });

  it("says that its time is not known, where none is on record", async () => {
    await readerAt({ checks: [...checksOf(), { ...READER, read: null }] });
    expect(words(find("[data-check-age]"))).toBe("age unknown");
  });
});

describe("an out of date reader report", () => {
  it("says for each card what changed, and never that the report is older than the draft", async () => {
    await readerAt(stale(state("mine", { stale: true, why: "card" }), state("ece", { stale: true, why: "earlier chapters" })));
    await vi.waitFor(() => expect(old()).toEqual(["Out of date for ECE + ME: the card changed since.", "Out of date for ECE: what the earlier chapters teach changed since."]));
    expect(words(row("reader"))).toBe("Reader slow old");
    await press(row("uncited"));
    await press(row("reader"));
    await vi.waitFor(() => expect(old()).toHaveLength(2));
    expect(document.body.textContent).not.toContain("older than the draft");
  });

  it("counts again when the window comes back and a word was marked elsewhere", async () => {
    const files = { ...FILED, reports: [{ ...FILED.reports[0]!, answers: "a" as string | null }] };
    const { asked } = await readerAt({ reads: { ...READS, "/api/review/files?": files } });
    const before = asked("/api/review/results?").length;
    files.reports[0]!.answers = "b";
    window.dispatchEvent(new Event("focus"));
    await vi.waitFor(() => expect(asked("/api/review/results?").length).toBeGreaterThan(before));
  });

  it("names only the cards that are", async () => {
    await readerAt(stale(state("mine"), state("ece", { stale: true, why: "draft" })));
    await vi.waitFor(() => expect(old()).toEqual(["Out of date for ECE: the draft changed since."]));
  });

  it("says what holds for every cause while the cause is not at hand", async () => {
    const plan = stale();
    await readerAt({ ...plan, reads: { ...READS, "/api/review/reader?": "The report cannot be read." } });
    expect(old()).toEqual(["Out of date: the draft, a card or an earlier chapter changed since it was read."]);
  });
});

describe("Run on the Reader check", () => {
  it("opens Read as… on the card the draft was read with last, and fills the prompt", async () => {
    const { bodies } = await readerAt();
    useAgentStore().$patch({ session: { ...SESSION, binding: { draft: DRAFT } } as never });
    expect([words(find(RUN)), find("[data-check-run]")]).toEqual(["Run…", null]);
    await press(RUN);
    await vi.waitFor(() => expect(form().querySelector<HTMLSelectElement>("[data-read-as-card]")!.value).toBe("mine"));
    await vi.waitFor(() => expect(form().querySelector<HTMLButtonElement>("[data-read-as-add]")!.disabled).toBe(false));
    await press("[data-read-as-add]");
    expect(prompt()).toBe(["Read this draft as the reader on a card with the reader-read-through skill.", `Draft: ${DRAFT}`, "Card: mine", "Part: the whole draft"].join("\n"));
    expect(bodies("/api/review/reader/write")).toEqual([]);
  });

  it("is Run… while nobody has read the draft, and offers no report", async () => {
    await readerAt({ checks: [...checksOf(), { ...READER, ...NOT_RUN, read: null }], reads: { ...READS, "/api/review/reader?": "No reader has read this draft yet." } });
    expect([words(find(RUN)), words(find("[data-check-said]")), find("[data-read-report]"), find("[data-check-download]"), find("[data-check-age]"), find("[data-check-detail] [role=alert]")]).toEqual(["Run…", "Not run yet.", null, null, null, null]);
  });

  it("needs a new conversation with OpenCode, which starts no separate agent", async () => {
    await readerAt();
    useAgentStore().$patch({ session: { ...SESSION, harness: "opencode", resumed: true } as never });
    await press(RUN);
    expect(words(form().querySelector("[data-read-as-harness]"))).toContain("the reading needs a new conversation. Start one below, then press Run… again.");
    expect(form().querySelector("[data-read-as-add]")).toBeNull();
  });

  it("is off, and says why, while an editor holds text that is not saved", async () => {
    buffers.set(bufferKey(DRAFT), { text: "x", expect: "e".repeat(64) });
    await readerAt();
    expect([find<HTMLButtonElement>(RUN).disabled, reasonOf(find(RUN))]).toEqual([true, "Save first: the editor has unsaved changes."]);
  });

  it("does not wait for a check that runs, as it runs none itself", async () => {
    const { fetcher } = await readerAt({}, "&check=uncited");
    const answered = fetcher.getMockImplementation()!;
    fetcher.mockImplementation((path: string, init?: RequestInit) => (path === "/api/review/uncited/write" ? new Promise(() => undefined) : (answered as (path: string, init?: RequestInit) => ReturnType<typeof answered>)(path, init)));
    await press("[data-check-run]");
    await press(row("reader"));
    expect([find<HTMLButtonElement>(RUN).disabled, find("[data-check-waits]")]).toEqual([false, null]);
    await unfold();
    expect(reasonOf(find("[data-check-more] fieldset"))).toBe("Wait for Uncited to finish.");
  });

  it("offers its two reads under More, each in words of its own", async () => {
    await readerAt();
    await unfold();
    expect(all("[data-check-more] [data-run]").map(words)).toEqual(["Print to the console", "Print a card with the terms taught earlier…"]);
  });
});

describe("a reading an agent files", () => {
  it("shows without a reload, and only a reading does it", async () => {
    const { plan, asked } = await readerAt({ checks: [...checksOf(), { ...READER, ...NOT_RUN }] });
    const before = asked("/api/review/results?").length;
    await runs(`python -m chitragupta.review reader ${DRAFT} --card mine --brief`);
    await shown();
    expect(asked("/api/review/results?")).toHaveLength(before);
    plan.checks = [...checksOf(), READER];
    await runs(`python -m chitragupta.review reader ${DRAFT} --card mine`, true, "a1");
    await shown();
    expect(words(find("[data-check-said]"))).toBe(SAID);
  });
});

describe("Run all but slow", () => {
  it("leaves Reader out, and says that an agent does the reading", async () => {
    const { asked } = await readerAt({ checks: [check("uncited"), { ...READER, slow: false }] }, "&check=uncited");
    expect(all("[data-check-left]")).toEqual([]);
    await press("[data-checks-all]");
    await vi.waitFor(() => expect(words(find("[data-checks-all]"))).toBe("Run all but slow"));
    expect(asked("/write")).toEqual(["/api/review/uncited/write"]);
    expect(all("[data-check-left]").map(words)).toEqual(["Not among those run: an agent does the reading, when you ask for one."]);
  });
});
