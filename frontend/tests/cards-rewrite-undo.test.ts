import { redo, undo } from "@codemirror/commands";
import { getActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { saveDraftText } from "@/api/draftText";

import { BETTER, card as comment, comment as feedback, openCard, RUN, save, STEP, tell as tellFeedback, told } from "./feedback-data";
import { settle } from "./landing-dom";
import { answered, card, done, event, FIRST, OTHER, press, ready, reply, SECOND, setUpRewrites, tell, unfold, whole } from "./rewrite-cards-data";
import { button, click, reopened, tearDown, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/rewrite", () => ({ askRewrite: vi.fn(), refineRewrite: vi.fn(), rewriteState: vi.fn(), forgetRewrites: vi.fn() }));
vi.mock("@/api/agent", async (original) => ({ ...(await original<typeof import("@/api/agent")>()), interrupt: vi.fn(async () => undefined), openSession: vi.fn(() => new Promise(() => undefined)) }));
vi.mock("@/api/uncited", () => ({ searchPassages: vi.fn(), getUncitedCards: vi.fn(() => new Promise(() => undefined)), refileUncited: vi.fn() }));
vi.mock("@/api/draftText", async (original) => {
  const real = await original<typeof import("@/api/draftText")>();
  return { ...real, saveDraftText: vi.fn(), getDraftText: vi.fn(real.getDraftText) };
});

const LATER = { ...RUN, id: "rfedcba987654" };
const HIS = { id: "aaaa1111", quote: STEP, text: whole(FIRST), run: RUN, action: "tighten", label: "Tighten" };
const HERS = { id: "bbbb2222", quote: STEP, text: whole(SECOND), run: LATER, action: "clarify", label: "Clarify" };
const COMMENT = { id: "cccc3333", quote: STEP, text: BETTER, run: RUN };

const doc = () => view().state.doc.toString();
const change = async (from: number, to: number, insert: string) => {
  view().dispatch({ changes: { from, to, insert } });
  await settle();
};
const back = async () => {
  undo(view());
  await settle();
};
const forth = async () => {
  redo(view());
  await settle();
};
const byHand = () => change(doc().indexOf(STEP), doc().indexOf(STEP) + STEP.length, "My own words.");
const sent = async () => {
  await save();
  return vi.mocked(saveDraftText).mock.lastCall![3];
};
const second = () => tell(event({ id: OTHER, action: "clarify", label: "Clarify" }), done(SECOND, { id: OTHER, action: "clarify", label: "Clarify", reply: reply(SECOND, "bbbb2222"), run: LATER }));
const acceptComment = async () => click(button(await openCard("cccc3333"), "Accept"));
const commented = () => tellFeedback(told([feedback("cccc3333", { kind: "rewrite", text: BETTER })]));

describe("what a Save says was accepted, after an Undo", () => {
  beforeEach(setUpRewrites);
  afterEach(tearDown);

  it("names the second of two threads on one sentence once the first was undone", async () => {
    await ready();
    await answered();
    await second();
    await press("Accept");
    await back();
    await press("Accept", OTHER);
    expect(card()!.querySelector("[data-settled^=accepted]")).toBeNull();
    expect(await sent()).toEqual([HERS]);
  });

  it("names the first when the second was undone", async () => {
    await ready();
    await answered();
    await second();
    await press("Accept", OTHER);
    await back();
    await press("Accept");
    expect(await sent()).toEqual([HIS]);
  });

  it("tells a comment and a thread on one sentence apart, whichever was undone", async () => {
    await ready();
    await commented();
    await second();
    await acceptComment();
    await back();
    await press("Accept", OTHER);
    await back();
    await acceptComment();
    expect(card(OTHER)!.querySelector("[data-settled^=accepted]")).toBeNull();
    await back();
    await press("Accept", OTHER);
    expect(comment("cccc3333")!.querySelector("[data-settled^=accepted]")).toBeNull();
    expect(await sent()).toEqual([HERS]);
  });

  it("names no thread and no comment once undone and typed over by hand", async () => {
    await ready();
    await answered();
    await commented();
    await press("Accept");
    await back();
    await acceptComment();
    await back();
    await byHand();
    expect(await sent()).toEqual([]);
  });

  it("sees an Undo that something else follows at once", async () => {
    await ready();
    await answered();
    await press("Accept");
    undo(view());
    await byHand();
    expect(await sent()).toEqual([]);
  });

  it("names it again after a Redo", async () => {
    await ready();
    await answered();
    await press("Accept");
    await back();
    await forth();
    expect(card()!.querySelector("[data-settled^=accepted]")).not.toBeNull();
    expect(await sent()).toEqual([HIS]);
  });

  it("names the second of two threads that gave the very same reply, once the first was undone", async () => {
    await ready();
    await answered();
    await tell(event({ id: OTHER, action: "clarify", label: "Clarify" }), done(FIRST, { id: OTHER, action: "clarify", label: "Clarify", reply: reply(FIRST, "bbbb2222"), run: LATER }));
    await press("Accept");
    await back();
    await press("Accept", OTHER);
    expect(card()!.querySelector("[data-settled^=accepted]")).toBeNull();
    expect(await sent()).toEqual([{ ...HERS, text: whole(FIRST) }]);
  });

  it("names a reply that begins with the whole old sentence, after the editor is closed and opened again", async () => {
    const longer = `${STEP} It lags.`;
    const { wrapper, router } = await ready();
    const given = reply(FIRST);
    await tell(event(), done(FIRST, { reply: { ...given, comment: { ...given.comment, text: longer } } }));
    await press("Accept");
    const pinia = getActivePinia()!;
    wrapper.unmount();
    await reopened(pinia, router);
    await change(0, 0, "Above.\n\n");
    expect(card()!.querySelector("[data-settled^=accepted]")).not.toBeNull();
    expect(await sent()).toEqual([{ ...HIS, text: longer.replace(" It lags", "\nIt lags") }]);
  });

  it("still names a comment edited by hand, and through the Undo of a later edit", async () => {
    await ready();
    await commented();
    await acceptComment();
    await change(doc().indexOf(BETTER) + 5, doc().indexOf(BETTER) + 5, " indeed");
    await change(0, 0, "Above.\n\n");
    await back();
    expect(await sent()).toEqual([COMMENT]);
  });

  it("still names a thread edited by hand, and through the Undo of a later edit", async () => {
    await ready();
    await answered();
    await press("Accept");
    await change(doc().indexOf("lags") + 4, doc().indexOf("lags") + 4, " far behind");
    await change(0, 0, "Above.\n\n");
    await back();
    expect(card()!.querySelector("[data-settled^=accepted]")).not.toBeNull();
    expect(await sent()).toEqual([HIS]);
  });

  it("names the reply that a Redo brings back, not the one that came since", async () => {
    await ready();
    await answered();
    await press("Accept");
    await back();
    await tell(event({ asked: "Again" }), done(SECOND, { asked: "Again", run: LATER }));
    await forth();
    expect(card()!.querySelector("[data-settled^=accepted]")).not.toBeNull();
    expect(await sent()).toEqual([HIS]);
  });

  it("names a comment accepted in the text", async () => {
    await ready();
    await commented();
    await acceptComment();
    expect(await sent()).toEqual([COMMENT]);
  });

  it("takes a wrapped rewrite back whole, and the card says it is no longer accepted", async () => {
    await ready();
    const before = doc();
    const long = "keeps its state in step with the asset it mirrors, seconds behind it";
    await answered(long);
    await press("Accept");
    expect(doc()).not.toContain(whole(long));
    expect(doc().split(/\s+/).join(" ")).toContain(whole(long));
    expect(card()!.querySelector("[data-settled^=accepted]")).not.toBeNull();
    await back();
    expect(doc()).toBe(before);
    expect(card()!.querySelector("[data-settled^=accepted]")).toBeNull();
    await forth();
    expect(card()!.querySelector("[data-settled^=accepted]")).not.toBeNull();
    const [named] = (await sent()) as [typeof HIS];
    expect(named).toMatchObject({ ...HIS, id: "bbbb2222", text: expect.stringContaining("\n") });
    expect(named.text.split(/\s+/).join(" ")).toBe(whole(long));
    expect(vi.mocked(saveDraftText).mock.lastCall![1]).toContain(named.text);
  });

  it("shows a card as edited, and accepts nothing, once its sentence was split into two paragraphs", async () => {
    await ready();
    await answered();
    const at = doc().indexOf(STEP) + STEP.indexOf(" keeps") + 1;
    await change(at, at, "\n\n");
    const split = doc();
    expect(card()!.dataset.edited).toBe("true");
    expect(card()!.querySelector("[data-settled^=edited]")).not.toBeNull();
    await unfold();
    expect(button(card()!, "Accept").disabled).toBe(true);
    await press("Accept");
    expect(doc()).toBe(split);
    expect(await sent()).toEqual([]);
  });
});
