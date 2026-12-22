import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getActivePinia } from "pinia";

import { saveDraftText } from "@/api/draftText";
import { Refusal } from "@/api/client";
import { placeFeedback } from "@/api/feedback";
import { useAgentStore } from "@/stores/agent";

import { BETTER, card, comment, ids, NOTE, openCard, placed, QUESTION, REWRITE, RUN, save, setUpFeedback, STEP, tell, told } from "./feedback-data";
import { settle } from "./landing-dom";
import { DRAFT, TEXT } from "./sources-data";
import { button, buttons, chip, click, deferred, disk, opened, reopened, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/draftText", async (original) => ({ ...(await original<typeof import("@/api/draftText")>()), saveDraftText: vi.fn() }));

const accept = async (id = "aaaa1111") => click(button(await openCard(id), "Accept"));
const type = async (at: number, insert: string) => {
  view().dispatch({ changes: { from: at, insert } });
  await settle();
};
const doc = () => view().state.doc.toString();

describe("the Feedback cards", () => {
  beforeEach(setUpFeedback);
  afterEach(tearDown);

  it("puts each comment beside its sentence, and those on another draft nowhere", async () => {
    await opened();
    expect(placeFeedback).not.toHaveBeenCalled();
    await tell(told([comment("dddd4444")], "content/drafts/other.md"));
    expect(ids()).toEqual([]);
    await tell();
    expect(new Set(ids())).toEqual(new Set(["aaaa1111", "bbbb2222", "cccc3333"]));
    expect(placeFeedback).toHaveBeenCalledTimes(1);
    expect(useAgentStore().feedback.map((one) => one.draft)).toEqual(["content/drafts/other.md"]);
    expect(text()).toContain("Feedback is not saved; a reload clears it.");
  });

  it("shows both texts and the warnings of a rewrite, and the words of a question", async () => {
    await opened();
    await tell();
    const rewrite = await openCard("aaaa1111");
    expect([...rewrite.querySelectorAll("blockquote")].map(text)).toEqual([STEP, BETTER]);
    expect(text(rewrite.querySelector("[data-warning]"))).toBe("⚠ Adds the number 7");
    expect(buttons(rewrite).slice(1)).toEqual(["Accept", "Edit here", "Discard"]);
    const question = await openCard("bbbb2222");
    expect(text(question)).toContain("Why quantum?");
    expect(buttons(question).slice(1)).toEqual(["Edit here", "Discard"]);
  });

  it("adds a later round to the comments already there, each once", async () => {
    await opened();
    await tell(told([NOTE]));
    await tell(told([NOTE, QUESTION]));
    expect(ids()).toHaveLength(2);
  });

  it("filters by kind", async () => {
    await opened();
    await tell();
    await chip("question", "Feedback");
    expect(ids()).toEqual(["bbbb2222"]);
    await chip("rewrite", "Feedback");
    expect(new Set(ids())).toEqual(new Set(["aaaa1111", "bbbb2222"]));
    await chip("all", "Feedback");
    await chip("note", "Feedback");
    expect(ids()).toEqual(["cccc3333"]);
  });

  it("puts an accepted rewrite in the unsaved text, names its run in the Save, and is then gone", async () => {
    await opened();
    await tell();
    await accept();
    expect(doc()).toBe(TEXT.replace(STEP, BETTER));
    expect(disk.text).toBe(TEXT);
    expect(text(card("aaaa1111")!.querySelector("[data-accepted]"))).toBe("accepted, save to keep");
    expect(buttons(card("aaaa1111")!)).toHaveLength(1);
    await save();
    expect(saveDraftText).toHaveBeenCalledWith(DRAFT, doc(), "e".repeat(64), [{ id: "aaaa1111", quote: STEP, text: BETTER, run: RUN }]);
    expect(new Set(ids())).toEqual(new Set(["bbbb2222", "cccc3333"]));
    await type(0, "x");
    await save();
    expect(vi.mocked(saveDraftText).mock.lastCall![3]).toEqual([]);
  });

  it("opens an accepted rewrite again when it was undone before the Save", async () => {
    await opened();
    await tell(told([REWRITE]));
    await accept();
    view().dispatch({ changes: { from: 0, to: doc().length, insert: `${TEXT}More.\n` } });
    await settle();
    await save();
    expect(buttons(await openCard("aaaa1111"))).toContain("Accept");
  });

  it("keeps an accepted rewrite accepted when new comments come before the Save", async () => {
    await opened();
    await tell(told([REWRITE]));
    await accept();
    await tell(told([NOTE]));
    expect(card("aaaa1111")!.querySelector("[data-accepted]")).not.toBeNull();
    await click(document.querySelector<HTMLElement>("[data-discard-all]")!);
    expect(ids()).toEqual(["aaaa1111"]);
    await save();
    expect(vi.mocked(saveDraftText).mock.lastCall![3]).toHaveLength(1);
    expect(ids()).toEqual([]);
  });

  it("says so, and changes nothing, when the sentence was changed under Accept", async () => {
    await opened();
    await tell(told([REWRITE]));
    const drawn = await openCard("aaaa1111");
    const target = button(drawn, "Accept");
    view().dispatch({ changes: { from: TEXT.indexOf(STEP) + 2, insert: "good " } });
    const now = doc();
    target.click();
    await settle();
    expect(doc()).toBe(now);
    expect(text(card("aaaa1111")!.querySelector("[role=alert]"))).toBe("The sentence no longer reads as it did; nothing was changed.");
  });

  it("follows edits elsewhere, dims a comment whose sentence is edited, and drops it at the Save", async () => {
    await opened();
    await tell(told([REWRITE, NOTE]));
    await type(0, "A new line.\n\n");
    expect(card("aaaa1111")!.dataset.edited).toBeUndefined();
    await click(button(await openCard("cccc3333"), "Edit here"));
    const { from, to } = view().state.selection.main;
    expect(view().state.sliceDoc(from, to)).toBe("Lines run three shifts");
    await type(from + 2, "NN");
    expect(card("cccc3333")!.dataset.edited).toBe("true");
    expect(text(await openCard("cccc3333"))).toContain("edited; goes at the next save if the sentence changed");
    await save();
    expect(ids()).toEqual(["aaaa1111"]);
    await accept();
    expect(doc()).toContain(BETTER);
  });

  it("discards one at once, and all of them", async () => {
    await opened();
    await tell();
    await click(button(await openCard("cccc3333"), "Discard"));
    expect(ids()).not.toContain("cccc3333");
    const folded = [...document.querySelectorAll<HTMLElement>("[data-feedback-card]")].find((one) => !one.querySelector("blockquote"))!;
    await click(button(folded, "Discard"));
    expect(ids()).toHaveLength(1);
    await click(document.querySelector<HTMLElement>("[data-discard-all]")!);
    expect(ids()).toEqual([]);
    expect(document.querySelector("[data-discard-all]")).toBeNull();
  });

  it("shows comments on a file newer than the editor's text as edited, and none can be accepted", async () => {
    await opened();
    Object.assign(disk, { text: `New.\n${TEXT}`, expect: "1".repeat(64) });
    await tell(told([REWRITE]));
    expect(card("aaaa1111")!.dataset.edited).toBe("true");
    expect(button(await openCard("aaaa1111"), "Accept").disabled).toBe(true);
  });

  it("keeps the comments and says why when they cannot be placed, and tries again when asked", async () => {
    vi.mocked(placeFeedback).mockRejectedValueOnce(new Refusal("no answer"));
    await opened();
    await tell();
    expect(ids()).toEqual([]);
    const problem = document.querySelector<HTMLElement>("[data-feedback-problem]")!;
    expect(text(problem)).toContain("The comments could not be placed: The server is not answering.");
    await click(button(problem, "Try again"));
    expect(ids()).toHaveLength(3);
    expect(document.querySelector("[data-feedback-problem]")).toBeNull();
  });

  it("takes only the latest answer, and a late failure says nothing", async () => {
    const slow = deferred();
    const failing = deferred();
    vi.mocked(placeFeedback)
      .mockImplementationOnce(async (_draft, quotes) => (await slow.promise, { ...placed(quotes), places: [] }))
      .mockImplementationOnce(async (_draft, quotes) => (await failing.promise, placed(quotes)));
    await opened();
    await tell(told([NOTE]));
    await tell(told([QUESTION]));
    await tell(told([REWRITE]));
    slow.done();
    failing.fail(new Error("no"));
    await settle();
    expect(ids()).toHaveLength(3);
    expect(document.querySelector("[data-feedback-problem]")).toBeNull();
  });

  it("keeps its comments while the editor is closed, with an accepted one still in the kept text", async () => {
    const { wrapper, router } = await opened();
    await tell(told([REWRITE, NOTE]));
    await accept();
    const pinia = getActivePinia()!;
    wrapper.unmount();
    await reopened(pinia, router);
    expect(new Set(ids())).toEqual(new Set(["aaaa1111", "cccc3333"]));
    expect(card("aaaa1111")!.querySelector("[data-accepted]")).not.toBeNull();
  });

  it("is absent from a dossier file's editor", async () => {
    await opened({ draft: DRAFT, name: "steering.md" });
    await tell();
    expect(ids()).toEqual([]);
    expect(document.querySelector("[data-feedback]")).toBeNull();
    expect(useAgentStore().feedback).toHaveLength(1);
  });
});
