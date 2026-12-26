import { redo, undo } from "@codemirror/commands";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { saveDraftText } from "@/api/draftText";
import { forgetRewrites } from "@/api/rewrite";
import { useAgentStore } from "@/stores/agent";

import { card as comment, comment as feedback, openCard, RUN, save, STEP, tell as tellFeedback, told } from "./feedback-data";
import { settle } from "./landing-dom";
import { answered, card, done, elsewhere, event, FIRST, ID, ids, LINES, names, OTHER, press, quotes, ready, SECOND, SELECTED, setUpRewrites, tell, whole, unfold } from "./rewrite-cards-data";
import { TEXT } from "./sources-data";
import { button, click, disk, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/rewrite", () => ({ askRewrite: vi.fn(), refineRewrite: vi.fn(), rewriteState: vi.fn(), forgetRewrites: vi.fn() }));
vi.mock("@/api/agent", async (original) => ({ ...(await original<typeof import("@/api/agent")>()), interrupt: vi.fn(async () => undefined), openSession: vi.fn(() => new Promise(() => undefined)) }));
vi.mock("@/api/uncited", () => ({ searchPassages: vi.fn(), getUncitedCards: vi.fn(() => new Promise(() => undefined)), refileUncited: vi.fn() }));
vi.mock("@/api/draftText", async (original) => {
  const real = await original<typeof import("@/api/draftText")>();
  return { ...real, saveDraftText: vi.fn(), getDraftText: vi.fn(real.getDraftText) };
});

const doc = () => view().state.doc.toString();
const type = async (at: number, insert: string) => {
  view().dispatch({ changes: { from: at, insert } });
  await settle();
};
const accepted = () => vi.mocked(saveDraftText).mock.lastCall![3];
const SENT = { id: "aaaa1111", quote: STEP, text: whole(FIRST), run: RUN, action: "tighten", label: "Tighten" };

describe("accepting a rewrite", () => {
  beforeEach(setUpRewrites);
  afterEach(tearDown);

  it("puts an accepted reply in the unsaved text and names its run and action in the Save", async () => {
    await ready();
    await answered();
    await press("Accept");
    expect(doc()).toBe(TEXT.replace(STEP, whole(FIRST)));
    expect(disk.text).toBe(TEXT);
    expect(text(card()!.querySelector("[data-settled^=accepted]"))).toContain("accepted, save to keep");
    expect(names()).toEqual([]);
    await save();
    expect(accepted()).toEqual([SENT]);
    expect(ids()).toEqual([]);
    expect(forgetRewrites).toHaveBeenCalledWith(useAgentStore().tab, [ID]);
  });

  it("opens again on Undo, sends nothing for it, and takes it back on Redo", async () => {
    await ready();
    await answered();
    await press("Accept");
    undo(view());
    await settle();
    expect(names()).toEqual(["Accept", "Again", "Reject", "Send"]);
    redo(view());
    await settle();
    expect(card()!.querySelector("[data-settled^=accepted]")).not.toBeNull();
    undo(view());
    await type(TEXT.length, "More.\n");
    await save();
    expect(accepted()).toEqual([]);
    expect(ids()).toEqual([ID]);
  });

  it("saves a comment's rewrite and a thread's together", async () => {
    await ready();
    await tellFeedback(told([feedback("cccc3333", { kind: "rewrite", quote: LINES, text: "Lines run all day" })]));
    await answered();
    await click(button(await openCard("cccc3333"), "Accept"));
    await press("Accept");
    await save();
    expect(accepted()).toEqual([{ id: "cccc3333", quote: LINES, text: "Lines run all day", run: RUN }, SENT]);
    expect(ids()).toEqual([]);
    expect(comment("cccc3333")).toBeNull();
  });

  it("keeps two threads on two sentences apart, each open on its own card", async () => {
    await ready();
    await answered();
    await tell(elsewhere());
    expect(ids()).toEqual([ID, OTHER]);
    expect(quotes(OTHER)).toEqual([LINES]);
    await press("Accept");
    expect(card(OTHER)!.dataset.edited).toBeUndefined();
  });

  it("dims a second thread on the same sentence once the first is accepted", async () => {
    await ready();
    await answered();
    await tell(event({ id: OTHER }), done(SECOND, { id: OTHER }));
    await press("Accept");
    expect(card(OTHER)!.dataset.edited).toBe("true");
    expect(button(await unfold(OTHER), "Accept").disabled).toBe(true);
  });

  it("follows edits elsewhere, and dims while its sentence is edited until a Save drops it", async () => {
    await ready();
    await tell(event());
    await type(0, "A new line.\n\n");
    expect(card()!.dataset.edited).toBeUndefined();
    await type(doc().indexOf(STEP) + 6, "NN");
    expect(card()!.dataset.edited).toBe("true");
    await tell(done());
    expect(card()!.dataset.edited).toBe("true");
    await unfold();
    expect(quotes()).toEqual([SELECTED, FIRST]);
    expect(text(card())).toContain("edited; goes at the next save if the sentence changed");
    expect(button(card()!, "Accept").disabled).toBe(true);
    await save();
    expect(ids()).toEqual([]);
    expect(forgetRewrites).toHaveBeenCalledWith(useAgentStore().tab, [ID]);
  });

  it("says so, and changes nothing, when the sentence was changed under Accept", async () => {
    await ready();
    await answered();
    const target = button(card()!, "Accept");
    view().dispatch({ changes: { from: TEXT.indexOf(STEP) + 2, insert: "good " } });
    const now = doc();
    target.click();
    await settle();
    expect(doc()).toBe(now);
    expect(text((await unfold()).querySelector("[role=alert]"))).toBe("The sentence no longer reads as it did; nothing was changed.");
  });

  it("folds the earlier reply when a later one replaces it, and accepts the later", async () => {
    await ready();
    await answered();
    await tell(event({ asked: "follow it" }));
    expect(quotes()).toEqual([SELECTED, FIRST]);
    expect(button(card()!, "Accept").disabled).toBe(true);
    await tell(done(SECOND, { asked: "follow it" }));
    expect(text(card()!.querySelector("details summary"))).toBe(`Earlier: ${FIRST}`);
    expect(quotes()).toEqual([SELECTED, SECOND]);
    await press("Accept");
    expect(doc()).toBe(TEXT.replace(STEP, whole(SECOND)));
  });

  it("can be rejected from its folded row, and not once accepted", async () => {
    await ready();
    await answered();
    await click(card()!.querySelector<HTMLElement>("[data-row-toggle]")!);
    expect(names()).toEqual(["Reject"]);
    await click(card()!.querySelector<HTMLElement>("[data-row-toggle]")!);
    await press("Accept");
    await click(card()!.querySelector<HTMLElement>("[data-row-toggle]")!);
    expect(names()).toEqual([]);
    undo(view());
    await settle();
    await press("Reject");
    expect(ids()).toEqual([]);
  });
});
