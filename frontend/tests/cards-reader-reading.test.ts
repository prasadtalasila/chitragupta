import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { applyEvent, emptyConversation, READING_LOST } from "@/agent/reduce";
import { cancelReading } from "@/api/agent";
import type { AgentEvent, ReadingEvent } from "@/api/generated/webapp/agent-event";
import { listCards } from "@/api/profile";
import { onlyReading, readAsk, readHere } from "@/cards/reader/ask";
import ReadingLine from "@/cards/reader/ReadingLine.vue";
import { clockOf } from "@/lib/day";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";

import { SESSION } from "./agent-dom";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { CARD_ROWS } from "./reader-data";
import { refused } from "./reader-dom";
import { DRAFT } from "./sources-data";
import { button, buttons, click, text } from "./sources-dom";

vi.mock("@/api/agent", async (real) => ({ ...(await real<object>()), cancelReading: vi.fn(async () => undefined) }));
vi.mock("@/api/profile", () => ({ COPY: "", listCards: vi.fn() }));

const STARTED = "2026-12-30T14:05:09+00:00";
const EVENT: ReadingEvent = { kind: "reading", seq: 5, agent: null, id: "r1", draft: DRAFT, card: "ece", started: STARTED, state: "reading", says: null, open: null };
const SAVED = "Saved: 3 wording, 1 correction.";
const ASK = `Read this draft as the reader on a card with the reader-read-through skill.\nDraft: ${DRAFT}\nCard: ece\nPart: the whole draft`;

let seq = 10;
const tell = async (fields: Partial<ReadingEvent> = {}) => {
  useAgentStore().receive({ ...EVENT, ...fields, seq: seq++ });
  await settle();
};
const asked = (words: string) => useAgentStore().receive({ kind: "prompt", seq: seq++, agent: null, text: words, turn: 1 });
const root = () => document.querySelector<HTMLElement>("[data-readings]")!;
const line = (id = "r1") => document.querySelector<HTMLElement>(`[data-reading="${id}"]`);
const said = (id = "r1") => text(line(id)?.querySelector("span"));

async function mounted(session: object = {}) {
  const found = await mountWithApp(ReadingLine, { draft: DRAFT });
  useAgentStore().$patch({ session: { ...SESSION, state: "running", ...session } as never });
  useConnectionStore().link = "connected";
  asked(ASK);
  await settle();
  return found;
}

describe("the line beside a draft while an agent reads it", () => {
  beforeEach(() => {
    vi.mocked(cancelReading).mockReset().mockResolvedValue(undefined);
    vi.mocked(listCards).mockReset().mockResolvedValue({ verb: "profile card list", command: "c", version: "1", cards: CARD_ROWS, notes: [] });
  });
  afterEach(unmountAll);

  it("shows nothing, and is there to be spoken, until a reading is heard of", async () => {
    await mounted();
    expect([line(), root().getAttribute("role"), root().getAttribute("aria-atomic"), root().className]).toEqual([null, "status", "false", "sr-only"]);
    expect(listCards).not.toHaveBeenCalled();
    await tell({ draft: "content/drafts/other.md" });
    expect(line()).toBeNull();
  });

  it("says who reads, since when, and what editing meanwhile costs", async () => {
    await mounted();
    await tell();
    expect(said()).toBe(`Reading as ECE, started ${clockOf(STARTED)}. You can keep editing. If you change a sentence before it is done, a finding about it will not show.`);
    expect(clockOf(STARTED)).toMatch(/^\d\d:\d5$/);
  });

  it("waits for the card's title, so that it is spoken once", async () => {
    let done: (found: Awaited<ReturnType<typeof listCards>>) => void = () => undefined;
    vi.mocked(listCards).mockImplementation(() => new Promise((free) => (done = free)));
    await mounted();
    await tell();
    expect(line()).toBeNull();
    done({ verb: "profile card list", command: "c", version: "1", cards: CARD_ROWS, notes: [] });
    await settle();
    expect(said()).toContain("Reading as ECE,");
  });

  it("names the card by its file when the titles cannot be read", async () => {
    vi.mocked(listCards).mockRejectedValue(refused("no"));
    await mounted();
    await tell();
    expect(said()).toContain("Reading as ece,");
  });

  it("promises no editing while the agent holds the draft", async () => {
    await mounted({ binding: { draft: DRAFT } });
    await tell();
    expect(said()).toBe(`Reading as ECE, started ${clockOf(STARTED)}.`);
  });

  it("follows it through saving to its outcome, which goes when it is closed", async () => {
    await mounted();
    await tell();
    await tell({ state: "saving" });
    expect(said()).toBe("Saving the findings of the reading as ECE.");
    expect(button(line()!, "Cancel").getAttribute("aria-disabled")).toBe("true");
    await click(button(line()!, "Cancel"));
    expect(cancelReading).not.toHaveBeenCalled();
    await tell({ state: "done", says: SAVED });
    expect(said()).toBe(`Reading as ECE: ${SAVED}`);
    await click(button(line()!, "Close"));
    expect(line()).toBeNull();
  });

  it("leads to the findings it saved, but not where they are listed or when none is open", async () => {
    const link = () => line()!.querySelector<HTMLAnchorElement>("[data-reading-findings]");
    const { router } = await mounted();
    await router.push("/drafts/a/survey?step=content&mode=edit");
    await tell();
    await tell({ state: "done", says: SAVED, open: 4 });
    expect([text(link()), link()!.getAttribute("href")]).toEqual(["See the findings", "#/drafts/a/survey?step=checks&check=reader"]);
    await click(link()!);
    await vi.waitFor(() => expect(router.currentRoute.value.query.check).toBe("reader"));
    await settle();
    expect(link()).toBeNull();
    await router.push("/drafts/a/survey");
    await tell();
    await tell({ state: "done", says: "Saved: no findings. It replaces 2 earlier ones.", open: 0 });
    expect([said(), link()]).toEqual(["Reading as ECE: Saved: no findings. It replaces 2 earlier ones.", null]);
  });

  it("cancels a request that asks for this reading alone, at once", async () => {
    await mounted();
    await tell();
    await click(button(line()!, "Cancel"));
    expect(vi.mocked(cancelReading).mock.calls).toEqual([[useAgentStore().tab, "r1"]]);
    await tell({ state: "stopping" });
    expect([said(), button(line()!, "Cancel").getAttribute("aria-disabled")]).toEqual(["Stopping the reading as ECE…", "true"]);
    await tell({ state: "cancelled", says: "Cancelled. Nothing was saved." });
    expect(said()).toBe("Reading as ECE: Cancelled. Nothing was saved.");
  });

  it("says first that a larger request stops whole", async () => {
    await mounted();
    asked(`${ASK}\nThen fix the first finding.`);
    await tell();
    await click(button(line()!, "Cancel"));
    expect(text(line()!.querySelector("[data-reading-more]"))).toBe("This stops your whole request.");
    expect(said()).toBe(`Reading as ECE, started ${clockOf(STARTED)}.`);
    expect([cancelReading, document.activeElement?.textContent?.trim()]).toEqual([expect.objectContaining({ mock: expect.objectContaining({ calls: [] }) }), "Stop it all"]);
    await click(button(line()!, "Keep it"));
    expect([buttons(line()!), document.activeElement?.textContent?.trim()]).toEqual([["Cancel"], "Cancel"]);
    expect(cancelReading).not.toHaveBeenCalled();
    await click(button(line()!, "Cancel"));
    await click(button(line()!, "Stop it all"));
    expect(cancelReading).toHaveBeenCalledTimes(1);
  });

  it("asks nothing more once saving began under the question", async () => {
    await mounted();
    asked("Read it, then fix it.");
    await tell();
    await click(button(line()!, "Cancel"));
    await tell({ state: "saving" });
    expect(buttons(line()!)).toEqual(["Cancel"]);
  });

  it("asks first when another reading runs in the same request", async () => {
    await mounted();
    await tell();
    await tell({ id: "r2", card: "mine" });
    expect(document.querySelectorAll("[data-reading]")).toHaveLength(2);
    await click(button(line("r2")!, "Cancel"));
    expect(line("r2")!.querySelector("[data-reading-more]")).not.toBeNull();
  });

  it("asks first when the page never saw the request", async () => {
    await mounted();
    useAgentStore().items = [];
    await tell();
    await click(button(line()!, "Cancel"));
    expect(line()!.querySelector("[data-reading-more]")).not.toBeNull();
  });

  it("keeps the reason of a refused cancel for the Agent pane", async () => {
    vi.mocked(cancelReading).mockRejectedValue(refused("no"));
    await mounted();
    await tell();
    await click(button(line()!, "Cancel"));
    expect(useAgentStore().notice).not.toBeNull();
  });

  it("goes while the page hears nothing from the agent, and comes back with it", async () => {
    await mounted();
    await tell();
    useConnectionStore().link = "offline";
    await settle();
    expect(line()).toBeNull();
    useConnectionStore().link = "connected";
    await settle();
    expect(line()).not.toBeNull();
    await tell({ state: "failed", says: "Nothing was saved: x" });
    useConnectionStore().link = "offline";
    await settle();
    expect(line()).not.toBeNull();
  });
});

describe("what the page keeps of a reading", () => {
  const over: ReadingEvent = { ...EVENT, seq: 7, state: "done", says: SAVED };
  const session = (at: number) => ({ ...SESSION, seq: at }) as AgentEvent;
  const after = (...events: AgentEvent[]) => {
    const state = emptyConversation();
    for (const event of events) applyEvent(state, event);
    return Object.values(state.readings).map((one) => [one.id, one.state, one.says]);
  };

  it("passes over how one ended when it did not hear it begin", () => {
    expect(after(session(1), over)).toEqual([]);
    expect(after(session(1), EVENT, over)).toEqual([["r1", "done", SAVED]]);
  });

  it("drops the earlier outcome of a draft when its next reading begins", () => {
    const other = { ...EVENT, id: "r0", draft: "content/drafts/other.md" };
    expect(after(session(1), { ...other, seq: 2 }, { ...other, seq: 3, state: "failed", says: "x" }, EVENT, over, { ...EVENT, id: "r2", seq: 8 })).toEqual([
      ["r0", "failed", "x"],
      ["r2", "reading", null],
    ]);
  });

  it("ends one whose conversation is gone, and leaves an outcome as it was", () => {
    expect(after(session(4), EVENT, session(2))).toEqual([["r1", "failed", READING_LOST]]);
    expect(after(session(4), EVENT, over, session(2))).toEqual([["r1", "done", SAVED]]);
    expect(after(session(4), EVENT, { kind: "closed", seq: 9, agent: null, why: "server_stopping" })).toEqual([["r1", "failed", READING_LOST]]);
  });
});

describe("whether a request asks for one reading alone", () => {
  const reading = { draft: DRAFT, card: "ece", part: "Results, line 84", alone: true };
  beforeEach(() => void setActivePinia(createPinia()));

  it("does for what the form writes", () => {
    for (const words of [readAsk(reading), `\n${readAsk({ ...reading, alone: false })}\n`, readHere(reading, "content/dossiers/x"), readHere(reading, null)]) {
      expect(onlyReading(words, reading), words).toBe(true);
      expect(onlyReading(words, { ...reading, card: "mine" }), words).toBe(false);
    }
  });

  it("does not for anything more or less", () => {
    const form = readAsk(reading);
    for (const words of ["", "Read it as ece.", `Hello.\n${form}`, `${form}\n${form}`, `${form}\nand fix it`]) expect(onlyReading(words, reading), words).toBe(false);
  });
});
